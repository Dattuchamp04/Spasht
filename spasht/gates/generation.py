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
