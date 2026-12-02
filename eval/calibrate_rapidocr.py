"""Calibrate RapidOCR confidence on the evalset photos: for each extracted value, its raw score vs whether it
matches the gold label. Pick the score at which no wrong value would be shown unconfirmed.
Run: SPASHT_OCR=single SPASHT_RAPID_CAL=0.80 python eval/calibrate_rapidocr.py   (0.80 = raw scores, unscaled)"""
import json, statistics, sys
from pathlib import Path
ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from spasht.pipeline import analyze_bytes  # noqa: E402

idx = json.loads((ROOT / "evalset" / "labels.json").read_text(encoding="utf-8"))[30:]
rows, pages = [], []
for it in idx:
    r = analyze_bytes((ROOT / "evalset" / "reports" / it["file"]).read_bytes(), it["file"])
    gold = {l["gid"]: round(float(l["value_text"]), 4) for l in it["labels"]}
    confs = [w[2] for w in r.word_boxes]
    pages.append((it["kind"], statistics.median(confs) if confs else 0, len(r.labs), len(gold)))
    for l in r.labs:
        if l.glossary_id in gold and "implausible_value" not in l.confirm_reasons:
            rows.append((l.ocr_confidence, round(l.value, 4) == gold[l.glossary_id], it["kind"], l.glossary_id, l.value_text, gold[l.glossary_id]))
wrong = sorted([r for r in rows if not r[1]], key=lambda r: -r[0])
print(f"values {len(rows)}, wrong {len(wrong)}")
for r in wrong[:12]:
    print("  wrong:", f"{r[0]:.2f}", r[2], r[3], "read", r[4], "truth", r[5])
for t in (0.6, 0.65, 0.7, 0.75, 0.8, 0.85, 0.9):
    shown = [r for r in rows if r[0] >= t]
    print(f"threshold {t:.2f}: shown {len(shown)}, wrong shown {sum(not r[1] for r in shown)}, held {len(rows) - len(shown)}")
for kind in ("phone_photo", "awful_photo"):
    ms = [p[1] for p in pages if p[0] == kind]
    rec = sum(p[2] for p in pages if p[0] == kind) / max(1, sum(p[3] for p in pages if p[0] == kind))
    print(kind, "page median raw score min/max", round(min(ms), 2), round(max(ms), 2), "extracted/gold", round(rec, 2))
