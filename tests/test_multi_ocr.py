"""Several OCR readers on one photo: agreement, disagreement, gap-filling, and the OCR.space adapter."""
from pathlib import Path

from PIL import Image

from spasht import ingest as ing
from spasht.ingest import ocrspace
from spasht.pipeline import analyze_ingested, analyze_bytes

ROOT = Path(__file__).resolve().parents[1]


def _read(text, conf, engine, page=0):
    """Fake OCR read: every word gets the same confidence and a dummy box."""
    import re
    spans = [(m.start(), m.end(), conf, page, (0, 0, 10, 10)) for m in re.finditer(r"\S+", text)]
    return {"text": text, "spans": spans, "engine": engine, "image": None}


def _doc(main, *alts):
    return ing.Ingested(main["text"], main["spans"], "photo", main["engine"], [], alt_reads=list(alts))


ROWS = "Haemoglobin 11.5 g/dL 12.0 - 15.0\nSodium 142 mmol/L 135 - 145\n"


def test_two_engines_agreeing_clear_a_low_confidence_hold():
    r = analyze_ingested(_doc(_read(ROWS, 0.55, "tesseract:eng"), _read(ROWS, 0.6, "rapidocr+shadowproof", 1)))
    assert all(l.cross_checked and not l.needs_user_confirm for l in r.labs)
    assert len(r.ocr_readers) == 2


def test_same_engine_twice_is_not_a_cross_check():
    r = analyze_ingested(_doc(_read(ROWS, 0.55, "rapidocr"), _read(ROWS, 0.55, "rapidocr+shadowproof", 1)))
    assert not any(l.cross_checked for l in r.labs)
    assert all(l.needs_user_confirm for l in r.labs)


def test_engines_disagreeing_hold_the_value_and_show_the_other_reading():
    other = ROWS.replace("11.5", "11.6")
    r = analyze_ingested(_doc(_read(ROWS, 0.95, "tesseract:eng"), _read(other, 0.95, "rapidocr")))
    hb = next(l for l in r.labs if l.glossary_id == "hb")
    assert hb.needs_user_confirm and "readers_disagree" in hb.confirm_reasons and hb.other_readings == ["11.6"]
    na = next(l for l in r.labs if l.glossary_id == "na")
    assert na.cross_checked and not na.needs_user_confirm


def test_agreement_never_overrides_physics():
    bad = "Potassium 31 mmol/L 3.5 - 5.1\n"
    r = analyze_ingested(_doc(_read(bad, 0.95, "tesseract:eng"), _read(bad, 0.95, "rapidocr")))
    (k,) = r.labs
    assert k.cross_checked and k.needs_user_confirm and "implausible_value" in k.confirm_reasons


def test_value_only_a_second_reader_saw_is_added_and_checkable():
    main = "Haemoglobin 11.5 g/dL 12.0 - 15.0\n"
    r = analyze_ingested(_doc(_read(main, 0.95, "tesseract:eng"), _read(ROWS, 0.6, "rapidocr+shadowproof", 1)))
    na = next(l for l in r.labs if l.glossary_id == "na")
    assert na.needs_user_confirm and r.text[na.value_span[0]:na.value_span[1]] == "142"   # Gate 1 still holds


def test_value_two_secondary_engines_agree_on_is_shown():
    main = "Haemoglobin 11.5 g/dL 12.0 - 15.0\n"
    r = analyze_ingested(_doc(_read(main, 0.95, "tesseract:eng"), _read(ROWS, 0.95, "rapidocr"),
                              _read(ROWS, ocrspace.NO_CONFIDENCE, "ocrspace:engine2")))
    na = next(l for l in r.labs if l.glossary_id == "na")
    assert na.cross_checked and not na.needs_user_confirm


