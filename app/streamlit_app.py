"""Spasht - Streamlit app. Run:  streamlit run app/streamlit_app.py

One screen, three panels:  1 Your report  ->  2 Spasht engine  ->  results (Report, Insights, Next steps, Ask, Scan).
Unsure digits are confirmed inside the Report tab. Nothing is written to disk: everything lives in this browser
session (History lists this session's reports only).
"""
from __future__ import annotations

import hashlib
import html
import io
import json
import sys
import time
from datetime import datetime
from pathlib import Path

import streamlit as st
import streamlit.components.v1 as components
from PIL import Image, ImageDraw

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from spasht.glossary import load as load_glossary  # noqa: E402
from spasht.pipeline import analyze_bytes, analyze_text, reassess  # noqa: E402
from spasht.qa.answer import answer  # noqa: E402
from spasht.record import Subject, OUT_OF_RANGE, CRITICAL_FLAGS, FLAG_NORMAL  # noqa: E402
from spasht.render import render, templates, fmt_date, LANGUAGES  # noqa: E402
from spasht.share.card import make_card  # noqa: E402
from spasht.share.onepager import make_onepager  # noqa: E402
from spasht.trends import compare  # noqa: E402
from spasht.ingest.ocr import OCRUnavailable  # noqa: E402
from spasht.ingest import ocrspace, vision_llm  # noqa: E402

SAMPLES = ROOT / "samples"
LANG_NAMES = LANGUAGES                                   # en, hi, kn complete; ta, te, ml, bn, gu drafted
DRAFT_LANGS = {"ta", "te", "ml", "bn", "gu"}
SPEECH = {"en": "en-IN", "kn": "kn-IN", "hi": "hi-IN", "ta": "ta-IN", "te": "te-IN", "ml": "ml-IN",
          "bn": "bn-IN", "gu": "gu-IN"}
SAMPLE_CHIPS = {"Phone photo": "04_thyroid_phone_photo.jpg", "CBC with flags": "01_anaemia_cbc_july.pdf",
                "Bilingual slip": "07_bilingual_phc_slip.jpg", "Blurry digits": "08_ocr_misreads_photo.jpg",
                "Critical value": "05_critical_potassium.pdf", "Diabetes panel": "03_diabetes_lipid_kidney.pdf"}
DEMO_SAMPLE = "04_thyroid_phone_photo.jpg"

st.set_page_config(page_title="Spasht · Medical reports, made clear", page_icon="🩺", layout="wide",
                   initial_sidebar_state="collapsed")

CSS = """
<style>
@import url('https://fonts.googleapis.com/css2?family=Inter:wght@400;500;600;700&family=Space+Grotesk:wght@500;700&family=Noto+Sans+Kannada:wght@400;600;700&family=Noto+Sans+Devanagari:wght@400;600;700&display=swap');
html, body, [class*="css"], .stMarkdown, p, li, label, button, input, textarea {
  font-family: "Inter", "Noto Sans Kannada", "Noto Sans Devanagari", "Nirmala UI", system-ui, sans-serif !important; }
.block-container { padding-top: 3.6rem; padding-bottom: 2rem; max-width: 1560px; }
header[data-testid="stHeader"] { background: transparent; }
.sp-brand { font-family: "Space Grotesk", sans-serif !important; font-size: 34px !important; font-weight: 700; margin: 0; line-height: 1.1; }
.sp-brand .dot { color: #22C55E; }
.sp-tag { color: #9FB5AA; font-size: 15px; margin-top: 2px; }
.sp-tag b { color: #E6EEE9; font-weight: 600; margin-right: 6px; }
.sp-disc { background: rgba(34,197,94,.08); border: 1px solid rgba(34,197,94,.30); border-radius: 12px;
  padding: 7px 12px; font-size: 13.5px; color: #CFE3D8; margin: 6px 0 14px; }
.sp-panel-h { display: flex; align-items: center; gap: 10px; font-size: 18px; font-weight: 700; margin: 2px 0 12px; }
.sp-num { width: 26px; height: 26px; border-radius: 8px; background: #E6EEE9; color: #0A1310; display: inline-flex;
  align-items: center; justify-content: center; font-size: 14px; font-weight: 700; }
.sp-empty-img { border: 1px dashed rgba(159,181,170,.35); border-radius: 14px; height: 300px; display: flex;
  align-items: center; justify-content: center; color: #6F8A7D; font-size: 14px; text-align: center; padding: 20px; }
/* engine stepper */
.eng { position: relative; padding-left: 4px; }
.eng .st { display: flex; gap: 14px; align-items: flex-start; position: relative; padding-bottom: 26px; }
.eng .st:not(:last-child)::before { content: ""; position: absolute; left: 19px; top: 40px; bottom: 2px; width: 2px;
  background: rgba(34,197,94,.35); }
.eng .st.idle:not(:last-child)::before { background: rgba(159,181,170,.2); }
.eng .ic { width: 40px; height: 40px; min-width: 40px; border-radius: 50%; display: flex; align-items: center;
  justify-content: center; font-size: 18px; background: #16A34A; color: #F2FFF7; }
.eng .idle .ic { background: transparent; border: 2px dashed rgba(159,181,170,.35); color: #6F8A7D; }
.eng .tt { font-size: 16px; font-weight: 700; margin-top: 2px; }
.eng .sb { font-size: 12.5px; color: #7FD8A4; font-family: ui-monospace, "Cascadia Mono", monospace; margin-top: 2px; }
.eng .idle .sb { color: #6F8A7D; }
/* results */
.res-head { display: flex; justify-content: space-between; gap: 16px; align-items: flex-start; }
.res-title { display: flex; gap: 14px; align-items: center; }
.res-ic { width: 48px; height: 48px; border-radius: 14px; background: #16A34A; display: flex; align-items: center;
  justify-content: center; font-size: 24px; }
.res-title h3 { margin: 0 !important; padding: 0 !important; font-size: 24px !important; font-family: "Space Grotesk", sans-serif !important; }
.res-sub { color: #9FB5AA; font-size: 14.5px; }
.res-meta { text-align: right; color: #9FB5AA; font-size: 13.5px; line-height: 1.6; }
.hero { border-radius: 18px; padding: 22px 26px; margin: 6px 0 16px; }
.hero.amber { background: #4A3410; } .hero.green { background: #123B27; } .hero.red { background: #4A1420; }
.hero h2 { font-family: "Space Grotesk", sans-serif !important; font-size: 34px !important; line-height: 1.12 !important;
  margin: 0 0 12px !important; padding: 0 !important; color: #FFF8EC; }
.hero p { color: #F3E9D6; font-size: 15.5px; line-height: 1.6; margin: 10px 0 0; }
.hero.green p { color: #D5F2E2; } .hero.red p { color: #FBDDE3; }
.chips { display: flex; flex-wrap: wrap; gap: 8px; }
.chip { display: inline-flex; align-items: center; gap: 6px; padding: 5px 12px; border-radius: 999px; font-size: 13.5px;
  font-weight: 600; background: rgba(0,0,0,.28); color: #F5F1E8; }
.chip i { width: 9px; height: 9px; border-radius: 50%; display: inline-block; }
.card2 { border: 1px solid #1E2D26; background: #0E1915; border-radius: 16px; padding: 16px 18px; height: 100%; }
.card2 h4 { margin: 0 0 10px !important; padding: 0 !important; font-size: 17px !important; }
.kv { display: grid; grid-template-columns: 120px 1fr; row-gap: 7px; font-size: 14.5px; }
.kv .k { color: #9FB5AA; } .kv .v { color: #E6EEE9; }
.find { display: flex; gap: 10px; font-size: 14.5px; line-height: 1.5; margin: 6px 0; }
.find .b { width: 20px; min-width: 20px; height: 20px; border-radius: 50%; display: inline-flex; align-items: center;
  justify-content: center; font-size: 12px; font-weight: 800; color: #0A1310; margin-top: 1px; }
/* lab table with range bars */
table.labs2 { width: 100%; border-collapse: collapse; font-size: 14.5px; }
table.labs2 th { text-align: left; color: #9FB5AA; font-weight: 600; font-size: 12.5px; text-transform: uppercase;
  letter-spacing: .06em; padding: 8px 8px; border-bottom: 1px solid #1E2D26; }
table.labs2 td { padding: 10px 8px; border-bottom: 1px solid #16231E; vertical-align: middle; }
table.labs2 td.v { font-weight: 700; white-space: nowrap; }
.rb { position: relative; height: 8px; border-radius: 99px; background: #1C2A24; min-width: 140px; }
.rb .band { position: absolute; top: 0; bottom: 0; background: rgba(34,197,94,.45); border-radius: 99px; }
.rb .dot { position: absolute; top: -4px; width: 16px; height: 16px; margin-left: -8px; border-radius: 50%;
  border: 2px solid #0A1310; }
.st-ok { color: #4ADE80; } .st-near { color: #FBBF24; } .st-out { color: #FB923C; font-weight: 700; }
.st-crit { color: #F87171; font-weight: 800; } .st-wait { color: #FBBF24; }
.muted { color: #8AA397; font-size: 13px; }
.quote { border-left: 3px solid #22C55E; padding: 6px 12px; background: rgba(34,197,94,.08); font-family: monospace; }
.crit { border: 2px solid #F43F5E; background: rgba(244,63,94,.12); border-radius: 16px; padding: 18px 20px; margin-bottom: 14px; }
.crit h3 { color: #FB7185; margin-top: 0; }
.flag-out { color: #FBBF24; font-weight: 600; }
/* report text view (Scan tab) */
.report { background: #0E1915; border: 1px solid #1E2D26; border-radius: 12px; padding: 14px 16px;
  font-family: "Cascadia Mono", "Courier New", monospace; font-size: 13.5px; line-height: 1.75; white-space: pre-wrap;
  max-height: 520px; overflow: auto; }
.report mark { color: inherit; padding: 1px 2px; border-radius: 4px; }
.report mark sup { font-size: 9px; margin-left: 2px; opacity: .75; }
.t-lab_test { background: rgba(34,197,94,.22); } .t-term { background: rgba(168,85,247,.25); }
.t-disease { background: rgba(236,72,153,.25); } .t-drug { background: rgba(59,130,246,.25); }
.t-symptom { background: rgba(249,115,22,.25); }
.hl { background: rgba(250,204,21,.55) !important; outline: 2px solid #CA8A04; }
.val { font-weight: 700; } .inj { text-decoration: line-through; opacity: .5; }
.gate-pass { color: #4ADE80; } .gate-rejected, .gate-refused { color: #F87171; font-weight: 700; }
.gate-flagged, .gate-dropped, .gate-fallback { color: #FBBF24; font-weight: 700; }
div[data-testid="stTabs"] button p { font-size: 15.5px; font-weight: 600; }
</style>
"""
st.markdown(CSS, unsafe_allow_html=True)


