"""Lab-value extraction driven by the Indian Lab Layout Pack.

A result row = a known test name, then a value, then optionally a printed flag,
a unit and a reference range. Every field keeps its character span.
"""
from __future__ import annotations

import re
from functools import lru_cache
from pathlib import Path
from typing import Optional

import yaml

from ..glossary import Glossary
from ..record import (LabResult, Subject, FLAG_LOW, FLAG_HIGH, FLAG_NORMAL, FLAG_UNKNOWN,
                      FLAG_CRITICAL_LOW, FLAG_CRITICAL_HIGH)
from ..textutil import parse_num, NUM as _NUM_GRAMMAR, GROUPED, COMMA_DECIMAL
from ..units import repair_ocr_unit

LAYOUT_PATH = Path(__file__).resolve().parents[2] / "layouts" / "indian_lab_layouts.yaml"
OCR_CONF_THRESHOLD = 0.80     # below this, a digit goes to the Confirm screen
UNUSUAL_FACTOR = 4.0          # beyond 4x the usual range: probably a dropped decimal; ask the user


@lru_cache(maxsize=1)
def layout_pack() -> dict:
    with open(LAYOUT_PATH, encoding="utf-8") as f:
        lp = yaml.safe_load(f)
    lp["_noise"] = [re.compile(p) for p in lp["noise_patterns"]]
    lp["_stop"] = [re.compile(p) for p in lp["stop_headings"]]
    lp["_resume"] = [re.compile(p) for p in lp["resume_headings"]]
    conf = lp["ocr_digit_confusions"]
    lp["_confusable"] = "".join(re.escape(k) for k in conf)
    lp["_conf_map"] = str.maketrans({k: v for k, v in conf.items()})
    return lp


NUM = _NUM_GRAMMAR
_SKIP_SEP = re.compile(r"[\s:=\-–.)\]]*")   # ")" closes an alias matched inside "(RBC)"
_SKIP_PAREN = re.compile(r"\s*[\(\[][^)\]\d]*[A-Za-z][^)\]]*[\)\]]\s*[:\-]?\s*")
# a printed flag stands alone ("9.8 L g/dL"); "L" glued to letters is a unit ("Lakhs/cu"), not Low
_FLAG = re.compile(r"\s*(\(?(?:HIGH|LOW|High|Low|H|L)\)?|\*|↑|↓)(?=\s|$)")
_RANGE_BOTH = re.compile(rf"(?P<lo>{NUM})\s*(?:-|–|—|~|to|TO|=(?=\d))\s*(?P<hi>{NUM})")   # "1=6": OCR read "-" as "="
_RANGE_UP = re.compile(rf"(?i)(?:<=|<|≤|up\s*to|upto|less\s+than|below)\s*(?P<hi>{NUM})")
_RANGE_LO = re.compile(rf"(?i)(?:>=|>|≥|more\s+than|greater\s+than|above)\s*(?P<lo>{NUM})")
_RANGE_AFTER = re.compile(rf"\s*(?:-|–|—|~|to|=(?=\d))\s*(?:{NUM})")
_SEXED = re.compile(rf"(?i)\b(male|female|men|women|m|f)\s*[:\-]?\s*(?P<lo>{NUM})\s*(?:-|–|to)\s*(?P<hi>{NUM})")


def _value_at(s: str, lp: dict) -> Optional[tuple[int, int, str, bool]]:
    """Return (start, end, normalised_text, substituted) for a value at the start of s."""
    m = re.match(rf"(?:{GROUPED})(?![\d,])", s)
    if m:
        return m.start(), m.end(), m.group(0), False
    m = re.match(COMMA_DECIMAL, s)
    if m:                                            # "3,05": decimal point misread as a comma -> ask
        return m.start(), m.end(), m.group(0), True
    c = lp["_confusable"]
    m = re.match(rf"[\d{c}]+(?:\.[\d{c}]+)?", s)
    if not m or not re.search(r"\d", m.group(0)):
        return None
    raw = m.group(0)
    end = m.end()
    if raw != re.sub(rf"[{c}]", "", raw):           # contains confusable letters
        if end < len(s) and s[end].isalpha():       # it's a word, not a mis-read number
            return None
        if raw[0] not in "0123456789" and not re.match(rf"[{c}]\.", raw):
            return None
    if raw.endswith("."):                            # "4." at the end of a cell is punctuation
        raw, end = raw[:-1], end - 1
    fixed = raw.translate(lp["_conf_map"])
    if not re.fullmatch(r"\d+(?:\.\d+)?", fixed):
        return None
    return m.start(), end, fixed, fixed != raw


def _min_conf(span, conf_spans) -> float:
    if not conf_spans:
        return 1.0
    vals = [w[2] for w in conf_spans if w[0] < span[1] and w[1] > span[0]]
    return min(vals) if vals else 1.0


# a label, then separators, then a number that starts a token (not "l84", where a letter is glued to digits)
_LABEL = re.compile(r"(?P<label>[A-Za-z][A-Za-z.()+\-/]*(?:\s+[A-Za-z(][A-Za-z.()+\-/]*){0,6})(?:\s+|\s*[:=\-]+\s*)(?=\d)")


