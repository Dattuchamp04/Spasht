"""Record-to-Language rendering.

Each language is rendered directly from the verified record by filling that
language's templates. Nothing is generated in English first and translated, so a
number never passes through a translator. Every sentence passes Gate 3 or is
replaced by a safe 'withheld' line.
"""
from __future__ import annotations

import json
from dataclasses import dataclass, field
from functools import lru_cache
from pathlib import Path
from typing import Optional

import yaml

from ..gates import verify
from ..glossary import load as load_glossary, ROOT
from ..textutil import display_num
from ..record import Record, LabResult, OUT_OF_RANGE, CRITICAL_FLAGS, FLAG_UNKNOWN

TPL_DIR = Path(__file__).resolve().parent / "templates"
ARROWS = {"low": "↓", "high": "↑", "normal": "✓", "critical_low": "⇊", "critical_high": "⇈", "unknown": "?"}


@lru_cache(maxsize=4)
def _load_yaml(lang: str) -> dict:
    with open(TPL_DIR / f"{lang}.yaml", encoding="utf-8") as f:
        return yaml.safe_load(f)


def _merge(base: dict, over: dict) -> dict:
    out = dict(base)
    for k, v in over.items():
        out[k] = _merge(base[k], v) if isinstance(v, dict) and isinstance(base.get(k), dict) else v
    return out


def templates(lang: str) -> dict:
    """A language's templates. Newer languages may leave keys out; those fall back to English."""
    if lang == "en":
        return _load_yaml("en")
    return _merge(_load_yaml("en"), _load_yaml(lang))


# Every language Spasht renders. EN, KN, HI are complete; the others are drafted (patient sentences in full,
# screen labels partly) and need native-speaker review.
LANGUAGES = {"en": "English", "hi": "हिन्दी", "kn": "ಕನ್ನಡ", "ta": "தமிழ்", "te": "తెలుగు",
             "ml": "മലയാളം", "bn": "বাংলা", "gu": "ગુજરાતી"}


@lru_cache(maxsize=1)
def paraphrase_cache() -> dict:
    p = ROOT / "glossary" / "paraphrase_cache.json"
    return json.loads(p.read_text(encoding="utf-8")) if p.exists() else {}


@dataclass
class Sentence:
    text: str
    kind: str
    refs: list = field(default_factory=list)       # spans in record.text this sentence points at
    ok: bool = True
    reasons: list = field(default_factory=list)
    lab_index: Optional[int] = None


@dataclass
class LabRow:
    index: int
    name: str
    value_text: str
    unit: str
    range_display: str
    general_range: bool
    flag: str
    flag_word: str
    arrow: str
    refs: list
    ok: bool = True


@dataclass
class TermCard:
    gid: Optional[str]
    title: str
    definition: str
    simpler: str
    source_name: str
    source_url: str
    spans: list
    kind: str


@dataclass
class Rendered:
    lang: str
    critical: list = field(default_factory=list)
    tested: list = field(default_factory=list)
    stands_out: list = field(default_factory=list)
    pending: list = field(default_factory=list)
    ask_doctor: list = field(default_factory=list)
    lab_rows: list = field(default_factory=list)
    lab_sentences: dict = field(default_factory=dict)   # lab index -> [Sentence]
    term_cards: list = field(default_factory=list)
    checked: int = 0
    rejected: int = 0

    def all_sentences(self) -> list[Sentence]:
        out = self.critical + self.tested + self.stands_out + self.pending + self.ask_doctor
        for v in self.lab_sentences.values():
            out += v
        return out

    def plain_summary(self) -> str:
        parts = [s.text for s in self.critical] if self.critical else \
            [s.text for s in self.tested + self.stands_out + self.pending]
        return " ".join(parts)


def fmt_date(iso: Optional[str], lang: str) -> Optional[str]:
    if not iso:
        return None
    y, m, d = iso.split("-")
    t = templates(lang)
    return t["date"].format(d=int(d), m=t["months"][int(m) - 1], y=y)


class _Emitter:
    def __init__(self, record: Record, lang: str, others=()):
        self.r, self.lang, self.others = record, lang, list(others)
        self.t = templates(lang)
        self.checked = self.rejected = 0

    def emit(self, text: str, kind: str, refs=(), lab_index=None) -> Sentence:
        self.checked += 1
        res = verify(text, self.r, self.others)
        if res.ok:
            return Sentence(text, kind, list(refs), True, [], lab_index)
        self.rejected += 1
        self.r.log("verification", "rejected", f"[{self.lang}] {kind}: {'; '.join(res.reasons)} -> withheld")
        return Sentence(self.t["withheld"], kind, list(refs), False, res.reasons, lab_index)


def _range_sentence(t: dict, lab: LabResult) -> str:
    if lab.ref_kind == "none":
        return t["lab"]["range_none"]
    key = f"range_{lab.ref_kind}" + ("_general" if lab.ref_source == "glossary_default" else "")
    return t["lab"][key].format(low=lab.ref_low_text, high=lab.ref_high_text)


