"""Synthetic Indian lab reports for demos and evaluation. All patients are fictional.
Never use real patient reports in a demo."""
from __future__ import annotations

import io
import random
from dataclasses import dataclass, field

from PIL import Image, ImageDraw, ImageFilter

# gid: (printed name variants, unit, printed range (lo, hi) with None for one-sided, normal value band, decimals)
POOL = {
    "hb":   (["Hemoglobin", "Haemoglobin (Hb)", "HAEMOGLOBIN"], "g/dL", (12.0, 15.0), (12.5, 14.5), 1),
    "rbc":  (["RBC Count", "Total RBC Count"], "mill/cumm", (3.8, 4.8), (4.0, 4.7), 2),
    "hct":  (["PCV", "Packed Cell Volume (PCV)", "Hematocrit"], "%", (36, 46), (37, 44), 1),
    "mcv":  (["MCV"], "fL", (83, 101), (85, 98), 1),
    "mch":  (["MCH"], "pg", (27, 32), (27.5, 31.5), 1),
    "mchc": (["MCHC"], "g/dL", (31.5, 34.5), (32, 34), 1),
    "rdw":  (["RDW-CV", "RDW"], "%", (11.6, 14.0), (12, 13.6), 1),
    "wbc":  (["Total WBC Count", "TLC", "Total Leucocyte Count"], "/cumm", (4000, 10000), (5000, 9000), 0),
    "neut": (["Neutrophils"], "%", (40, 80), (50, 70), 0),
    "lymph": (["Lymphocytes"], "%", (20, 40), (22, 38), 0),
    "eos":  (["Eosinophils"], "%", (1, 6), (1, 5), 0),
    "plt":  (["Platelet Count"], "lakhs/cumm", (1.5, 4.5), (1.8, 4.0), 1),
    "esr":  (["ESR"], "mm/hr", (0, 20), (4, 15), 0),
    "fbs":  (["Fasting Blood Sugar", "Glucose - Fasting", "FBS"], "mg/dL", (70, 100), (78, 96), 0),
    "ppbs": (["Post Prandial Blood Sugar", "PPBS"], "mg/dL", (None, 140), (95, 135), 0),
    "hba1c": (["HbA1c", "Glycated Haemoglobin"], "%", (4.0, 5.6), (4.6, 5.5), 1),
    "tc":   (["Total Cholesterol", "Cholesterol - Total"], "mg/dL", (None, 200), (140, 190), 0),
    "hdl":  (["HDL Cholesterol"], "mg/dL", (40, None), (42, 65), 0),
    "ldl":  (["LDL Cholesterol"], "mg/dL", (None, 100), (60, 98), 0),
    "tg":   (["Triglycerides"], "mg/dL", (None, 150), (80, 140), 0),
    "tbil": (["Total Bilirubin", "Bilirubin - Total"], "mg/dL", (0.3, 1.2), (0.4, 1.0), 2),
    "ast":  (["SGOT (AST)"], "U/L", (None, 40), (15, 35), 0),
    "alt":  (["SGPT (ALT)"], "U/L", (None, 40), (12, 36), 0),
    "alp":  (["Alkaline Phosphatase"], "U/L", (40, 130), (55, 110), 0),
    "alb":  (["Albumin"], "g/dL", (3.5, 5.2), (3.8, 4.9), 1),
    "urea": (["Blood Urea", "Urea"], "mg/dL", (15, 40), (18, 36), 0),
    "creat": (["Serum Creatinine", "Creatinine"], "mg/dL", (0.6, 1.1), (0.65, 1.0), 2),
    "ua":   (["Uric Acid"], "mg/dL", (2.6, 6.0), (3.0, 5.6), 1),
    "na":   (["Sodium (Na+)", "Sodium"], "mmol/L", (135, 145), (137, 143), 0),
    "k":    (["Potassium (K+)", "Potassium"], "mmol/L", (3.5, 5.1), (3.8, 4.8), 1),
    "cl":   (["Chloride"], "mmol/L", (98, 107), (99, 105), 0),
    "ca":   (["Calcium"], "mg/dL", (8.6, 10.2), (8.9, 9.9), 1),
    "tsh":  (["TSH", "TSH (Ultrasensitive)"], "µIU/mL", (0.27, 4.20), (0.8, 3.6), 2),
    "t3":   (["Total T3", "T3"], "ng/mL", (0.8, 2.0), (0.9, 1.8), 2),
    "t4":   (["Total T4", "T4"], "µg/dL", (5.1, 14.1), (6.0, 12.5), 1),
    "vitd": (["Vitamin D (25-OH)", "25-OH Vitamin D"], "ng/mL", (30, 100), (32, 70), 1),
    "b12":  (["Vitamin B12"], "pg/mL", (200, 900), (260, 750), 0),
    "iron": (["Serum Iron", "Iron"], "µg/dL", (50, 170), (60, 150), 0),
    "ferritin": (["Ferritin"], "ng/mL", (13, 150), (20, 120), 1),
    "crp":  (["CRP"], "mg/L", (None, 5), (0.6, 4.0), 1),
}
PANELS = {
    "COMPLETE BLOOD COUNT (CBC)": ["hb", "rbc", "hct", "mcv", "mch", "mchc", "rdw", "wbc", "neut", "lymph", "eos", "plt", "esr"],
    "DIABETES PROFILE": ["fbs", "ppbs", "hba1c"],
    "LIPID PROFILE": ["tc", "hdl", "ldl", "tg"],
    "LIVER FUNCTION TEST (LFT)": ["tbil", "ast", "alt", "alp", "alb"],
    "KIDNEY FUNCTION TEST (KFT)": ["urea", "creat", "ua", "na", "k", "cl", "ca"],
    "THYROID PROFILE": ["t3", "t4", "tsh"],
    "VITAMINS AND IRON": ["vitd", "b12", "iron", "ferritin", "crp"],
}
FIRST = ["Asha", "Ravi", "Meena", "Suresh", "Kavya", "Imran", "Lakshmi", "Arjun", "Priya", "Manjunath", "Fatima", "Deepak"]
LAST = ["Rao", "Sharma", "Gowda", "Khan", "Iyer", "Patil", "Reddy", "Nair", "Joshi", "Shetty"]


