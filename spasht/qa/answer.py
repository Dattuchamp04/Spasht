"""Answer a question about THIS report. Templated value answers, glossary definitions,
or a verbatim line from the report. Never free-written text."""
from __future__ import annotations

import os
import re
from dataclasses import dataclass, field
from typing import Optional

from rapidfuzz import fuzz

from ..gates import verify
from ..glossary import load as load_glossary
from ..record import Record
from ..render.renderer import templates, lab_text
from ..textutil import compile_alternation
from . import router

_DEF_Q = re.compile(r"(?i)\bwhat\s+(is|are|does|do)\b|\bmean(ing|s)?\b|\bexplain\b|\bstand\s+for\b|क्या\s*(है|होता|होती)"
                    r"|मतलब|अर्थ|ಎಂದರೇನು|ಅರ್ಥ|ಏನು")
_STOP = set("what is my the a an of on in for to and does do are was how much value level report test result is it".split())


@dataclass
class Answer:
    intent: str
    text: str
    highlights: list = field(default_factory=list)   # spans in record.text
    definition: Optional[dict] = None                # {title, text, source_name, source_url}
    quote: Optional[str] = None
    gate: str = ""
    bullets: list = field(default_factory=list)       # one verified sentence per value, for lists


# Everyday words people use for a whole group of tests ("my sugar", "ನನ್ನ ಸಕ್ಕರೆ", "मेरा कोलेस्ट्रॉल").
_CATEGORY_WORDS = {
    "blood_sugar": ["sugar", "glucose", "blood sugar", "शुगर", "ग्लूकोज़", "ग्लूकोज", "ಸಕ್ಕರೆ", "ಗ್ಲೂಕೋಸ್", "sakkare"],
    "cholesterol": ["cholesterol", "lipid", "lipids", "lipid profile", "कोलेस्ट्रॉल", "कोलेस्ट्रोल", "ಕೊಲೆಸ್ಟ್ರಾಲ್"],
    "thyroid": ["thyroid", "थायरॉइड", "थायराइड", "ಥೈರಾಯ್ಡ್"],
    "liver": ["liver", "lft", "लिवर", "जिगर", "ಯಕೃತ್ತು", "ಲಿವರ್"],
    "kidney": ["kidney", "kidneys", "renal", "kft", "किडनी", "गुर्दे", "ಕಿಡ್ನಿ", "ಮೂತ್ರಪಿಂಡ"],
    "blood_count": ["blood count", "cbc", "haemogram", "hemogram", "ब्लड काउंट", "ರಕ್ತ ಕಣ"],
    "vitamins_iron": ["vitamin", "vitamins", "विटामिन", "ವಿಟಮಿನ್"],
    "salts_minerals": ["electrolytes", "salts", "minerals", "लवण", "ಲವಣ"],
    "urine": ["urine", "पेशाब", "मूत्र", "ಮೂತ್ರ"],
}
_CAT_RE = {c: compile_alternation(w) for c, w in _CATEGORY_WORDS.items()}


def _category_mentions(q: str, record: Record) -> list[str]:
    g = load_glossary()
    out: list[str] = []
    for cat, rx in _CAT_RE.items():
        if rx.search(q):
            for l in record.labs:
                if g.by_id[l.glossary_id]["category"] == cat and l.glossary_id not in out:
                    out.append(l.glossary_id)
    return out


def _mentions(q: str) -> list[str]:
    g = load_glossary()
    found: list[str] = []
    for m in g.test_alias_re.finditer(q):
        gid = g.id_for_alias(m.group(0))
        if gid and gid not in found:
            found.append(gid)
    for m in g.term_alias_re.finditer(q):
        gid = g.id_for_alias(m.group(0))
        if gid and gid not in found:
            found.append(gid)
    return found


def _definition(gid: str, lang: str) -> dict:
    g = load_glossary()
    e = g.by_id[gid]
    return {"title": g.display_name(gid, lang), "text": g.what(gid, lang),
            "source_name": e["source"]["name"], "source_url": e["source"]["url"]}


def answer(question: str, record: Record, lang: str = "en") -> Answer:
    t = templates(lang)
    intent = router.classify(question)
    if intent in router.REFUSING:
        record.log("router", "refused", f"{intent}: {question[:80]!r}")
        return Answer(intent, t["refusals"][intent], gate=f"router:{intent}")
    if record.has_critical:
        record.log("router", "refused", f"critical value present: {question[:80]!r}")
        return Answer("critical_locked", t["refusals"]["critical_locked"], gate="router:critical_locked")

    overview = _overview(question, record, t, lang)
    if overview is not None:
        return overview

    g = load_glossary()
    gids = _mentions(question) or _category_mentions(question, record)
    by_gid = {}
    for i, l in enumerate(record.labs):
        by_gid.setdefault(l.glossary_id, []).append(i)
    asks_def = bool(_DEF_Q.search(question))

    if gids:
        texts, highlights, definition = [], [], None
        for gid in gids[:6]:
            entry = g.by_id[gid]
            if entry["kind"] == "lab_test" and gid in by_gid:
                for i in by_gid[gid]:
                    lab = record.labs[i]
                    name = g.display_name(gid, lang)
                    if lab.needs_user_confirm:
                        texts.append(t["answers"]["value_pending"].format(test=name))
                    else:
                        texts.append(lab_text(t, name, lab))
                        highlights += [s for s in (lab.value_span, lab.range_span) if s]
                if asks_def and definition is None:
                    definition = _definition(gid, lang)
            elif entry["kind"] == "lab_test":
                texts.append(t["answers"]["not_in_report"])
                definition = definition or _definition(gid, lang)
            else:
                texts.append(t["answers"]["definition_intro"])
                definition = definition or _definition(gid, lang)
                highlights += [e.span for e in record.entities if e.glossary_id == gid]
        text = " ".join(dict.fromkeys(texts))
        res = verify(text, record)
        if not res.ok:
            record.log("verification", "rejected", f"answer withheld: {'; '.join(res.reasons)}")
            return Answer("report", t["withheld"], gate="verification:rejected")
        record.log("verification", "pass", f"answer verified ({len(res.numbers)} numbers checked)")
        return Answer("report", text, highlights, definition, gate="verification:pass")

    # free-form: an extractive model may point at a span; else lexical match to one line.
    span = _extractive(question, record)
    if span:
        s, e = record.line_of(span)
        line = record.text[s:e].strip()
        record.log("verification", "pass", "answer is a verbatim line of the report (span-grounded)")
        return Answer("report", t["answers"]["quote_intro"], [(s, e)], quote=line, gate="span")
    record.log("router", "pass", "no grounded answer found -> declined to guess")
    return Answer("not_found", t["answers"]["not_found"], gate="not_found")