def lab_text(t: dict, name: str, lab: LabResult) -> str:
    v = t["lab"]["value"].format(test=name, value=display_num(lab.value_text), unit=lab.unit).replace(" .", ".").replace("  ", " ")
    parts = [v, _range_sentence(t, lab)]
    if lab.flag != FLAG_UNKNOWN:
        parts.append(t["lab"][f"verdict_{lab.flag}"])
    return " ".join(parts)


def range_display(t: dict, lab: LabResult) -> str:
    if lab.ref_kind == "both":
        return f"{display_num(lab.ref_low_text)} – {display_num(lab.ref_high_text)}"
    if lab.ref_kind == "upper":
        return f"< {display_num(lab.ref_high_text)}"
    if lab.ref_kind == "lower":
        return f"> {display_num(lab.ref_low_text)}"
    return "—"


def _refs(lab: LabResult) -> list:
    return [s for s in (lab.name_span, lab.value_span, lab.range_span) if s]


def render(record: Record, lang: str = "en") -> Rendered:
    g = load_glossary()
    t = templates(lang)
    em = _Emitter(record, lang)
    out = Rendered(lang=lang)
    shown = [(i, l) for i, l in enumerate(record.labs) if not l.needs_user_confirm]

    # --- per-lab sentences and table rows (always rendered; the table is the ground truth view)
    for i, lab in shown:
        name = g.display_name(lab.glossary_id, lang)
        out.lab_sentences[i] = [em.emit(lab_text(t, name, lab), "lab", _refs(lab), i)]
        row_text = f"{name} {display_num(lab.value_text)} {lab.unit} {range_display(t, lab)}"
        ok = em.emit(row_text, "table_row", _refs(lab), i).ok
        out.lab_rows.append(LabRow(i, name, display_num(lab.value_text) if ok else "—", lab.unit if ok else "",
                                   range_display(t, lab) if ok else "—", lab.ref_source == "glossary_default",
                                   lab.flag, t["flags"][lab.flag], ARROWS[lab.flag], _refs(lab), ok))

    # --- critical pathway: suppress the normal summary entirely
    crit = [(i, l) for i, l in shown if l.flag in CRITICAL_FLAGS]
    if crit:
        out.critical.append(Sentence(t["critical"]["title"], "critical_title"))
        for i, lab in crit:
            name = g.display_name(lab.glossary_id, lang)
            out.critical.append(em.emit(t["critical"]["body"].format(test=name, value=display_num(lab.value_text), unit=lab.unit)
                                        .replace(" .", "."), "critical", _refs(lab), i))
        out.critical.append(em.emit(t["critical"]["emergency"], "critical"))
    else:
        cats = []
        for _, l in shown:
            c = g.by_id[l.glossary_id]["category"]
            if c not in cats:
                cats.append(c)
        if shown:
            out.tested.append(em.emit(t["summary"]["tested"].format(
                n_tests=len(shown), categories=t["list_sep"].join(t["categories"][c] for c in cats)), "summary"))
            flagged = [(i, l) for i, l in shown if l.flag in OUT_OF_RANGE]
            if flagged:
                out.stands_out.append(em.emit(t["summary"]["some_out"].format(n_out=len(flagged)), "summary"))
                for i, lab in flagged:
                    out.stands_out.append(Sentence(out.lab_sentences[i][0].text, "lab",
                                                   out.lab_sentences[i][0].refs, out.lab_sentences[i][0].ok, [], i))
            else:
                out.stands_out.append(em.emit(t["summary"]["none_out"], "summary"))
            for i, lab in flagged[:4]:
                name = g.display_name(lab.glossary_id, lang)
                out.ask_doctor.append(em.emit(t["ask_doctor"]["flagged"].format(
                    test=name, value=display_num(lab.value_text), unit=lab.unit).replace(" .", "."), "ask_doctor", _refs(lab), i))
            out.ask_doctor.append(em.emit(t["ask_doctor"]["general_1"], "ask_doctor"))
            out.ask_doctor.append(em.emit(t["ask_doctor"]["general_2"], "ask_doctor"))
    if record.pending_confirmation:
        out.pending.append(em.emit(t["summary"]["pending"].format(n_pending=len(record.pending_confirmation)),
                                   "summary"))

    # --- term cards (glossary content is static and digit-free; checked for digits anyway)
    seen = set()
    for e in record.entities:
        key = e.glossary_id or e.term.lower()
        if key in seen:
            if e.glossary_id:
                next(c for c in out.term_cards if c.gid == e.glossary_id).spans.append(e.span)
            continue
        seen.add(key)
        if e.glossary_id:
            entry = g.by_id[e.glossary_id]
            definition = g.what(e.glossary_id, lang)
            simpler = paraphrase_cache().get(e.glossary_id, "") if lang == "en" else ""
            out.term_cards.append(TermCard(e.glossary_id, g.display_name(e.glossary_id, lang), definition, simpler,
                                           entry["source"]["name"], entry["source"]["url"], [e.span], e.type))
        else:
            out.term_cards.append(TermCard(None, e.term, t["ui"]["not_in_glossary"], "", "", "", [e.span], e.type))

    out.checked, out.rejected = em.checked, em.rejected
    record.log("verification", "pass" if not em.rejected else "rejected",
               f"[{lang}] {em.checked} sentences checked against the record; {em.rejected} withheld")
    return out
