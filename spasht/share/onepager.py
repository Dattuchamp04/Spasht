"""One-page PDF for the doctor: patient-language summary on the left, clinical English
on the right, questions at the bottom. Rendered as an A4 image so Kannada and Hindi are
shaped correctly, then saved as PDF."""
from __future__ import annotations

import io

from PIL import Image, ImageDraw

from ..glossary import load as load_glossary
from ..record import Record
from ..render.renderer import Rendered, templates, fmt_date
from .fonts import font, draw, wrap

DPI = 150
W, H = int(8.27 * DPI), int(11.69 * DPI)
M = 70
INK, MUTED, ACCENT, AMBER = "#111827", "#4B5563", "#1D4ED8", "#B45309"


def make_onepager(record: Record, patient: Rendered, clinical: Rendered) -> bytes:
    g = load_glossary()
    tp, te = templates(patient.lang), templates("en")
    img = Image.new("RGB", (W, H), "white")
    d = ImageDraw.Draw(img)
    d.rectangle([0, 0, W, 10], fill=ACCENT)
    y = M
    d.text((M, y), "Spasht", font=font("en", 34, True), fill=ACCENT)
    date = fmt_date(record.report_date, "en")
    sub = " · ".join(x for x in [f"Report date: {date}" if date else "",
                                 f"Age {record.subject.age_years}" if record.subject.age_years else "",
                                 (record.subject.sex or "").title()] if x)
    d.text((M + 160, y + 12), sub, font=font("en", 20), fill=MUTED)
    y += 70
    col_w = (W - 3 * M) // 2
    xl, xr = M, 2 * M + col_w

    def para(x, y0, text, lang, size, col=INK, bold=False, width=col_w, gap=8):
        lh = int(size * (1.75 if lang != "en" else 1.4))
        for ln in wrap(text, size, width, bold):
            draw(d, (x, y0), ln, size, bold, col)
            y0 += lh
        return y0 + gap

    # left: patient language
    yl = para(xl, y, tp["ui"]["patient_column"], patient.lang, 24, ACCENT, True)
    src = patient.critical or (patient.tested + patient.stands_out + patient.pending)
    for s in src:
        yl = para(xl, yl, s.text, patient.lang, 18)
    # right: clinical English table
    yr = para(xr, y, te["ui"]["clinical_column"], "en", 24, ACCENT, True)
    f, fb = font("en", 16), font("en", 16, True)
    cols = [0, int(col_w * 0.37), int(col_w * 0.72)]
    for i, hdr in enumerate(["Test", "Result", "Ref. range (report)"]):
        d.text((xr + cols[i], yr), hdr, font=fb, fill=MUTED)
    yr += 30
    for row in clinical.lab_rows:
        lab = record.labs[row.index]
        flag = {"low": " L", "high": " H", "critical_low": " LL", "critical_high": " HH"}.get(lab.flag, "")
        colr = AMBER if flag else INK
        name = g.name(lab.glossary_id, "en")
        d.text((xr + cols[0], yr), name[:22], font=f, fill=INK)
        d.text((xr + cols[1], yr), f"{row.value_text} {row.unit}{flag}", font=fb if flag else f, fill=colr)
        rng = row.range_display + (" *" if row.general_range else "")
        d.text((xr + cols[2], yr), rng, font=f, fill=MUTED)
        yr += 28
        if yr > H - 420:
            break
    if any(r.general_range for r in clinical.lab_rows):
        yr = para(xr, yr + 6, "* No range printed; general adult range shown.", "en", 15, MUTED)
    pend = record.pending_confirmation
    if pend:
        yr = para(xr, yr + 6, "Values not shown (unconfirmed OCR): " + ", ".join(g.name(l.glossary_id, 'en') for l in pend),
                  "en", 15, AMBER)
    # bottom: questions
    y = max(yl, yr) + 20
    d.line([M, y, W - M, y], fill="#E5E7EB", width=2)
    y += 20
    y = para(M, y, tp["ui"]["ask_doctor"], patient.lang, 22, ACCENT, True, W - 2 * M)
    for s in patient.ask_doctor[:6]:
        y = para(M, y, "• " + s.text, patient.lang, 17, INK, False, W - 2 * M, 4)
    para(M, H - M - 50, te["ui"]["generated_by"] + " " + te["ui"]["disclaimer"], "en", 15, MUTED, False, W - 2 * M)
    buf = io.BytesIO()
    img.save(buf, "PDF", resolution=DPI)
    return buf.getvalue()