def parse_row(line: str, off: int, g: Glossary, lp: dict, conf_spans) -> Optional[LabResult]:
    if not re.search(r"\d", line):
        return None
    known_name = False
    for m in g.test_alias_re.finditer(line):
        gid = g.id_for_alias(m.group(0))
        if not gid or g.by_id[gid]["kind"] != "lab_test":
            continue
        known_name = True
        lab = _row_from(line, off, g, lp, conf_spans, gid, m.start(), m.end())
        if lab is not None or lab is False:
            return lab or None
    if known_name:            # a real name whose value did not parse ("l84"): never re-read it another way
        return None
    # No known name at all: try an OCR-garbled long name ("NEUTROPHIIS 71 % 40-75"). The value is untouched.
    for m in _LABEL.finditer(line):
        label = m.group("label").strip()
        core = re.sub(r"\([^)]*\)?", " ", label)
        gid = g.fuzzy_test_id(core) or g.fuzzy_test_id(label)
        if gid:
            s0 = m.start("label")
            lab = _row_from(line, off, g, lp, conf_spans, gid, s0, s0 + len(label))
            if lab:
                lab.name_fuzzy = True
                return lab
        break                                       # only the first label on the row is the test name
    return None


def _row_from(line, off, g, lp, conf_spans, gid, ns, ne):
    """Parse value, unit and range after a test name at line[ns:ne]. None: no value; False: stop the row."""
    i = ne
    while True:                                   # skip separators and lettered parentheticals
        j = _SKIP_SEP.match(line, i).end()
        p = _SKIP_PAREN.match(line, j)
        if p and p.end() > j:
            i = p.end()
            continue
        i = j
        break
    if i < len(line) and line[i] in "<>≤≥":     # "<0.5": below detection, not interpreted
        return False
    v = _value_at(line[i:], lp)
    if not v:
        return None
    vs, ve, vtext, substituted = v
    vs, ve = i + vs, i + ve
    if _RANGE_AFTER.match(line, ve):           # "1 - 6": the value cell is missing; this is the range
        return False
    if re.match(r"\.\d", line[ve:ve + 2]):        # "4.63.5 - 5.2": value glued to its range -> unreadable
        return False
    lab = LabResult(test=line[ns:ne], glossary_id=gid, value=parse_num(vtext),
                    value_text=line[vs:ve], unit="", value_span=(off + vs, off + ve),
                    name_span=(off + ns, off + ne), line_span=(off, off + len(line)))
    if substituted:
        lab.confirm_reasons.append("ocr_character_substitution")
        lab.needs_user_confirm = True
    rest_start = ve
    f = _FLAG.match(line, rest_start)
    if f:
        lab.printed_flag = f.group(1).strip("()")
        rest_start = f.end()
    rest = line[rest_start:]
    # unit (first known unit in the rest of the row), masked out before range search
    um = g.unit_re.search(rest)
    masked = rest
    if um:
        lab.unit = repair_ocr_unit(um.group(0))
        masked = rest[:um.start()] + " " * (um.end() - um.start()) + rest[um.end():]
    _attach_range(lab, masked, off + rest_start)
    lab.ocr_confidence = _min_conf(lab.value_span, conf_spans)
    return lab


def _attach_range(lab: LabResult, rest: str, abs_off: int) -> None:
    sexed = list(_SEXED.finditer(rest))
    if len(sexed) >= 2:
        lab.range_options = []
        for m in sexed:
            sx = "male" if m.group(1).lower() in ("male", "men", "m") else "female"
            lab.range_options.append({"sex": sx, "lo": parse_num(m.group("lo")), "hi": parse_num(m.group("hi")),
                                      "lo_text": m.group("lo"), "hi_text": m.group("hi"),
                                      "span": (abs_off + m.start("lo"), abs_off + m.end("hi"))})
        return
    cands = []
    for kind, rx in (("both", _RANGE_BOTH), ("upper", _RANGE_UP), ("lower", _RANGE_LO)):
        m = rx.search(rest)
        if m:
            cands.append((m.start(), kind, m))
    if not cands:
        return
    _, kind, m = min(cands, key=lambda c: c[0])
    lab.ref_kind, lab.ref_source = kind, "printed_on_report"
    lab.range_span = (abs_off + m.start(), abs_off + m.end())
    lab.range_text = m.group(0)
    if kind in ("both", "lower"):
        lab.ref_low, lab.ref_low_text = parse_num(m.group("lo")), m.group("lo")
    if kind in ("both", "upper"):
        lab.ref_high, lab.ref_high_text = parse_num(m.group("hi")), m.group("hi")


