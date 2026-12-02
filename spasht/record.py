"""The shared record: the one contract every module reads and writes.

Rule 1 (Gate 1): no span, no display. Every fact points into `text`.
Rule 2: `ref_source` is never invented.
Rule 3: `needs_user_confirm` blocks rendering of that value.
Rule 4: render language changes nothing in the record.
"""
from __future__ import annotations

from dataclasses import dataclass, field, asdict
from typing import Optional

Span = tuple[int, int]

FLAG_LOW, FLAG_HIGH, FLAG_NORMAL, FLAG_CRITICAL_LOW, FLAG_CRITICAL_HIGH, FLAG_UNKNOWN = (
    "low", "high", "normal", "critical_low", "critical_high", "unknown")
CRITICAL_FLAGS = {FLAG_CRITICAL_LOW, FLAG_CRITICAL_HIGH}
OUT_OF_RANGE = {FLAG_LOW, FLAG_HIGH, FLAG_CRITICAL_LOW, FLAG_CRITICAL_HIGH}


@dataclass
class Entity:
    term: str
    type: str                 # lab_test | term | disease | drug | symptom | other
    span: Span
    glossary_id: Optional[str] = None
    confidence: float = 1.0
    source: str = "glossary"  # glossary | ner_model


@dataclass
class LabResult:
    test: str                         # as printed on the report
    glossary_id: str
    value: float
    value_text: str                   # exact characters read, e.g. "9.8"
    unit: str                         # as printed; "" if none
    value_span: Span
    name_span: Span
    line_span: Span
    ref_low: Optional[float] = None
    ref_high: Optional[float] = None
    ref_low_text: str = ""
    ref_high_text: str = ""
    ref_kind: str = "none"            # both | upper | lower | none
    ref_source: str = "none"          # printed_on_report | glossary_default | none
    range_span: Optional[Span] = None
    range_text: str = ""
    printed_flag: str = ""            # H / L / * as printed, if any
    flag: str = FLAG_UNKNOWN
    flag_rule: str = "no_range"
    plausible: Optional[bool] = None
    ocr_confidence: float = 1.0
    needs_user_confirm: bool = False
    confirm_reasons: list[str] = field(default_factory=list)
    value_source: str = "report"      # report | user_confirmed
    range_options: list = field(default_factory=list)  # sex-specific ranges printed on one row
    page_quality_low: bool = False    # the whole photo was too unclear to trust any digit
    name_fuzzy: bool = False          # test name matched despite OCR misspelling ("BOSTNOPHILS")
    cross_checked: bool = False       # two different OCR engines read exactly these digits
    other_readings: list = field(default_factory=list)  # different digits another OCR engine saw here


@dataclass
class Subject:
    sex: Optional[str] = None         # male | female
    age_years: Optional[int] = None
    source: str = "none"              # report | user_confirmed | none
    sex_span: Optional[Span] = None
    age_span: Optional[Span] = None


@dataclass
class GateEvent:
    gate: str                         # extraction | generation | verification | router | injection
    action: str                       # pass | dropped | rejected | refused | flagged | fallback
    detail: str


@dataclass
class Record:
    report_id: str
    text: str
    source_kind: str = "text"         # text | pdf | photo | scan
    ocr_engine: str = "none"
    report_date: Optional[str] = None # ISO yyyy-mm-dd
    report_date_span: Optional[Span] = None
    subject: Subject = field(default_factory=Subject)
    entities: list[Entity] = field(default_factory=list)
    labs: list[LabResult] = field(default_factory=list)
    pii_masked: int = 0
    image_quality: Optional[float] = None   # median OCR word confidence (photos/scans)
    low_quality: bool = False
    ocr_readers: list = field(default_factory=list)                # OCR engines that read this photo
    injection_lines: list[Span] = field(default_factory=list)
    gate_log: list[GateEvent] = field(default_factory=list)
    timings_ms: dict = field(default_factory=dict)
    page_images: list = field(default_factory=list, repr=False)   # PIL images, never serialised
    word_boxes: list = field(default_factory=list, repr=False)    # OCR (start, end, conf, page, box)

    # --- helpers -------------------------------------------------------
    def log(self, gate: str, action: str, detail: str) -> None:
        ev = GateEvent(gate, action, detail)
        if ev not in self.gate_log[-12:]:      # reruns of the UI must not flood the log
            self.gate_log.append(ev)

    def span_text(self, span: Optional[Span]) -> str:
        if not span:
            return ""
        return self.text[span[0]:span[1]]

    def line_of(self, span: Span) -> Span:
        s = self.text.rfind("\n", 0, span[0]) + 1
        e = self.text.find("\n", span[1])
        return (s, len(self.text) if e == -1 else e)

    def crop_for(self, span: Span, pad: int = 14):
        """Image crop of the report line containing `span`, from OCR word boxes (photos/scans only)."""
        if not self.word_boxes or not self.page_images:
            return None
        ls = self.line_of(span)
        boxes = [w for w in self.word_boxes if len(w) >= 5 and w[0] < ls[1] and w[1] > ls[0]]
        if not boxes:
            return None
        page = boxes[0][3]
        img = self.page_images[min(page, len(self.page_images) - 1)]
        l = min(b[4][0] for b in boxes); t = min(b[4][1] for b in boxes)
        r = max(b[4][0] + b[4][2] for b in boxes); btm = max(b[4][1] + b[4][3] for b in boxes)
        return img.crop((max(0, l - pad), max(0, t - pad), min(img.width, r + pad), min(img.height, btm + pad)))

    @property
    def has_critical(self) -> bool:
        return any(l.flag in CRITICAL_FLAGS and not l.needs_user_confirm for l in self.labs)

    @property
    def pending_confirmation(self) -> list[LabResult]:
        return [l for l in self.labs if l.needs_user_confirm]

    @property
    def displayable_labs(self) -> list[LabResult]:
        return [l for l in self.labs if not l.needs_user_confirm]

    def to_dict(self) -> dict:
        d = asdict(self)
        d.pop("page_images", None)
        d.pop("word_boxes", None)
        return d


def span_ok(text: str, span: Optional[Span]) -> bool:
    return (span is not None and len(span) == 2 and 0 <= span[0] < span[1] <= len(text))


def validate(record: Record) -> list[str]:
    """Return a list of contract violations. Empty list == valid."""
    errs: list[str] = []
    t = record.text
    for i, e in enumerate(record.entities):
        if not span_ok(t, e.span):
            errs.append(f"entity[{i}] {e.term!r}: bad span {e.span}")
    for i, l in enumerate(record.labs):
        for name in ("value_span", "name_span", "line_span"):
            if not span_ok(t, getattr(l, name)):
                errs.append(f"lab[{i}] {l.test!r}: bad {name}")
        if span_ok(t, l.value_span) and l.value_source == "report":
            if t[l.value_span[0]:l.value_span[1]] != l.value_text:
                errs.append(f"lab[{i}] {l.test!r}: value_text does not match span")
        if l.ref_source == "printed_on_report" and not span_ok(t, l.range_span):
            errs.append(f"lab[{i}] {l.test!r}: printed range without span")
        if l.ref_source not in ("printed_on_report", "glossary_default", "none"):
            errs.append(f"lab[{i}] {l.test!r}: invented ref_source {l.ref_source!r}")
    return errs
