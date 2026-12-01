"""Adapter for bodhan-ai/indic-ocr (layout parser + OCR, 23 languages, tables).

The model is gated on Hugging Face: request access and accept the licence first.
The package ships its own code in the repo (see the model card). This adapter
follows the model card's two-stage API; confirm names against the card's README
after access is granted, then set SPASHT_OCR=indic.
"""
from __future__ import annotations

import sys
from functools import lru_cache

from PIL import Image


@lru_cache(maxsize=1)
def _engine():
    from huggingface_hub import snapshot_download
    repo = snapshot_download("bodhan-ai/indic-ocr")
    if repo not in sys.path:
        sys.path.insert(0, repo)
    from indic_ocr import IndicDocLayout, IndicBlockOCR  # type: ignore
    return IndicDocLayout(), IndicBlockOCR()


def indic_ocr_image(img: Image.Image) -> tuple[str, list[tuple[int, int, float]], str]:
    layout, ocr = _engine()
    blocks = layout(img)
    lines, spans, pos = [], [], 0
    for b in blocks:
        res = ocr(img, b)
        for ln in (res.get("lines") or [res]):
            t = (ln.get("text") or "").strip()
            if not t:
                continue
            conf = float(ln.get("confidence", ln.get("score", 0.9)))
            spans.append((pos, pos + len(t), conf))
            lines.append(t)
            pos += len(t) + 1
    return "\n".join(lines), spans, "indic-ocr"
