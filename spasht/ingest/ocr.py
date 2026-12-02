"""OCR with per-word confidence. Photos get up to three independent readers (see read_photo):
Tesseract, RapidOCR on Sridatta's shadow-proof clean-up (enhance.py), and OCR.space when switched on.

Returns text plus (start, end, confidence 0..1) for every word, so the lab parser
can send any low-confidence digit to the Confirm screen.
"""
from __future__ import annotations

import os
import re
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


class OCRUnavailable(RuntimeError):
    """No OCR engine could run on this machine. PDFs and pasted text still work."""


@lru_cache(maxsize=1)
def tesseract_available() -> bool:
    try:
        import pytesseract
        _configure_tesseract()
        pytesseract.get_tesseract_version()
        return True
    except Exception:
        return False


@lru_cache(maxsize=1)
def rapidocr_available() -> bool:
    for mod in ("rapidocr", "rapidocr_onnxruntime"):
        try:
            __import__(mod)
            return True
        except Exception:
            continue
    return False


def ocr_image(img: Image.Image) -> tuple[str, list, str, Image.Image]:
    """Returns (text, word spans [(start, end, conf, page, box)], engine, the image the boxes refer to).

    Engine order: Indic-OCR if asked for -> RapidOCR (most accurate, pip-installed) -> Tesseract -> OCRUnavailable.
    SPASHT_OCR=tesseract forces Tesseract.
    """
    want = os.environ.get("SPASHT_OCR", "auto")
    if want == "indic":
        try:
            from ..plugins.indic_ocr import indic_ocr_image
            t, sp, eng = indic_ocr_image(img)
            return t, sp, eng, img
        except Exception as ex:  # fall back, but say so
            print(f"[spasht] Indic-OCR unavailable ({ex}); falling back")
    pre = preprocess(img)
    if want != "tesseract" and rapidocr_available():     # the most accurate engine on report photos
        t, sp, eng = _rapidocr(pre)
        return t, sp, eng, pre
    if tesseract_available():
        t, sp, eng = _tesseract(pre)
        return t, sp, eng, pre
    raise OCRUnavailable("No OCR engine found. Run: pip install rapidocr onnxruntime")


def read_photo(img: Image.Image, cloud: bool = False) -> list[dict]:
    """Independent reads of one photo. The first is the main read.

    Local (always, in parallel): RapidOCR 3 (PP-OCRv4), the most accurate engine in our tests, then Tesseract
    as a second opinion (it also reads Kannada/Hindi). SPASHT_SHADOWPROOF=1 adds RapidOCR on the shadow-proof
    clean-up.
    Cloud (only when `cloud` is True and a key is set): Gemini, Groq and OCR.space, run in parallel on a copy of
    the photo with personal details blacked out. They are votes that can confirm a local reading, never sole
    authors of a number (see vision_llm.py).
    Each read is {"text", "spans", "engine", "image"}; a span's page index says which image its box is on.
    SPASHT_OCR=single|rapid|indic gives one local read, as before.
    """
    from . import enhance as enh, ocrspace, vision_llm as ai
    want = os.environ.get("SPASHT_OCR", "auto")
    if want != "auto":
        t, sp, eng, used = ocr_image(img)
        reads = [{"text": t, "spans": sp, "engine": eng, "image": used}]
    else:
        pre = preprocess(img)
        jobs = []
        if rapidocr_available():
            jobs.append((lambda: _rapidocr(pre), pre))
        if tesseract_available():
            jobs.append((lambda: _tesseract(pre), pre))
        from . import surya_reader
        if surya_reader.available():         # your own Surya server (GPU): a table-aware voter
            jobs.append((lambda: surya_reader.read(pre), pre))
        if os.environ.get("SPASHT_SHADOWPROOF") == "1" and rapidocr_available() and enh.available():
            clean = enh.enhance(img)
            jobs.append((lambda: _clean_tag(_rapidocr(clean)), clean))
        if not jobs:
            raise OCRUnavailable("No OCR engine found. Run: pip install rapidocr onnxruntime")
        reads = _run_parallel(jobs)
        if not reads:
            raise OCRUnavailable("Every OCR reader failed on this photo")
    if cloud:
        main = reads[0]
        safe = ai.redact(main["image"], main["text"], main["spans"])   # names/phones/IDs painted over
        cjobs = []
        if ai.gemini_available():
            cjobs.append((lambda: ai.read_gemini(safe), main["image"]))
        if ai.groq_available():
            cjobs.append((lambda: ai.read_groq(safe), main["image"]))
        if ocrspace.available():
            cjobs.append((lambda: ocrspace.read(safe), main["image"]))
        reads += _run_parallel(cjobs, first_page=0, known=[r["image"] for r in reads])
    return reads


def _run_parallel(jobs, first_page: int = 0, known: list | None = None) -> list[dict]:
    """Run reader jobs [(fn, image)] in parallel. One reader failing never stops the others."""
    from concurrent.futures import ThreadPoolExecutor
    if not jobs:
        return []
    outs = []
    with ThreadPoolExecutor(max_workers=len(jobs)) as ex:
        futs = [ex.submit(fn) for fn, _ in jobs]
        for (_, im), f in zip(jobs, futs):
            try:
                outs.append((f.result(), im))
            except Exception as e:
                print(f"[spasht] an OCR reader failed: {type(e).__name__}: {str(e)[:200]}")
    pages: list = list(known or [])
    reads = []
    for (t, sp, eng), im in outs:
        if not any(im is p for p in pages):
            pages.append(im)
        page = next(i for i, p in enumerate(pages) if p is im)
        reads.append({"text": t, "spans": [tuple(w[:3]) + (page,) + tuple(w[4:]) for w in sp],
                      "engine": eng, "image": im})
    return reads


