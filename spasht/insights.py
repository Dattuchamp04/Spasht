"""Related-test insights: when several tests that doctors read together are outside the range at once.

Deterministic and conservative. It names the tests and says they are related; it never names a condition
("anaemia", "diabetes") and never says what it means for the person. Every sentence passes Gate 3.
"""
from __future__ import annotations

from dataclasses import dataclass

from .gates import verify
from .glossary import load as load_glossary
from .record import Record, OUT_OF_RANGE
from .render.renderer import templates

GROUPS = {
    "iron_rbc": ["hb", "rbc", "hct", "mcv", "mch", "mchc", "rdw", "iron", "ferritin", "tsat", "tibc", "b12", "folate"],
    "sugar": ["fbs", "ppbs", "rbs", "hba1c"],
    "lipids": ["tc", "ldl", "hdl", "tg", "vldl", "nonhdl", "chol_hdl"],
    "liver": ["ast", "alt", "alp", "ggt", "tbil", "dbil", "ibil", "alb", "tp", "glob", "ag"],
    "kidney": ["creat", "urea", "bun", "ua", "egfr"],
    "thyroid": ["tsh", "t3", "t4", "ft3", "ft4"],
    "salts": ["na", "k", "cl", "ca", "mg", "phos"],
    "inflammation": ["wbc", "neut", "lymph", "crp", "esr"],
}


@dataclass
class Insight:
    group: str
    text: str
    lab_indexes: list


def related(record: Record, lang: str = "en") -> list[Insight]:
    t = templates(lang)
    g = load_glossary()
    out = []
    for group, ids in GROUPS.items():
        hits = [i for i, l in enumerate(record.labs)
                if l.glossary_id in ids and not l.needs_user_confirm and l.flag in OUT_OF_RANGE]
        if len(hits) < 2:
            continue
        names = t["list_sep"].join(g.display_name(record.labs[i].glossary_id, lang) for i in hits)
        text = t["insights"]["related"].format(names=names, group=t["insights"]["groups"][group])
        res = verify(text, record)
        if res.ok:
            out.append(Insight(group, text, hits))
        else:
            record.log("verification", "rejected", f"insight withheld: {'; '.join(res.reasons)}")
    return out
