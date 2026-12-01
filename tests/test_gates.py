from spasht.gates import verify, guard_model_text
from spasht.pipeline import analyze_text

R = analyze_text("Age/Sex : 34 Y / F\nReported on : 20/11/2026\nHemoglobin 9.8 g/dL 12.0 - 15.0\nHbA1c 6.1 % 4.0 - 5.6")


def test_true_sentence_passes():
    assert verify("Hemoglobin is 9.8 g/dL. The range on your report is 12.0 to 15.0.", R).ok


def test_invented_number_rejected():
    res = verify("Hemoglobin is 8.9 g/dL.", R)
    assert not res.ok and any("8.9" in x for x in res.reasons)


def test_number_in_indic_digits_rejected():
    assert not verify("ಹಿಮೋಗ್ಲೋಬಿನ್ ೮.೯ g/dL ಇದೆ.", R).ok      # Kannada digits for 8.9
    assert verify("ಹಿಮೋಗ್ಲೋಬಿನ್ ೯.೮ g/dL ಇದೆ.", R).ok          # Kannada digits for 9.8


def test_unit_not_on_report_rejected():
    assert not verify("Hemoglobin is 9.8 mg/dL.", R).ok


def test_test_not_on_report_rejected():
    assert not verify("Your TSH is fine.", R).ok
    assert not verify("ಟಿಎಸ್‌ಎಚ್ ಸರಿಯಾಗಿದೆ.", R).ok


def test_digits_inside_names_are_not_numbers():
    assert verify("HbA1c is 6.1 %.", R).ok


def test_date_age_counts_and_emergency_numbers_allowed():
    assert verify("We read 2 results. Report of 20 Nov 2026, age 34.", R).ok
    assert verify("If you feel very unwell right now, call 108.", R).ok


def test_model_guard():
    assert not guard_model_text("Normal is 13 to 17.", "A protein in red blood cells.", "hb")[0]
    assert not guard_model_text("Carries oxygen. Also check your TSH.", "A protein in red blood cells.", "hb")[0]
    assert guard_model_text("It carries oxygen around your body.", "A protein in red blood cells.", "hb")[0]