# "What's bad in my report?" / "What is good?": a factual list of what is outside / inside the printed ranges.
# It states where values sit against the report's own ranges, never what they mean for the person's health.
_OUT_Q = re.compile(r"(?i)\b(bad|abnormal|wrong|problems?|concerns?|negatives?|not\s+normal|out\s+of\s+range|outside|high|low"
                    r"|flagged|off)\b|ख़राब|खराब|असामान्य|सीमा\s*से\s*बाहर|ಕೆಟ್ಟ|ಅಸಹಜ|ವ್ಯಾಪ್ತಿಯಿಂದ\s*ಹೊರ|kharab")
_IN_Q = re.compile(r"(?i)\b(good|normal|fine|okay|ok|positives?|within|in\s+range|healthy\s+values)\b|अच्छा|सामान्य|ಒಳ್ಳೆಯ|ಸಾಮಾನ್ಯ|accha")
_LIST_Q = re.compile(r"(?i)\b(what|which|any|anything|show|list|tell|find)\b|क्या|कौन|ಏನು|ಯಾವ|kya|kaun")


def _overview(question: str, record: Record, t: dict, lang: str) -> Optional[Answer]:
    if not _LIST_Q.search(question) or _mentions(question):
        return None
    out_q, in_q = bool(_OUT_Q.search(question)), bool(_IN_Q.search(question))
    if not (out_q or in_q):
        return None
    g = load_glossary()
    shown = [l for l in record.labs if not l.needs_user_confirm]
    texts, bullets, highlights = [], [], []
    if out_q:
        out = [l for l in shown if l.flag in ("low", "high", "critical_low", "critical_high")]
        if out:
            texts.append(t["summary"]["some_out"].format(n_out=len(out)))
            for l in out[:12]:
                bullets.append(lab_text(t, g.display_name(l.glossary_id, lang), l))
                highlights += [s for s in (l.value_span, l.range_span) if s]
        else:
            texts.append(t["summary"]["none_out"])
    if in_q:
        ins = [l for l in shown if l.flag == "normal"]
        if ins:
            names = t["list_sep"].join(g.display_name(l.glossary_id, lang) for l in ins)
            texts.append(t["answers"]["in_range"].format(names=names))
            highlights += [l.value_span for l in ins]
    pending = [l for l in record.labs if l.needs_user_confirm]
    if pending:
        texts.append(t["summary"]["pending"].format(n_pending=len(pending)))
    text = " ".join(texts)
    for sent in [text, *bullets]:
        res = verify(sent, record)
        if not res.ok:
            record.log("verification", "rejected", f"overview withheld: {'; '.join(res.reasons)}")
            return Answer("report", t["withheld"], gate="verification:rejected")
    record.log("verification", "pass", f"overview answer verified ({len(bullets) + 1} sentences)")
    return Answer("report", text, highlights, gate="verification:pass", bullets=bullets)


def _extractive(question: str, record: Record) -> Optional[tuple[int, int]]:
    inj = record.injection_lines
    if os.environ.get("SPASHT_ENABLE_HF_QA", "0") == "1":
        try:
            from ..plugins.hf_qa import extract_answer
            r = extract_answer(question, record.text)
            if r and not any(a <= r[0] < b for a, b in inj) and "•" not in record.text[r[0]:r[1]]:
                return r[0], r[1]
        except Exception as ex:
            record.log("router", "fallback", f"extractive model unavailable ({ex}); using line match")
    words = [w for w in re.findall(r"[A-Za-z]{3,}", question.lower()) if w not in _STOP]
    if not words:
        return None
    best, best_score, pos = None, 0, 0
    for line in record.text.split("\n"):
        span = (pos, pos + len(line))
        pos += len(line) + 1
        low = line.lower()
        if not line.strip() or "•" in line or any(a <= span[0] < b for a, b in inj):
            continue
        overlap = sum(1 for w in words if w in low)
        if overlap == 0:
            continue
        score = fuzz.token_set_ratio(" ".join(words), low) + 15 * overlap
        if score > best_score:
            best, best_score = span, score
    return best if best_score >= 75 else None
