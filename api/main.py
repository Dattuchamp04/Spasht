"""Spasht API (FastAPI): the same engine as the Streamlit app, for the Next.js web app and any other client.

Run locally:   uvicorn api.main:app --reload --port 8000
Docker / Hugging Face Spaces: see api/Dockerfile (port 7860).

Privacy: reports live only in this process's memory, keyed by a random session id, and expire after
SPASHT_SESSION_TTL seconds (default 30 minutes). Nothing is written to disk or a database.
"""
from __future__ import annotations

import io
import os
import secrets
import sys
import time
from collections import OrderedDict
from pathlib import Path
from threading import Lock
from typing import Optional

from fastapi import FastAPI, File, Form, HTTPException, UploadFile
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import Response
from pydantic import BaseModel

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from spasht import __version__ as SPASHT_VERSION  # noqa: E402
from spasht.glossary import load as load_glossary  # noqa: E402
from spasht.ingest.ocr import OCRUnavailable  # noqa: E402
from spasht.insights import related  # noqa: E402
from spasht.pipeline import analyze_bytes, analyze_text, reassess  # noqa: E402
from spasht.qa.chat import chat, suggestions  # noqa: E402
from spasht.record import Record, Subject, OUT_OF_RANGE, CRITICAL_FLAGS, FLAG_NORMAL  # noqa: E402
from spasht.render import render, LANGUAGES, fmt_date  # noqa: E402
from spasht.share.card import make_card  # noqa: E402
from spasht.share.onepager import make_onepager  # noqa: E402

SAMPLES = ROOT / "samples"
TTL = int(os.environ.get("SPASHT_SESSION_TTL", "1800"))
MAX_SESSIONS = int(os.environ.get("SPASHT_MAX_SESSIONS", "300"))
MAX_UPLOAD = 25 * 1024 * 1024

app = FastAPI(title="Spasht API", version=str(SPASHT_VERSION),
              description="Lab reports explained in Indian languages. No model ever writes a number.")
app.add_middleware(CORSMiddleware,
                   allow_origins=[o.strip() for o in os.environ.get("SPASHT_CORS_ORIGINS", "*").split(",")],
                   allow_methods=["*"], allow_headers=["*"])

_store: "OrderedDict[str, tuple[float, Record, str]]" = OrderedDict()
_lock = Lock()


def _put(r: Record, name: str) -> str:
    sid = secrets.token_urlsafe(16)
    with _lock:
        _store[sid] = (time.time(), r, name)
        while len(_store) > MAX_SESSIONS:
            _store.popitem(last=False)
    return sid


def _get(sid: str) -> tuple[Record, str]:
    with _lock:
        now = time.time()
        for k in [k for k, (t, _, _) in _store.items() if now - t > TTL]:
            del _store[k]
        if sid not in _store:
            raise HTTPException(404, "Report not found or expired. Upload it again.")
        t, r, name = _store.pop(sid)
        _store[sid] = (now, r, name)
        return r, name


def _lang(lang: str) -> str:
    if lang not in LANGUAGES:
        raise HTTPException(400, f"lang must be one of {sorted(LANGUAGES)}")
    return lang


def _near(l) -> bool:
    if l.flag != FLAG_NORMAL or l.ref_low is None or l.ref_high is None or l.ref_high <= l.ref_low:
        return False
    m = 0.05 * (l.ref_high - l.ref_low)
    return (l.value - l.ref_low) <= m or (l.ref_high - l.value) <= m


def _state(l) -> str:
    if l.needs_user_confirm:
        return "confirm"
    if l.flag in CRITICAL_FLAGS:
        return "critical"
    if l.flag in OUT_OF_RANGE:
        return "outside"
    return "near" if _near(l) else "in_range"


