"""Several OCR readers on one photo: agreement, disagreement, gap-filling, and the OCR.space adapter."""
from pathlib import Path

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