def _clean_tag(res):
    t, sp, eng = res
    return t, sp, eng + "+shadowproof"


# RapidOCR scores are rescaled so that RAPID_CONF_AT_THRESHOLD lands on the shared 0.80 threshold.
# Calibrated on the 20 evalset photos with RapidOCR 3 (eval/calibrate_rapidocr.py): the only wrong value
# scored 0.965, so on its own RapidOCR must score >= 0.97 to skip the Confirm screen. Agreement with
# Tesseract clears a lower score.
RAPID_CONF_AT_THRESHOLD = float(os.environ.get("SPASHT_RAPID_CAL", "0.97"))
_CAMEL = re.compile(r"[A-Za-zµμ]{5,}")


def _split_glued(text: str) -> str:
    """RapidOCR sometimes drops spaces: 'VitaminB12' -> 'Vitamin B12', '0HVitaminD' -> '0H Vitamin D'.
    Only long letter runs are touched, so units (mg/dL, µIU/mL) and names like HbA1c stay intact."""
    def fix(m):
        w = m.group(0)
        w = re.sub(r"(?<=[a-zµμ])(?=[A-Z])", " ", w)
        return re.sub(r"(?<=[A-Z])(?=[A-Z][a-z])", " ", w)
    return _CAMEL.sub(fix, text)


@lru_cache(maxsize=1)
def _rapid_engine():
    """RapidOCR 3 (PP-OCRv4 models) when installed - it reads Indian report photos far better than the older
    rapidocr-onnxruntime package, which stays as a fallback. No angle classifier: on report rows it flipped
    lines upside down ("EOSINOPHILS" -> "SIHEONISOG")."""
    try:
        from rapidocr import RapidOCR
        eng = RapidOCR(params={"Global.use_cls": False, "Global.text_score": 0.3, "Det.box_thresh": 0.3,
                               "Global.log_level": "error"})

        def run(arr):
            out = eng(arr)
            if out is None or out.boxes is None:
                return []
            return [(b.tolist(), t, float(sc)) for b, t, sc in zip(out.boxes, out.txts, out.scores)]
        run.version = 3
        return run
    except ImportError:
        from rapidocr_onnxruntime import RapidOCR as OldRapidOCR
        old = OldRapidOCR(use_angle_cls=False)

        def run_old(arr):
            res, _ = old(arr, text_score=0.3, box_thresh=0.3)   # keep faint short cells ("71", "01")
            return res or []
        run_old.version = 1
        return run_old


def _rapidocr(img: Image.Image) -> tuple[str, list, str]:
    res = _rapid_engine()(np.asarray(img.convert("RGB")))
    items = []
    for box, text, score in res:
        xs, ys = [p[0] for p in box], [p[1] for p in box]
        l, t, r, b = min(xs), min(ys), max(xs), max(ys)
        items.append({"x": l, "yc": (t + b) / 2, "h": b - t, "box": (int(l), int(t), int(r - l), int(b - t)),
                      "text": _split_glued(text.strip()), "conf": min(1.0, 0.80 * float(score) / RAPID_CONF_AT_THRESHOLD)})
    if not items:
        return "", [], "rapidocr"
    med_h = sorted(i["h"] for i in items)[len(items) // 2]
    items.sort(key=lambda i: i["yc"])
    lines: list[list[dict]] = []
    for it in items:                      # group boxes into rows by vertical centre
        if lines and abs(it["yc"] - sum(i["yc"] for i in lines[-1]) / len(lines[-1])) < 0.6 * med_h:
            lines[-1].append(it)
        else:
            lines.append([it])
    parts, spans, pos = [], [], 0
    for ln in lines:
        ln.sort(key=lambda i: i["x"])
        line = ""
        for it in ln:
            if not it["text"]:
                continue
            if line:
                line += "  "             # two spaces: keeps names and values apart, like a printed table
            st = pos + len(line)
            line += it["text"]
            for m in re.finditer(r"\S+", it["text"]):   # one span per word, sharing the box's confidence
                spans.append((st + m.start(), st + m.end(), it["conf"], 0, it["box"]))
        parts.append(line)
        pos += len(line) + 1
    return "\n".join(parts), spans, "rapidocr"


def _tesseract(img: Image.Image) -> tuple[str, list[tuple[int, int, float]], str]:
    import pytesseract
    langs = tesseract_langs()
    d = pytesseract.image_to_data(img, lang=langs, config="--psm 6 --oem 1",
                                  output_type=pytesseract.Output.DICT)
    if langs != "eng" and "eng" in langs.split("+"):
        # English-only page? The Hindi/Kannada models then invent Indic digits inside English rows
        # ("0-1" -> "0७1"), so read it again with English alone.
        sure = "".join(w for w, c in zip(d["text"], d["conf"]) if float(c) >= 60)   # ignore noise "words"
        indic = len(re.findall(r"[\u0900-\u097F\u0C80-\u0CFF]", sure))
        latin = len(re.findall(r"[A-Za-z]", sure))
        if indic < 0.03 * max(1, indic + latin):
            langs = "eng"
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
