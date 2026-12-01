"""Family card: one tall PNG in the chosen language, readable as a WhatsApp thumbnail.
Kannada and Devanagari are shaped with HarfBuzz (Pillow + raqm) so conjuncts render correctly."""
from __future__ import annotations

import io

from PIL import Image, ImageDraw

from ..record import Record
from ..render.renderer import Rendered, templates, fmt_date
from .fonts import draw, wrap

W, PAD = 1080, 64
INK, MUTED, ACCENT, AMBER, RED_SOFT, BG = "#111827", "#4B5563", "#1D4ED8", "#B45309", "#9F1239", "#FFFFFF"


def make_card(record: Record, rendered: Rendered) -> bytes:
    lang = rendered.lang
    t = templates(lang)
    blocks: list[tuple[str, str, int, bool]] = []   # (text, colour, size, bold)
    blocks.append(("Spasht · " + t["ui"]["tagline"], ACCENT, 40, True))
    d = fmt_date(record.report_date, lang)
    if d:
        blocks.append((d, MUTED, 30, False))
    if rendered.critical:
        for i, s in enumerate(rendered.critical):
            blocks.append((s.text, RED_SOFT if i == 0 else INK, 44 if i == 0 else 34, i == 0))
    else:
        for s in rendered.tested:
            blocks.append((s.text, INK, 34, False))
        if rendered.stands_out:
            blocks.append((t["ui"]["stands_out"], AMBER, 38, True))
            for s in rendered.stands_out:
                blocks.append((("• " if s.kind == "lab" else "") + s.text, INK, 34, False))
        if rendered.ask_doctor:
            blocks.append((t["ui"]["ask_doctor"], ACCENT, 38, True))
            for s in rendered.ask_doctor:
                blocks.append(("• " + s.text, INK, 32, False))
    for s in rendered.pending:
        blocks.append((s.text, AMBER, 32, False))
    blocks.append((t["ui"]["disclaimer"], MUTED, 30, True))

    laid, h = [], PAD
    for text, col, size, bold in blocks:
        lines = wrap(text, size, W - 2 * PAD, bold)
        lh = int(size * 1.75)               # Indic scripts need generous line height
        laid.append((lines, (size, bold), col, lh))
        h += lh * len(lines) + int(size * 0.55)
    h += PAD
    img = Image.new("RGB", (W, h), BG)
    dr = ImageDraw.Draw(img)
    dr.rectangle([0, 0, W, 12], fill=ACCENT)
    y = PAD
    for lines, (size, bold), col, lh in laid:
        for ln in lines:
            draw(dr, (PAD, y), ln, size, bold, col)
            y += lh
        y += int(size * 0.55)
    buf = io.BytesIO()
    img.save(buf, "PNG", optimize=True)
    return buf.getvalue()
