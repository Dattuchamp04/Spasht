"""Gate 2 - Generation. A language model is never allowed to write a number.

Numbers, units, ranges and flags are rendered by template. The only text a model
may produce is a rewording of a glossary definition, which contains no patient
data. This guard enforces that on any model output before it can be cached or shown.
"""
from __future__ import annotations

import re

from ..glossary import load as load_glossary
from ..textutil import ascii_digits

_DIGIT = re.compile(r"\d")


def guard_model_text(candidate: str, source_definition: str, gid: str) -> tuple[bool, str]:
    g = load_glossary()
    c = ascii_digits(candidate or "").strip()
    if not c:
        return False, "empty"
    if _DIGIT.search(c):
        return False, "model wrote a digit"
    if g.unit_re.search(c):
        return False, "model wrote a unit"
    for m in g.test_name_re.finditer(c):
        other = g.id_for_name(m.group(0))
        if other and other != gid and m.group(0).lower() not in source_definition.lower():
            return False, f"model introduced another test: {m.group(0)}"
    if len(c) > 2 * max(len(source_definition), 80):
        return False, "model output too long"
    return True, "ok"


# ---------------------------------------------------------------- plain-language explanations (Smart Ask)
_DIAGNOSE = re.compile(r"(?i)\byou\s+(have|might\s+have|may\s+have|probably\s+have|are\s+suffering|are\s+diagnosed|"
                       r"definitely)\b|\bdiagnos|\byou\s+should\s+(take|stop|start|eat|avoid)\b")


def guard_explanation(candidate: str, record) -> tuple[bool, str]:
    """A model may explain in plain words, but it may not: write a digit or a unit, name a test that is not on
    this report, diagnose, or give medicine, dose, diet or exercise advice. Any one of these rejects it."""
    from ..qa import router
    from .verify import allowed_test_ids
    g = load_glossary()
    c = ascii_digits(candidate or "").strip()
    if not c:
        return False, "empty"
    if len(c) > 1200:
        return False, "too long"
    if _DIGIT.search(c):
        return False, "model wrote a digit"
    if g.unit_re.search(c):
        return False, "model wrote a unit"
    ok_ids = allowed_test_ids(record)
    for m in g.test_name_re.finditer(c):
        gid = g.id_for_name(m.group(0))
        if gid and gid not in ok_ids:
            return False, f"model named a test not on the report: {m.group(0)}"
    if _DIAGNOSE.search(c):
        return False, "model diagnosed or advised"
    kind = router.classify(c)
    if kind in (router.DOSAGE, router.ADVICE, router.INJECTION, router.EMERGENCY):
        return False, f"model text looks like {kind}"
    return True, "ok"
