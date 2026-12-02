"""Age, sex and report date. Read from the report before PII masking."""
from __future__ import annotations

import re
from datetime import date
from typing import Optional

from ..record import Subject

_SEX_WORDS = {"m": "male", "male": "male", "f": "female", "female": "female",
              "पुरुष": "male", "महिला": "female", "स्त्री": "female", "ಪುರುಷ": "male", "ಮಹಿಳೆ": "female", "ಸ್ತ್ರೀ": "female"}

_AGE_SEX = re.compile(r"(?i)\b(?:age\s*/\s*(?:sex|gender)\s*[:\-]?\s*)?(\d{1,3})\s*(?:y|yrs?|years?|\S)?\.?\s*(?:\d{1,2}\s*m\w*\s*)?/\s*(male|female|m|f)\b")
# "Age/Sex: 76Y  Female" - the label makes the slash between age and sex optional
_AGE_SEX_LBL = re.compile(r"(?i)\bage\s*/\s*(?:sex|gender)\s*[:\-]?\s*(\d{1,3})\s*(?:y|yrs?|years?)?\.?\s*/?\s*(male|female|m|f)\b")
_AGE = re.compile(r"(?i)(?:\bage|आयु|उम्र|ವಯಸ್ಸು)\s*(?:/\s*(?:sex|gender))?\s*[:\-]?\s*(\d{1,3})(?!\d)")
_SEX = re.compile(r"(?i)(?:\b(?:sex|gender)|लिंग|ಲಿಂಗ)\s*[:\-]?\s*(male|female|m|f|पुरुष|महिला|स्त्री|ಪುರುಷ|ಮಹಿಳೆ|ಸ್ತ್ರೀ)(?![A-Za-z])")


def extract_subject(text: str) -> Subject:
    s = Subject()
    m = _AGE_SEX_LBL.search(text) or _AGE_SEX.search(text)
    if m:
        s.age_years, s.age_span = int(m.group(1)), m.span(1)
        s.sex, s.sex_span = _SEX_WORDS[m.group(2).lower()], m.span(2)
    if s.age_years is None and (m := _AGE.search(text)):
        s.age_years, s.age_span = int(m.group(1)), m.span(1)
    if s.sex is None and (m := _SEX.search(text)):
        s.sex, s.sex_span = _SEX_WORDS[m.group(1).lower()], m.span(1)
    if s.age_years is not None and not (0 < s.age_years < 120):
        s.age_years, s.age_span = None, None
    if s.sex or s.age_years is not None:
        s.source = "report"
    return s


_MONTHS = {m: i for i, m in enumerate(
    ["jan", "feb", "mar", "apr", "may", "jun", "jul", "aug", "sep", "oct", "nov", "dec"], 1)}
_D_NUM = r"(\d{1,2})[/\-.](\d{1,2})[/\-.](\d{4}|\d{2})"
_D_MON = r"(\d{1,2})[\s\-/]*([A-Za-z]{3,9})[\s\-/,]*(\d{4})"
_D_ISO = r"(\d{4})-(\d{2})-(\d{2})"
_LABELS = [r"report(?:ed)?\s*(?:on|date)?", r"date\s+of\s+report", r"(?:sample\s+)?collect(?:ed|ion)\s*(?:on|date)?",
           r"received\s*(?:on)?", r"registered\s*(?:on)?", r"date"]


def _parse(m: re.Match, kind: str) -> Optional[date]:
    try:
        if kind == "num":
            d, mo, y = int(m.group(1)), int(m.group(2)), int(m.group(3))
            y = y + 2000 if y < 100 else y
            return date(y, mo, d)            # Indian reports are day-first
        if kind == "mon":
            mo = _MONTHS.get(m.group(2)[:3].lower())
            return date(int(m.group(3)), mo, int(m.group(1))) if mo else None
        return date(int(m.group(1)), int(m.group(2)), int(m.group(3)))
    except (ValueError, TypeError):
        return None


def extract_report_date(text: str) -> tuple[Optional[str], Optional[tuple[int, int]]]:
    for label in _LABELS:
        for kind, pat in (("num", _D_NUM), ("mon", _D_MON), ("iso", _D_ISO)):
            rx = re.compile(rf"(?i)\b{label}\s*(?:&\s*time)?\s*[:\-]?\s*{pat}")
            for m in rx.finditer(text):
                d = _parse(m, kind)
                if d and 2000 <= d.year <= 2100:
                    return d.isoformat(), (m.start(1), m.end(3))
    return None, None


def evidence(text: str) -> dict:
    """The exact snippets that give age, sex and report date in `text` (used to borrow them from another
    OCR reader's text without copying whole lines, which may carry a name)."""
    out = {}
    m = _AGE_SEX_LBL.search(text) or _AGE_SEX.search(text)
    if m:
        out["age"] = out["sex"] = m.group(0)
    if "age" not in out and (m := _AGE.search(text)):
        out["age"] = m.group(0)
    if "sex" not in out and (m := _SEX.search(text)):
        out["sex"] = m.group(0)
    for label in _LABELS:
        for kind, pat in (("num", _D_NUM), ("mon", _D_MON), ("iso", _D_ISO)):
            for m in re.finditer(rf"(?i)\b{label}\s*(?:&\s*time)?\s*[:\-]?\s*{pat}", text):
                d = _parse(m, kind)
                if d and 2000 <= d.year <= 2100 and "date" not in out:
                    out["date"] = m.group(0)
    return out
