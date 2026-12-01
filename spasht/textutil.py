"""Small text helpers shared across modules."""
from __future__ import annotations
import re

# Letters of the scripts we handle. Python's \w misses Indic combining marks,
# so we build our own "word character" class for boundaries.
WORDCH = r"A-Za-z0-9_ऀ-ॿಀ-೿"
LETTER = r"A-Za-zऀ-ॿಀ-೿"

_INDIC_DIGITS = str.maketrans("೦೧೨೩೪೫೬೭೮೯०१२३४५६७८९", "01234567890123456789")


def ascii_digits(s: str) -> str:
    """Kannada and Devanagari digits -> ASCII, so a number cannot hide in another script."""
    return s.translate(_INDIC_DIGITS)


def bounded(pattern: str) -> str:
    """Wrap a regex so it only matches as a whole word in any of our scripts."""
    return rf"(?<![{WORDCH}]){pattern}(?![{WORDCH}])"


def compile_alternation(phrases, flags=re.IGNORECASE, word=True):
    """Longest-first alternation of literal phrases."""
    uniq = sorted({p for p in phrases if p}, key=len, reverse=True)
    if not uniq:
        return re.compile(r"(?!x)x")
    body = "|".join(re.escape(p) for p in uniq)
    pat = bounded(f"(?:{body})") if word else f"(?:{body})"
    return re.compile(pat, flags)


NUM_RE = re.compile(r"\d{1,3}(?:,\d{2,3})+(?:\.\d+)?|\d+(?:\.\d+)?")


def parse_num(s: str) -> float:
    return float(s.replace(",", ""))
