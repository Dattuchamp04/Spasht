"""Spasht - Streamlit app. Run:  streamlit run app/streamlit_app.py

Screens: 0 Language -> 1 Capture -> 2 Confirm (only when needed) -> 3 Results.
Nothing is written to disk. Everything lives in this browser session.
"""
from __future__ import annotations

import html
import json
import sys
import time
from pathlib import Path

import streamlit as st
import streamlit.components.v1 as components

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from spasht.glossary import load as load_glossary  # noqa: E402
from spasht.pipeline import analyze_bytes, analyze_text, reassess  # noqa: E402
from spasht.qa.answer import answer  # noqa: E402
from spasht.record import Subject, OUT_OF_RANGE, CRITICAL_FLAGS  # noqa: E402
from spasht.render import render, templates, fmt_date  # noqa: E402
from spasht.share.card import make_card  # noqa: E402
from spasht.share.onepager import make_onepager  # noqa: E402
from spasht.trends import compare  # noqa: E402
from spasht.ingest.ocr import OCRUnavailable  # noqa: E402
from spasht.ingest import ocrspace, vision_llm  # noqa: E402

SAMPLES = ROOT / "samples"
LANGS = {"kn": "ಕನ್ನಡ", "hi": "हिन्दी", "en": "English"}
SPEECH = {"en": "en-IN", "kn": "kn-IN", "hi": "hi-IN"}

st.set_page_config(page_title="Spasht · ಸ್ಪಷ್ಟ · स्पष्ट", page_icon="🩺", layout="wide")

CSS = """
<style>
/* Theme-aware: translucent tints + inherited text colour, so light AND dark mode both read well. */
html, body, [class*="css"], .stMarkdown, p, li, label, button, input, textarea {
  font-family: "Noto Sans", "Noto Sans Kannada", "Noto Sans Devanagari", "Nirmala UI", "Tunga", "Kohinoor Devanagari",
               system-ui, sans-serif !important; }
.stMarkdown p, .stMarkdown li { font-size: 18px; line-height: 1.8; }
.block-container { padding-top: 3.2rem; max-width: 1280px; }
.disclaimer { background: rgba(59,130,246,.12); border: 1px solid rgba(59,130,246,.40); color: inherit;
  padding: 8px 14px; border-radius: 10px; font-size: 16px; margin-bottom: 12px; }
.brand { font-size: 34px; font-weight: 800; color: #3B82F6; margin: 0; }
.tag { opacity: .75; font-size: 18px; margin-top: -6px; }
.report { background: rgba(127,127,127,.07); border: 1px solid rgba(127,127,127,.28); color: inherit;
  border-radius: 12px; padding: 14px 16px; font-family: "Noto Sans Mono", "Cascadia Mono", "Courier New", monospace;
  font-size: 14.5px; line-height: 1.75; white-space: pre-wrap; max-height: 640px; overflow: auto; }
.report mark { color: inherit; padding: 1px 2px; border-radius: 4px; }
.report mark sup { font-size: 9px; font-family: system-ui, sans-serif; margin-left: 2px; opacity: .75; }
.t-lab_test { background: rgba(59,130,246,.24); } .t-term { background: rgba(168,85,247,.24); }
.t-disease { background: rgba(236,72,153,.24); } .t-drug { background: rgba(34,197,94,.24); }
.t-symptom { background: rgba(249,115,22,.24); }
.hl { background: rgba(250,204,21,.60) !important; outline: 2px solid #CA8A04; }
.val { font-weight: 700; }
.inj { text-decoration: line-through; opacity: .5; }
.card { border: 1px solid rgba(127,127,127,.28); background: rgba(127,127,127,.06); border-radius: 12px;
  padding: 14px 16px; margin: 8px 0; }
.crit { border: 2px solid #E11D48; background: rgba(225,29,72,.10); border-radius: 14px; padding: 18px; }
.crit h3 { color: #E11D48; margin-top: 0; }
.flag-out { color: #D97706; font-weight: 700; } .flag-ok { color: #16A34A; } .flag-crit { color: #E11D48; font-weight: 800; }
table.labs { width: 100%; border-collapse: collapse; font-size: 17px; }
table.labs th { text-align: left; opacity: .7; font-weight: 600; border-bottom: 2px solid rgba(127,127,127,.3); padding: 8px 6px; }
table.labs td { border-bottom: 1px solid rgba(127,127,127,.18); padding: 9px 6px; vertical-align: top; }
.muted { opacity: .65; font-size: 14px; }
.gate-pass { color: #16A34A; } .gate-rejected, .gate-refused { color: #E11D48; font-weight: 700; }
.gate-flagged, .gate-dropped, .gate-fallback { color: #D97706; font-weight: 700; }
.quote { border-left: 4px solid #3B82F6; padding: 6px 12px; background: rgba(59,130,246,.08); font-family: monospace; }
</style>
"""
st.markdown(CSS, unsafe_allow_html=True)


