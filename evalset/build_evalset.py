"""Build the 50-report labelled eval set: 30 clean PDFs, 15 phone photos, 5 awful photos.
All synthetic; labels are exact because the generator wrote the reports.
Run: python evalset/build_evalset.py"""
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from spasht.synth import build, random_spec, to_pdf, to_image  # noqa: E402

OUT = Path(__file__).resolve().parent / "reports"
OUT.mkdir(exist_ok=True)
layouts = ["tabular", "colon", "govt_phc"]
index = []
for i in range(50):
    spec = random_spec(seed=1000 + i, layout=layouts[i % 3])
    text, labels = build(spec)
    if i < 30:
        name, data, kind = f"r{i:02d}.pdf", to_pdf(text), "clean_pdf"
    elif i < 45:
        name, data, kind = f"r{i:02d}.jpg", to_image(text, degrade=1 + (i % 2), seed=i), "phone_photo"
    else:
        name, data, kind = f"r{i:02d}.jpg", to_image(text, degrade=3, seed=i), "awful_photo"
    (OUT / name).write_bytes(data)
    index.append({"file": name, "kind": kind, "layout": spec.layout, "sex": spec.sex, "age": spec.age,
                  "date": spec.date, "labels": labels, "source_text": text})
(Path(__file__).resolve().parent / "labels.json").write_text(json.dumps(index, ensure_ascii=False, indent=1),
                                                             encoding="utf-8")
print(f"wrote {len(index)} reports; {sum(len(x['labels']) for x in index)} labelled lab values")
