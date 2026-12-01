"""Turn an upload (PDF, photo, scan or pasted text) into text + per-word confidence."""
from __future__ import annotations

import io
from dataclasses import dataclass, field
from pathlib import Path

from PIL import Image

IMAGE_EXT = {".png", ".jpg", ".jpeg", ".webp", ".bmp", ".tif", ".tiff"}


@dataclass
class Ingested:
    text: str
    conf_spans: list = field(default_factory=list)
    source_kind: str = "text"
    ocr_engine: str = "none"
    images: list = field(default_factory=list)


def from_text(text: str) -> Ingested:
    return Ingested(text=text.replace("\r\n", "\n").replace("\r", "\n"))


def from_bytes(data: bytes, filename: str) -> Ingested:
    ext = Path(filename).suffix.lower()
    if ext in (".txt", ".text", ".md"):
        return from_text(data.decode("utf-8", errors="replace"))
    if ext == ".pdf":
        return _pdf(data)
    if ext in IMAGE_EXT:
        from .ocr import ocr_image
        img = Image.open(io.BytesIO(data))
        img.load()
        text, spans, engine, used = ocr_image(img)
        return Ingested(text, spans, "photo", engine, [used.convert("RGB")])
    raise ValueError(f"unsupported file type: {ext}")


def _pdf(data: bytes) -> Ingested:
    import pdfplumber
    pages, images = [], []
    with pdfplumber.open(io.BytesIO(data)) as pdf:
        for p in pdf.pages:
            pages.append(p.extract_text() or "")
    text = "\n".join(pages)
    if len(text.strip()) >= 40 * max(1, len(pages)) * 0.5:
        try:
            images = _render_pdf(data, scale=1.3)
        except Exception:
            images = []
        return Ingested(text, [], "pdf", "pdfplumber", images)
    # scanned PDF: no text layer, OCR each page
    from .ocr import ocr_image
    imgs = _render_pdf(data, scale=3.0)
    parts, spans, pos, engine, used_imgs = [], [], 0, "none", []
    for page, img in enumerate(imgs):
        t, sp, engine, used = ocr_image(img)
        spans += [(w[0] + pos, w[1] + pos, w[2], page) + tuple(w[4:]) for w in sp]
        used_imgs.append(used.convert("RGB"))
        parts.append(t)
        pos += len(t) + 1
    return Ingested("\n".join(parts), spans, "scan", engine, used_imgs)


def _render_pdf(data: bytes, scale: float) -> list[Image.Image]:
    import pypdfium2 as pdfium
    doc = pdfium.PdfDocument(data)
    return [doc[i].render(scale=scale).to_pil().convert("RGB") for i in range(len(doc))]
