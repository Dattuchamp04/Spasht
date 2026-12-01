"""Gate 3 - Verification.

A deterministic checker that sits in front of the renderer. Before any sentence
is shown, every numeral, unit and lab-test name in it must exist in the record
(or in the cited glossary range that the record already carries, labelled).
One failure and the sentence is discarded. This file is the project's thesis.
"""
from __future__ import annotations

import re
from dataclasses import dataclass, field
from typing import Iterable

from ..glossary import load as load_glossary
from ..record import Record, OUT_OF_RANGE, FLAG_LOW, FLAG_HIGH, CRITICAL_FLAGS
from ..textutil import ascii_digits, LETTER
from ..units import norm_unit

# Emergency numbers (India ambulance 108, emergency 112) are the only numbers a
# sentence may contain that do not come from the report. They appear only in
# fixed safety text, never in anything about the user's results.
SAFE_CONSTANTS = {108.0, 112.0}

# A number counts unless it is glued to a preceding letter (HbA1c, T3, B12, ಎಚ್‌ಬಿಎ1ಸಿ).
_NUM = re.compile(rf"(?<![{LETTER}\d.,^])\d{{1,3}}(?:,\d{{2,3}})+(?:\.\d+)?|(?<![{LETTER}\d.,^])\d+(?:\.\d+)?")


@dataclass
class VerifyResult:
    ok: bool
    reasons: list[str] = field(default_factory=list)
    numbers: list[float] = field(default_factory=list)


def _key(x: float) -> float:
    return round(float(x), 4)


def record_counts(r: Record) -> set[float]:
    """Counts the renderer may state. Recomputed here, never trusted from the renderer."""
    shown = r.displayable_labs
    out = {len(shown), sum(1 for l in shown if l.flag in OUT_OF_RANGE),
           sum(1 for l in shown if l.flag == FLAG_LOW), sum(1 for l in shown if l.flag == FLAG_HIGH),
           sum(1 for l in shown if l.flag in CRITICAL_FLAGS), len(r.pending_confirmation)}
    return {float(x) for x in out}


def allowed_numbers(r: Record) -> set[float]:
    nums: set[float] = set()
    for l in r.labs:
        nums.add(_key(l.value))
        for v in (l.ref_low, l.ref_high):
            if v is not None:
                nums.add(_key(v))
    if r.subject.age_years is not None:
        nums.add(float(r.subject.age_years))
    if r.report_date:
        y, m, d = r.report_date.split("-")
        nums.update({float(y), float(int(m)), float(int(d)), float(int(y) % 100)})
    nums |= record_counts(r)
    return nums


def allowed_units(r: Record) -> set[str]:
    return {norm_unit(l.unit) for l in r.labs if l.unit}


def allowed_test_ids(r: Record) -> set[str]:
    ids = {l.glossary_id for l in r.labs}
    ids |= {e.glossary_id for e in r.entities if e.glossary_id}
    return ids


def verify(sentence: str, record: Record, others: Iterable[Record] = ()) -> VerifyResult:
    g = load_glossary()
    recs = [record, *others]
    text = ascii_digits(sentence)
    reasons: list[str] = []

    # 1. Test names: a test may only be named if it is in the record.
    ids_ok = set().union(*(allowed_test_ids(x) for x in recs))
    for m in g.test_name_re.finditer(text):
        gid = g.id_for_name(m.group(0))
        if gid and gid not in ids_ok:
            reasons.append(f"test '{m.group(0)}' is not on the report")
    stripped = g.test_name_re.sub(" ", text)

    # 2. Units: every unit token must be a unit printed on (one of) the report(s).
    units_ok = set().union(*(allowed_units(x) for x in recs))
    for m in g.unit_re.finditer(stripped):
        if norm_unit(m.group(0)) not in units_ok:
            reasons.append(f"unit '{m.group(0)}' is not on the report")
    stripped = g.unit_re.sub(" ", stripped)

    # 3. Numbers: every number must be a value, range limit, age, date part or count from the record.
    nums_ok = set().union(*(allowed_numbers(x) for x in recs)) | SAFE_CONSTANTS
    found: list[float] = []
    for m in _NUM.finditer(stripped):
        v = float(m.group(0).replace(",", ""))
        found.append(v)
        if _key(v) not in nums_ok:
            reasons.append(f"number {m.group(0)} is not on the report")

    return VerifyResult(ok=not reasons, reasons=reasons, numbers=found)