# ------------------------------------------------------------------ state
def S():
    ss = st.session_state
    ss.setdefault("step", "lang")
    ss.setdefault("lang", "kn")
    ss.setdefault("record", None)
    ss.setdefault("older", None)
    ss.setdefault("qa", [])
    ss.setdefault("highlight", [])
    ss.setdefault("term", None)
    return ss


ss = S()
T = templates(ss.lang)
U = T["ui"]
g = load_glossary()


def header():
    c1, c2 = st.columns([3, 2])
    with c1:
        st.markdown('<p class="brand">Spasht · ಸ್ಪಷ್ಟ · स्पष्ट</p>', unsafe_allow_html=True)
        st.markdown(f'<p class="tag">{html.escape(U["tagline"])}</p>', unsafe_allow_html=True)
    with c2:
        if ss.step != "lang":
            choice = st.radio(" ", list(LANGS), format_func=LANGS.get, horizontal=True,
                              index=list(LANGS).index(ss.lang), label_visibility="collapsed", key="lang_switch")
            if choice != ss.lang:
                ss.lang = choice
                st.rerun()
    st.markdown(f'<div class="disclaimer">⚕️ {html.escape(U["disclaimer"])}</div>', unsafe_allow_html=True)


def go(step):
    ss.step = step
    st.rerun()


# ------------------------------------------------------------------ report pane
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
        labels[e.span[1] - 1] = lbl.get(e.type, lbl["term"])[ss.lang]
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


def speak_button(text, key):
    js_text = json.dumps(text).replace("<", "\\u003c")
    lang = SPEECH[ss.lang]
    _embed(f"""
    <button id="b" style="font-size:17px;padding:8px 16px;border-radius:10px;border:1px solid #1D4ED8;
      background:transparent;color:#3B82F6;cursor:pointer">🔊 {html.escape(U['listen'])}</button>
    <span id="m" style="font-family:sans-serif;font-size:13px;color:#888;margin-left:8px"></span>
    <script>
    const t = {js_text}, lang = "{lang}";
    document.getElementById('b').onclick = () => {{
      const s = window.speechSynthesis; if (!s) {{ document.getElementById('m').innerText='No speech on this browser'; return; }}
      s.cancel(); const u = new SpeechSynthesisUtterance(t); u.lang = lang; u.rate = 0.92;
      const v = s.getVoices().find(v => v.lang && v.lang.toLowerCase().startsWith(lang.slice(0,2)));
      if (v) u.voice = v; else document.getElementById('m').innerText = 'No ' + lang + ' voice installed; using default';
      s.speak(u);
    }};
    </script>""", 52)


def _embed(markup: str, height: int):
    if hasattr(st, "iframe"):
        st.iframe(markup, height=height)
    else:  # older Streamlit
        components.html(markup, height=height)


# ------------------------------------------------------------------ screen 0: language
def screen_lang():
    st.markdown("<br>", unsafe_allow_html=True)
    st.markdown("### ನಿಮ್ಮ ಭಾಷೆಯನ್ನು ಆರಿಸಿ · अपनी भाषा चुनें · Choose your language")
    cols = st.columns(3)
    for col, (code, name) in zip(cols, LANGS.items()):
        with col:
            if st.button(name, key=f"lang_{code}", width="stretch", type="primary"):
                ss.lang = code
                go("capture")


