"""Gate 1 - Extraction. Nothing enters the record without a valid character span."""
from __future__ import annotations

from ..record import Record, span_ok


def enforce_extraction(r: Record) -> Record:
    before_e, before_l = len(r.entities), len(r.labs)
    r.entities = [e for e in r.entities if span_ok(r.text, e.span)]
    kept = []
    for l in r.labs:
        if not (span_ok(r.text, l.value_span) and span_ok(r.text, l.name_span)):
            continue
        if l.value_source == "report" and r.text[l.value_span[0]:l.value_span[1]] != l.value_text:
            continue
        if l.ref_source == "printed_on_report" and not span_ok(r.text, l.range_span):
            l.ref_low = l.ref_high = None
            l.ref_kind, l.ref_source = "none", "none"
        kept.append(l)
    r.labs = kept
    dropped = (before_e - len(r.entities)) + (before_l - len(r.labs))
    r.log("extraction", "dropped" if dropped else "pass",
          f"{len(r.labs)} lab values and {len(r.entities)} terms carry spans into the report"
          + (f"; {dropped} without a valid span were dropped" if dropped else ""))
    return r