def view(sid: str, r: Record, name: str, lang: str) -> dict:
    """Everything a client needs to draw the report in one language. Every sentence passed Gate 3."""
    g = load_glossary()
    rd = render(r, lang)
    rows = {row.index: row for row in rd.lab_rows}
    labs = []
    for i, l in enumerate(r.labs):
        row = rows.get(i)
        labs.append({
            "index": i, "test_id": l.glossary_id, "name": g.display_name(l.glossary_id, lang),
            "loinc": g.by_id[l.glossary_id].get("loinc"), "category": g.by_id[l.glossary_id]["category"],
            "value": None if l.needs_user_confirm else l.value, "value_text": l.value_text, "unit": l.unit,
            "ref_low": l.ref_low, "ref_high": l.ref_high, "range_display": row.range_display if row else "",
            "general_range": bool(row and row.general_range), "flag": l.flag, "state": _state(l),
            "flag_word": row.flag_word if row else "", "needs_confirm": l.needs_user_confirm,
            "confirm_reasons": l.confirm_reasons, "other_readings": l.other_readings,
            "cross_checked": l.cross_checked, "has_crop": r.crop_for(l.value_span) is not None,
            "sentences": [s.text for s in rd.lab_sentences.get(i, []) if s.ok],
        })
    counts = {k: sum(1 for x in labs if x["state"] == k) for k in ("in_range", "near", "outside", "critical", "confirm")}
    # What to do next, decided only from the flags printed on the report (never from an AI):
    # today = a critical value; visit = something outside the range; confirm = digits to check first; routine.
    urgency = ("today" if counts["critical"] else "visit" if counts["outside"] else
               "confirm" if counts["confirm"] else "routine")
    return {
        "id": sid, "file": name, "lang": lang, "languages": LANGUAGES, "spasht_version": str(SPASHT_VERSION),
        "source_kind": r.source_kind, "ocr_readers": r.ocr_readers, "low_quality": r.low_quality,
        "subject": {"age": r.subject.age_years, "sex": r.subject.sex},
        "report_date": fmt_date(r.report_date, lang) if r.report_date else None,
        "pii_masked": r.pii_masked, "counts": counts, "labs": labs, "urgency": urgency,
        "report_date_iso": r.report_date,
        "critical": [s.text for s in rd.critical],
        "tested": [s.text for s in rd.tested], "stands_out": [s.text for s in rd.stands_out],
        "pending": [s.text for s in rd.pending], "ask_doctor": [s.text for s in rd.ask_doctor],
        "insights": [{"group": x.group, "text": x.text} for x in related(r, lang)],
        "terms": [{"title": c.title, "definition": c.definition, "source_name": c.source_name,
                   "source_url": c.source_url} for c in rd.term_cards],
        "suggestions": suggestions(r, lang),
        "safety": {"sentences_checked": rd.checked, "sentences_withheld": rd.rejected,
                   "log": [{"gate": e.gate, "action": e.action, "detail": e.detail} for e in r.gate_log[-40:]]},
        "has_photo": bool(r.page_images),
    }


@app.get("/api/health")
def health():
    from spasht.ingest import ocr
    return {"ok": True, "version": str(SPASHT_VERSION), "rapidocr": ocr.rapidocr_available(),
            "tesseract": ocr.tesseract_available(), "languages": list(LANGUAGES)}


@app.get("/api/ui")
def ui(lang: str = "en"):
    """Screen labels for a language (missing keys fall back to English)."""
    from spasht.render import templates
    t = templates(_lang(lang))
    return {"ui": t["ui"], "chat": t.get("chat", {}), "flags": t["flags"], "categories": t["categories"],
            "languages": LANGUAGES}


@app.get("/api/samples")
def samples():
    return sorted(p.name for p in SAMPLES.glob("[0-9]*") if p.suffix in (".pdf", ".jpg", ".png", ".txt"))


def _analyze(data: Optional[bytes], name: str, text: Optional[str], lang: str, cloud: bool) -> dict:
    try:
        r = analyze_text(text) if text is not None else analyze_bytes(data, name, cloud_ocr=cloud)
    except OCRUnavailable as e:
        raise HTTPException(503, f"No OCR engine available on the server: {e}")
    except Exception as e:
        raise HTTPException(422, f"Could not read this file ({type(e).__name__}).")
    if not r.labs:
        raise HTTPException(422, "No lab values found. Is this a lab report?")
    sid = _put(r, name)
    return view(sid, r, name, lang)


@app.post("/api/analyze")
async def analyze(file: Optional[UploadFile] = File(None), text: Optional[str] = Form(None),
                  lang: str = Form("en"), cloud_ocr: bool = Form(False)):
    _lang(lang)
    if file is None and not (text and text.strip()):
        raise HTTPException(400, "Send a file or text.")
    if file is not None:
        data = await file.read()
        if len(data) > MAX_UPLOAD:
            raise HTTPException(413, "File too large (25 MB max).")
        return _analyze(data, file.filename or "upload", None, lang, cloud_ocr)
    return _analyze(None, "typed values", text, lang, False)