# ------------------------------------------------------------------ screen 1: capture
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


def cloud_readers() -> list[str]:
    return [n for n, ok in (("Gemini", vision_llm.gemini_available()), ("Groq", vision_llm.groq_available()),
                            ("OCR.space", ocrspace.available())) if ok]


_load_cloud_keys()


def run_analysis(kind, payload, name=""):
    with st.status(U["step_reading"], expanded=True) as status:
        t0 = time.perf_counter()
        try:
            r = analyze_text(payload) if kind == "text" else \
                analyze_bytes(payload, name, cloud_ocr=bool(ss.get("cloud_ocr")))
        except OCRUnavailable:
            status.update(label=U["ocr_missing"], state="error")
            st.error(U["ocr_missing"])
            return None
        except Exception as ex:  # unreadable file -> friendly error, with the real reason for debugging
            status.update(label=U["unreadable"], state="error")
            st.error(U["unreadable"])
            st.caption(f"{type(ex).__name__}: {str(ex)[:200]}")
            return None
        st.write("✓ " + U["step_terms"])
        render(r, ss.lang)
        st.write("✓ " + U["step_checking"])
        r.timings_ms["total"] = round((time.perf_counter() - t0) * 1000)
        status.update(label=f"✓ {r.timings_ms['total'] / 1000:.1f} s", state="complete")
    return r


def needs_confirm(r):
    return bool(r.pending_confirmation) or (r.subject.sex is None and any(l.range_options for l in r.labs))


def screen_capture():
    st.markdown(f"## {U['capture_title']}")
    left, right = st.columns([3, 2])
    payload = None
    with left:
        cam = st.camera_input(U["camera"]) if st.toggle("📷 " + U["camera"], key="cam_on") else None
        up = st.file_uploader(U["upload"], type=["pdf", "png", "jpg", "jpeg", "webp", "txt"])
        txt = st.text_area(U["paste"], height=140)
    with right:
        samples = sorted(p.name for p in SAMPLES.glob("[0-9]*") if p.suffix != ".py")
        pick = st.selectbox(U["sample"], ["—"] + samples)
        if pick != "—":
            p = SAMPLES / pick
            if p.suffix in (".jpg", ".png"):
                st.image(str(p), width="stretch")
            elif p.suffix == ".txt":
                st.code(p.read_text(encoding="utf-8")[:900])
            else:
                st.caption("PDF · " + pick)
    if cam is not None:
        payload = ("bytes", cam.getvalue(), "camera.jpg")
    elif up is not None:
        payload = ("bytes", up.getvalue(), up.name)
        if txt.strip():
            st.info(U["using_file"])
    elif txt.strip():
        payload = ("text", txt, "")
    elif pick != "—":
        payload = ("bytes", (SAMPLES / pick).read_bytes(), pick)
    if cloud_readers():                 # opt-in: only offered when a key is configured
        st.checkbox("☁ " + U["cloud_ocr_label"].format(names=", ".join(cloud_readers())), key="cloud_ocr")
    ack = st.checkbox(U["ack"])
    if st.button(U["analyze"], type="primary", disabled=not (payload and ack), width="stretch"):
        r = run_analysis(*payload)
        if r is None:
            return
        if not r.labs:
            st.error(U["no_results"])
            return
        ss.record, ss.qa, ss.highlight, ss.older = r, [], [], None
        go("confirm" if needs_confirm(r) else "results")


