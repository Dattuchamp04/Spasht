"""Loader and lookups for the Bharat Lab Glossary (glossary/bharat_lab_glossary.json)."""
from __future__ import annotations

import json
import re
from functools import lru_cache
from pathlib import Path
from typing import Optional

from .textutil import compile_alternation, bounded
from .units import norm_unit, EXTRA_UNITS

ROOT = Path(__file__).resolve().parent.parent
GLOSSARY_PATH = ROOT / "glossary" / "bharat_lab_glossary.json"
LANGS = ("en", "kn", "hi")


class Glossary:
    def __init__(self, data: dict):
        self.meta = data.get("meta", {})
        self.entries: list[dict] = data["entries"]
        self.by_id = {e["id"]: e for e in self.entries}
        self.tests = [e for e in self.entries if e["kind"] == "lab_test"]

        # alias -> id (lower-cased). Native-script names are aliases too.
        self.alias_to_id: dict[str, str] = {}
        for e in self.entries:
            for a in self._all_aliases(e):
                self.alias_to_id.setdefault(a.lower(), e["id"])

        # Parser: aliases of lab tests (any length), longest first, word-bounded.
        test_aliases = [a for e in self.tests for a in self._all_aliases(e)]
        self.test_alias_re = compile_alternation(test_aliases)
        # Fuzzy fallback for OCR-garbled long names ("BOSTNOPHILS", "PLATECETCOONT"): letters only, >= 7.
        self.fuzzy_keys: list[tuple[str, str]] = []
        for e in self.tests:
            for a in self._all_aliases(e):
                k = re.sub(r"[^a-z]", "", a.lower())
                if len(k) >= 7 and a.isascii():
                    self.fuzzy_keys.append((k, e["id"]))
        # Free-text term spotting: only aliases >= 4 chars to avoid "PT"/"pH" noise.
        term_aliases = [a for e in self.entries for a in self._all_aliases(e) if len(a) >= 4]
        self.term_alias_re = compile_alternation(term_aliases)

        # Names used by Gate 3 to detect test names inside a rendered sentence.
        self.test_name_index: list[tuple[str, str]] = []
        for e in self.tests:
            for lang in LANGS:
                n = e["name"].get(lang)
                if n:
                    self.test_name_index.append((n, e["id"]))
        self.test_name_re = compile_alternation([n for n, _ in self.test_name_index])
        self._name_lookup = {n.lower(): i for n, i in self.test_name_index}

        # Unit lexicon (display variants), longest first.
        units = set(EXTRA_UNITS)
        for e in self.tests:
            units.update(e.get("units", {}).keys())
        self.unit_variants = sorted(units, key=len, reverse=True)
        body = "|".join(re.escape(u) for u in self.unit_variants)
        # A unit must not be glued to a preceding letter ("mg/dL" must not yield "g/dL").
        self.unit_re = re.compile(rf"(?<![A-Za-z/])(?:{body})(?![A-Za-z])", re.IGNORECASE)

    @staticmethod
    def _all_aliases(e: dict) -> list[str]:
        out = list(e.get("aliases", []))
        out += [v for v in e["name"].values() if v]
        return out

    # ------------------------------------------------------------------
    def get(self, gid: Optional[str]) -> Optional[dict]:
        return self.by_id.get(gid) if gid else None

    def id_for_alias(self, alias: str) -> Optional[str]:
        return self.alias_to_id.get(alias.strip().lower())

    def fuzzy_test_id(self, label: str, min_score: float = 86.0, margin: float = 6.0) -> Optional[str]:
        """Best lab test for an OCR-garbled label, or None when the match is weak or ambiguous."""
        from rapidfuzz import fuzz
        k = re.sub(r"[^a-z]", "", label.lower())
        if len(k) < 7:
            return None                    # short names (MCH / MCV / MCHC) are too easy to confuse
        best: dict[str, float] = {}
        for key, gid in self.fuzzy_keys:
            if abs(len(key) - len(k)) > 3:
                continue
            sc = fuzz.ratio(k, key)
            if sc > best.get(gid, 0):
                best[gid] = sc
        if not best:
            return None
        ranked = sorted(best.items(), key=lambda x: -x[1])
        top, score = ranked[0]
        if score < min_score or (len(ranked) > 1 and score - ranked[1][1] < margin):
            return None
        return top

    def id_for_name(self, name: str) -> Optional[str]:
        return self._name_lookup.get(name.strip().lower())

    def name(self, gid: str, lang: str) -> str:
        e = self.by_id[gid]
        return e["name"].get(lang) or e["name"]["en"]

    def display_name(self, gid: str, lang: str) -> str:
        """Native name with the English name in brackets so it can be matched to the slip."""
        e = self.by_id[gid]
        native = e["name"].get(lang)
        if lang == "en" or not native:          # no native name yet: the English name, as printed on slips
            return e["name"]["en"]
        return f"{native} ({e['name']['en']})"

    def what(self, gid: str, lang: str) -> str:
        e = self.by_id[gid]
        return e["what"].get(lang) or e["what"]["en"]

    def unit_factor(self, gid: str, unit: str) -> Optional[float]:
        """Factor converting `unit` to the entry's canonical unit, or None if unknown."""
        e = self.by_id[gid]
        units = e.get("units", {})
        if not unit:
            return 1.0
        nu = norm_unit(unit)
        for k, f in units.items():
            if norm_unit(k) == nu:
                return float(f)
        return None

    def is_canonical(self, gid: str, unit: str) -> bool:
        e = self.by_id[gid]
        return (not unit) or norm_unit(unit) == norm_unit(e.get("canonical_unit", ""))


@lru_cache(maxsize=1)
def load(path: Optional[str] = None) -> Glossary:
    p = Path(path) if path else GLOSSARY_PATH
    with open(p, encoding="utf-8") as f:
        return Glossary(json.load(f))
