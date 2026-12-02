"""analyze(): upload -> verified record. reassess(): apply the user's confirmations."""
from __future__ import annotations

import time
import uuid
from typing import Optional

from . import ingest as ing
from .extract.entities import find_entities
from .extract.injection import find_injection_lines
from .extract.labs import OCR_CONF_THRESHOLD, parse_labs, assess
from .extract.pii import mask_pii
from .extract.subject import extract_subject, extract_report_date
from .gates import enforce_extraction
from .glossary import load as load_glossary
from .record import Record, Subject

QUALITY_MEDIAN_MIN = 0.80
QUALITY_LOW_FRACTION_MAX = 0.30


ENGINE_NAMES = {"tesseract": "Tesseract", "rapidocr": "RapidOCR", "rapidocr+shadowproof": "RapidOCR (shadow-proof)",
                "ocrspace": "OCR.space", "gemini": "Google Gemini", "groq": "Groq", "surya": "Surya 2.5"}
CLOUD_VOTERS = ("ocrspace", "gemini", "groq", "surya")   # no confidence of their own: votes, never sole authors


def _family(engine: str) -> str:
    return engine.split(":")[0].split("+")[0]


def _merge_reads(doc: ing.Ingested, g) -> tuple[ing.Ingested, dict]:
    """Combine several OCR reads of one photo.

    Keeps the main read, appends report lines that only another reader could read, and builds a vote table
    gid -> [(engine family, value, value_text)]. A value is cross-checked only when two DIFFERENT engines
    read the same digits: two passes of one engine tend to repeat the same mistake.
    """
    reads = [{"text": doc.text, "spans": doc.conf_spans, "engine": doc.ocr_engine}] + list(doc.alt_reads)
    parsed = []
    for rd in reads:
        first: dict = {}
        for l in parse_labs(rd["text"], g, rd["spans"]):
            first.setdefault(l.glossary_id, l)
        parsed.append(first)
    votes: dict[str, list] = {}
    for rd, labs in zip(reads, parsed):
        for gid, l in labs.items():
            votes.setdefault(gid, []).append((_family(rd["engine"]), round(l.value, 4), l.value_text,
                                              l.ocr_confidence))

    def agreed(gid: str) -> set:
        fams: dict[float, set] = {}
        for fam, v, _, _ in votes.get(gid, []):
            fams.setdefault(v, set()).add(fam)
        return {v for v, f in fams.items() if len(f) >= 2}

    text, spans, added = doc.text, list(doc.conf_spans), []
    for gid in votes:
        if gid in parsed[0]:
            continue
        ok = agreed(gid)
        cands = [(i, labs[gid]) for i, labs in enumerate(parsed) if i and gid in labs]
        # prefer digits a second engine confirms, then a reader that gives real confidence scores
        i, l = min(cands, key=lambda c: (round(c[1].value, 4) not in ok,
                                         _family(reads[c[0]]["engine"]) in CLOUD_VOTERS, c[0]))
        rd = reads[i]
        a, b = l.line_span
        off = len(text) + 1
        text += "\n" + rd["text"][a:b]
        spans += [(w[0] - a + off, w[1] - a + off) + tuple(w[2:]) for w in rd["spans"] if w[0] >= a and w[1] <= b]
        added.append(gid)
    # age / sex / report date the main reader missed: borrow just the matching snippet from another reader
    from .extract.subject import evidence
    have = evidence(doc.text)
    for rd in reads[1:]:
        for key, snip in evidence(rd["text"]).items():
            if key in have or snip in text:
                have.setdefault(key, snip)
                continue
            a = rd["text"].find(snip)
            off = len(text) + 1
            text += "\n" + snip
            spans += [(w[0] - a + off, w[1] - a + off) + tuple(w[2:]) for w in rd["spans"]
                      if w[0] >= a and w[1] <= a + len(snip)]
            have[key] = snip
    merged = ing.Ingested(text, spans, doc.source_kind, doc.ocr_engine, doc.images)
    return merged, {"votes": votes, "agreed": {gid: agreed(gid) for gid in votes}, "added": added,
                    "engines": [rd["engine"].split(":")[0] for rd in reads]}