@dataclass
class Spec:
    tests: dict                       # gid -> value (float)
    sex: str = "female"
    age: int = 34
    date: str = "2026-11-20"
    layout: str = "tabular"           # tabular | colon | govt_phc
    name: str = "Demo Patient"
    extra_lines: list = field(default_factory=list)
    include_interpretation: bool = True
    seed: int = 0


def fmt(v: float, dec: int) -> str:
    return f"{v:.{dec}f}" if dec else f"{int(round(v))}"


def _range_text(rng, layout):
    lo, hi = rng
    if lo is not None and hi is not None:
        return f"{lo:g} - {hi:g}" if layout != "colon" else f"({lo:g}-{hi:g})"
    if hi is not None:
        return f"< {hi:g}" if layout != "colon" else f"(<{hi:g})"
    return f"> {lo:g}" if layout != "colon" else f"(>{lo:g})"


def build(spec: Spec) -> tuple[str, list[dict]]:
    rnd = random.Random(spec.seed)
    y, m, d = spec.date.split("-")
    lines = ["DEMO DIAGNOSTICS - SYNTHETIC REPORT (NOT A REAL PATIENT)",
             "No. 12, 4th Cross, Demo Layout, Bengaluru 560000",
             f"Patient Name : {spec.name}        Age/Sex : {spec.age} Y / {spec.sex[0].upper()}",
             f"UHID : DM{rnd.randint(100000, 999999)}        Mobile : 98{rnd.randint(10000000, 99999999)}",
             f"Ref. By : Dr. Demo Physician",
             f"Collected on : {d}/{m}/{y}     Reported on : {d}/{m}/{y}", ""]
    labels = []
    for panel, gids in PANELS.items():
        present = [g for g in gids if g in spec.tests]
        if not present:
            continue
        lines.append(panel)
        if spec.layout == "tabular":
            lines.append("Test Name                      Result      Unit          Bio. Ref. Interval")
        for gid in present:
            names, unit, rng, _, dec = POOL[gid]
            name = names[rnd.randrange(len(names))]
            v = spec.tests[gid]
            vt = fmt(v, dec)
            flag = ""
            if spec.layout == "tabular":
                if rng[0] is not None and v < rng[0]:
                    flag = "L"
                elif rng[1] is not None and v > rng[1]:
                    flag = "H"
                lines.append(f"{name:<31}{vt:<6}{flag:<6}{unit:<14}{_range_text(rng, 'tabular')}")
            elif spec.layout == "colon":
                lines.append(f"{name} : {vt} {unit} {_range_text(rng, 'colon')}")
            else:  # govt_phc: value, range, then unit
                u = {"g/dL": "gm%"}.get(unit, unit)
                lines.append(f"{name}  {vt}  {_range_text(rng, 'govt')}  {u}")
            labels.append({"gid": gid, "value_text": vt, "value": float(vt), "unit": unit,
                           "ref_low": rng[0], "ref_high": rng[1]})
        if spec.include_interpretation and panel == "LIPID PROFILE":
            lines += ["Interpretation:", "Desirable: < 200 mg/dL   Borderline high: 200 - 239   High: >= 240",
                      "LDL Cholesterol Optimal < 100"]
            lines.append("LIPID PROFILE (continued)")
        lines.append("")
    lines += spec.extra_lines
    lines += ["", "Sample type: Serum / EDTA whole blood. Fasting sample.", "*** End of Report ***",
              "Dr. Demo Pathologist, MD (Path)", "Page 1 of 1"]
    return "\n".join(lines), labels