def parse_labs(text: str, g: Glossary, conf_spans=None) -> list[LabResult]:
    lp = layout_pack()
    labs: list[LabResult] = []
    seen: set[tuple[str, str]] = set()
    active = True
    off = 0
    for line in text.split("\n"):
        here = off
        off += len(line) + 1
        if any(rx.search(line) for rx in lp["_noise"]):
            continue
        if any(rx.search(line) for rx in lp["_stop"]):
            active = False
            continue
        if any(rx.search(line) for rx in lp["_resume"]):
            active = True
        if not active:
            continue
        lab = parse_row(line, here, g, lp, conf_spans)
        if lab is None:
            continue
        key = (lab.glossary_id, lab.value_text)
        if key in seen:                     # multi-page reports repeat rows
            continue
        seen.add(key)
        labs.append(lab)
    return labs


# ---------------------------------------------------------------- assessment
def assess(lab: LabResult, g: Glossary, subject: Subject) -> LabResult:
    """Plausibility, confidence, reference range choice and flag. Pure function of the row."""
    e = g.by_id[lab.glossary_id]
    lab.confirm_reasons = [r for r in lab.confirm_reasons if r in ("ocr_character_substitution", "readers_disagree")] \
        if lab.value_source == "report" else []
    factor = g.unit_factor(lab.glossary_id, lab.unit)
    canon = lab.value * factor if factor is not None else None
    lo, hi = e["plausible"]
    lab.plausible = (lo <= canon <= hi) if canon is not None else None
    if lab.plausible is False:              # physics beats everyone, including the user
        lab.confirm_reasons.append("implausible_value")
    if lab.value_source == "report":
        # two different engines agreeing digit for digit outweighs one engine's low confidence
        if lab.ocr_confidence < OCR_CONF_THRESHOLD and not lab.cross_checked:
            lab.confirm_reasons.append("low_ocr_confidence")
        # soft tier: possible but far from usual (typical of a dropped decimal). The user may confirm it.
        rng0 = e["ranges"].get(subject.sex or "", None) or e["ranges"].get("any") or \
            next(iter(e["ranges"].values()), [None, None])
        if canon is not None and lab.plausible and rng0:
            lo0, hi0 = rng0
            if (hi0 and canon > hi0 * UNUSUAL_FACTOR) or (lo0 and canon < lo0 / UNUSUAL_FACTOR):
                lab.confirm_reasons.append("unusual_value")
        if lab.page_quality_low and not lab.cross_checked:
            lab.confirm_reasons.append("low_image_quality")
    lab.needs_user_confirm = bool(lab.confirm_reasons)

    # sex-specific ranges printed on the report
    opts = getattr(lab, "range_options", None)
    if opts:
        pick = next((o for o in opts if o["sex"] == subject.sex), None)
        if pick:
            lab.ref_kind, lab.ref_source = "both", "printed_on_report"
            lab.ref_low, lab.ref_high = pick["lo"], pick["hi"]
            lab.ref_low_text, lab.ref_high_text = pick["lo_text"], pick["hi_text"]
            lab.range_span = pick["span"]
        else:
            lab.ref_kind, lab.ref_source, lab.ref_low, lab.ref_high = "none", "none", None, None

    # glossary default only when nothing printed, adult, unit matches canonical exactly
    if lab.ref_source != "printed_on_report":
        lab.ref_kind, lab.ref_source, lab.ref_low, lab.ref_high = "none", "none", None, None
        lab.ref_low_text = lab.ref_high_text = ""
        adult = subject.age_years is None or subject.age_years >= 18
        rng = e["ranges"].get(subject.sex) if subject.sex else None
        rng = rng or e["ranges"].get("any")
        unit_ok = (bool(lab.unit) and g.is_canonical(lab.glossary_id, lab.unit)) or \
            (not lab.unit and not e.get("canonical_unit"))   # a missing unit is not evidence of the canonical one
        if adult and rng and unit_ok:
            a, b = rng
            lab.ref_low, lab.ref_high = a, b
            lab.ref_low_text = _fmt(a) if a is not None else ""
            lab.ref_high_text = _fmt(b) if b is not None else ""
            lab.ref_kind = "both" if a is not None and b is not None else ("upper" if b is not None else "lower")
            lab.ref_source = "glossary_default"

    # flag
    v = lab.value
    if lab.ref_kind == "none":
        lab.flag = FLAG_UNKNOWN
        lab.flag_rule = "sex_specific_range_needs_sex" if opts else "no_range"
    elif lab.ref_low is not None and v < lab.ref_low:
        lab.flag, lab.flag_rule = FLAG_LOW, f"below_{'printed' if lab.ref_source == 'printed_on_report' else 'general'}_low"
    elif lab.ref_high is not None and v > lab.ref_high:
        lab.flag, lab.flag_rule = FLAG_HIGH, f"above_{'printed' if lab.ref_source == 'printed_on_report' else 'general'}_high"
    else:
        lab.flag, lab.flag_rule = FLAG_NORMAL, "within_range"

    crit = e.get("critical") or {}
    if canon is not None and lab.plausible:
        if "low" in crit and canon < crit["low"]:
            lab.flag, lab.flag_rule = FLAG_CRITICAL_LOW, "below_critical_threshold"
        elif "high" in crit and canon > crit["high"]:
            lab.flag, lab.flag_rule = FLAG_CRITICAL_HIGH, "above_critical_threshold"
    return lab


def _fmt(x: float) -> str:
    return f"{x:g}"