def test_ocrspace_response_is_converted_to_spans_with_boxes():
    data = {"IsErroredOnProcessing": False, "ParsedResults": [{"TextOverlay": {"Lines": [
        {"MinTop": 40, "Words": [{"WordText": "Sodium", "Left": 10, "Top": 40, "Width": 60, "Height": 12},
                                 {"WordText": "142", "Left": 120, "Top": 40, "Width": 25, "Height": 12}]},
        {"MinTop": 10, "Words": [{"WordText": "SERUM", "Left": 10, "Top": 10, "Width": 50, "Height": 12}]}]}}]}
    text, spans = ocrspace.parse_response(data, scale=2.0)
    assert text == "SERUM\nSodium 142"
    s = next(sp for sp in spans if text[sp[0]:sp[1]] == "142")
    assert s[2] == ocrspace.NO_CONFIDENCE and s[4] == (240, 80, 50, 24)


def test_ocrspace_error_is_raised_not_swallowed():
    import pytest
    with pytest.raises(RuntimeError):
        ocrspace.parse_response({"IsErroredOnProcessing": True, "ErrorMessage": ["quota"]})


def test_real_photo_is_read_by_every_available_engine():
    import spasht.ingest.ocr as ocr
    if not (ocr.tesseract_available() and ocr.rapidocr_available()):
        return
    r = analyze_bytes((ROOT / "samples/04_thyroid_phone_photo.jpg").read_bytes(), "x.jpg")
    assert r.ocr_readers[:2] == ["RapidOCR", "Tesseract"] and len(r.page_images) == 1
    assert any(l.cross_checked for l in r.labs)
    for l in r.labs:                       # every crop comes from the image that reader actually saw
        assert r.crop_for(l.value_span) is not None


def test_confident_reading_is_not_overturned_by_an_unsure_one():
    main = _read(ROWS, 0.95, "rapidocr")
    unsure = _read(ROWS.replace("11.5", "43.5"), 0.4, "tesseract:eng")
    r = analyze_ingested(_doc(main, unsure))
    hb = next(l for l in r.labs if l.glossary_id == "hb")
    assert not hb.needs_user_confirm and hb.other_readings == []


def test_trinity_style_subject_borrowed_from_the_second_reader():
    main = _read("HEMOGLOBIN 11.5 g/dl 11.0-16.0\n", 0.95, "rapidocr")
    other = _read("Name : XYZ ABC\nAge/Sex: 76Y  Female  Reported on 06/06/2020\n", 0.9, "tesseract:eng")
    r = analyze_ingested(_doc(main, other))
    assert (r.subject.age_years, r.subject.sex) == (76, "female")
    assert "XYZ" not in r.text                     # only the age/sex snippet is borrowed, never the name line


# ---------------------------------------------------------------- cloud AI readers (Gemini / Groq), mocked
def _fake_post(payload_text):
    import json as _j

    def post(url, body, headers):
        if "googleapis" in url:
            return {"candidates": [{"content": {"parts": [{"text": payload_text}]}}]}
        return {"choices": [{"message": {"content": payload_text}}]}
    return post


def test_gemini_and_groq_rows_become_votes(monkeypatch):
    from spasht.ingest import vision_llm as ai
    rows = '{"rows":[{"test":"HEMOGLOBIN","value":"11.5","unit":"g/dl","range":"11.0-16.0"},' \
           '{"test":"Patient","value":"","unit":"","range":""}]}'
    monkeypatch.setattr(ai, "_post_json", _fake_post(rows))
    monkeypatch.setenv("GEMINI_API_KEY", "x")
    monkeypatch.setenv("GROQ_API_KEY", "y")
    for fn, fam in ((ai.read_gemini, "gemini"), (ai.read_groq, "groq")):
        text, spans, eng = fn(Image.new("RGB", (100, 100), "white"))
        assert text == "HEMOGLOBIN  11.5  g/dl  11.0-16.0" and eng.startswith(fam + ":")
        assert all(s[2] == ai.VOTE_CONFIDENCE for s in spans)