# ------------------------------------------------------------------ screen 2: confirm
def screen_confirm():
    r = ss.record
    st.markdown(f"## {U['confirm_title']}")
    if r.low_quality:
        st.warning("📷 " + U["retake_photo"])
    st.markdown(U["confirm_intro"])
    n_ok = sum(1 for l in r.labs if l.cross_checked and not l.needs_user_confirm)
    if r.ocr_readers and n_ok:
        st.success("✓ " + U["cross_checked_note"].format(n=n_ok) + "  \n" + " · ".join(r.ocr_readers))
    corrections = {}
    for i, lab in enumerate(r.labs):
        if not lab.needs_user_confirm:
            continue
        with st.container(border=True):
            c1, c2 = st.columns([2, 3])
            with c1:
                st.markdown(f"**{html.escape(g.display_name(lab.glossary_id, ss.lang))}**")
                for reason in lab.confirm_reasons:
                    if reason == "low_image_quality" and r.low_quality:
                        continue        # the photo banner above already says this once
                    msg = U["reason_" + reason]
                    if reason == "readers_disagree":
                        msg = msg.format(other=" / ".join(lab.other_readings))
                    st.markdown(f"<span class='flag-out'>⚠ {html.escape(msg)}</span>",
                                unsafe_allow_html=True)
                corrections[i] = st.text_input(f"{lab.unit or ' '}", value=lab.value_text, key=f"fix_{i}")
            with c2:
                crop = r.crop_for(lab.value_span)
                if crop is not None:
                    st.image(crop, caption=U["found_on_report"], width="stretch")
                else:
                    a, b = lab.line_span
                    st.code(r.text[a:b])
    sex = r.subject.sex
    if sex is None and any(l.range_options for l in r.labs):
        pick = st.radio(U["sex_q"], ["female", "male"], format_func=lambda x: U[x], horizontal=True, index=None)
        sex = pick
    if st.button(U["confirm"], type="primary", width="stretch"):
        subj = Subject(sex=sex, age_years=r.subject.age_years,
                       source="user_confirmed" if sex != r.subject.sex else r.subject.source)
        reassess(r, corrections, subj)
        if needs_confirm(r):
            st.warning(U["reason_implausible_value"])
            st.rerun()
        go("results")


# ------------------------------------------------------------------ screen 3: results
def lab_table(rendered):
    rows = []
    for row in rendered.lab_rows:
        cls = "flag-crit" if row.flag in CRITICAL_FLAGS else ("flag-out" if row.flag in OUT_OF_RANGE else "flag-ok")
        star = f' <span class="muted">* {html.escape(U["general_range_note"])}</span>' if row.general_range else ""
        rows.append(f"<tr><td>{html.escape(row.name)}</td><td><b>{html.escape(row.value_text)}</b> {html.escape(row.unit)}</td>"
                    f"<td>{html.escape(row.range_display)}{star}</td>"
                    f"<td class='{cls}'>{row.arrow} {html.escape(row.flag_word)}</td></tr>")
    return (f"<table class='labs'><tr><th>{U['col_test']}</th><th>{U['col_value']}</th><th>{U['col_range']}</th>"
            f"<th>{U['col_flag']}</th></tr>{''.join(rows)}</table>")


