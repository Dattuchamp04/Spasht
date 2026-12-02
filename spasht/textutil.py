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


# Thousands grouping, western (7,500 / 1,234,567) or Indian (1,00,000): the last group always has 3 digits.
GROUPED = r"\d{1,3}(?:,\d{3})+(?:\.\d+)?|\d{1,2}(?:,\d{2})+,\d{3}(?:\.\d+)?"
# "3,05" / "11,0": a comma followed by 1-2 digits is never a thousands group, so it is a decimal point
# the OCR misread. Spasht reads it as a decimal and always asks the user to confirm it.
COMMA_DECIMAL = r"\d+,\d{1,2}(?![\d,])"
NUM = rf"{GROUPED}|{COMMA_DECIMAL}|\d+(?:\.\d+)?"
NUM_RE = re.compile(NUM)
_COMMA_DEC_FULL = re.compile(r"\d+,\d{1,2}")


def is_comma_decimal(s: str) -> bool:
    return bool(_COMMA_DEC_FULL.fullmatch(s.strip()))


def parse_num(s: str) -> float:
    s = s.strip()
    if is_comma_decimal(s):
        return float(s.replace(",", "."))
    return float(s.replace(",", ""))


def display_num(s: str) -> str:
    """How a number from the report is shown: a misread decimal comma is shown as a point."""
    return s.replace(",", ".") if is_comma_decimal(s) else s