def test_ai_vote_confirms_an_unsure_local_reading_but_never_authors_one():
    from spasht.ingest import vision_llm as ai
    main = _read(ROWS, 0.55, "rapidocr")                        # unsure local read
    t, sp, eng = ai.rows_to_read([{"test": "Haemoglobin", "value": "11.5", "unit": "g/dL", "range": "12.0 - 15.0"},
                                  {"test": "Potassium", "value": "4.1", "unit": "mmol/L", "range": "3.5-5.1"}],
                                 "gemini:test")
    r = analyze_ingested(_doc(main, {"text": t, "spans": sp, "engine": eng, "image": None}))
    hb = next(l for l in r.labs if l.glossary_id == "hb")
    assert hb.cross_checked and not hb.needs_user_confirm      # Gemini agreed with RapidOCR: shown
    k = next(l for l in r.labs if l.glossary_id == "k")
    assert k.needs_user_confirm                                # only the model saw it: you check it
    assert "Google Gemini" in r.ocr_readers


def test_ai_disagreement_cannot_overturn_a_confident_local_reading():
    from spasht.ingest import vision_llm as ai
    main = _read(ROWS, 0.95, "rapidocr")
    t, sp, eng = ai.rows_to_read([{"test": "Haemoglobin", "value": "17.5", "unit": "g/dL"}], "groq:test")
    r = analyze_ingested(_doc(main, {"text": t, "spans": sp, "engine": eng, "image": None}))
    hb = next(l for l in r.labs if l.glossary_id == "hb")
    assert hb.value == 11.5 and not hb.needs_user_confirm


def test_photo_is_redacted_before_any_cloud_upload():
    from spasht.ingest import vision_llm as ai
    img = Image.new("RGB", (400, 60), "white")
    text = "Name : Ramesh Kumar\nHb 11.5"
    spans = [(0, 4, .9, 0, (0, 0, 40, 20)), (7, 13, .9, 0, (60, 0, 60, 20)), (14, 19, .9, 0, (130, 0, 50, 20)),
             (20, 22, .9, 0, (200, 0, 20, 20)), (23, 27, .9, 0, (230, 0, 40, 20))]
    out = ai.redact(img, text, spans)
    assert out.getpixel((90, 10)) == (0, 0, 0)        # the name is painted over
    assert out.getpixel((250, 10)) == (255, 255, 255) # the value is not


def test_surya_table_blocks_become_aligned_rows_and_votes():
    from types import SimpleNamespace as B
    from spasht.ingest import surya_reader as sr
    blocks = [B(reading_order=1, label="Table", html="<table><tr><th>Test</th><th>Result</th><th>Unit</th><th>Range"
                "<tr><td>Haemoglobin<td>11.5<td>g/dL<td>12.0 - 15.0</tr><tr><td>Sodium<td>142<td>mmol/L<td>135 - 145"
                "</table>", bbox=[10, 100, 610, 300], skipped=False, error=False),
              B(reading_order=0, label="Text", html="<p>TRINITY HOSPITAL</p>", bbox=[0, 0, 300, 40],
                skipped=False, error=False),
              B(reading_order=2, label="Picture", html="", bbox=[0, 0, 1, 1], skipped=True, error=False)]
    text, spans = sr.blocks_to_read(blocks)
    assert text.split("\n") == ["TRINITY HOSPITAL", "Test  Result  Unit  Range",
                                "Haemoglobin  11.5  g/dL  12.0 - 15.0", "Sodium  142  mmol/L  135 - 145"]
    assert all(s[2] == sr.VOTE_CONFIDENCE for s in spans) and spans[-1][4] == (10, 100, 600, 200)
    main = _read(ROWS, 0.55, "rapidocr")
    r = analyze_ingested(_doc(main, {"text": text, "spans": spans, "engine": "surya:2.5", "image": None}))
    assert all(l.cross_checked and not l.needs_user_confirm for l in r.labs)
    assert "Surya 2.5" in r.ocr_readers


def test_surya_is_off_unless_switched_on(monkeypatch):
    from spasht.ingest import surya_reader as sr
    monkeypatch.delenv("SPASHT_SURYA", raising=False)
    assert not sr.available()
