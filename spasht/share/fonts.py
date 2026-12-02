"""Font handling for share images. The bundled Noto fonts are per-script subsets, so
mixed text ("ಹಿಮೋಗ್ಲೋಬಿನ್ 9.8 g/dL") is split into script runs, each drawn with its own
font on a shared baseline. Shaping is done by HarfBuzz (Pillow + raqm)."""
from __future__ import annotations

from functools import lru_cache
from pathlib import Path

from PIL import ImageFont

FONT_DIR = Path(__file__).resolve().parents[2] / "assets" / "fonts"
_FILES = {"en": "NotoSans", "kn": "NotoSansKannada", "hi": "NotoSansDevanagari", "ta": "NotoSansTamil",
          "te": "NotoSansTelugu", "ml": "NotoSansMalayalam", "bn": "NotoSansBengali", "gu": "NotoSansGujarati"}
_RANGES = [(0x0C80, 0x0CFF, "kn"), (0x0900, 0x097F, "hi"), (0xA8E0, 0xA8FF, "hi"), (0x0B80, 0x0BFF, "ta"),
           (0x0C00, 0x0C7F, "te"), (0x0D00, 0x0D7F, "ml"), (0x0980, 0x09FF, "bn"), (0x0A80, 0x0AFF, "gu")]
_NEUTRAL = {" ", "‌", "‍"}


@lru_cache(maxsize=48)
def font(script: str, size: int, bold: bool = False) -> ImageFont.FreeTypeFont:
    name = f"{_FILES.get(script, 'NotoSans')}-{'Bold' if bold else 'Regular'}.ttf"
    return ImageFont.truetype(str(FONT_DIR / name), size, layout_engine=ImageFont.Layout.RAQM)


def _script(ch: str) -> str:
    o = ord(ch)
    for a, b, sc in _RANGES:
        if a <= o <= b:
            return sc
    return "en"


def runs(text: str) -> list[tuple[str, str]]:
    out: list[list] = []
    for ch in text:
        sc = out[-1][0] if (ch in _NEUTRAL and out) else _script(ch)
        if out and out[-1][0] == sc:
            out[-1][1] += ch
        else:
            out.append([sc, ch])
    return [(s, t) for s, t in out]


def measure(text: str, size: int, bold: bool = False) -> float:
    return sum(font(s, size, bold).getlength(t) for s, t in runs(text))


def draw(d, xy, text: str, size: int, bold: bool = False, fill="#000"):
    x, y = xy
    base = y + int(size * 1.15)
    for s, t in runs(text):
        f = font(s, size, bold)
        d.text((x, base), t, font=f, fill=fill, anchor="ls")
        x += f.getlength(t)


def wrap(text: str, size: int, width: int, bold: bool = False) -> list[str]:
    lines, cur = [], ""
    for word in text.split(" "):
        trial = f"{cur} {word}".strip()
        if measure(trial, size, bold) <= width or not cur:
            cur = trial
        else:
            lines.append(cur)
            cur = word
    if cur:
        lines.append(cur)
    return lines
