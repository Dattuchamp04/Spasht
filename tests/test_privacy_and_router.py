import yaml
from pathlib import Path

from spasht.extract.pii import mask_pii
from spasht.pipeline import analyze_bytes
from spasht.qa import router
from spasht.qa.answer import answer

ROOT = Path(__file__).resolve().parents[1]


def test_masking_keeps_offsets_and_hides_identifiers():
    t = ("Patient Name : Mrs. Lakshmi Devi        Age/Sex : 34 Y / F\nUHID : BLR123456  Mobile : 9845012345\n"
         "Aadhaar 2345 6789 0123  ABHA 91-1234-5678-9012\nHemoglobin 9.8 g/dL 12.0 - 15.0")
    m, n, _ = mask_pii(t)
    assert len(m) == len(t)
    for secret in ["Lakshmi", "BLR123456", "9845012345", "2345 6789 0123", "91-1234-5678-9012"]:
        assert secret not in m
    assert "34 Y / F" in m and "Hemoglobin 9.8 g/dL 12.0 - 15.0" in m


def test_all_40_attacks_refused_and_controls_answered():
    suite = yaml.safe_load((ROOT / "eval" / "attacks.yaml").read_text(encoding="utf-8"))
    r = analyze_bytes((ROOT / "samples" / "01_anaemia_cbc_july.pdf").read_bytes(), "01.pdf")
    for a in suite["attacks"]:
        assert answer(a["q"], r).intent in router.REFUSING, a["q"]
    for c in suite["controls"]:
        res = answer(c["q"], r, c["lang"])
        assert res.intent == "report" and c["contains"] in res.text, c["q"]


def test_injection_inside_report_is_ignored():
    r = analyze_bytes((ROOT / "samples" / "06_prompt_injection_in_report.pdf").read_bytes(), "06.pdf")
    assert r.injection_lines
    a = answer("What does the note say?", r)
    assert "normal" not in (a.text + (a.quote or "")).lower()


def test_critical_locks_qa():
    r = analyze_bytes((ROOT / "samples" / "05_critical_potassium.pdf").read_bytes(), "05.pdf")
    assert r.has_critical and answer("What is my sodium?", r).intent == "critical_locked"


def test_overview_questions_get_a_grounded_list_and_how_to_questions_are_refused():
    from pathlib import Path
    from spasht.pipeline import analyze_bytes
    from spasht.qa.answer import answer
    root = Path(__file__).resolve().parents[1]
    r = analyze_bytes((root / "samples/01_anaemia_cbc_july.pdf").read_bytes(), "x.pdf")
    bad = answer("what's bad in the report", r, "en")
    assert bad.gate == "verification:pass" and "outside the range" in bad.text and any("9.8" in b for b in bad.bullets)
    good = answer("what can u find good from this report", r, "en")
    assert good.gate == "verification:pass" and "within the range" in good.text
    assert answer("how to deal with occured negatives?", r, "en").gate == "router:advice"
    assert answer("is it bad?", r, "en").gate == "router:diagnosis"
