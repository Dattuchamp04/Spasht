"""Remove personal details before any model sees the text.

Masking is SAME-LENGTH (every non-space character becomes a bullet), so every
character offset in the record stays valid. Names, phone numbers, Aadhaar-like and
ABHA numbers, email, IDs, addresses and dates of birth are masked. Age, sex and the
report date are kept: the product needs them and they do not identify a person alone.
Optional: Microsoft Presidio adds NER-based detection when installed.
"""
from __future__ import annotations

import re

MASK = "•"
_STOP = (r"(?=\s{2,}|\s*\||\s+(?:age|sex|gender|uhid|lab\s*no|sample|date|ref|dob|mobile|phone|reg)\b"
         r"|\s+(?:आयु|उम्र|लिंग|पता|ವಯಸ್ಸು|ಲಿಂಗ|ವಿಳಾಸ)|\s*$)")
PATTERNS = [
    # labelled names: "Patient Name : Demo Patient"
    (re.compile(rf"(?im)^\s*(?:[^\n:/]{{1,25}}/\s*)?(?:patient(?:'s)?\s*name|name\s+of\s+(?:the\s+)?patient|pt\.?\s*name|name|रोगी\s*का\s*नाम|नाम|ರೋಗಿಯ\s*ಹೆಸರು|ಹೆಸರು)\s*[:\-]\s*(.+?){_STOP}"), 1),
    (re.compile(rf"(?im)^\s*(?:referred\s*by|ref\.?\s*by|ref\.?\s*doctor|consultant)\s*[:\-]\s*(.+?){_STOP}"), 1),
    # honorific + name anywhere
    (re.compile(r"\b(?:Mr|Mrs|Ms|Miss|Smt|Shri|Sri|Kum|Master|Baby|Dr)\.?\s+([A-Z][a-zA-Z]+(?: [A-Z]\.)*(?: [A-Z][a-zA-Z]+){0,3})"), 1),
    # identifiers
    (re.compile(r"(?i)\b(?:uhid|mrn|patient\s*id|lab\s*(?:no|id)|sample\s*(?:no|id)|reg(?:istration)?\.?\s*no|visit\s*(?:no|id)|bill\s*no|barcode|accession\s*no|ip\s*no|op\s*no|abha(?:\s*(?:no|number|id|address))?)\.?\s*[:\-]\s*([A-Za-z0-9@/._\-]+)"), 1),
    (re.compile(r"(?im)^\s*address\s*[:\-]\s*(.+)$"), 1),
    (re.compile(r"(?i)\b(?:dob|d\.o\.b\.?|date\s+of\s+birth)\s*[:\-]\s*(\d{1,2}[/\-.]\d{1,2}[/\-.]\d{2,4}|\d{1,2}\s+[A-Za-z]{3,9}\s+\d{4})"), 1),
    # bare numbers
    (re.compile(r"(?<!\d)(?:\+91[\s\-]?)?[6-9]\d{4}[\s\-]?\d{5}(?!\d)"), 0),                 # Indian mobile
    (re.compile(r"(?<![\d.,])[2-9]\d{3}\s\d{4}\s\d{4}(?![\d.,])|(?<![\d.,])\d{12}(?![\d.,])"), 0),  # Aadhaar-like
    (re.compile(r"(?<!\d)\d{2}-\d{4}-\d{4}-\d{4}(?!\d)"), 0),                               # ABHA number
    (re.compile(r"[\w.+\-]+@[\w\-]+(?:\.[\w\-]+)+|[\w.]+@(?:abdm|sbx)\b"), 0),               # email / ABHA address
]


def mask_pii(text: str) -> tuple[str, int, list[tuple[int, int]]]:
    spans: list[tuple[int, int]] = []
    for rx, grp in PATTERNS:
        for m in rx.finditer(text):
            s, e = m.span(grp)
            if e > s:
                spans.append((s, e))
    spans = _presidio_spans(text) + spans
    if not spans:
        return text, 0, []
    chars = list(text)
    for s, e in spans:
        for i in range(s, e):
            if not chars[i].isspace():
                chars[i] = MASK
    return "".join(chars), len(spans), sorted(spans)


def _presidio_spans(text: str) -> list[tuple[int, int]]:
    """Optional Presidio pass. Returns [] when Presidio is not installed."""
    import os
    if os.environ.get("SPASHT_PRESIDIO", "0") != "1":
        return []
    try:
        from presidio_analyzer import AnalyzerEngine  # type: ignore
    except Exception:
        return []
    res = AnalyzerEngine().analyze(text=text, language="en",
                                   entities=["PERSON", "PHONE_NUMBER", "EMAIL_ADDRESS", "LOCATION"])
    return [(r.start, r.end) for r in res if r.score >= 0.6]
