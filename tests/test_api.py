"""The FastAPI backend used by the Next.js web app."""
from pathlib import Path

import pytest

fastapi = pytest.importorskip("fastapi")
from fastapi.testclient import TestClient  # noqa: E402

from api.main import app  # noqa: E402

ROOT = Path(__file__).resolve().parents[1]
client = TestClient(app)


def test_health_and_samples():
    assert client.get("/api/health").json()["ok"]
    assert "01_anaemia_cbc_july.pdf" in client.get("/api/samples").json()


def test_analyze_render_ask_confirm_and_outputs():
    with open(ROOT / "samples/01_anaemia_cbc_july.pdf", "rb") as f:
        v = client.post("/api/analyze", files={"file": ("r.pdf", f, "application/pdf")}, data={"lang": "en"}).json()
    sid = v["id"]
    assert v["counts"]["outside"] >= 10 and v["labs"][0]["loinc"] == "718-7" and v["insights"]
    assert v["safety"]["sentences_withheld"] == 0
    kn = client.get(f"/api/report/{sid}?lang=kn").json()
    assert kn["lang"] == "kn" and [l["value_text"] for l in kn["labs"]] == [l["value_text"] for l in v["labs"]]
    a = client.post(f"/api/report/{sid}/ask", json={"question": "what's bad in the report"}).json()
    assert "outside the range" in a["text"]
    assert client.post(f"/api/report/{sid}/ask", json={"question": "how many iron tablets"}).json()["gate"] == "router:dosage"
    assert client.get(f"/api/report/{sid}/card.png").headers["content-type"] == "image/png"
    assert client.get(f"/api/report/{sid}/doctor.pdf").content[:4] == b"%PDF"
    assert client.post(f"/api/report/{sid}/confirm", json={"corrections": {}, "lang": "hi"}).json()["lang"] == "hi"
    assert client.delete(f"/api/report/{sid}").json()["forgotten"]
    assert client.get(f"/api/report/{sid}").status_code == 404


def test_photo_sample_with_confirm_flow_and_crops():
    v = client.post("/api/samples/08_ocr_misreads_photo.jpg").json()
    pending = [l for l in v["labs"] if l["needs_confirm"]]
    assert pending and v["has_photo"]
    i = pending[0]["index"]
    if pending[0]["has_crop"]:
        assert client.get(f"/api/report/{v['id']}/crop/{i}.png").status_code == 200
    assert client.get(f"/api/report/{v['id']}/overlay.png").status_code == 200
    fixed = client.post(f"/api/report/{v['id']}/confirm",
                        json={"corrections": {str(l["index"]): l["value_text"] for l in pending}}).json()
    assert fixed["counts"]["confirm"] <= len([l for l in pending if "implausible_value" in l["confirm_reasons"]])


def test_bad_input_is_rejected_cleanly():
    assert client.post("/api/analyze", data={"lang": "en"}).status_code == 400
    assert client.post("/api/analyze", data={"text": "hello world", "lang": "en"}).status_code == 422
    assert client.post("/api/analyze", data={"text": "Hb 9 g/dL 12-15", "lang": "xx"}).status_code == 400
    assert client.get("/api/report/nope").status_code == 404


def test_urgency_comes_only_from_printed_flags_and_ui_strings_cover_every_language():
    crit = client.post("/api/samples/05_critical_potassium.pdf").json()
    assert crit["urgency"] == "today"
    v = client.post("/api/samples/01_anaemia_cbc_july.pdf").json()
    assert v["urgency"] == "visit" and v["report_date_iso"]
    for lang in v["languages"]:
        u = client.get(f"/api/ui?lang={lang}").json()
        assert u["ui"]["urgency_today"] and u["chat"]["greet"]
