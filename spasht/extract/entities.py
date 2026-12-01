"""Term spotting. Every entity carries a span and, where possible, a glossary id."""
from __future__ import annotations

import os

from ..glossary import Glossary
from ..record import Entity, LabResult


def find_entities(text: str, g: Glossary, labs: list[LabResult]) -> list[Entity]:
    ents: list[Entity] = []
    taken: list[tuple[int, int]] = []
    for l in labs:
        ents.append(Entity(term=l.test, type="lab_test", span=l.name_span, glossary_id=l.glossary_id))
        taken.append(l.name_span)
    for m in g.term_alias_re.finditer(text):
        s, e = m.span()
        if any(s < b and e > a for a, b in taken):
            continue
        gid = g.id_for_alias(m.group(0))
        if not gid:
            continue
        kind = g.by_id[gid]["kind"]
        ents.append(Entity(term=m.group(0), type="lab_test" if kind == "lab_test" else "term",
                           span=(s, e), glossary_id=gid))
        taken.append((s, e))
    if os.environ.get("SPASHT_ENABLE_NER", "0") == "1":
        from ..plugins.hf_ner import ner_entities
        for e in ner_entities(text):
            if not any(e.span[0] < b and e.span[1] > a for a, b in taken):
                ents.append(e)
                taken.append(e.span)
    ents.sort(key=lambda e: e.span[0])
    return ents
