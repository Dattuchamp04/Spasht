"""Cloud AI readers: Google Gemini and Groq vision models read the lab table from the photo.

They are VOTERS, never authors. Their digits:
  - confirm a reading when a different engine read exactly the same digits (then it is shown);
  - can never put a number on screen on their own (confidence is set just under the display threshold);
  - can never overturn a confident local reading.
So a model that misreads or invents a value can at most send that row to the Confirm screen.

Privacy: they only ever see a copy of the photo with personal details blacked out (see redact()), they are
opt-in per upload, and they run only when an API key is configured:
  GEMINI_API_KEY  (free key: https://aistudio.google.com/apikey)
  GROQ_API_KEY    (free key: https://console.groq.com/keys)
Models: SPASHT_GEMINI_MODEL / SPASHT_GROQ_MODEL, else the first default that answers.
"""
from __future__ import annotations

import base64
import io
import json
import os
import re
import urllib.error
import urllib.request

from PIL import Image, ImageDraw

VOTE_CONFIDENCE = 0.79          # just under the 0.80 display threshold: a vote, never a sole author
GEMINI_MODELS = ("gemini-4-neon", "gemini-3.8-flash", "gemini-3.6-flash")
GROQ_MODELS = ("qwen/qwen3.8-27b", "meta-llama/llama-4-scout-17b-16e-instruct")
TIMEOUT = float(os.environ.get("SPASHT_AI_TIMEOUT", "25"))

PROMPT = """You are reading a photo of a medical laboratory report.
Copy every lab result row EXACTLY as printed. Return only JSON:
{"rows": [{"test": "...", "value": "...", "unit": "...", "range": "..."}]}
Rules:
- Copy digits character for character as printed, including commas and decimal points. Never correct,
  convert, round, compute or guess a value. If a cell is unreadable, use "".
- "range" is the normal/reference range exactly as printed (for example "11.0-16.0"), or "".
- Do not include the patient's name, phone number, IDs or the doctor's name.
- No commentary, no markdown."""


def _key(name: str) -> str:
    return os.environ.get(name, "").strip()


def gemini_available() -> bool:
    return bool(_key("GEMINI_API_KEY"))


def groq_available() -> bool:
    return bool(_key("GROQ_API_KEY"))


def _jpeg_b64(img: Image.Image, max_side: int = 2000) -> str:
    im = img.convert("RGB")
    if max(im.size) > max_side:
        s = max_side / max(im.size)
        im = im.resize((int(im.width * s), int(im.height * s)), Image.LANCZOS)
    buf = io.BytesIO()
    im.save(buf, "JPEG", quality=88)
    return base64.b64encode(buf.getvalue()).decode("ascii")


def _post_json(url: str, body: dict, headers: dict) -> dict:
    req = urllib.request.Request(url, data=json.dumps(body).encode("utf-8"), method="POST",
                                 headers={"Content-Type": "application/json", **headers})
    with urllib.request.urlopen(req, timeout=TIMEOUT) as resp:
        return json.loads(resp.read().decode("utf-8"))


def _models(env: str, defaults: tuple) -> list[str]:
    m = os.environ.get(env, "").strip()
    return [m] if m else list(defaults)


def _try_models(models: list[str], call) -> tuple[dict, str]:
    last = None
    for m in models:
        try:
            return call(m), m
        except urllib.error.HTTPError as e:      # unknown / not-enabled model: try the next one
            last = e
            if e.code in (400, 403, 404):
                continue
            raise
    raise RuntimeError(f"no model answered ({last})")


def _rows_from_text(raw: str) -> list[dict]:
    raw = raw.strip()
    raw = re.sub(r"^```(?:json)?\s*|\s*```$", "", raw)
    data = json.loads(raw)
    rows = data.get("rows", data if isinstance(data, list) else [])
    return [r for r in rows if isinstance(r, dict)]


def rows_to_read(rows: list[dict], engine: str) -> tuple[str, list, str]:
    """Model rows -> (text, spans, engine) in Spasht's read format. No boxes: a model gives no positions."""
    lines, spans, pos = [], [], 0
    for r in rows:
        test = re.sub(r"\s+", " ", str(r.get("test", ""))).strip()
        value = re.sub(r"\s+", "", str(r.get("value", "")))
        if not test or not re.fullmatch(r"[\d.,]*\d[\d.,]*", value):
            continue                              # a row without a clean printed number is not a vote
        unit = re.sub(r"\s+", " ", str(r.get("unit", ""))).strip()
        rng = re.sub(r"\s+", "", str(r.get("range", "")))
        line = "  ".join(x for x in (test, value, unit, rng) if x)
        for m in re.finditer(r"\S+", line):
            spans.append((pos + m.start(), pos + m.end(), VOTE_CONFIDENCE, 0))
        lines.append(line)
        pos += len(line) + 1
    return "\n".join(lines), spans, engine


def read_gemini(img: Image.Image) -> tuple[str, list, str]:
    key, b64 = _key("GEMINI_API_KEY"), _jpeg_b64(img)

    def call(model):
        return _post_json(
            f"https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent",
            {"contents": [{"parts": [{"text": PROMPT}, {"inline_data": {"mime_type": "image/jpeg", "data": b64}}]}],
             "generationConfig": {"temperature": 0, "responseMimeType": "application/json"}},
            {"x-goog-api-key": key})
    data, model = _try_models(_models("SPASHT_GEMINI_MODEL", GEMINI_MODELS), call)
    text = "".join(p.get("text", "") for p in data["candidates"][0]["content"]["parts"])
    return rows_to_read(_rows_from_text(text), f"gemini:{model}")


def read_groq(img: Image.Image) -> tuple[str, list, str]:
    key, b64 = _key("GROQ_API_KEY"), _jpeg_b64(img)

    def call(model):
        return _post_json(
            "https://api.groq.com/openai/v1/chat/completions",
            {"model": model, "temperature": 0, "response_format": {"type": "json_object"},
             "messages": [{"role": "user", "content": [
                 {"type": "text", "text": PROMPT},
                 {"type": "image_url", "image_url": {"url": f"data:image/jpeg;base64,{b64}"}}]}]},
            {"Authorization": f"Bearer {key}"})
    data, model = _try_models(_models("SPASHT_GROQ_MODEL", GROQ_MODELS), call)
    return rows_to_read(_rows_from_text(data["choices"][0]["message"]["content"]), f"groq:{model}")


def redact(img: Image.Image, text: str, spans: list) -> Image.Image:
    """Copy of the photo with every word box that holds a personal detail painted over.
    Personal details are found by Spasht's own PII masker on the local OCR text, before any upload."""
    from ..extract.pii import mask_pii
    masked, n, _ = mask_pii(text)
    out = img.convert("RGB").copy()
    if not n:
        return out
    hidden = {i for i, (a, b) in enumerate(zip(text, masked)) if a != b}
    d = ImageDraw.Draw(out)
    for w in spans:
        if len(w) >= 5 and w[4] and any(i in hidden for i in range(w[0], w[1])):
            l, t, bw, bh = w[4]
            d.rectangle((l - 4, t - 4, l + bw + 4, t + bh + 4), fill=(0, 0, 0))
    return out