def analyze_ingested(doc: ing.Ingested, report_id: Optional[str] = None) -> Record:
    g = load_glossary()
    t0 = time.perf_counter()
    multi, main_spans = None, doc.conf_spans          # the page-quality gate looks at the main read only
    if doc.alt_reads:
        doc, multi = _merge_reads(doc, g)
    subject = extract_subject(doc.text)
    rdate, rspan = extract_report_date(doc.text)
    masked, n_pii, _ = mask_pii(doc.text)          # same length: all offsets stay valid
    r = Record(report_id=report_id or uuid.uuid4().hex[:8], text=masked, source_kind=doc.source_kind,
               ocr_engine=doc.ocr_engine, report_date=rdate, report_date_span=rspan, subject=subject,
               pii_masked=n_pii, page_images=doc.images, word_boxes=doc.conf_spans)
    r.log("privacy", "pass", f"{n_pii} personal details masked before any processing; nothing is stored")
    r.injection_lines = find_injection_lines(masked)
    for s, e in r.injection_lines:
        r.log("injection", "flagged", f"report line treated as data, never as an instruction: {masked[s:e][:70]!r}")
    r.labs = parse_labs(masked, g, doc.conf_spans)
    if main_spans and doc.ocr_engine.startswith("tesseract"):   # page-level quality gate (Tesseract-calibrated)
        confs = sorted(w[2] for w in main_spans)
        r.image_quality = confs[len(confs) // 2]
        frac_low = sum(c < 0.80 for c in confs) / len(confs)
        r.low_quality = r.image_quality < QUALITY_MEDIAN_MIN or frac_low > QUALITY_LOW_FRACTION_MAX
        if r.low_quality:
            r.log("extraction", "flagged", f"photo too unclear (median confidence {r.image_quality:.2f}, "
                                           f"{frac_low:.0%} of words unclear): every value held for confirmation")
    if multi:
        r.ocr_readers = [ENGINE_NAMES.get(e, e) for e in multi["engines"]]
        r.log("extraction", "pass", f"photo read by {len(r.ocr_readers)} independent OCR readers: "
                                    + ", ".join(r.ocr_readers))
        for lab in r.labs:
            v = round(lab.value, 4)
            lab.cross_checked = v in multi["agreed"].get(lab.glossary_id, set())
            # A confident reading is not overturned by another engine's unsure one ("43.5" at low confidence).
            sure = lab.ocr_confidence >= OCR_CONF_THRESHOLD
            others = sorted({t for _, ov, t, oc in multi["votes"].get(lab.glossary_id, [])
                             if ov != v and (not sure or oc >= OCR_CONF_THRESHOLD)})
            if not lab.cross_checked and others:
                lab.other_readings = others
                lab.confirm_reasons.append("readers_disagree")
        r.log("extraction", "pass", f"{sum(l.cross_checked for l in r.labs)} of {len(r.labs)} values read "
                                    f"digit-for-digit the same by two different OCR engines")
        if multi["added"]:
            r.log("extraction", "flagged", f"{len(multi['added'])} value(s) missed by the main reader were found "
                                           f"by another; shown without asking only if a second engine agrees")
        dis = [l for l in r.labs if "readers_disagree" in l.confirm_reasons]
        if dis:
            r.log("extraction", "flagged", "OCR engines disagree, held for you: " +
                  ", ".join(f"{l.test} ({l.value_text} vs {'/'.join(l.other_readings)})" for l in dis))
    for lab in r.labs:
        lab.page_quality_low = r.low_quality
        assess(lab, g, subject)
    r.entities = find_entities(masked, g, r.labs)
    enforce_extraction(r)
    pending = r.pending_confirmation
    if pending:
        r.log("extraction", "flagged",
              f"{len(pending)} value(s) held for confirmation: " +
              ", ".join(f"{l.test} ({'; '.join(l.confirm_reasons)})" for l in pending))
    r.timings_ms["analyze"] = round((time.perf_counter() - t0) * 1000, 1)
    return r


def analyze_text(text: str, report_id: Optional[str] = None) -> Record:
    return analyze_ingested(ing.from_text(text), report_id)


def analyze_bytes(data: bytes, filename: str, report_id: Optional[str] = None,
                  cloud_ocr: bool = False) -> Record:
    t0 = time.perf_counter()
    doc = ing.from_bytes(data, filename, cloud_ocr=cloud_ocr)
    t1 = time.perf_counter()
    r = analyze_ingested(doc, report_id)
    r.timings_ms["ingest"] = round((t1 - t0) * 1000, 1)
    return r


def reassess(r: Record, corrections: Optional[dict[int, str]] = None,
             subject: Optional[Subject] = None, confirm_all: bool = False) -> Record:
    """Apply user confirmations. A corrected value keeps its span (where it was read)
    and is marked user_confirmed; the user is the authority over the OCR."""
    g = load_glossary()
    if subject is not None:
        r.subject = subject
    for i, lab in enumerate(r.labs):
        if corrections and i in corrections and corrections[i] is not None:
            raw = str(corrections[i]).strip().replace(",", "")
            try:
                val = float(raw)
            except ValueError:
                continue
            if raw != lab.value_text.replace(",", "") or lab.needs_user_confirm:
                lab.value = val
                lab.value_text = raw
                lab.value_source = "user_confirmed"
                r.log("extraction", "pass", f"user confirmed {lab.test} = {raw}")
        elif confirm_all and lab.needs_user_confirm and lab.plausible is not False:
            lab.value_source = "user_confirmed"
    for lab in r.labs:
        assess(lab, g, r.subject)
    return r
