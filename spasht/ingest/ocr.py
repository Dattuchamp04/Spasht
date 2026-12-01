"""OCR with per-word confidence. Tesseract by default; Indic-OCR when enabled.

Returns text plus (start, end, confidence 0..1) for every word, so the lab parser
can send any low-confidence digit to the Confirm screen.
"""
from __future__ import annotations

import os
from functools import lru_cache

import numpy as np
from PIL import Image, ImageOps


def _configure_tesseract() -> None:
    """Windows: find tesseract.exe; any OS: use the project's own tessdata (eng+hin+kan) when present."""
    import pytesseract
    from pathlib import Path
    if os.name == "nt" and not os.environ.get("SPASHT_TESSERACT_CMD"):
        for c in (r"C:\Program Files\Tesseract-OCR\tesseract.exe", r"C:\Program Files (x86)\Tesseract-OCR\tesseract.exe",
                  os.path.expandvars(r"%LOCALAPPDATA%\Programs\Tesseract-OCR\tesseract.exe")):
            if Path(c).exists():
                pytesseract.pytesseract.tesseract_cmd = c
                break
    if os.environ.get("SPASHT_TESSERACT_CMD"):
        pytesseract.pytesseract.tesseract_cmd = os.environ["SPASHT_TESSERACT_CMD"]
    local = Path(__file__).resolve().parents[2] / "assets" / "tessdata"
    if local.is_dir() and any(local.glob("*.traineddata")) and "TESSDATA_PREFIX" not in os.environ:
        os.environ["TESSDATA_PREFIX"] = str(local)


@lru_cache(maxsize=1)
def tesseract_langs() -> str:
    _configure_tesseract()
    want = os.environ.get("SPASHT_TESS_LANGS")
    if want:
        return want
    try:
        import pytesseract
        have = set(pytesseract.get_languages(config=""))
    except Exception:
        return "eng"
    return "+".join(l for l in ("eng", "hin", "kan") if l in have) or "eng"


def preprocess(img: Image.Image) -> Image.Image:
    img = ImageOps.exif_transpose(img).convert("L")
    if img.width < 1600:
        scale = 1600 / img.width
        img = img.resize((int(img.width * scale), int(img.height * scale)), Image.LANCZOS)
    img = ImageOps.autocontrast(img, cutoff=1)
    return deskew(img)


def deskew(img: Image.Image, max_angle: float = 6.0, step: float = 0.5) -> Image.Image:
    """Projection-profile deskew for the small tilts of phone photos."""
    small = img.copy()
    small.thumbnail((900, 900))
    a = np.asarray(small, dtype=np.uint8)
    ink = Image.fromarray(((a < 128) * 255).astype(np.uint8))
    best, best_score = 0.0, -1.0
    for ang in np.arange(-max_angle, max_angle + 1e-9, step):
        r = np.asarray(ink.rotate(float(ang), expand=False, fillcolor=0), dtype=np.float32)
        score = float(np.var(r.sum(axis=1)))
        if score > best_score:
            best, best_score = float(ang), score
    if abs(best) < 0.25:
        return img
    return img.rotate(best, expand=True, fillcolor=255, resample=Image.BICUBIC)


def ocr_image(img: Image.Image) -> tuple[str, list, str, Image.Image]:
    """Returns (text, word spans [(start, end, conf, page, box)], engine, the image the boxes refer to)."""
    if os.environ.get("SPASHT_OCR", "tesseract") == "indic":
        try:
            from ..plugins.indic_ocr import indic_ocr_image
            t, sp, eng = indic_ocr_image(img)
            return t, sp, eng, img
        except Exception as ex:  # fall back, but say so
            print(f"[spasht] Indic-OCR unavailable ({ex}); using Tesseract")
    pre = preprocess(img)
    t, sp, eng = _tesseract(pre)
    return t, sp, eng, pre


def _tesseract(img: Image.Image) -> tuple[str, list[tuple[int, int, float]], str]:
    import pytesseract
    langs = tesseract_langs()
    d = pytesseract.image_to_data(img, lang=langs, config="--psm 6 --oem 1",
                                  output_type=pytesseract.Output.DICT)
    lines: dict[tuple, list[tuple[int, str, float]]] = {}
    for i, w in enumerate(d["text"]):
        if not w or not w.strip():
            continue
        key = (d["block_num"][i], d["par_num"][i], d["line_num"][i])
        conf = float(d["conf"][i])
        box = (d["left"][i], d["top"][i], d["width"][i], d["height"][i])
        lines.setdefault(key, []).append((d["left"][i], w, max(conf, 0.0) / 100.0, box))
    text_parts, spans, pos = [], [], 0
    for key in sorted(lines):
        words = sorted(lines[key])
        line = ""
        for _, w, c, box in words:
            if line:
                line += " "
            s = pos + len(line)
            line += w
            spans.append((s, s + len(w), c, 0, box))
        text_parts.append(line)
        pos += len(line) + 1
    return "\n".join(text_parts), spans, f"tesseract:{langs}"
