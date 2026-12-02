"""OCR.space cloud reader (optional, opt-in).

Turned on only when an API key is set (SPASHT_OCRSPACE_KEY, or the same name in Streamlit secrets) AND the
user ticks the box for this upload, because it sends the photo to OCR.space's servers.
Free keys: https://ocr.space/ocrapi (about 25,000 calls a month, 1 MB per image).

OCR.space gives words and boxes but no confidence score, so its digits are never shown on their own:
they count as a vote that can confirm what Tesseract or RapidOCR read.
"""
from __future__ import annotations

import io
import json
import os
import urllib.request
import uuid

from PIL import Image

ENDPOINT = os.environ.get("SPASHT_OCRSPACE_URL", "https://api.ocr.space/parse/image")
MAX_BYTES = 1_000_000           # free-tier upload limit
NO_CONFIDENCE = 0.5             # below every display threshold: OCR.space alone never shows a number


def api_key() -> str:
    return os.environ.get("SPASHT_OCRSPACE_KEY", "").strip()


def available() -> bool:
    return bool(api_key())


def _jpeg_under_limit(img: Image.Image) -> tuple[bytes, float]:
    """JPEG under 1 MB. Returns (bytes, scale) where scale maps uploaded pixels back to `img` pixels."""
    im, scale = img.convert("L"), 1.0
    for _ in range(8):
        for q in (85, 75, 65):
            buf = io.BytesIO()
            im.save(buf, "JPEG", quality=q)
            if buf.tell() <= MAX_BYTES:
                return buf.getvalue(), scale
        im = im.resize((int(im.width * 0.8), int(im.height * 0.8)), Image.LANCZOS)
        scale /= 0.8
    return buf.getvalue(), scale


def _post(jpeg: bytes, timeout: float) -> dict:
    boundary = uuid.uuid4().hex
    fields = {"language": "eng", "isOverlayRequired": "true", "OCREngine": "2", "scale": "true",
              "isTable": "true", "detectOrientation": "true"}
    body = io.BytesIO()
    for k, v in fields.items():
        body.write(f"--{boundary}\r\nContent-Disposition: form-data; name=\"{k}\"\r\n\r\n{v}\r\n".encode())
    body.write(f"--{boundary}\r\nContent-Disposition: form-data; name=\"file\"; filename=\"report.jpg\"\r\n"
               f"Content-Type: image/jpeg\r\n\r\n".encode())
    body.write(jpeg)
    body.write(f"\r\n--{boundary}--\r\n".encode())
    req = urllib.request.Request(ENDPOINT, data=body.getvalue(), method="POST",
                                 headers={"apikey": api_key(), "Content-Type": f"multipart/form-data; boundary={boundary}"})
    with urllib.request.urlopen(req, timeout=timeout) as resp:
        return json.loads(resp.read().decode("utf-8"))


def parse_response(data: dict, scale: float = 1.0) -> tuple[str, list]:
    """OCR.space JSON -> (text, spans [(start, end, conf, page, box)]) in Spasht's format."""
    if data.get("IsErroredOnProcessing") or not data.get("ParsedResults"):
        msg = data.get("ErrorMessage") or data.get("ErrorDetails") or "no result"
        raise RuntimeError(f"OCR.space: {msg}")
    lines = (data["ParsedResults"][0].get("TextOverlay") or {}).get("Lines") or []
    parts, spans, pos = [], [], 0
    for ln in sorted(lines, key=lambda l: (l.get("MinTop", 0))):
        words = sorted(ln.get("Words") or [], key=lambda w: w.get("Left", 0))
        line = ""
        for w in words:
            t = str(w.get("WordText", "")).strip()
            if not t:
                continue
            if line:
                line += " "
            s = pos + len(line)
            line += t
            box = tuple(int(round(float(w.get(k, 0)) * scale)) for k in ("Left", "Top", "Width", "Height"))
            spans.append((s, s + len(t), NO_CONFIDENCE, 0, box))
        parts.append(line)
        pos += len(line) + 1
    return "\n".join(parts), spans


def read(img: Image.Image, timeout: float = 20.0) -> tuple[str, list, str]:
    jpeg, scale = _jpeg_under_limit(img)
    text, spans = parse_response(_post(jpeg, timeout), scale)
    return text, spans, "ocrspace:engine2"