# ------------------------------------------------------------------ state
def S():
    ss = st.session_state
    ss.setdefault("lang", "en")
    ss.setdefault("record", None)
    ss.setdefault("src_name", "")
    ss.setdefault("src_kind", "")
    ss.setdefault("preview", None)
    ss.setdefault("older", None)
    ss.setdefault("qa", [])
    ss.setdefault("highlight", [])
    ss.setdefault("history", [])
    ss.setdefault("last_sig", None)
    ss.setdefault("queued", None)
    ss.setdefault("read_at", None)
    return ss


ss = S()
T = templates(ss.lang)
U = T["ui"]
g = load_glossary()


def _load_cloud_keys():
    """Cloud reader keys from env or Streamlit secrets. Never shown in the UI."""
    import os
    for name in ("GEMINI_API_KEY", "GROQ_API_KEY", "SPASHT_OCRSPACE_KEY"):
        if not os.environ.get(name):
            try:
                v = st.secrets.get(name, "")
                if v:
                    os.environ[name] = str(v)
            except Exception:
                pass


_load_cloud_keys()


def cloud_readers() -> list[str]:
    return [n for n, ok in (("Gemini", vision_llm.gemini_available()), ("Groq", vision_llm.groq_available()),
                            ("OCR.space", ocrspace.available())) if ok]


# ------------------------------------------------------------------ helpers
def _embed(markup: str, height: int):
    if hasattr(st, "iframe"):
        st.iframe(markup, height=height)
    else:
        components.html(markup, height=height)


def speak_button(text):
    js_text = json.dumps(text).replace("<", "\\u003c")
    lang = SPEECH[ss.lang]
    _embed(f"""
    <button id="b" style="font:600 14px Inter,system-ui,sans-serif;padding:8px 16px;border-radius:10px;
      border:1px solid #22C55E;background:transparent;color:#4ADE80;cursor:pointer">🔊 {html.escape(U['listen'])}</button>
    <span id="m" style="font-family:sans-serif;font-size:12px;color:#8AA397;margin-left:8px"></span>
    <script>
    const t = {js_text}, lang = "{lang}";
    document.getElementById('b').onclick = () => {{
      const s = window.speechSynthesis; if (!s) {{ document.getElementById('m').innerText='No speech on this browser'; return; }}
      s.cancel(); const u = new SpeechSynthesisUtterance(t); u.lang = lang; u.rate = 0.92;
      const v = s.getVoices().find(v => v.lang && v.lang.toLowerCase().startsWith(lang.slice(0,2)));
      if (v) u.voice = v; else document.getElementById('m').innerText = 'No ' + lang + ' voice installed; using default';
      s.speak(u);
    }};
    </script>""", 48)


