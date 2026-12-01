"""Compare two reports. Pure arithmetic on two verified records; no model."""
from __future__ import annotations

from dataclasses import dataclass
from typing import Optional

from .glossary import load as load_glossary
from .record import Record, LabResult, OUT_OF_RANGE, FLAG_UNKNOWN
from .render.renderer import templates, fmt_date, _Emitter, Sentence
from .units import norm_unit


@dataclass
class TrendRow:
    gid: str
    name: str
    old: LabResult
    new: LabResult
    direction: str          # moved_into | moved_out | closer | further | same_side | stayed_in | no_range | unit_mismatch
    sentence: Sentence


def _dist(lab: LabResult, lo: Optional[float], hi: Optional[float]) -> float:
    if lo is not None and lab.value < lo:
        return lo - lab.value
    if hi is not None and lab.value > hi:
        return lab.value - hi
    return 0.0


def _direction(old: LabResult, new: LabResult) -> str:
    if new.flag == FLAG_UNKNOWN or old.flag == FLAG_UNKNOWN:
        return "no_range"
    o_out, n_out = old.flag in OUT_OF_RANGE, new.flag in OUT_OF_RANGE
    if o_out and not n_out:
        return "moved_into"
    if not o_out and n_out:
        return "moved_out"
    if not o_out and not n_out:
        return "stayed_in"
    do, dn = _dist(old, new.ref_low, new.ref_high), _dist(new, new.ref_low, new.ref_high)
    if abs(dn - do) <= 0.02 * max(abs(do), 1e-9):
        return "same_side"
    return "closer" if dn < do else "further"


def compare(older: Record, newer: Record, lang: str = "en") -> tuple[list[TrendRow], Optional[Sentence]]:
    if (older.report_date and newer.report_date and older.report_date > newer.report_date):
        older, newer = newer, older
    g = load_glossary()
    t = templates(lang)
    em = _Emitter(newer, lang, others=[older])
    old_by = {}
    for l in older.displayable_labs:
        old_by.setdefault(l.glossary_id, l)
    rows: list[TrendRow] = []
    for new in newer.displayable_labs:
        old = old_by.get(new.glossary_id)
        if not old:
            continue
        name = g.display_name(new.glossary_id, lang)
        if norm_unit(old.unit) != norm_unit(new.unit):
            s = em.emit(t["trend"]["unit_mismatch"].format(test=name), "trend")
            rows.append(TrendRow(new.glossary_id, name, old, new, "unit_mismatch", s))
            continue
        d = _direction(old, new)
        od, nd = fmt_date(older.report_date, lang), fmt_date(newer.report_date, lang)
        key = "line" if (od and nd) else "line_nodate"
        text = t["trend"][key].format(test=name, old_value=old.value_text, new_value=new.value_text, unit=new.unit,
                                      old_date=od, new_date=nd).replace(" .", ".").replace(" ,", ",")
        text += " " + t["trend"][d]
        rows.append(TrendRow(new.glossary_id, name, old, new, d, em.emit(text, "trend", [new.value_span])))
    none = None if rows else em.emit(t["trend"]["none_common"], "trend")
    newer.log("verification", "pass" if not em.rejected else "rejected",
              f"[{lang}] trend: {em.checked} sentences checked against both reports; {em.rejected} withheld")
    return rows, none