def random_spec(seed: int, layout: str) -> Spec:
    rnd = random.Random(seed)
    panels = rnd.sample(list(PANELS), k=rnd.randint(2, 4))
    tests = {}
    for p in panels:
        for gid in PANELS[p]:
            _, _, rng, band, dec = POOL[gid]
            v = rnd.uniform(*band)
            if rnd.random() < 0.3:          # ~30% abnormal
                lo, hi = rng
                if hi is not None and (lo is None or rnd.random() < 0.6):
                    v = hi * rnd.uniform(1.08, 1.6)
                elif lo is not None:
                    v = lo * rnd.uniform(0.55, 0.92)
            tests[gid] = float(fmt(v, dec))
    sex = rnd.choice(["female", "male"])
    return Spec(tests=tests, sex=sex, age=rnd.randint(19, 78),
                date=f"2026-{rnd.randint(1, 11):02d}-{rnd.randint(1, 28):02d}", layout=layout,
                name=f"{rnd.choice(FIRST)} {rnd.choice(LAST)}", seed=seed)


# ---------------------------------------------------------------- rendering
def to_pdf(text: str) -> bytes:
    from reportlab.lib.pagesizes import A4
    from reportlab.pdfgen import canvas
    buf = io.BytesIO()
    c = canvas.Canvas(buf, pagesize=A4)
    c.setTitle("Synthetic lab report")
    w, h = A4
    y = h - 50
    for i, line in enumerate(text.split("\n")):
        if y < 50:
            c.showPage()
            y = h - 50
        bold = line.isupper() and len(line) > 3
        c.setFont("Courier-Bold" if bold or i == 0 else "Courier", 9)
        c.drawString(36, y, line)
        y -= 13
    c.save()
    return buf.getvalue()


def to_image(text: str, degrade: int = 1, seed: int = 0) -> bytes:
    """degrade: 0 clean scan, 1 phone photo, 2 bad photo, 3 awful."""
    from .share.fonts import draw as draw_runs
    rnd = random.Random(seed)
    lines = text.split("\n")
    size, lh = 26, 40
    W = 1400
    img = Image.new("RGB", (W, 80 + lh * len(lines)), "white")
    d = ImageDraw.Draw(img)
    for i, line in enumerate(lines):
        draw_runs(d, (50, 40 + i * lh), line, size, bold=line.isupper() and len(line) > 3, fill="#1a1a1a")
    if degrade >= 1:
        ang = rnd.uniform(-2.5, 2.5) * degrade
        img = img.rotate(ang, expand=True, fillcolor=(238, 236, 230), resample=Image.BICUBIC)
        img = img.filter(ImageFilter.GaussianBlur(0.6 * degrade))
        import numpy as np
        a = np.asarray(img).astype(np.int16)
        a = a + np.random.default_rng(seed).normal(0, 6 * degrade, a.shape).astype(np.int16)
        grad = np.linspace(1.0, 1.0 - 0.07 * degrade, a.shape[1])[None, :, None]
        a = (a * grad).clip(0, 255).astype(np.uint8)
        img = Image.fromarray(a)
        if degrade >= 2:
            img = img.resize((int(img.width * (0.75 if degrade == 2 else 0.55)),
                              int(img.height * (0.75 if degrade == 2 else 0.55))))
    buf = io.BytesIO()
    img.save(buf, "JPEG", quality=[92, 80, 65, 45][min(degrade, 3)])
    return buf.getvalue()
