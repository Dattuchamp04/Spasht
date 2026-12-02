import re
from pathlib import Path

import yaml

from spasht.glossary import load
from spasht.pipeline import analyze_bytes, analyze_text
from spasht.render import render
from spasht.share.card import make_card
from spasht.share.onepager import make_onepager
from spasht.trends import compare

ROOT = Path(__file__).resolve().parents[1]
NUM = re.compile(r"(?<![A-Za-zऀ-ॿಀ-೿\d.])\d+(?:\.\d+)?")


def flat(d, p=""):
    out = {}
    for k, v in d.items():
        out.update(flat(v, p + k + ".") if isinstance(v, dict) else {p + k: v})
    return out


def test_templates_parity_and_no_literal_numbers():
    tp = {l: flat(yaml.safe_load((ROOT / f"spasht/render/templates/{l}.yaml").read_text(encoding="utf-8")))
          for l in ("en", "kn", "hi")}
    assert set(tp["en"]) == set(tp["kn"]) == set(tp["hi"])
    for l, d in tp.items():
        for k, v in d.items():
            if isinstance(v, str) and not k.startswith(("critical.emergency", "refusals.emergency")):
                assert not NUM.search(re.sub(r"\{\w+\}", "", v)), (l, k, v)


def test_glossary_definitions_have_no_numbers():
    for e in load().entries:
        for lang, w in e["what"].items():
            assert not NUM.search(w), (e["id"], lang)


def test_same_numbers_in_every_language():
    r = analyze_bytes((ROOT / "samples/03_diabetes_lipid_kidney.pdf").read_bytes(), "03.pdf")
    out = {l: render(r, l) for l in ("en", "kn", "hi")}
    for i, s in out["en"].lab_sentences.items():
        n = sorted(NUM.findall(s[0].text))
        assert n == sorted(NUM.findall(out["kn"].lab_sentences[i][0].text)) == sorted(NUM.findall(out["hi"].lab_sentences[i][0].text))
    assert all(o.rejected == 0 for o in out.values())


def test_critical_suppresses_normal_summary():
    r = analyze_text("Potassium 7.0 mmol/L 3.5-5.1\nSodium 139 mmol/L 135-145")
    rd = render(r, "kn")
    assert rd.critical and not rd.tested and not rd.stands_out


def test_trend_direction():
    old = analyze_text("Reported on : 18/07/2026\nHemoglobin 8.9 g/dL 12.0 - 15.0\nFasting Blood Sugar 95 mg/dL 70 - 100")
    new = analyze_text("Reported on : 20/11/2026\nHemoglobin 9.8 g/dL 12.0 - 15.0\nFasting Blood Sugar 104 mg/dL 70 - 100")
    rows, _ = compare(old, new, "hi")
    assert {r.gid: r.direction for r in rows} == {"hb": "closer", "fbs": "moved_out"}
    assert all(r.sentence.ok for r in rows)


def test_share_outputs():
    r = analyze_bytes((ROOT / "samples/01_anaemia_cbc_july.pdf").read_bytes(), "01.pdf")
    rd = render(r, "kn")
    assert make_card(r, rd)[:4] == b"\x89PNG"
    assert make_onepager(r, rd, render(r, "en"))[:4] == b"%PDF"


def test_every_sample_analyses():
    for p in sorted((ROOT / "samples").glob("[0-9]*")):
        if p.suffix == ".py":
            continue
        r = analyze_bytes(p.read_bytes(), p.name)
        assert r.labs, p.name
        assert all(o.rejected == 0 for o in (render(r, l) for l in ("en", "kn", "hi"))), p.name


def test_photo_without_tesseract_uses_fallback_or_explains(monkeypatch):
    import spasht.ingest.ocr as ocr
    monkeypatch.setattr(ocr, "tesseract_available", lambda: False)
    data = (ROOT / "samples/04_thyroid_phone_photo.jpg").read_bytes()
    if ocr.rapidocr_available():
        r = analyze_bytes(data, "x.jpg")
        assert r.ocr_engine == "rapidocr" and {l.glossary_id for l in r.labs} >= {"tsh", "t4"}
    monkeypatch.setattr(ocr, "rapidocr_available", lambda: False)
    import pytest
    with pytest.raises(ocr.OCRUnavailable):
        analyze_bytes(data, "x.jpg")


def test_every_language_renders_with_zero_withheld_sentences_and_falls_back_cleanly():
    from spasht.render import LANGUAGES, templates
    from spasht.pipeline import analyze_bytes
    r = analyze_bytes((ROOT / "samples/01_anaemia_cbc_july.pdf").read_bytes(), "x.pdf")
    en_nums = None
    for lang in LANGUAGES:
        t = templates(lang)
        assert set(templates("en")["ui"]) <= set(t["ui"])            # missing keys fall back to English
        rd = render(r, lang)
        assert rd.rejected == 0 and rd.checked > 0, lang
        nums = sorted(x for s in rd.stands_out for x in __import__("re").findall(r"\d+(?:\.\d+)?", s.text))
        en_nums = en_nums or nums
        assert nums == en_nums, lang                                    # same numbers in every language
