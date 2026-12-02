from spasht.glossary import load
from spasht.extract.labs import parse_labs, assess
from spasht.record import Subject

G = load()


def labs(text, sex="female"):
    out = parse_labs(text, G)
    for l in out:
        assess(l, G, Subject(sex=sex, age_years=40))
    return out


def test_four_layouts():
    for line in ["Hemoglobin                9.8   L    g/dL       12.0 - 15.0",
                 "Haemoglobin (Hb) : 9.8 g/dL (12.0-15.0)",
                 "Hb 9.8 12-15 gm%",
                 "हीमोग्लोबिन / Hemoglobin 9.8 g/dL 12.0 - 15.0"]:
        (l,) = labs(line)
        assert (l.glossary_id, l.value, l.flag) == ("hb", 9.8, "low"), line


def test_indian_number_grouping_and_lakhs():
    a, b = labs("Platelet Count 1,20,000 /cumm 1,50,000 - 4,10,000\nPlatelets 1.2 lakhs/cumm 1.5 - 4.5")
    assert a.value == 120000 and a.flag == "low"
    assert b.value == 1.2 and b.unit == "lakhs/cumm" and b.flag == "low"


def test_one_sided_ranges():
    tc, hdl = labs("Total Cholesterol 245 mg/dL <200\nHDL Cholesterol 38 mg/dL >40")
    assert tc.flag == "high" and tc.ref_kind == "upper"
    assert hdl.flag == "low" and hdl.ref_kind == "lower"


def test_spans_point_at_the_value():
    text = "x\nTSH 5.6 µIU/mL 0.27 - 4.20"
    (l,) = parse_labs(text, G)
    assert text[l.value_span[0]:l.value_span[1]] == "5.6"
    assert text[l.range_span[0]:l.range_span[1]] == "0.27 - 4.20"


def test_ocr_letter_in_number_is_held():
    (l,) = labs("SGPT (ALT) 4O U/L 0 - 40")
    assert l.value == 40 and l.needs_user_confirm and "ocr_character_substitution" in l.confirm_reasons


def test_impossible_value_is_held_and_cannot_be_confirmed():
    (l,) = labs("Hemoglobin 98 g/dL 12.0 - 15.0")
    assert l.needs_user_confirm and "implausible_value" in l.confirm_reasons
    l.value_source = "user_confirmed"
    assess(l, G, Subject(sex="female"))
    assert l.needs_user_confirm


def test_unusual_value_is_held_but_confirmable():
    (l,) = labs("Serum Creatinine 14 mg/dL 0.6 - 1.1")
    assert "unusual_value" in l.confirm_reasons
    l.value_source = "user_confirmed"
    assess(l, G, Subject(sex="female"))
    assert not l.needs_user_confirm


def test_sex_specific_printed_ranges():
    (f,) = labs("Creatinine 1.2 mg/dL Male: 0.7-1.3 Female: 0.6-1.1", "female")
    (m,) = labs("Creatinine 1.2 mg/dL Male: 0.7-1.3 Female: 0.6-1.1", "male")
    (u,) = labs("Creatinine 1.2 mg/dL Male: 0.7-1.3 Female: 0.6-1.1", None)
    assert (f.flag, m.flag, u.flag) == ("high", "normal", "unknown")


def test_interpretation_rows_are_not_results():
    out = labs("LIPID PROFILE\nTotal Cholesterol 180 mg/dL <200\nINTERPRETATION\nTotal Cholesterol Desirable <200\n"
               "Borderline 200-239")
    assert len(out) == 1


def test_qualified_values_not_interpreted():
    assert labs("CRP <0.5 mg/L <5") == []


def test_critical_value():
    (k,) = labs("Potassium 7.0 mmol/L 3.5-5.1")
    assert k.flag == "critical_high"


def test_glossary_default_only_with_a_real_unit():
    (a,) = labs("Vitamin D 18 ng/mL")
    (b,) = labs("Serum Iron 125")
    assert a.ref_source == "glossary_default" and a.flag == "low"
    assert b.ref_source == "none" and b.flag == "unknown"


def test_range_is_never_mistaken_for_a_missing_value():
    assert labs("Eosinophils  1 - 6  %") == []
    assert labs("Neutrophils  40 - 80") == []
    (l,) = labs("Eosinophils 4 % 1 - 6")
    assert l.value == 4


def test_glued_ocr_words_are_split_but_units_survive():
    from spasht.ingest.ocr import _split_glued
    assert _split_glued("VitaminB12") == "Vitamin B12"
    assert _split_glued("25-0HVitaminD") == "25-0H Vitamin D"
    for keep in ("mg/dL", "µIU/mL", "HbA1c", "lakhs/cumm"):
        assert _split_glued(keep) == keep
