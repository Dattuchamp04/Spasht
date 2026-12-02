"""Unit normalisation. Used ONLY for internal safety checks (plausibility,
critical values, choosing a glossary default range). Displayed values are
never converted: the user always sees the unit exactly as printed."""
from __future__ import annotations
import re

_REPL = [
    (r"[µμ]", "u"), (r"\s+", ""), (r"10³", "10^3"), (r"10⁶", "10^6"), (r"10⁹", "10^9"), (r"²", "2"), (r"\*\*|\*", "^"),
    (r"^x", ""), (r"cu\.?mm|cmm|mm3", "ul"), (r"/microl(itre|iter)?", "/ul"),
    (r"gms?/", "g/"), (r"gms?%", "g%"), (r"mcg", "ug"), (r"millions?|mill", "10^6"),
    (r"thou|k/", "10^3/"), (r"lacs?|lakhs?|lakh", "lakh"), (r"cells/", "/"),
    (r"miu/l$", "uiu/ml"), (r"meq/l", "mmol/l"), (r"iu/l", "u/l"),
    (r"secs?|seconds", "s"), (r"mm/1sthr|mm/hr\.?|mmin1sthr|mm/1hr|mm/h$", "mm/hr"),
    (r"10\^9/l", "10^3/ul"), (r"10\^12/l", "10^6/ul"),
]


# OCR misreads of the µ and I glyphs on phone photos. Repairing a glyph is not a
# conversion: the number is untouched; only "yg/dL" is displayed as "µg/dL".
OCR_UNIT_FIXES = {
    "yg/dl": "µg/dL", "pg/dl": "µg/dL", "ug/dl": "µg/dL",
    "yiu/ml": "µIU/mL", "piu/ml": "µIU/mL", "plu/ml": "µIU/mL", "ulu/ml": "µIU/mL", "µlu/ml": "µIU/mL",
    "ylu/ml": "µIU/mL", "uiu/ml": "µIU/mL", "pIU/mL".lower(): "µIU/mL",
    "ymol/l": "µmol/L", "umol/l": "µmol/L", "gm/di": "g/dL", "g/di": "g/dL", "mg/di": "mg/dL",
    # typewriter-style reports photographed on a phone (seen on a Trinity Hospital CBC)
    "g/d1": "g/dL", "gidl": "g/dL", "g/dl1": "g/dL", "mg/d1": "mg/dL",
    "mmo1/1": "mmol/L", "mmol/1": "mmol/L", "mmo1/l": "mmol/L", "f1": "fL",
    "lakhs/cu": "lakhs/cumm", "lakh/cu": "lakh/cumm", "lakha/cu": "lakhs/cumm", "lakhs/cmm": "lakhs/cumm",
    "cells/cu": "cells/cumm", "cells/cmm": "cells/cumm", "mill/cmm": "mill/cumm", "mil/cmm": "mill/cumm",
}


def repair_ocr_unit(u: str) -> str:
    return OCR_UNIT_FIXES.get(u.strip().lower(), u)


def norm_unit(u: str) -> str:
    s = (u or "").strip().lower()
    for a, b in _REPL:
        s = re.sub(a, b, s)
    s = s.replace("10^3/ul", "10^3/ul").replace("10^3ul", "10^3/ul")
    if s.startswith("/ul") or s == "/ul":
        s = "/ul"
    return s


# Display variants the parser recognises after a value. Glossary units are added at load time.
EXTRA_UNITS = [
    "g/dL", "gm/dL", "gm/dl", "g/dl", "gm%", "g%", "mg/dL", "mg/dl", "mg/L", "g/L", "%", "fL", "fl", "pg",
    "/cumm", "/cu mm", "cells/cumm", "/µL", "/uL", "/ul", "10^3/µL", "10^3/uL", "x10^3/µL", "10³/µL",
    "10^6/µL", "x10^6/µL", "10^9/L", "x10^9/L", "10^12/L", "lakhs/cumm", "lakh/cumm", "lakhs/cu mm",
    "mill/cumm", "million/cumm", "millions/cumm", "thou/µL", "mm/hr", "mm/1st hr", "mm in 1st hr",
    "U/L", "IU/L", "u/l", "mmol/L", "mEq/L", "mmol/l", "µIU/mL", "uIU/mL", "mIU/L", "ng/mL", "ng/dL",
    "pg/mL", "µg/dL", "ug/dL", "mcg/dL", "nmol/L", "pmol/L", "µmol/L", "umol/L", "sec", "secs",
    "seconds", "yg/dL", "pg/dL", "yIU/mL", "pIU/mL", "plU/mL", "ulU/mL", "µlU/mL", "ylU/mL", "ymol/L",
    "gm/dI", "g/dI", "mg/dI", "g/d1", "gidl", "mg/d1", "mmo1/1", "mmol/1", "mmo1/l", "f1",
    "lakhs/cu", "lakh/cu", "lakha/cu", "lakhs/cmm", "cells/cu", "cells/cmm", "mill/cmm", "mil/cmm", "mL/min/1.73m2", "mL/min/1.73 m2", "mL/min/1.73m²", "ml/min/1.73m2",
]
