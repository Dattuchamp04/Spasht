"""Surya 2.5 reader (datalab-to/surya): a layout- and table-aware vision model that keeps lab rows aligned.

Surya runs as an inference server: vLLM on an NVIDIA GPU, or llama.cpp on CPU / Apple Silicon (slow).
Spasht talks to it through the `surya-ocr` client:
    pip install surya-ocr
    export SPASHT_SURYA=1
    export SURYA_INFERENCE_URL=http://your-gpu-host:8000/v1     # optional: an already-running server
Licences: Surya code Apache-2.0; model weights under a modified OpenRAIL-M licence (free for research,
personal use and startups under the funding/revenue limit in Surya's README). Check it before commercial use.

Surya is a generative model, so like Gemini it is a VOTER: its digits confirm a local reading (then the value
is shown without asking) but never put a number on screen alone. Its table output gives Spasht whole rows
(test | value | unit | range) even when a phone photo is skewed.
"""
from __future__ import annotations

import html as _html
import os
import re
from functools import lru_cache

from PIL import Image

VOTE_CONFIDENCE = 0.79          # just under the display threshold: Surya confirms, it never authors


def available() -> bool:
    if os.environ.get("SPASHT_SURYA", "").lower() not in ("1", "true", "yes"):
        return False
    try:
        import surya  # noqa: F401
        return True
    except Exception:
        return False


@lru_cache(maxsize=1)
def _predictor():
    from surya import SuryaInferenceManager, RecognitionPredictor
    return RecognitionPredictor(SuryaInferenceManager())


_TAG = re.compile(r"<[^>]+>")
_ROW = re.compile(r"(?is)<tr[^>]*>(.*?)(?=<tr[^>]*>|</table>|$)")
_CELL = re.compile(r"(?is)<t[dh][^>]*>(.*?)(?=<t[dh][^>]*>|</tr>|$)")
_BREAK = re.compile(r"(?i)<br\s*/?>|</p>|</li>|</h\d>|</div>")


def _clean(s: str) -> str:
    return re.sub(r"\s+", " ", _html.unescape(_TAG.sub(" ", s))).strip()


def html_to_lines(block_html: str) -> list[str]:
    """A Surya block's HTML -> report lines. Table rows become 'cell  cell  cell' lines."""
    if re.search(r"(?i)<table", block_html):
        lines = []
        for row in _ROW.findall(block_html):
            cells = [_clean(c) for c in _CELL.findall(row)]
            cells = [c for c in cells if c]
            if cells:
                lines.append("  ".join(cells))
        return lines
    return [ln for ln in (_clean(p) for p in _BREAK.split(block_html)) if ln]


def blocks_to_read(blocks) -> tuple[str, list]:
    """Surya page blocks -> (text, spans). Every token of a block carries the block's box, so a crop shows the
    block (for a table, the table) the digits came from."""
    lines_out, spans, pos = [], [], 0
    for b in sorted(blocks, key=lambda b: getattr(b, "reading_order", 0)):
        if getattr(b, "skipped", False) or getattr(b, "error", False) or not getattr(b, "html", ""):
            continue
        x0, y0, x1, y1 = (list(getattr(b, "bbox", None) or [0, 0, 0, 0]) + [0, 0, 0, 0])[:4]
        box = (int(x0), int(y0), int(max(1, x1 - x0)), int(max(1, y1 - y0)))
        for line in html_to_lines(b.html):
            for m in re.finditer(r"\S+", line):
                spans.append((pos + m.start(), pos + m.end(), VOTE_CONFIDENCE, 0, box))
            lines_out.append(line)
            pos += len(line) + 1
    return "\n".join(lines_out), spans


def read(img: Image.Image) -> tuple[str, list, str]:
    page = _predictor()([img.convert("RGB")])[0]
    text, spans = blocks_to_read(page.blocks)
    return text, spans, "surya:2.5"