def screen_results():
    r = ss.record
    rd = render(r, ss.lang)
    d = fmt_date(r.report_date, ss.lang)
    meta = " · ".join(x for x in [d, f"{r.timings_ms.get('total', '')} ms" if r.timings_ms.get("total") else ""] if x)
    top1, top2 = st.columns([4, 1])
    top1.caption(meta)
    if top2.button(U["new_report"]):
        for k in ("record", "older", "qa", "highlight", "term"):
            ss[k] = [] if k in ("qa", "highlight") else None
        go("capture")

    left, right = st.columns([5, 6], gap="large")
    with right:
        tabs = st.tabs([U["tab_summary"], U["tab_labs"], U["tab_ask"], U["tab_share"], U["tab_compare"], U["tab_safety"]])
        with tabs[0]:
            if rd.critical:
                body = "".join(f"<p>{html.escape(s.text)}</p>" for s in rd.critical[1:])
                st.markdown(f"<div class='crit'><h3>⚠ {html.escape(rd.critical[0].text)}</h3>{body}</div>",
                            unsafe_allow_html=True)
            else:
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
            if rd.ask_doctor:
                st.markdown(f"#### {U['ask_doctor']}")
                for s in rd.ask_doctor:
                    st.markdown(f"- {html.escape(s.text)}")
            speak_button(rd.plain_summary(), "sum")
        with tabs[1]:
            st.markdown(lab_table(rd), unsafe_allow_html=True)
            opts = {f"{row.arrow} {row.name}": row.index for row in rd.lab_rows}
            sel = st.selectbox("  ", ["—"] + list(opts), label_visibility="collapsed", key="lab_sel")
            if sel != "—":
                i = opts[sel]
                st.info(rd.lab_sentences[i][0].text)
                ss.highlight = [s for s in (r.labs[i].value_span, r.labs[i].range_span, r.labs[i].name_span) if s]
        with tabs[2]:
            q = st.chat_input(U["ask_placeholder"])
            if q:
                a = answer(q, r, ss.lang)
                ss.qa.insert(0, (q, a))
                ss.highlight = a.highlights
            for q_, a in ss.qa[:6]:
                with st.chat_message("user"):
                    st.write(q_)
                with st.chat_message("assistant", avatar="🩺"):
                    st.write(a.text)
                    if a.quote:
                        st.markdown(f"<div class='quote'>{html.escape(a.quote)}</div>", unsafe_allow_html=True)
                    if a.definition:
                        dd = a.definition
                        st.markdown(f"<div class='card'><b>{html.escape(dd['title'])}</b><br>{html.escape(dd['text'])}"
                                    f"<br><span class='muted'>{U['source']}: <a href='{dd['source_url']}' target='_blank'>"
                                    f"{html.escape(dd['source_name'])}</a></span></div>", unsafe_allow_html=True)
                    st.caption(f"gate: {a.gate}")
        with tabs[3]:
            card = make_card(r, rd)
            st.download_button(U["share_card"], card, file_name=f"spasht_{ss.lang}.png", mime="image/png",
                               width="stretch")
            pdf = make_onepager(r, rd, render(r, "en") if ss.lang != "en" else rd)
            st.download_button(U["doctor_pdf"], pdf, file_name="spasht_for_doctor.pdf", mime="application/pdf",
                               width="stretch")
            st.image(card, width=360)
        with tabs[4]:
            samples = sorted(p.name for p in SAMPLES.glob("[0-9]*") if p.suffix != ".py")
            up = st.file_uploader(U["compare_upload"], type=["pdf", "png", "jpg", "jpeg", "txt"], key="cmp_up")
            pick = st.selectbox(U["sample"], ["—"] + samples, key="cmp_pick")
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
        with tabs[5]:
            st.markdown(f"**{rd.checked}** sentences checked · **{rd.rejected}** withheld · "
                        f"**{len(r.labs)}** values with spans · **{r.pii_masked}** personal details masked")
            probe = st.text_input("Try to make it say something wrong", key="probe")
            if probe:
                a = answer(probe, r, ss.lang)
                st.markdown(f"→ **{a.gate}**  \n{html.escape(a.text)}")
            for ev in reversed(r.gate_log[-40:]):
                st.markdown(f"<span class='gate-{ev.action}'>{ev.gate.upper()} · {ev.action}</span> "
                            f"<span class='muted'>{html.escape(ev.detail)}</span>", unsafe_allow_html=True)
    with left:
        st.markdown(f"#### {U['report']}")
        if r.page_images:
            with st.expander("🖼️", expanded=False):
                st.image(r.page_images[0], width="stretch")
        cards = {c.title: c for c in rd.term_cards}
        if cards:
            pick = st.pills(U["terms"], list(cards), key="term_pick")
            if pick:
                c = cards[pick]
                ss.highlight = c.spans
                src = (f"<br><span class='muted'>{U['source']}: <a href='{c.source_url}' target='_blank'>"
                       f"{html.escape(c.source_name)}</a></span>") if c.source_url else ""
                simpler = f"<br><i>{html.escape(c.simpler)}</i>" if c.simpler else ""
                st.markdown(f"<div class='card'><b>{html.escape(c.title)}</b><br>{html.escape(c.definition)}{simpler}{src}"
                            f"</div>", unsafe_allow_html=True)
        st.markdown(report_html(r, ss.highlight), unsafe_allow_html=True)


# ------------------------------------------------------------------ router
header()
{"lang": screen_lang, "capture": screen_capture, "confirm": screen_confirm, "results": screen_results}[ss.step]()
st.markdown(f"<br><p class='muted'>{html.escape(U['disclaimer'])} · Nothing you upload is stored.</p>",
            unsafe_allow_html=True)