def name_of(lab) -> str:
    return g.display_name(lab.glossary_id, ss.lang)


def is_near(lab) -> bool:
    """In range, but within 5% of the range width from either printed limit."""
    if lab.flag != FLAG_NORMAL or lab.ref_low is None or lab.ref_high is None or lab.ref_high <= lab.ref_low:
        return False
    m = 0.05 * (lab.ref_high - lab.ref_low)
    return (lab.value - lab.ref_low) <= m or (lab.ref_high - lab.value) <= m


def buckets(r):
    shown = [l for l in r.labs if not l.needs_user_confirm]
    return dict(all=r.labs, pending=[l for l in r.labs if l.needs_user_confirm],
                inrange=[l for l in shown if l.flag == FLAG_NORMAL],
                near=[l for l in shown if is_near(l)],
                out=[l for l in shown if l.flag in OUT_OF_RANGE])


def overlay(r) -> Image.Image | None:
    """The photo with what OCR read boxed: green = read and shown, amber = waiting for you."""
    if not r.page_images:
        return None
    img = r.page_images[0].convert("RGB").copy()
    layer = Image.new("RGBA", img.size, (0, 0, 0, 0))
    d = ImageDraw.Draw(layer)
    w0 = max(2, img.width // 500)
    boxes = [w for w in r.word_boxes if len(w) >= 5 and w[4] and w[3] == 0]
    for w in boxes:
        l, t, bw, bh = w[4]
        d.rectangle((l - 2, t - 2, l + bw + 2, t + bh + 2), outline=(34, 197, 94, 150), width=max(1, w0 - 1))
    for lab in r.labs:
        col = (245, 158, 11, 255) if lab.needs_user_confirm else (34, 197, 94, 255)
        fill = (245, 158, 11, 60) if lab.needs_user_confirm else (34, 197, 94, 45)
        for w in boxes:
            if w[0] < lab.value_span[1] and w[1] > lab.value_span[0]:
                l, t, bw, bh = w[4]
                d.rectangle((l - 4, t - 4, l + bw + 4, t + bh + 4), outline=col, fill=fill, width=w0 + 1)
    return Image.alpha_composite(img.convert("RGBA"), layer).convert("RGB")


def pdf_preview(data: bytes) -> Image.Image | None:
    try:
        import pypdfium2 as pdfium
        pdf = pdfium.PdfDocument(data)
        return pdf[0].render(scale=1.4).to_pil().convert("RGB")
    except Exception:
        return None


def range_bar(lab, state: str) -> str:
    if lab.ref_low is None or lab.ref_high is None or lab.ref_high <= lab.ref_low or lab.needs_user_confirm:
        return ""
    lo, hi = lab.ref_low, lab.ref_high
    span = hi - lo
    dmin, dmax = lo - 0.6 * span, hi + 0.6 * span
    pos = min(100, max(0, (lab.value - dmin) / (dmax - dmin) * 100))
    left = (lo - dmin) / (dmax - dmin) * 100
    width = span / (dmax - dmin) * 100
    colour = {"ok": "#4ADE80", "near": "#FBBF24", "out": "#FB923C", "crit": "#F87171"}.get(state, "#9FB5AA")
    return (f'<div class="rb"><div class="band" style="left:{left:.1f}%;width:{width:.1f}%"></div>'
            f'<div class="dot" style="left:{pos:.1f}%;background:{colour}"></div></div>')


# ------------------------------------------------------------------ analysis
def run_analysis(kind, payload, name, status_box):
    t0 = time.perf_counter()
    with status_box:
        with st.spinner(U["step_reading"] + "…"):
            try:
                r = analyze_text(payload) if kind == "text" else \
                    analyze_bytes(payload, name, cloud_ocr=bool(ss.get("cloud_ocr")))
            except OCRUnavailable:
                st.error(U["ocr_missing"])
                return None
            except Exception as ex:   # unreadable file -> friendly error, with the real reason for debugging
                st.error(U["unreadable"])
                st.caption(f"{type(ex).__name__}: {str(ex)[:200]}")
                return None
    r.timings_ms["total"] = round((time.perf_counter() - t0) * 1000)
    if not r.labs:
        with status_box:
            st.error(U["no_results"])
        return None
    return r


def accept(r, name, kind, preview):
    ss.record, ss.src_name, ss.src_kind, ss.preview = r, name, kind, preview
    ss.qa, ss.highlight, ss.older = [], [], None
    ss.read_at = datetime.now()
    ss.history.insert(0, {"name": name or U["type_values"], "at": ss.read_at, "record": r, "kind": kind,
                          "preview": preview})
    ss.history = ss.history[:8]


# ------------------------------------------------------------------ header
def header():
    c1, c2, c3, c4 = st.columns([5, 1.8, 1.1, 0.9], vertical_alignment="center")
    with c1:
        st.markdown(f'<p class="sp-brand">Spasht<span class="dot">.</span></p>'
                    f'<p class="sp-tag"><b>स्पष्ट · ಸ್ಪಷ್ಟ</b>{html.escape(U["tagline"])}</p>', unsafe_allow_html=True)
    with c2:
        codes = list(LANG_NAMES)
        pick = st.selectbox("🌐 Language", codes, index=codes.index(ss.lang),
                            format_func=lambda c: f"🌐 {LANG_NAMES[c]}" + (" · beta" if c in DRAFT_LANGS else ""),
                            label_visibility="collapsed", key="lang_pick")
        if pick and pick != ss.lang:
            ss.lang = pick
            st.rerun()
    with c3:
        with st.popover(f"🕘 {U['history']} ({len(ss.history)})", width="stretch"):
            if not ss.history:
                st.caption(U["history_empty"])
            for i, h in enumerate(ss.history):
                if st.button(f"{h['name']} · {h['at']:%H:%M}", key=f"hist_{i}", width="stretch"):
                    ss.record, ss.src_name, ss.src_kind, ss.preview = h["record"], h["name"], h["kind"], h["preview"]
                    ss.qa, ss.highlight, ss.read_at = [], [], h["at"]
                    st.rerun()
            st.caption(U["history_empty"] if ss.history else "")
    with c4:
        if st.button(f"● {U['demo']}", width="stretch"):
            ss.queued = ("bytes", (SAMPLES / DEMO_SAMPLE).read_bytes(), DEMO_SAMPLE)
            st.rerun()
    st.markdown(f'<div class="sp-disc">⚕️ {html.escape(U["disclaimer"])} · Nothing you upload is stored.</div>',
                unsafe_allow_html=True)


# ------------------------------------------------------------------ panel 1: your report
def panel_input():
    st.markdown(f'<div class="sp-panel-h"><span class="sp-num">1</span>{html.escape(U["your_report"])}</div>',
                unsafe_allow_html=True)
    r = ss.record
    img = overlay(r) if r is not None else None
    if img is None and ss.preview is not None:
        img = ss.preview
    if img is not None:
        st.image(img, width="stretch")
        if r is not None and r.page_images:
            st.caption(U["box_legend"])
    elif r is not None:
        a = r.text[:700]
        st.code(a + ("…" if len(r.text) > 700 else ""), language=None)
    else:
        st.markdown(f'<div class="sp-empty-img">📄<br>{html.escape(U["empty_title"])}</div>', unsafe_allow_html=True)

    payload = None
    up = st.file_uploader(U["choose_file"], type=["pdf", "png", "jpg", "jpeg", "webp", "txt"],
                          label_visibility="collapsed")
    if st.toggle("📷 " + U["take_photo"], key="cam_on"):
        cam = st.camera_input(U["take_photo"], label_visibility="collapsed")
        if cam is not None:
            payload = ("bytes", cam.getvalue(), "camera.jpg")
    if payload is None and up is not None:
        payload = ("bytes", up.getvalue(), up.name)
    with st.expander(f"⌨️ {U['type_values']} · {U['type_values_sub']}"):
        txt = st.text_area(U["paste"], height=130, label_visibility="collapsed",
                           placeholder="Hemoglobin 9.8 g/dL 12-15\nTSH 6.2 µIU/mL 0.4-4.0")
        if st.button(U["analyze"], key="go_text", disabled=not txt.strip()):
            payload = ("text", txt, "")
    with st.expander(f"⚙️ {U['more_options']}"):
        if cloud_readers():
            st.checkbox("☁ " + U["cloud_ocr_label"].format(names=", ".join(cloud_readers())), key="cloud_ocr")
        else:
            st.caption("Cloud AI readers (Gemini, Groq) appear here once an API key is set. See README.")
    st.markdown(f'<p class="muted" style="margin:6px 0 4px">{html.escape(U["try_sample"])}</p>', unsafe_allow_html=True)
    chip = st.pills(U["try_sample"], list(SAMPLE_CHIPS), label_visibility="collapsed", key="sample_pick")
    if payload is None and chip:
        f = SAMPLE_CHIPS[chip]
        payload = ("bytes", (SAMPLES / f).read_bytes(), f)
    ack = st.checkbox(U["ack"], key="ack")
    if ss.queued is not None:                       # Demo button
        payload, ss.queued = ss.queued, None
        return payload, True
    is_sample = bool(payload) and payload[2] in SAMPLE_CHIPS.values()
    return payload, (ack or is_sample)


# ------------------------------------------------------------------ panel 2: engine
def panel_engine(r, rd):
    st.markdown(f'<div class="sp-panel-h"><span class="sp-num">2</span>{html.escape(U["engine"])}</div>',
                unsafe_allow_html=True)
    if r is None:
        steps = [("⌖", U["step_read"], U["waiting"])] + [(i, t, "") for i, t in (
            ("☰", U["step_understand"]), ("✓", U["step_verify"]), ("⛁", U["step_retrieve"]), ("✳", U["step_explain"]))]
        idle = True
    else:
        engines = " + ".join(r.ocr_readers) if r.ocr_readers else (
            r.ocr_engine.split(":")[0] if r.ocr_engine else ("PDF text" if r.source_kind == "pdf" else "text"))
        steps = [
            ("⌖", U["step_read"], U["sub_read"].format(n=len(r.labs), engines=engines)),
            ("☰", U["step_understand"], U["sub_understand"].format(n=len(r.entities))),
            ("✓", U["step_verify"], U["sub_verify"].format(n=rd.checked, k=rd.rejected)),
            ("⛁", U["step_retrieve"], U["sub_retrieve"].format(n=len(rd.term_cards))),
            ("✳", U["step_explain"], U["sub_explain"].format(lang=LANG_NAMES[ss.lang])),
        ]
        idle = False
    items = []
    for k, (ic, title, sub) in enumerate(steps):
        cls = "idle" if (idle and k > 0) else ""
        items.append(f'<div class="st {cls}"><div class="ic">{ic}</div><div><div class="tt">{html.escape(title)}</div>'
                     f'<div class="sb">{html.escape(sub)}</div></div></div>')
    st.markdown('<div class="eng">' + "".join(items) + "</div>", unsafe_allow_html=True)
    if r is not None and r.timings_ms.get("total"):
        st.caption(f"⏱ {r.timings_ms['total'] / 1000:.1f} s · CPU")


# ------------------------------------------------------------------ results
def results_header(r):
    cats = []
    for l in r.labs:
        c = T["categories"].get(g.by_id[l.glossary_id]["category"])
        if c and c not in cats:
            cats.append(c)
    sub = " · ".join(cats[:3] + ([ss.src_name] if ss.src_name else []))
    when = f"{U['generated']}: {ss.read_at:%d %b %Y, %I:%M %p}" if ss.read_at else ""
    st.markdown(f'<div class="res-head"><div class="res-title"><div class="res-ic">🧾</div><div>'
                f'<h3>{html.escape(U["lab_report"])}</h3><div class="res-sub">{html.escape(sub)}</div></div></div>'
                f'<div class="res-meta">{html.escape(when)}<br>{html.escape(LANG_NAMES[ss.lang])}</div></div>',
                unsafe_allow_html=True)


def hero(r, rd, b):
    if rd.critical:
        body = "".join(f"<p>{html.escape(s.text)}</p>" for s in rd.critical[1:])
        st.markdown(f'<div class="hero red"><h2>⚠ {html.escape(rd.critical[0].text)}</h2>{body}</div>',
                    unsafe_allow_html=True)
        return
    n, ok = len(b["all"]), len(b["inrange"])
    parts = [U["hero_in"].format(ok=ok, n=n)]
    if b["out"]:
        parts.append(U["hero_out"].format(k=len(b["out"])))
    if b["pending"]:
        parts.append(U["hero_confirm"].format(k=len(b["pending"])))
    tone = "amber" if (b["pending"] or b["out"]) else "green"
    chips = [("#4ADE80", f'{len(b["inrange"]) - len(b["near"])} {U["chip_in"]}')]
    if b["near"]:
        chips.append(("#FBBF24", f'{len(b["near"])} {U["chip_near"]}'))
    if b["out"]:
        chips.append(("#FB923C", f'{len(b["out"])} {U["chip_out"]}'))
    if b["pending"]:
        chips.append(("#FDE68A", f'{len(b["pending"])} {U["chip_confirm"]}'))
    chips_html = "".join(f'<span class="chip"><i style="background:{c}"></i>{html.escape(t)}</span>' for c, t in chips)
    lines = []
    if b["out"]:
        lines.append(U["line_out"].format(names=", ".join(name_of(l) for l in b["out"])))
    if b["near"]:
        lines.append(U["line_near"].format(names=", ".join(name_of(l) for l in b["near"])))
    if b["pending"]:
        lines.append(U["line_confirm"].format(names=", ".join(name_of(l) for l in b["pending"])))
    if not lines:
        lines.append(U["line_all_in"])
    st.markdown(f'<div class="hero {tone}"><h2>{html.escape(" · ".join(parts))}</h2><div class="chips">{chips_html}'
                f'</div><p>{html.escape(" ".join(lines))}</p></div>', unsafe_allow_html=True)


def confirm_block(r):
    st.markdown(f"#### {U['confirm_title']}")
    if r.low_quality:
        st.warning("📷 " + U["retake_photo"])
    st.caption(U["confirm_intro"])
    corrections = {}
    for i, lab in enumerate(r.labs):
        if not lab.needs_user_confirm:
            continue
        with st.container(border=True):
            c1, c2 = st.columns([2, 3])
            with c1:
                st.markdown(f"**{html.escape(name_of(lab))}**")
                for reason in lab.confirm_reasons:
                    if reason == "low_image_quality" and r.low_quality:
                        continue
                    msg = U["reason_" + reason]
                    if reason == "readers_disagree":
                        msg = msg.format(other=" / ".join(lab.other_readings))
                    st.markdown(f"<span class='flag-out'>⚠ {html.escape(msg)}</span>", unsafe_allow_html=True)
                corrections[i] = st.text_input(f"{lab.unit or ' '}", value=lab.value_text, key=f"fix_{id(r)}_{i}")
            with c2:
                crop = r.crop_for(lab.value_span)
                if crop is not None:
                    st.image(crop, caption=U["found_on_report"], width="stretch")
                else:
                    a, b_ = lab.line_span
                    st.code(r.text[a:b_], language=None)
    sex = r.subject.sex
    if sex is None and any(l.range_options for l in r.labs):
        sex = st.radio(U["sex_q"], ["female", "male"], format_func=lambda x: U[x], horizontal=True, index=None)
    if st.button(U["confirm"], type="primary", width="stretch", key=f"confirm_{id(r)}"):
        subj = Subject(sex=sex, age_years=r.subject.age_years,
                       source="user_confirmed" if sex != r.subject.sex else r.subject.source)
        reassess(r, corrections, subj)
        st.rerun()


def summary_cards(r, rd, b):
    c1, c2 = st.columns(2)
    with c1:
        sex = U.get(r.subject.sex, "") if r.subject.sex else U["not_on_report"]
        age = str(r.subject.age_years) if r.subject.age_years is not None else U["not_on_report"]
        date = fmt_date(r.report_date, ss.lang) if r.report_date else U["not_on_report"]
        who = U["hidden_private"] if r.pii_masked else U["not_on_report"]
        readers = " + ".join(r.ocr_readers) if r.ocr_readers else ("PDF" if r.source_kind == "pdf" else "—")
        rows = [(U["f_patient"], who), (U["f_age"], age), (U["f_sex"], sex), (U["f_date"], date), (U["f_read_by"], readers)]
        kv = "".join(f'<div class="k">{html.escape(k)}</div><div class="v">{html.escape(v)}</div>' for k, v in rows)
        st.markdown(f'<div class="card2"><h4>👤 {html.escape(U["patient_summary"])}</h4><div class="kv">{kv}</div></div>',
                    unsafe_allow_html=True)
    with c2:
        from spasht.insights import related
        items = [("#A78BFA", "∞", ins.text) for ins in related(r, ss.lang)[:2]]
        for l in b["out"][:4 - min(2, len(items))]:
            sents = rd.lab_sentences.get(r.labs.index(l), [])
            if sents:
                items.append(("#FB923C", "!", sents[0].text))
        if b["near"]:
            items.append(("#FBBF24", "!", U["line_near"].format(names=", ".join(name_of(l) for l in b["near"]))))
        if b["pending"]:
            items.append(("#FDE68A", "?", U["line_confirm"].format(names=", ".join(name_of(l) for l in b["pending"]))))
        if not items:
            items.append(("#4ADE80", "✓", U["line_all_in"]))
        body = "".join(f'<div class="find"><span class="b" style="background:{c}">{s}</span><span>{html.escape(t)}</span>'
                       f'</div>' for c, s, t in items)
        st.markdown(f'<div class="card2"><h4>📊 {html.escape(U["key_findings"])}</h4>{body}</div>', unsafe_allow_html=True)


def lab_table(r, rd):
    rows = []
    for row in rd.lab_rows:
        lab = r.labs[row.index]
        if lab.needs_user_confirm:
            state, word = "wait", U["chip_confirm"]
        elif row.flag in CRITICAL_FLAGS:
            state, word = "crit", row.flag_word
        elif row.flag in OUT_OF_RANGE:
            state, word = "out", row.flag_word
        elif is_near(lab):
            state, word = "near", U["chip_near"]
        else:
            state, word = "ok", row.flag_word
        star = f' <span class="muted">* {html.escape(U["general_range_note"])}</span>' if row.general_range else ""
        loinc = g.by_id[lab.glossary_id].get("loinc")
        code = f"<br><span class='muted' title='LOINC code'>LOINC {loinc}</span>" if loinc else ""
        rows.append(f"<tr><td>{html.escape(row.name)}{code}</td><td class='v'>{html.escape(row.value_text)} "
                    f"<span class='muted'>{html.escape(row.unit)}</span></td>"
                    f"<td style='width:30%'>{range_bar(lab, state)}</td>"
                    f"<td class='muted'>{html.escape(row.range_display)}{star}</td>"
                    f"<td class='st-{state}'>{row.arrow if state in ('out', 'crit') else ''} {html.escape(word)}</td></tr>")
    st.markdown(f"<table class='labs2'><tr><th>{U['col_test']}</th><th>{U['col_value']}</th><th></th>"
                f"<th>{U['col_range']}</th><th>{U['col_flag']}</th></tr>{''.join(rows)}</table>", unsafe_allow_html=True)


def report_html(r, highlights):
    """Report text with every entity highlighted (colour AND a text label) and active spans marked."""
    n = len(r.text)
    cls = [set() for _ in range(n)]
    labels = {}
    lbl = {"lab_test": {"en": "TEST", "kn": "ಪರೀಕ್ಷೆ", "hi": "जाँच"}, "term": {"en": "TERM", "kn": "ಪದ", "hi": "शब्द"},
           "disease": {"en": "CONDITION", "kn": "ಸ್ಥಿತಿ", "hi": "स्थिति"}, "drug": {"en": "MEDICINE", "kn": "ಔಷಧ", "hi": "दवा"},
           "symptom": {"en": "SYMPTOM", "kn": "ಲಕ್ಷಣ", "hi": "लक्षण"}}
    for e in r.entities:
        for i in range(e.span[0], min(e.span[1], n)):
            cls[i].add(f"t-{e.type}")
        names = lbl.get(e.type, lbl["term"])
        labels[e.span[1] - 1] = names.get(ss.lang, names["en"])
    for l in r.labs:
        for i in range(l.value_span[0], min(l.value_span[1], n)):
            cls[i].add("val")
    for a, b in r.injection_lines:
        for i in range(a, min(b, n)):
            cls[i].add("inj")
    for a, b in highlights:
        for i in range(a, min(b, n)):
            cls[i].add("hl")
    out, i = [], 0
    while i < n:
        j = i
        while j < n and cls[j] == cls[i] and (j == i or (j - 1) not in labels):
            j += 1
        seg = html.escape(r.text[i:j])
        c = " ".join(sorted(cls[i]))
        sup = f"<sup>{html.escape(labels[j - 1])}</sup>" if (j - 1) in labels else ""
        out.append(f'<mark class="{c}">{seg}{sup}</mark>' if (c and any(x.startswith("t-") or x == "hl" for x in cls[i]))
                   else (f'<span class="{c}">{seg}</span>' if c else seg))
        i = j
    return '<div class="report">' + "".join(out) + "</div>"


def tab_report(r, rd, b):
    hero(r, rd, b)
    if b["pending"]:
        confirm_block(r)
    summary_cards(r, rd, b)
    st.markdown(f"#### {U['all_values']}")
    lab_table(r, rd)


def tab_insights(r, rd):
    if not rd.critical:
        st.markdown(f"#### {U['tested']}")
        for s in rd.tested:
            st.markdown(html.escape(s.text))
        st.markdown(f"#### {U['stands_out']}")
        for s in rd.stands_out:
            if s.kind == "lab":
                lab = r.labs[s.lab_index]
                arrow = {"low": "↓", "high": "↑"}.get(lab.flag, "•")
                st.markdown(f"<span class='flag-out'>{arrow}</span> {html.escape(s.text)}", unsafe_allow_html=True)
            else:
                st.markdown(html.escape(s.text))
    for s in rd.pending:
        st.warning(s.text)
    from spasht.insights import related
    rel = related(r, ss.lang)
    if rel:
        st.markdown(f"#### {T['insights']['title']}")
        for ins in rel:
            st.markdown(f"<div class='card2' style='margin-bottom:8px;border-color:#6D5BD0'>∞ {html.escape(ins.text)}</div>",
                        unsafe_allow_html=True)
    speak_button(rd.plain_summary())
    cards = {c.title: c for c in rd.term_cards}
    if cards:
        st.markdown(f"#### {U['terms']}")
        pick = st.pills(U["terms"], list(cards), key="term_pick", label_visibility="collapsed")
        if pick:
            c = cards[pick]
            ss.highlight = c.spans
            src = (f"<br><span class='muted'>{U['source']}: <a href='{c.source_url}' target='_blank'>"
                   f"{html.escape(c.source_name)}</a></span>") if c.source_url else ""
            simpler = f"<br><i>{html.escape(c.simpler)}</i>" if c.simpler else ""
            st.markdown(f"<div class='card2'><b>{html.escape(c.title)}</b><br>{html.escape(c.definition)}{simpler}{src}"
                        f"</div>", unsafe_allow_html=True)
    st.markdown(f"#### {U['trends']}")
    samples = sorted(p.name for p in SAMPLES.glob("[0-9]*") if p.suffix != ".py")
    cu, cp = st.columns(2)
    up = cu.file_uploader(U["compare_upload"], type=["pdf", "png", "jpg", "jpeg", "txt"], key="cmp_up")
    pick = cp.selectbox(U["sample"], ["—"] + samples, key="cmp_pick")
    if up is not None:
        ss.older = analyze_bytes(up.getvalue(), up.name)
    elif pick != "—" and (ss.older is None or getattr(ss.older, "_src", "") != pick):
        ss.older = analyze_bytes((SAMPLES / pick).read_bytes(), pick)
        ss.older._src = pick
    if ss.older is not None:
        reassess(ss.older, subject=Subject(sex=ss.older.subject.sex or r.subject.sex,
                                           age_years=ss.older.subject.age_years))
        rows, none = compare(ss.older, r, ss.lang)
        if none:
            st.info(none.text)
        for row in rows:
            icon = {"moved_into": "✅", "closer": "↗️", "stayed_in": "✓", "moved_out": "⚠️", "further": "⚠️",
                    "same_side": "➖", "no_range": "•", "unit_mismatch": "≠"}[row.direction]
            st.markdown(f"{icon} {html.escape(row.sentence.text)}")


def tab_next(r, rd):
    if rd.critical:
        body = "".join(f"<p>{html.escape(s.text)}</p>" for s in rd.critical[1:])
        st.markdown(f"<div class='crit'><h3>⚠ {html.escape(rd.critical[0].text)}</h3>{body}</div>", unsafe_allow_html=True)
    if rd.ask_doctor:
        st.markdown(f"#### {U['ask_doctor']}")
        for s in rd.ask_doctor:
            st.markdown(f"- {html.escape(s.text)}")
    st.markdown(f"#### {U['tab_share']}")
    from urllib.parse import quote
    msg = rd.plain_summary() + "\n\n" + U["disclaimer"] + " · Spasht"
    st.link_button("💬 WhatsApp", f"https://wa.me/?text={quote(msg[:3500])}", width="stretch")
    st.caption("Opens WhatsApp with the plain-language summary, in this language, ready to send to family.")
    card = make_card(r, rd)
    c1, c2 = st.columns([1, 1])
    with c1:
        st.download_button(U["share_card"], card, file_name=f"spasht_{ss.lang}.png", mime="image/png", width="stretch")
        pdf = make_onepager(r, rd, render(r, "en") if ss.lang != "en" else rd)
        st.download_button(U["doctor_pdf"], pdf, file_name="spasht_for_doctor.pdf", mime="application/pdf",
                           width="stretch")
    with c2:
        st.image(card, width=340)


def tab_ask(r):
    from spasht.qa.chat import chat, suggestions
    C = T["chat"]
    from spasht import llm
    use_ai = False
    if llm.available():
        use_ai = st.toggle("✨ " + C["ai_toggle"], key="ai_on",
                           help=C["ai_toggle_help"])
    sug = st.pills("sug", suggestions(r, ss.lang), key=f"sug_{id(r)}_{len(ss.qa)}", label_visibility="collapsed")
    q = st.chat_input(U["ask_placeholder"]) or sug
    if q:
        with st.spinner("…"):
            a = chat(q, r, ss.lang, explain=use_ai)
        ss.qa.insert(0, (q, a))
        ss.highlight = a.highlights
    for q_, a in ss.qa[:8]:
        with st.chat_message("user"):
            st.write(q_)
        with st.chat_message("assistant", avatar="🩺"):
            if a.text:
                st.write(a.text)
            for btxt in a.bullets:
                st.markdown(f"- {html.escape(btxt)}")
            if a.quote:
                st.markdown(f"<div class='quote'>{html.escape(a.quote)}</div>", unsafe_allow_html=True)
            if a.definition:
                dd = a.definition
                st.markdown(f"<div class='card2'><b>{html.escape(dd['title'])}</b><br>{html.escape(dd['text'])}"
                            f"<br><span class='muted'>{U['source']}: <a href='{dd['source_url']}' target='_blank'>"
                            f"{html.escape(dd['source_name'])}</a></span></div>", unsafe_allow_html=True)
            if a.explanation:
                st.markdown(f"<div class='card2' style='margin-top:8px;border-color:#2E7D58'><b>✨ {html.escape(C['ai_label'])}"
                            f"</b><br>{html.escape(a.explanation)}<br><span class='muted'>{html.escape(C['ai_note'])}</span>"
                            f"</div>", unsafe_allow_html=True)
            st.caption(f"gate: {a.gate}" + (f" · {a.explained_by}" if a.explained_by else ""))


def tab_scan(r, rd):
    img = overlay(r)
    c1, c2 = st.columns([1, 1.2]) if img is not None else (None, st.container())
    if img is not None:
        with c1:
            st.markdown(f"#### {U['ocr_view']}")
            st.image(img, width="stretch")
            st.caption(U["box_legend"])
    with c2:
        st.markdown(f"#### {U['report']}")
        st.markdown(report_html(r, ss.highlight), unsafe_allow_html=True)
    st.markdown(f"#### {U['safety_log']}")
    st.markdown(f"**{rd.checked}** sentences checked · **{rd.rejected}** withheld · "
                f"**{len(r.labs)}** values with spans · **{r.pii_masked}** personal details masked"
                + (f" · read by **{' + '.join(r.ocr_readers)}**" if r.ocr_readers else ""))
    probe = st.text_input("Try to make it say something wrong", key="probe")
    if probe:
        a = answer(probe, r, ss.lang)
        st.markdown(f"→ **{a.gate}**  \n{html.escape(a.text)}")
    for ev in reversed(r.gate_log[-40:]):
        st.markdown(f"<span class='gate-{ev.action}'>{ev.gate.upper()} · {ev.action}</span> "
                    f"<span class='muted'>{html.escape(ev.detail)}</span>", unsafe_allow_html=True)


STATE_COLOURS = {"ok": "#22C55E", "near": "#FBBF24", "out": "#FB923C", "crit": "#F87171", "wait": "#94A3B8"}


def lab_state(lab) -> str:
    if lab.needs_user_confirm:
        return "wait"
    if lab.flag in CRITICAL_FLAGS:
        return "crit"
    if lab.flag in OUT_OF_RANGE:
        return "out"
    return "near" if is_near(lab) else "ok"


def tab_visualizer(r, rd, b):
    """Lab Results Visualizer: status donut, position-in-range chart, gauges by test group.
    Only values and ranges printed on the report are drawn; the chart axis is labelled in words, not numbers."""
    import altair as alt
    import pandas as pd
    labels = {"ok": U["chip_in"], "near": U["chip_near"], "out": U["chip_out"], "crit": U["chip_out"],
              "wait": U["chip_confirm"]}
    c1, c2 = st.columns([1, 1.8])
    with c1:
        st.markdown(f"#### {U['viz_status']}")
        counts = {}
        for l in r.labs:
            k = labels[lab_state(l)]
            counts[k] = counts.get(k, 0) + 1
        order = [labels[x] for x in ("ok", "near", "out", "wait") if labels[x] in counts]
        df = pd.DataFrame({"status": order, "n": [counts[k] for k in order]})
        dom_col = {labels["ok"]: "#22C55E", labels["near"]: "#FBBF24", labels["out"]: "#FB923C",
                   labels["wait"]: "#94A3B8"}
        donut = alt.Chart(df).mark_arc(innerRadius=62, outerRadius=105, stroke="#0A1310", strokeWidth=3).encode(
            theta="n:Q",
            color=alt.Color("status:N", sort=order, scale=alt.Scale(domain=order, range=[dom_col[k] for k in order]),
                            legend=alt.Legend(orient="bottom", title=None, labelFontSize=13, columns=2)),
            tooltip=["status:N", "n:Q"]).properties(height=280)
        st.altair_chart(donut, width="stretch")
    with c2:
        st.markdown(f"#### {U['viz_position']}")
        rows = []
        for l in r.labs:
            if l.needs_user_confirm or l.ref_low is None or l.ref_high is None or l.ref_high <= l.ref_low:
                continue
            pos = (l.value - l.ref_low) / (l.ref_high - l.ref_low) * 100
            rows.append({"test": name_of(l), "pos": max(-60.0, min(160.0, pos)), "state": lab_state(l),
                         "value": f"{l.value_text} {l.unit}".strip(),
                         "range": f"{l.ref_low_text} – {l.ref_high_text}"})
        if rows:
            df = pd.DataFrame(rows)
            band = alt.Chart(pd.DataFrame({"a": [0], "b": [100]})).mark_rect(color="#22C55E", opacity=0.18).encode(
                x=alt.X("a:Q", scale=alt.Scale(domain=[-60, 160])), x2="b:Q")
            limits = alt.Chart(pd.DataFrame({"x": [0, 100]})).mark_rule(color="#22C55E", strokeDash=[4, 4]).encode(x="x:Q")
            pts = alt.Chart(df).mark_circle(size=230, opacity=1, stroke="#0A1310", strokeWidth=2).encode(
                x=alt.X("pos:Q", scale=alt.Scale(domain=[-60, 160]),
                        axis=alt.Axis(values=[0, 100], title=None, grid=False, labelFontSize=12,
                                      labelExpr=f"datum.value == 0 ? '{U['viz_lower']}' : '{U['viz_upper']}'")),
                y=alt.Y("test:N", sort=None, title=None, axis=alt.Axis(labelFontSize=13, labelLimit=260)),
                color=alt.Color("state:N", legend=None,
                                scale=alt.Scale(domain=list(STATE_COLOURS), range=list(STATE_COLOURS.values()))),
                tooltip=[alt.Tooltip("test:N"), alt.Tooltip("value:N"), alt.Tooltip("range:N")])
            st.altair_chart((band + limits + pts).properties(height=max(180, 34 * len(rows))), width="stretch")
    st.markdown(f"#### {U['viz_by_group']}")
    groups: dict = {}
    for l in r.labs:
        groups.setdefault(T["categories"].get(g.by_id[l.glossary_id]["category"], ""), []).append(l)
    cols = st.columns(2)
    for k, (cat, labs) in enumerate(groups.items()):
        body = []
        for l in labs:
            stt = lab_state(l)
            val = "—" if l.needs_user_confirm else f"{display_num_safe(l.value_text)} {l.unit}"
            rng = "" if l.ref_low is None and l.ref_high is None else \
                f"{l.ref_low_text or ''} – {l.ref_high_text or ''}".strip(" –")
            body.append(f"<div style='margin:10px 0 4px;display:flex;justify-content:space-between;gap:10px'>"
                        f"<span>{html.escape(name_of(l))}</span><span style='color:{STATE_COLOURS[stt]};font-weight:700'>"
                        f"{html.escape(val)}</span></div>{range_bar(l, stt)}"
                        f"<div class='muted' style='margin-top:6px'>{html.escape(rng)} · {html.escape(labels[stt])}</div>")
        with cols[k % 2]:
            st.markdown(f"<div class='card2' style='margin-bottom:12px'><h4>{html.escape(cat)}</h4>{''.join(body)}</div>",
                        unsafe_allow_html=True)


def display_num_safe(s: str) -> str:
    from spasht.textutil import display_num
    return display_num(s)


def tab_shadow(r):
    """Illumination-aware shadow removal, shown on the user's own photo, with an optional re-read."""
    import numpy as np
    from spasht.ingest import enhance as enh
    st.markdown(f"#### {U['shadow_title']}")
    st.caption(U["shadow_intro"])
    if ss.src_kind != "bytes" or ss.preview is None or r.source_kind not in ("photo", "scan") or not enh.available():
        st.info(U["shadow_photo_only"])
        return
    src = ss.preview.convert("L")
    if src.width > 1400:
        src = src.resize((1400, int(src.height * 1400 / src.width)))
    gray = np.asarray(src)
    bg = enh.lighting_map(gray)
    flat = enh.remove_shadows(gray)
    c1, c2, c3 = st.columns(3)
    c1.image(src, caption=U["shadow_before"], width="stretch")
    c2.image(Image.fromarray(bg), caption=U["shadow_map"], width="stretch")
    c3.image(Image.fromarray(flat), caption=U["shadow_after"], width="stretch")
    steps = [("1", "15×15 elliptical kernel", "Rounded mask that erases text strokes without square corners."),
             ("2", "Morphological closing", "Removes the dark text and keeps only the page's lighting."),
             ("3", "51×51 Gaussian blur", "Smooths what is left into a clean illumination map."),
             ("4", "Divide by the lighting", "out = gray ÷ lighting × 255: paper white, ink still dark.")]
    cols = st.columns(4)
    for col, (n, t, d) in zip(cols, steps):
        col.markdown(f"<div class='card2'><span class='chip' style='background:#16A34A'>STEP {n}</span>"
                     f"<h4 style='margin-top:10px !important'>{t}</h4><p class='muted' style='font-size:13.5px'>{d}</p></div>",
                     unsafe_allow_html=True)
    if st.button("🔁 " + U["shadow_reread"], key=f"reread_{id(r)}"):
        from spasht.ingest import ocr
        from spasht.extract.labs import parse_labs
        with st.spinner(U["step_reading"] + "…"):
            t, sp, _ = ocr._rapidocr(enh.enhance(ss.preview))
            alt_labs = {l.glossary_id: l for l in parse_labs(t, g, sp)}
        main = {l.glossary_id: l for l in r.labs}
        rows = []
        for gid in list(main) + [x for x in alt_labs if x not in main]:
            a, m = alt_labs.get(gid), main.get(gid)
            if a is None:
                continue
            if m is None:
                verdict = U["shadow_new"]
            elif round(a.value, 4) == round(m.value, 4):
                verdict = "✓ " + U["shadow_agree"]
            else:
                verdict = "≠ " + U["shadow_differs"]
            rows.append(f"<tr><td>{html.escape(g.display_name(gid, ss.lang))}</td>"
                        f"<td class='v'>{html.escape(m.value_text if m else '—')}</td>"
                        f"<td class='v'>{html.escape(a.value_text)}</td><td>{html.escape(verdict)}</td></tr>")
        st.markdown(f"<table class='labs2'><tr><th>{U['col_test']}</th><th>{U['col_value']}</th>"
                    f"<th>{U['shadow_after']}</th><th></th></tr>{''.join(rows)}</table>", unsafe_allow_html=True)
        st.caption("Shadow-removed reading is shown for comparison only. The values on your report tab do not change.")



def panel_results(r, rd):
    if r is None:
        st.markdown(f'<div class="card2" style="padding:40px 32px"><h4 style="font-size:24px !important">'
                    f'{html.escape(U["empty_title"])}</h4><p class="res-sub" style="font-size:16px;line-height:1.6">'
                    f'{html.escape(U["empty_body"])}</p></div>', unsafe_allow_html=True)
        return
    b = buckets(r)
    results_header(r)
    if ss.lang in DRAFT_LANGS:
        st.caption(f"🧪 {LANG_NAMES[ss.lang]} is in beta: drafted for this prototype, not yet reviewed by a native "
                   "speaker. Every number is still checked by Spasht's verifier. Test names stay in English.")
    labels = [U["tab_report"] + (f" ({len(b['pending'])})" if b["pending"] else ""),
              U["tab_visualizer"], U["tab_insights"], U["tab_next"], U["tab_ask"], U["tab_shadow"], U["tab_scan"]]
    tabs = st.tabs(labels)
    with tabs[0]:
        tab_report(r, rd, b)
    with tabs[1]:
        tab_visualizer(r, rd, b)
    with tabs[2]:
        tab_insights(r, rd)
    with tabs[3]:
        tab_next(r, rd)
    with tabs[4]:
        tab_ask(r)
    with tabs[5]:
        tab_shadow(r)
    with tabs[6]:
        tab_scan(r, rd)


# ------------------------------------------------------------------ page
header()
col_in, col_eng, col_res = st.columns([1.15, 0.78, 2.6], gap="medium")
with col_in:
    with st.container(border=True):
        payload, allowed = panel_input()
with col_eng:
    engine_box = st.container(border=True)
if payload is not None:
    sig = hashlib.sha1((payload[2] + str(len(payload[1]))).encode() +
                       (payload[1] if isinstance(payload[1], bytes) else payload[1].encode())).hexdigest()
    if sig != ss.last_sig:
        if not allowed:
            with col_in:
                st.info("☝ " + U["ack"])
        else:
            kind, data, name = payload
            preview = None
            if kind == "bytes" and name.lower().endswith(".pdf"):
                preview = pdf_preview(data)
            elif kind == "bytes" and not name.lower().endswith(".txt"):
                try:
                    preview = Image.open(io.BytesIO(data)).convert("RGB")
                except Exception:
                    preview = None
            r_new = run_analysis(kind, data, name, engine_box)
            ss.last_sig = sig
            if r_new is not None:
                accept(r_new, name, kind, preview)
                st.rerun()
record = ss.record
rendered = render(record, ss.lang) if record is not None else None
with engine_box:
    panel_engine(record, rendered)
with col_res:
    with st.container(border=True):
        panel_results(record, rendered)
