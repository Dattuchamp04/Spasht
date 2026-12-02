"""analyze(): upload -> verified record. reassess(): apply the user's confirmations."""
from __future__ import annotations

import time
import uuid
from typing import Optional

from . import ingest as ing
from .extract.entities import find_entities
from .extract.injection import find_injection_lines
from .extract.labs import parse_labs, assess
from .extract.pii import mask_pii
from .extract.subject import extract_subject, extract_report_date
from .gates import enforce_extraction
from .glossary import load as load_glossary
from .record import Record, Subject

QUALITY_MEDIAN_MIN = 0.80
QUALITY_LOW_FRACTION_MAX = 0.30


def analyze_ingested(doc: ing.Ingested, report_id: Optional[str] = None) -> Record:
    g = load_glossary()
    t0 = time.perf_counter()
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
    if doc.conf_spans and doc.ocr_engine.startswith("tesseract"):   # page-level quality gate (Tesseract-calibrated)
        confs = sorted(w[2] for w in doc.conf_spans)
        r.image_quality = confs[len(confs) // 2]
        frac_low = sum(c < 0.80 for c in confs) / len(confs)
        r.low_quality = r.image_quality < QUALITY_MEDIAN_MIN or frac_low > QUALITY_LOW_FRACTION_MAX
        if r.low_quality:
            r.log("extraction", "flagged", f"photo too unclear (median confidence {r.image_quality:.2f}, "
                                           f"{frac_low:.0%} of words unclear): every value held for confirmation")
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


def analyze_bytes(data: bytes, filename: str, report_id: Optional[str] = None) -> Record:
    t0 = time.perf_counter()
    doc = ing.from_bytes(data, filename)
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