@app.post("/api/samples/{name}")
def analyze_sample(name: str, lang: str = "en"):
    p = SAMPLES / Path(name).name
    if not p.exists() or p.suffix == ".py":
        raise HTTPException(404, "No such sample")
    if p.suffix == ".txt":
        return _analyze(None, p.name, p.read_text(encoding="utf-8"), _lang(lang), False)
    return _analyze(p.read_bytes(), p.name, None, _lang(lang), False)


@app.get("/api/report/{sid}")
def get_report(sid: str, lang: str = "en"):
    r, name = _get(sid)
    return view(sid, r, name, _lang(lang))


class ConfirmBody(BaseModel):
    corrections: dict[int, str] = {}
    sex: Optional[str] = None
    lang: str = "en"


@app.post("/api/report/{sid}/confirm")
def confirm(sid: str, body: ConfirmBody):
    r, name = _get(sid)
    sex = body.sex if body.sex in ("male", "female") else r.subject.sex
    subj = Subject(sex=sex, age_years=r.subject.age_years,
                   source="user_confirmed" if sex != r.subject.sex else r.subject.source)
    reassess(r, {int(k): v for k, v in body.corrections.items()}, subj, confirm_all=True)
    return view(sid, r, name, _lang(body.lang))


class AskBody(BaseModel):
    question: str
    lang: str = "en"
    explain: bool = False


@app.post("/api/report/{sid}/ask")
def ask(sid: str, body: AskBody):
    r, _ = _get(sid)
    q = body.question.strip()[:500]
    if not q:
        raise HTTPException(400, "Empty question")
    a = chat(q, r, _lang(body.lang), explain=body.explain)
    return {"intent": a.intent, "text": a.text, "bullets": a.bullets, "explanation": a.explanation,
            "explained_by": a.explained_by, "quote": a.quote, "definition": a.definition, "gate": a.gate}


def _png(img) -> Response:
    buf = io.BytesIO()
    img.convert("RGB").save(buf, "PNG")
    return Response(buf.getvalue(), media_type="image/png", headers={"Cache-Control": "private, max-age=600"})


@app.get("/api/report/{sid}/crop/{index}.png")
def crop(sid: str, index: int):
    r, _ = _get(sid)
    if not 0 <= index < len(r.labs):
        raise HTTPException(404, "No such value")
    c = r.crop_for(r.labs[index].value_span)
    if c is None:
        raise HTTPException(404, "No crop for this value")
    return _png(c)


@app.get("/api/report/{sid}/overlay.png")
def overlay_png(sid: str):
    from PIL import Image, ImageDraw
    r, _ = _get(sid)
    if not r.page_images:
        raise HTTPException(404, "Not a photo")
    img = r.page_images[0].convert("RGB").copy()
    layer = Image.new("RGBA", img.size, (0, 0, 0, 0))
    d = ImageDraw.Draw(layer)
    boxes = [w for w in r.word_boxes if len(w) >= 5 and w[4] and w[3] == 0]
    for lab in r.labs:
        col = (245, 158, 11, 255) if lab.needs_user_confirm else (34, 197, 94, 255)
        for w in boxes:
            if w[0] < lab.value_span[1] and w[1] > lab.value_span[0]:
                x, y, bw, bh = w[4]
                d.rectangle((x - 4, y - 4, x + bw + 4, y + bh + 4), outline=col, width=4)
    return _png(Image.alpha_composite(img.convert("RGBA"), layer))


@app.get("/api/report/{sid}/card.png")
def card(sid: str, lang: str = "en"):
    r, _ = _get(sid)
    return Response(make_card(r, render(r, _lang(lang))), media_type="image/png")


@app.get("/api/report/{sid}/doctor.pdf")
def doctor_pdf(sid: str, lang: str = "en"):
    r, _ = _get(sid)
    rd = render(r, _lang(lang))
    pdf = make_onepager(r, rd, render(r, "en") if lang != "en" else rd)
    return Response(pdf, media_type="application/pdf",
                    headers={"Content-Disposition": "attachment; filename=spasht_for_doctor.pdf"})


@app.delete("/api/report/{sid}")
def forget(sid: str):
    with _lock:
        _store.pop(sid, None)
    return {"forgotten": True}
