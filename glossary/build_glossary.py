"""Builds glossary/bharat_lab_glossary.json - the Bharat Lab Glossary.

Run:  python glossary/build_glossary.py

Every definition says what a test MEASURES. None says what a result MEANS for a
person's health: that is the doctor's job, and the product refuses to do it.
Definitions contain no digits (enforced below and in tests).
"""
import json
import re
from pathlib import Path
from urllib.parse import quote_plus

OUT = Path(__file__).with_name("bharat_lab_glossary.json")

def src(q):
    return {"name": "MedlinePlus (U.S. National Library of Medicine)",
            "url": "https://vsearch.nlm.nih.gov/vivisimo/cgi-bin/query-meta?v%3Aproject=medlineplus"
                   "&v%3Asources=medlineplus-bundle&query=" + quote_plus(q)}

N = None
# Unit families (display variant -> factor to canonical unit)
GDL   = {"g/dL": 1, "gm/dL": 1, "gm/dl": 1, "g/dl": 1, "g%": 1, "gm%": 1, "gms%": 1, "g/L": 0.1}
MGDL  = {"mg/dL": 1, "mg/dl": 1}
PCT   = {"%": 1}
UL_ENZ= {"U/L": 1, "IU/L": 1, "u/l": 1}
PERUL = {"/cumm": 1, "/cu mm": 1, "cells/cumm": 1, "/µL": 1, "/uL": 1, "cells/µL": 1,
         "10^3/µL": 1000, "x10^3/µL": 1000, "10³/µL": 1000, "10^9/L": 1000, "x10^9/L": 1000, "thou/µL": 1000}
MILL  = {"million/cumm": 1, "mill/cumm": 1, "millions/cumm": 1, "10^6/µL": 1, "x10^6/µL": 1, "10^12/L": 1}
PLT   = dict(PERUL, **{"lakhs/cumm": 100000, "lakh/cumm": 100000, "lakhs/cu mm": 100000})
MMOL  = {"mmol/L": 1, "mEq/L": 1, "mmol/l": 1}

T = []  # lab tests
def test(id, cat, names, aliases, canon, units, plaus, ranges, critical, what, q):
    T.append(dict(id=id, kind="lab_test", category=cat,
                  name=dict(zip(("en", "kn", "hi"), names)), aliases=aliases,
                  canonical_unit=canon, units=units, plausible=list(plaus),
                  ranges={k: list(v) for k, v in ranges.items()},
                  critical=critical or {}, what=dict(zip(("en", "kn", "hi"), what)), source=src(q)))

# ---------------------------------------------------------------- blood count
test("hb", "blood_count", ("Hemoglobin", "ಹಿಮೋಗ್ಲೋಬಿನ್", "हीमोग्लोबिन"),
     ["hemoglobin", "haemoglobin", "hb", "hgb", "hemoglobin (hb)", "haemoglobin (hb)", "hb%"],
     "g/dL", GDL, (2, 25), {"male": (13.0, 17.0), "female": (12.0, 15.0)}, {"low": 7.0, "high": 20.0},
     ("A protein in red blood cells that carries oxygen from your lungs to the rest of your body.",
      "ಕೆಂಪು ರಕ್ತ ಕಣಗಳಲ್ಲಿರುವ ಒಂದು ಪ್ರೋಟೀನ್. ಇದು ಶ್ವಾಸಕೋಶದಿಂದ ದೇಹದ ಎಲ್ಲಾ ಭಾಗಗಳಿಗೆ ಆಮ್ಲಜನಕವನ್ನು ಸಾಗಿಸುತ್ತದೆ.",
      "लाल रक्त कोशिकाओं में मौजूद एक प्रोटीन, जो फेफड़ों से पूरे शरीर तक ऑक्सीजन पहुँचाता है।"), "hemoglobin test")
test("rbc", "blood_count", ("RBC Count", "ಕೆಂಪು ರಕ್ತ ಕಣಗಳ ಸಂಖ್ಯೆ", "लाल रक्त कोशिका गिनती"),
     ["rbc count", "rbc", "red blood cell count", "red blood cells", "red blood cells (rbc)", "red cells", "total rbc count", "red cell count", "erythrocyte count", "r.b.c. count"],
     "million/cumm", MILL, (0.5, 9), {"male": (4.5, 5.5), "female": (3.8, 4.8)}, None,
     ("The number of red blood cells in a small amount of your blood. These cells carry oxygen.",
      "ನಿಮ್ಮ ರಕ್ತದ ಸ್ವಲ್ಪ ಪ್ರಮಾಣದಲ್ಲಿರುವ ಕೆಂಪು ರಕ್ತ ಕಣಗಳ ಸಂಖ್ಯೆ. ಈ ಕಣಗಳು ಆಮ್ಲಜನಕವನ್ನು ಸಾಗಿಸುತ್ತವೆ.",
      "आपके खून की थोड़ी मात्रा में लाल रक्त कोशिकाओं की गिनती। ये कोशिकाएँ ऑक्सीजन ले जाती हैं।"), "red blood cell count")
test("hct", "blood_count", ("Hematocrit", "ಹಿಮಟೋಕ್ರಿಟ್", "हीमेटोक्रिट"),
     ["hematocrit", "haematocrit", "pcv", "packed cell volume", "hct", "packed cell volume (pcv)", "pcv (hematocrit)"],
     "%", PCT, (8, 75), {"male": (40, 50), "female": (36, 46)}, None,
     ("How much of your blood is made up of red blood cells, shown as a percentage.",
      "ನಿಮ್ಮ ರಕ್ತದಲ್ಲಿ ಕೆಂಪು ರಕ್ತ ಕಣಗಳು ಎಷ್ಟು ಭಾಗ ಇವೆ ಎಂಬುದನ್ನು ಶೇಕಡಾವಾರು ರೂಪದಲ್ಲಿ ತೋರಿಸುತ್ತದೆ.",
      "आपके खून का कितना हिस्सा लाल रक्त कोशिकाओं से बना है, यह प्रतिशत में बताता है।"), "hematocrit test")
test("mcv", "blood_count", ("MCV", "ಎಂಸಿವಿ", "एमसीवी"),
     ["mcv", "mean corpuscular volume", "mean cell volume"], "fL", {"fL": 1, "fl": 1, "cu micron": 1},
     (40, 160), {"any": (83, 101)}, None,
     ("The average size of your red blood cells.", "ನಿಮ್ಮ ಕೆಂಪು ರಕ್ತ ಕಣಗಳ ಸರಾಸರಿ ಗಾತ್ರ.",
      "आपकी लाल रक्त कोशिकाओं का औसत आकार।"), "red blood cell indices")
test("mch", "blood_count", ("MCH", "ಎಂಸಿಎಚ್", "एमसीएच"),
     ["mch", "mean corpuscular hemoglobin", "mean corpuscular haemoglobin"], "pg", {"pg": 1},
     (8, 60), {"any": (27, 32)}, None,
     ("The average amount of haemoglobin inside each red blood cell.",
      "ಪ್ರತಿ ಕೆಂಪು ರಕ್ತ ಕಣದಲ್ಲಿರುವ ಹಿಮೋಗ್ಲೋಬಿನ್‌ನ ಸರಾಸರಿ ಪ್ರಮಾಣ.",
      "हर लाल रक्त कोशिका के अंदर हीमोग्लोबिन की औसत मात्रा।"), "red blood cell indices")
test("mchc", "blood_count", ("MCHC", "ಎಂಸಿಎಚ್‌ಸಿ", "एमसीएचसी"),
     ["mchc", "mean corpuscular hemoglobin concentration", "mean corpuscular haemoglobin concentration"],
     "g/dL", dict(GDL, **{"%": 1}), (15, 50), {"any": (31.5, 34.5)}, None,
     ("How concentrated the haemoglobin is inside your red blood cells.",
      "ನಿಮ್ಮ ಕೆಂಪು ರಕ್ತ ಕಣಗಳ ಒಳಗೆ ಹಿಮೋಗ್ಲೋಬಿನ್ ಎಷ್ಟು ದಟ್ಟವಾಗಿದೆ ಎಂಬುದು.",
      "आपकी लाल रक्त कोशिकाओं के अंदर हीमोग्लोबिन कितना गाढ़ा है।"), "red blood cell indices")
test("rdw", "blood_count", ("RDW", "ಆರ್‌ಡಿಡಬ್ಲ್ಯೂ", "आरडीडब्ल्यू"),
     ["rdw", "rdw-cv", "rdw cv", "red cell distribution width"], "%", PCT, (5, 40), {"any": (11.6, 14.0)}, None,
     ("How much your red blood cells vary in size. A higher number means more variation.",
      "ನಿಮ್ಮ ಕೆಂಪು ರಕ್ತ ಕಣಗಳ ಗಾತ್ರದಲ್ಲಿ ಎಷ್ಟು ವ್ಯತ್ಯಾಸವಿದೆ ಎಂಬುದು. ಸಂಖ್ಯೆ ಹೆಚ್ಚಿದ್ದರೆ ವ್ಯತ್ಯಾಸ ಹೆಚ್ಚು.",
      "आपकी लाल रक्त कोशिकाओं के आकार में कितना अंतर है। संख्या ज़्यादा हो तो अंतर ज़्यादा है।"), "red blood cell indices")
test("wbc", "blood_count", ("WBC Count", "ಬಿಳಿ ರಕ್ತ ಕಣಗಳ ಸಂಖ್ಯೆ", "श्वेत रक्त कोशिका गिनती"),
     ["wbc count", "total wbc count", "wbc", "tlc", "total leucocyte count", "total leukocyte count",
      "white blood cell count", "total count", "total leucocyte count (tlc)", "w.b.c. count"],
     "/cumm", PERUL, (200, 300000), {"any": (4000, 10000)}, {"low": 2000, "high": 30000},
     ("The number of white blood cells, which help your body fight infections.",
      "ಬಿಳಿ ರಕ್ತ ಕಣಗಳ ಸಂಖ್ಯೆ. ಇವು ಸೋಂಕುಗಳ ವಿರುದ್ಧ ಹೋರಾಡಲು ದೇಹಕ್ಕೆ ಸಹಾಯ ಮಾಡುತ್ತವೆ.",
      "श्वेत रक्त कोशिकाओं की गिनती। ये शरीर को संक्रमण से लड़ने में मदद करती हैं।"), "white blood count")
for gid, en, kn, hi, al, rng, w in [
    ("neut", "Neutrophils", "ನ್ಯೂಟ್ರೋಫಿಲ್ಸ್", "न्यूट्रोफिल्स", ["neutrophils", "neutrophil", "polymorphs", "neutrophils %"], (40, 80),
     ("The most common type of white blood cell. Shown as a share of all white blood cells.",
      "ಅತಿ ಹೆಚ್ಚು ಕಂಡುಬರುವ ಬಿಳಿ ರಕ್ತ ಕಣದ ವಿಧ. ಎಲ್ಲಾ ಬಿಳಿ ರಕ್ತ ಕಣಗಳಲ್ಲಿ ಇದರ ಪಾಲನ್ನು ತೋರಿಸುತ್ತದೆ.",
      "श्वेत रक्त कोशिकाओं का सबसे आम प्रकार। सभी श्वेत कोशिकाओं में इसका हिस्सा दिखाया जाता है।")),
    ("lymph", "Lymphocytes", "ಲಿಂಫೋಸೈಟ್ಸ್", "लिम्फोसाइट्स", ["lymphocytes", "lymphocyte", "lymphocytes %"], (20, 40),
     ("A type of white blood cell that is part of your immune system. Shown as a share of all white blood cells.",
      "ರೋಗನಿರೋಧಕ ವ್ಯವಸ್ಥೆಯ ಭಾಗವಾಗಿರುವ ಒಂದು ಬಗೆಯ ಬಿಳಿ ರಕ್ತ ಕಣ. ಎಲ್ಲಾ ಬಿಳಿ ರಕ್ತ ಕಣಗಳಲ್ಲಿ ಇದರ ಪಾಲನ್ನು ತೋರಿಸುತ್ತದೆ.",
      "श्वेत रक्त कोशिका का एक प्रकार, जो रोग-प्रतिरोधक तंत्र का हिस्सा है। सभी श्वेत कोशिकाओं में इसका हिस्सा दिखाया जाता है।")),
    ("mono", "Monocytes", "ಮೊನೊಸೈಟ್ಸ್", "मोनोसाइट्स", ["monocytes", "monocyte", "monocytes %"], (2, 10),
     ("A type of white blood cell that helps clear germs and dead cells.",
      "ರೋಗಾಣುಗಳು ಮತ್ತು ಸತ್ತ ಕಣಗಳನ್ನು ತೆಗೆದುಹಾಕಲು ಸಹಾಯ ಮಾಡುವ ಒಂದು ಬಗೆಯ ಬಿಳಿ ರಕ್ತ ಕಣ.",
      "श्वेत रक्त कोशिका का एक प्रकार, जो कीटाणुओं और मृत कोशिकाओं को साफ़ करने में मदद करता है।")),
    ("eos", "Eosinophils", "ಇಯೊಸಿನೊಫಿಲ್ಸ್", "इओसिनोफिल्स", ["eosinophils", "eosinophil", "eosinophils %", "eosinophiles"], (1, 6),
     ("A type of white blood cell involved in allergies and some infections.",
      "ಅಲರ್ಜಿ ಮತ್ತು ಕೆಲವು ಸೋಂಕುಗಳಲ್ಲಿ ಪಾತ್ರ ವಹಿಸುವ ಒಂದು ಬಗೆಯ ಬಿಳಿ ರಕ್ತ ಕಣ.",
      "श्वेत रक्त कोशिका का एक प्रकार, जो एलर्जी और कुछ संक्रमणों से जुड़ा होता है।")),
    ("baso", "Basophils", "ಬೇಸೊಫಿಲ್ಸ್", "बेसोफिल्स", ["basophils", "basophil", "basophils %", "basophiles"], (0, 2),
     ("A rare type of white blood cell involved in allergic reactions.",
      "ಅಲರ್ಜಿ ಪ್ರತಿಕ್ರಿಯೆಗಳಲ್ಲಿ ಪಾತ್ರ ವಹಿಸುವ, ಅಪರೂಪವಾಗಿ ಕಾಣುವ ಬಿಳಿ ರಕ್ತ ಕಣ.",
      "श्वेत रक्त कोशिका का एक दुर्लभ प्रकार, जो एलर्जी की प्रतिक्रिया से जुड़ा होता है।")),
]:
    test(gid, "blood_count", (en, kn, hi), al, "%", PCT, (0, 100), {"any": rng}, None, w, "blood differential")
test("plt", "blood_count", ("Platelet Count", "ಪ್ಲೇಟ್‌ಲೆಟ್ ಸಂಖ್ಯೆ", "प्लेटलेट गिनती"),
     ["platelet count", "platelets", "plt", "platelet", "platelet count (plt)"],
     "/cumm", PLT, (1000, 3000000), {"any": (150000, 410000)}, {"low": 20000, "high": 1000000},
     ("The number of platelets, tiny cells that help your blood clot and stop bleeding.",
      "ಪ್ಲೇಟ್‌ಲೆಟ್‌ಗಳ ಸಂಖ್ಯೆ. ಇವು ರಕ್ತ ಹೆಪ್ಪುಗಟ್ಟಲು ಮತ್ತು ರಕ್ತಸ್ರಾವ ನಿಲ್ಲಲು ಸಹಾಯ ಮಾಡುವ ಸಣ್ಣ ಕಣಗಳು.",
      "प्लेटलेट्स की गिनती। ये छोटी कोशिकाएँ खून को जमने और खून बहना रोकने में मदद करती हैं।"), "platelet tests")
test("mpv", "blood_count", ("MPV", "ಎಂಪಿವಿ", "एमपीवी"), ["mpv", "mean platelet volume"], "fL", {"fL": 1, "fl": 1},
     (3, 20), {"any": (7.5, 11.5)}, None,
     ("The average size of your platelets.", "ನಿಮ್ಮ ಪ್ಲೇಟ್‌ಲೆಟ್‌ಗಳ ಸರಾಸರಿ ಗಾತ್ರ.", "आपके प्लेटलेट्स का औसत आकार।"),
     "platelet tests")
test("esr", "blood_count", ("ESR", "ಇಎಸ್‌ಆರ್", "ईएसआर"),
     ["esr", "erythrocyte sedimentation rate", "esr (westergren)", "e.s.r."], "mm/hr",
     {"mm/hr": 1, "mm/1st hr": 1, "mm in 1st hr": 1, "mm/h": 1}, (0, 160), {"male": (0, 15), "female": (0, 20)}, None,
     ("How fast red blood cells settle at the bottom of a tube in one hour. It is a general sign of inflammation.",
      "ಒಂದು ಗಂಟೆಯಲ್ಲಿ ಕೆಂಪು ರಕ್ತ ಕಣಗಳು ಕೊಳವೆಯ ತಳಕ್ಕೆ ಎಷ್ಟು ವೇಗವಾಗಿ ಇಳಿಯುತ್ತವೆ ಎಂಬುದು. ಇದು ಉರಿಯೂತದ ಸಾಮಾನ್ಯ ಸೂಚಕ.",
      "एक घंटे में लाल रक्त कोशिकाएँ नली की तली में कितनी तेज़ी से बैठती हैं। यह सूजन का एक सामान्य संकेत है।"),
     "erythrocyte sedimentation rate")
# ---------------------------------------------------------------- blood sugar
GLU = dict(MGDL, **{"mmol/L": 18.0})
test("fbs", "blood_sugar", ("Fasting Blood Sugar", "ಉಪವಾಸದ ರಕ್ತದ ಸಕ್ಕರೆ", "खाली पेट ब्लड शुगर"),
     ["fasting blood sugar", "fbs", "glucose fasting", "fasting plasma glucose", "fpg", "blood sugar fasting",
      "glucose - fasting", "plasma glucose fasting", "plasma glucose - fasting", "blood glucose fasting", "glucose (fasting)"],
     "mg/dL", GLU, (10, 1500), {"any": (70, 100)}, {"low": 50, "high": 400},
     ("The amount of sugar (glucose) in your blood after not eating for at least eight hours.",
      "ಕನಿಷ್ಠ ಎಂಟು ಗಂಟೆಗಳ ಕಾಲ ಏನನ್ನೂ ತಿನ್ನದೆ ಇದ್ದ ನಂತರ ನಿಮ್ಮ ರಕ್ತದಲ್ಲಿರುವ ಸಕ್ಕರೆ (ಗ್ಲೂಕೋಸ್) ಪ್ರಮಾಣ.",
      "कम से कम आठ घंटे कुछ न खाने के बाद आपके खून में शुगर (ग्लूकोज़) की मात्रा।"), "blood glucose test")
test("ppbs", "blood_sugar", ("Post-Prandial Blood Sugar", "ಊಟದ ನಂತರದ ರಕ್ತದ ಸಕ್ಕರೆ", "खाने के बाद ब्लड शुगर"),
     ["post prandial blood sugar", "postprandial blood sugar", "post-prandial blood sugar", "ppbs", "glucose pp",
      "glucose post prandial", "plasma glucose pp", "blood sugar pp", "plasma glucose - pp", "glucose - post prandial",
      "ppbs (2 hrs)", "blood sugar (pp)", "glucose (pp)"],
     "mg/dL", GLU, (10, 1500), {"any": (N, 140)}, {"low": 50, "high": 400},
     ("The amount of sugar in your blood about two hours after a meal.",
      "ಊಟ ಮಾಡಿದ ಸುಮಾರು ಎರಡು ಗಂಟೆಗಳ ನಂತರ ನಿಮ್ಮ ರಕ್ತದಲ್ಲಿರುವ ಸಕ್ಕರೆಯ ಪ್ರಮಾಣ.",
      "खाना खाने के लगभग दो घंटे बाद आपके खून में शुगर की मात्रा।"), "blood glucose test")
test("rbs", "blood_sugar", ("Random Blood Sugar", "ಯಾದೃಚ್ಛಿಕ ರಕ್ತದ ಸಕ್ಕರೆ", "रैंडम ब्लड शुगर"),
     ["random blood sugar", "rbs", "glucose random", "random plasma glucose", "blood sugar random", "glucose (random)"],
     "mg/dL", GLU, (10, 1500), {"any": (70, 140)}, {"low": 50, "high": 400},
     ("The amount of sugar in your blood at any time of day, whether or not you have eaten.",
      "ನೀವು ಊಟ ಮಾಡಿರಲಿ ಇಲ್ಲದಿರಲಿ, ದಿನದ ಯಾವುದೇ ಸಮಯದಲ್ಲಿ ರಕ್ತದಲ್ಲಿರುವ ಸಕ್ಕರೆಯ ಪ್ರಮಾಣ.",
      "दिन के किसी भी समय खून में शुगर की मात्रा, चाहे आपने खाना खाया हो या नहीं।"), "blood glucose test")
test("hba1c", "blood_sugar", ("HbA1c", "ಎಚ್‌ಬಿಎ1ಸಿ", "एचबीए1सी"),
     ["hba1c", "glycated hemoglobin", "glycated haemoglobin", "glycosylated hemoglobin", "glycosylated haemoglobin",
      "hb a1c", "a1c", "hba1c (glycated hemoglobin)"],
     "%", PCT, (2, 20), {"any": (4.0, 5.6)}, None,
     ("Your average blood sugar over the past two to three months.",
      "ಕಳೆದ ಎರಡರಿಂದ ಮೂರು ತಿಂಗಳ ನಿಮ್ಮ ಸರಾಸರಿ ರಕ್ತದ ಸಕ್ಕರೆ ಮಟ್ಟ.",
      "पिछले दो से तीन महीनों में आपकी औसत ब्लड शुगर।"), "hemoglobin a1c test")
# ---------------------------------------------------------------- cholesterol
CHOL = dict(MGDL, **{"mmol/L": 38.67})
test("tc", "cholesterol", ("Total Cholesterol", "ಒಟ್ಟು ಕೊಲೆಸ್ಟ್ರಾಲ್", "कुल कोलेस्ट्रॉल"),
     ["total cholesterol", "cholesterol total", "serum cholesterol", "cholesterol", "s. cholesterol",
      "cholesterol - total", "cholesterol, total"],
     "mg/dL", CHOL, (30, 1200), {"any": (N, 200)}, None,
     ("The total amount of cholesterol, a type of fat, in your blood.",
      "ನಿಮ್ಮ ರಕ್ತದಲ್ಲಿರುವ ಕೊಲೆಸ್ಟ್ರಾಲ್ ಎಂಬ ಕೊಬ್ಬಿನ ಒಟ್ಟು ಪ್ರಮಾಣ.",
      "आपके खून में कोलेस्ट्रॉल नाम की चर्बी की कुल मात्रा।"), "cholesterol levels")
test("hdl", "cholesterol", ("HDL Cholesterol", "ಎಚ್‌ಡಿಎಲ್ ಕೊಲೆಸ್ಟ್ರಾಲ್", "एचडीएल कोलेस्ट्रॉल"),
     ["hdl cholesterol", "hdl", "hdl-c", "hdl cholesterol direct", "hdl - cholesterol", "hdl-cholesterol", "cholesterol - hdl"],
     "mg/dL", CHOL, (3, 250), {"male": (40, N), "female": (50, N)}, None,
     ("Often called good cholesterol. It helps carry extra cholesterol away from your blood vessels.",
      "ಇದನ್ನು ಒಳ್ಳೆಯ ಕೊಲೆಸ್ಟ್ರಾಲ್ ಎನ್ನುತ್ತಾರೆ. ಇದು ರಕ್ತನಾಳಗಳಿಂದ ಹೆಚ್ಚುವರಿ ಕೊಲೆಸ್ಟ್ರಾಲ್ ಅನ್ನು ದೂರ ಸಾಗಿಸಲು ಸಹಾಯ ಮಾಡುತ್ತದೆ.",
      "इसे अच्छा कोलेस्ट्रॉल कहा जाता है। यह अतिरिक्त कोलेस्ट्रॉल को खून की नलियों से दूर ले जाने में मदद करता है।"),
     "hdl cholesterol")
test("ldl", "cholesterol", ("LDL Cholesterol", "ಎಲ್‌ಡಿಎಲ್ ಕೊಲೆಸ್ಟ್ರಾಲ್", "एलडीएल कोलेस्ट्रॉल"),
     ["ldl cholesterol", "ldl", "ldl-c", "ldl cholesterol direct", "ldl - cholesterol", "ldl-cholesterol",
      "cholesterol - ldl", "ldl cholesterol (calculated)"],
     "mg/dL", CHOL, (3, 800), {"any": (N, 100)}, None,
     ("Often called bad cholesterol. It can build up on the walls of blood vessels.",
      "ಇದನ್ನು ಕೆಟ್ಟ ಕೊಲೆಸ್ಟ್ರಾಲ್ ಎನ್ನುತ್ತಾರೆ. ಇದು ರಕ್ತನಾಳಗಳ ಗೋಡೆಗಳ ಮೇಲೆ ಶೇಖರವಾಗಬಹುದು.",
      "इसे खराब कोलेस्ट्रॉल कहा जाता है। यह खून की नलियों की दीवारों पर जम सकता है।"), "ldl cholesterol")
test("vldl", "cholesterol", ("VLDL Cholesterol", "ವಿಎಲ್‌ಡಿಎಲ್ ಕೊಲೆಸ್ಟ್ರಾಲ್", "वीएलडीएल कोलेस्ट्रॉल"),
     ["vldl cholesterol", "vldl", "vldl-c", "vldl - cholesterol", "cholesterol - vldl"],
     "mg/dL", CHOL, (1, 400), {"any": (2, 30)}, None,
     ("A type of cholesterol carrier that mostly carries triglycerides, another kind of fat.",
      "ಟ್ರೈಗ್ಲಿಸರೈಡ್ ಎಂಬ ಇನ್ನೊಂದು ಬಗೆಯ ಕೊಬ್ಬನ್ನು ಹೆಚ್ಚಾಗಿ ಸಾಗಿಸುವ ಕೊಲೆಸ್ಟ್ರಾಲ್ ವಾಹಕ.",
      "कोलेस्ट्रॉल ले जाने वाला एक प्रकार, जो ज़्यादातर ट्राइग्लिसराइड नाम की दूसरी चर्बी ले जाता है।"), "vldl cholesterol")
test("tg", "cholesterol", ("Triglycerides", "ಟ್ರೈಗ್ಲಿಸರೈಡ್‌ಗಳು", "ट्राइग्लिसराइड्स"),
     ["triglycerides", "triglyceride", "tg", "s. triglycerides", "serum triglycerides", "triglycerides (tg)"],
     "mg/dL", dict(MGDL, **{"mmol/L": 88.57}), (10, 6000), {"any": (N, 150)}, None,
     ("A type of fat in your blood that comes from food and is stored for energy.",
      "ಆಹಾರದಿಂದ ಬರುವ ಮತ್ತು ಶಕ್ತಿಗಾಗಿ ಶೇಖರವಾಗುವ ರಕ್ತದಲ್ಲಿನ ಒಂದು ಬಗೆಯ ಕೊಬ್ಬು.",
      "खून में एक प्रकार की चर्बी, जो खाने से आती है और ऊर्जा के लिए जमा होती है।"), "triglycerides test")
test("chol_hdl", "cholesterol", ("Cholesterol/HDL Ratio", "ಕೊಲೆಸ್ಟ್ರಾಲ್/ಎಚ್‌ಡಿಎಲ್ ಅನುಪಾತ", "कोलेस्ट्रॉल/एचडीएल अनुपात"),
     ["total cholesterol/hdl ratio", "tc/hdl ratio", "chol/hdl ratio", "cholesterol/hdl ratio", "tc / hdl ratio",
      "total cholesterol / hdl ratio", "chol/hdl"],
     "", {}, (0.5, 25), {"any": (N, 5.0)}, None,
     ("Your total cholesterol divided by your HDL cholesterol.",
      "ನಿಮ್ಮ ಒಟ್ಟು ಕೊಲೆಸ್ಟ್ರಾಲ್ ಅನ್ನು HDL ಕೊಲೆಸ್ಟ್ರಾಲ್‌ನಿಂದ ಭಾಗಿಸಿದಾಗ ಬರುವ ಅನುಪಾತ.",
      "आपके कुल कोलेस्ट्रॉल को HDL कोलेस्ट्रॉल से भाग देने पर मिलने वाला अनुपात।"), "cholesterol levels")
test("nonhdl", "cholesterol", ("Non-HDL Cholesterol", "ನಾನ್-ಎಚ್‌ಡಿಎಲ್ ಕೊಲೆಸ್ಟ್ರಾಲ್", "नॉन-एचडीएल कोलेस्ट्रॉल"),
     ["non-hdl cholesterol", "non hdl cholesterol", "non-hdl", "non hdl"], "mg/dL", CHOL, (5, 1000), {"any": (N, 130)}, None,
     ("All the cholesterol in your blood except the good HDL cholesterol.",
      "ಒಳ್ಳೆಯ HDL ಕೊಲೆಸ್ಟ್ರಾಲ್ ಹೊರತುಪಡಿಸಿ ರಕ್ತದಲ್ಲಿರುವ ಉಳಿದ ಎಲ್ಲಾ ಕೊಲೆಸ್ಟ್ರಾಲ್.",
      "अच्छे HDL कोलेस्ट्रॉल को छोड़कर खून का बाकी सारा कोलेस्ट्रॉल।"), "cholesterol levels")
# ---------------------------------------------------------------- liver
BIL = dict(MGDL, **{"µmol/L": 0.0585, "umol/L": 0.0585})
test("tbil", "liver", ("Total Bilirubin", "ಒಟ್ಟು ಬಿಲಿರುಬಿನ್", "कुल बिलीरुबिन"),
     ["total bilirubin", "bilirubin total", "bilirubin - total", "s. bilirubin total", "serum bilirubin total",
      "bilirubin, total", "bilirubin (total)"],
     "mg/dL", BIL, (0.05, 60), {"any": (0.3, 1.2)}, None,
     ("Bilirubin is a yellow substance made when old red blood cells break down. The liver clears it. This is the total amount.",
      "ಹಳೆಯ ಕೆಂಪು ರಕ್ತ ಕಣಗಳು ಒಡೆದಾಗ ಉಂಟಾಗುವ ಹಳದಿ ವಸ್ತು ಬಿಲಿರುಬಿನ್. ಯಕೃತ್ತು ಇದನ್ನು ಹೊರಹಾಕುತ್ತದೆ. ಇದು ಅದರ ಒಟ್ಟು ಪ್ರಮಾಣ.",
      "बिलीरुबिन एक पीला पदार्थ है जो पुरानी लाल रक्त कोशिकाओं के टूटने पर बनता है। लिवर इसे बाहर निकालता है। यह इसकी कुल मात्रा है।"),
     "bilirubin blood test")
test("dbil", "liver", ("Direct Bilirubin", "ನೇರ ಬಿಲಿರುಬಿನ್", "डायरेक्ट बिलीरुबिन"),
     ["direct bilirubin", "bilirubin direct", "conjugated bilirubin", "bilirubin - direct", "bilirubin, direct", "bilirubin (direct)"],
     "mg/dL", BIL, (0.0, 40), {"any": (0.0, 0.3)}, None,
     ("The part of bilirubin that the liver has already processed.", "ಯಕೃತ್ತು ಈಗಾಗಲೇ ಸಂಸ್ಕರಿಸಿದ ಬಿಲಿರುಬಿನ್‌ನ ಭಾಗ.",
      "बिलीरुबिन का वह हिस्सा जिसे लिवर पहले ही प्रोसेस कर चुका है।"), "bilirubin blood test")
test("ibil", "liver", ("Indirect Bilirubin", "ಪರೋಕ್ಷ ಬಿಲಿರುಬಿನ್", "इनडायरेक्ट बिलीरुबिन"),
     ["indirect bilirubin", "bilirubin indirect", "unconjugated bilirubin", "bilirubin - indirect", "bilirubin, indirect",
      "bilirubin (indirect)"],
     "mg/dL", BIL, (0.0, 40), {"any": (0.1, 1.0)}, None,
     ("The part of bilirubin that the liver has not yet processed.", "ಯಕೃತ್ತು ಇನ್ನೂ ಸಂಸ್ಕರಿಸದ ಬಿಲಿರುಬಿನ್‌ನ ಭಾಗ.",
      "बिलीरुबिन का वह हिस्सा जिसे लिवर ने अभी प्रोसेस नहीं किया है।"), "bilirubin blood test")
test("ast", "liver", ("SGOT / AST", "ಎಸ್‌ಜಿಒಟಿ", "एसजीओटी"),
     ["sgot", "ast", "sgot (ast)", "ast (sgot)", "aspartate aminotransferase", "aspartate transaminase", "s.g.o.t.",
      "sgot/ast", "ast/sgot"],
     "U/L", UL_ENZ, (1, 15000), {"any": (N, 40)}, None,
     ("An enzyme found mostly in the liver and muscles. Doctors use it to check liver health.",
      "ಮುಖ್ಯವಾಗಿ ಯಕೃತ್ತು ಮತ್ತು ಸ್ನಾಯುಗಳಲ್ಲಿ ಇರುವ ಒಂದು ಕಿಣ್ವ. ಯಕೃತ್ತಿನ ಆರೋಗ್ಯ ಪರೀಕ್ಷಿಸಲು ವೈದ್ಯರು ಇದನ್ನು ಬಳಸುತ್ತಾರೆ.",
      "एक एंजाइम जो ज़्यादातर लिवर और मांसपेशियों में होता है। डॉक्टर लिवर की जाँच के लिए इसका उपयोग करते हैं।"), "ast test")
test("alt", "liver", ("SGPT / ALT", "ಎಸ್‌ಜಿಪಿಟಿ", "एसजीपीटी"),
     ["sgpt", "alt", "sgpt (alt)", "alt (sgpt)", "alanine aminotransferase", "alanine transaminase", "s.g.p.t.",
      "sgpt/alt", "alt/sgpt"],
     "U/L", UL_ENZ, (1, 15000), {"any": (N, 40)}, None,
     ("An enzyme found mainly in the liver. Doctors use it to check liver health.",
      "ಮುಖ್ಯವಾಗಿ ಯಕೃತ್ತಿನಲ್ಲಿ ಇರುವ ಒಂದು ಕಿಣ್ವ. ಯಕೃತ್ತಿನ ಆರೋಗ್ಯ ಪರೀಕ್ಷಿಸಲು ವೈದ್ಯರು ಇದನ್ನು ಬಳಸುತ್ತಾರೆ.",
      "एक एंजाइम जो मुख्य रूप से लिवर में होता है। डॉक्टर लिवर की जाँच के लिए इसका उपयोग करते हैं।"), "alt blood test")
test("alp", "liver", ("Alkaline Phosphatase", "ಆಲ್ಕಲೈನ್ ಫಾಸ್ಫಟೇಸ್", "एल्कलाइन फॉस्फेटेज़"),
     ["alkaline phosphatase", "alp", "alk phos", "alkaline phosphatase (alp)", "s. alkaline phosphatase"],
     "U/L", UL_ENZ, (5, 5000), {"any": (40, 130)}, None,
     ("An enzyme found in the liver and bones.", "ಯಕೃತ್ತು ಮತ್ತು ಮೂಳೆಗಳಲ್ಲಿ ಇರುವ ಒಂದು ಕಿಣ್ವ.",
      "लिवर और हड्डियों में पाया जाने वाला एक एंजाइम।"), "alkaline phosphatase")
test("ggt", "liver", ("GGT", "ಜಿಜಿಟಿ", "जीजीटी"),
     ["ggt", "gamma gt", "gamma glutamyl transferase", "ggtp", "gamma-glutamyl transferase", "gamma glutamyl transpeptidase"],
     "U/L", UL_ENZ, (1, 5000), {"any": (N, 55)}, None,
     ("An enzyme found mostly in the liver and bile ducts.", "ಮುಖ್ಯವಾಗಿ ಯಕೃತ್ತು ಮತ್ತು ಪಿತ್ತನಾಳಗಳಲ್ಲಿ ಇರುವ ಒಂದು ಕಿಣ್ವ.",
      "एक एंजाइम जो ज़्यादातर लिवर और पित्त की नलियों में होता है।"), "gamma glutamyl transferase test")
GPROT = {"g/dL": 1, "gm/dL": 1, "gm/dl": 1, "g/dl": 1, "g/L": 0.1}
test("tp", "liver", ("Total Protein", "ಒಟ್ಟು ಪ್ರೋಟೀನ್", "कुल प्रोटीन"),
     ["total protein", "protein total", "total proteins", "serum total protein", "protein, total", "s. total protein"],
     "g/dL", GPROT, (1.5, 15), {"any": (6.4, 8.3)}, None,
     ("The total amount of protein in your blood, made up of albumin and globulin.",
      "ಆಲ್ಬುಮಿನ್ ಮತ್ತು ಗ್ಲೋಬ್ಯುಲಿನ್ ಸೇರಿ ನಿಮ್ಮ ರಕ್ತದಲ್ಲಿರುವ ಪ್ರೋಟೀನ್‌ನ ಒಟ್ಟು ಪ್ರಮಾಣ.",
      "आपके खून में प्रोटीन की कुल मात्रा, जिसमें एल्ब्यूमिन और ग्लोब्युलिन शामिल हैं।"), "total protein and albumin globulin ratio")
test("alb", "liver", ("Albumin", "ಆಲ್ಬುಮಿನ್", "एल्ब्यूमिन"), ["albumin", "serum albumin", "s. albumin"],
     "g/dL", GPROT, (0.5, 8), {"any": (3.5, 5.2)}, None,
     ("The main protein made by your liver. It keeps fluid inside your blood vessels.",
      "ನಿಮ್ಮ ಯಕೃತ್ತು ತಯಾರಿಸುವ ಮುಖ್ಯ ಪ್ರೋಟೀನ್. ಇದು ರಕ್ತನಾಳಗಳ ಒಳಗೆ ದ್ರವವನ್ನು ಹಿಡಿದಿಡುತ್ತದೆ.",
      "आपके लिवर द्वारा बनाया जाने वाला मुख्य प्रोटीन। यह खून की नलियों के अंदर तरल को बनाए रखता है।"), "albumin blood test")
test("glob", "liver", ("Globulin", "ಗ್ಲೋಬ್ಯುಲಿನ್", "ग्लोब्युलिन"), ["globulin", "serum globulin", "s. globulin"],
     "g/dL", GPROT, (0.3, 10), {"any": (2.0, 3.5)}, None,
     ("A group of proteins in your blood, including many that fight infection.",
      "ಸೋಂಕಿನ ವಿರುದ್ಧ ಹೋರಾಡುವ ಹಲವನ್ನು ಒಳಗೊಂಡ, ರಕ್ತದಲ್ಲಿರುವ ಪ್ರೋಟೀನ್‌ಗಳ ಒಂದು ಗುಂಪು.",
      "खून में प्रोटीन का एक समूह, जिनमें से कई संक्रमण से लड़ते हैं।"), "total protein and albumin globulin ratio")
test("ag", "liver", ("A/G Ratio", "ಎ/ಜಿ ಅನುಪಾತ", "ए/जी अनुपात"),
     ["a/g ratio", "albumin/globulin ratio", "a : g ratio", "ag ratio", "a:g ratio", "albumin globulin ratio"],
     "", {}, (0.1, 6), {"any": (1.0, 2.1)}, None,
     ("Your albumin compared with your globulin.", "ನಿಮ್ಮ ಆಲ್ಬುಮಿನ್ ಮತ್ತು ಗ್ಲೋಬ್ಯುಲಿನ್ ನಡುವಿನ ಅನುಪಾತ.",
      "आपके एल्ब्यूमिन और ग्लोब्युलिन का अनुपात।"), "total protein and albumin globulin ratio")
# ---------------------------------------------------------------- kidney
test("urea", "kidney", ("Blood Urea", "ರಕ್ತದ ಯೂರಿಯಾ", "ब्लड यूरिया"),
     ["urea", "blood urea", "serum urea", "s. urea", "urea (serum)"], "mg/dL", MGDL, (1, 600), {"any": (15, 40)}, None,
     ("A waste product made when your body breaks down protein. Your kidneys remove it.",
      "ದೇಹವು ಪ್ರೋಟೀನ್ ಅನ್ನು ವಿಭಜಿಸಿದಾಗ ಉಂಟಾಗುವ ತ್ಯಾಜ್ಯ ವಸ್ತು. ನಿಮ್ಮ ಮೂತ್ರಪಿಂಡಗಳು ಇದನ್ನು ಹೊರಹಾಕುತ್ತವೆ.",
      "प्रोटीन टूटने पर शरीर में बनने वाला एक अपशिष्ट पदार्थ। आपकी किडनी इसे बाहर निकालती है।"), "bun blood urea nitrogen")
test("bun", "kidney", ("Blood Urea Nitrogen", "ರಕ್ತದ ಯೂರಿಯಾ ಸಾರಜನಕ", "ब्लड यूरिया नाइट्रोजन"),
     ["bun", "blood urea nitrogen", "urea nitrogen", "bun (blood urea nitrogen)"], "mg/dL", MGDL, (1, 300), {"any": (7, 20)}, None,
     ("The nitrogen part of urea in your blood. Your kidneys remove it.",
      "ರಕ್ತದಲ್ಲಿರುವ ಯೂರಿಯಾದ ಸಾರಜನಕ ಭಾಗ. ಮೂತ್ರಪಿಂಡಗಳು ಇದನ್ನು ಹೊರಹಾಕುತ್ತವೆ.",
      "खून में यूरिया का नाइट्रोजन वाला हिस्सा। किडनी इसे बाहर निकालती है।"), "bun blood urea nitrogen")
test("creat", "kidney", ("Creatinine", "ಕ್ರಿಯೇಟಿನಿನ್", "क्रिएटिनिन"),
     ["creatinine", "serum creatinine", "s. creatinine", "creatinine serum", "creatinine, serum", "creatinine (serum)"],
     "mg/dL", dict(MGDL, **{"µmol/L": 0.0113, "umol/L": 0.0113}), (0.1, 30), {"male": (0.7, 1.3), "female": (0.6, 1.1)}, None,
     ("A waste product from normal muscle use. Your kidneys filter it out, so it is used to check kidney function.",
      "ಸಾಮಾನ್ಯ ಸ್ನಾಯು ಚಟುವಟಿಕೆಯಿಂದ ಉಂಟಾಗುವ ತ್ಯಾಜ್ಯ ವಸ್ತು. ಮೂತ್ರಪಿಂಡಗಳು ಇದನ್ನು ಶೋಧಿಸುತ್ತವೆ, ಆದ್ದರಿಂದ ಮೂತ್ರಪಿಂಡದ ಕಾರ್ಯ ಪರೀಕ್ಷಿಸಲು ಇದನ್ನು ಬಳಸುತ್ತಾರೆ.",
      "मांसपेशियों के सामान्य इस्तेमाल से बनने वाला अपशिष्ट। किडनी इसे छानती है, इसलिए किडनी की जाँच में इसका उपयोग होता है।"),
     "creatinine test")
test("ua", "kidney", ("Uric Acid", "ಯೂರಿಕ್ ಆಮ್ಲ", "यूरिक एसिड"),
     ["uric acid", "serum uric acid", "s. uric acid", "uric acid, serum"], "mg/dL", MGDL, (0.3, 30),
     {"male": (3.5, 7.2), "female": (2.6, 6.0)}, None,
     ("A waste product made when the body breaks down certain foods. Your kidneys remove most of it.",
      "ಕೆಲವು ಆಹಾರಗಳನ್ನು ದೇಹ ವಿಭಜಿಸಿದಾಗ ಉಂಟಾಗುವ ತ್ಯಾಜ್ಯ ವಸ್ತು. ಮೂತ್ರಪಿಂಡಗಳು ಇದರ ಬಹುಪಾಲನ್ನು ಹೊರಹಾಕುತ್ತವೆ.",
      "कुछ खाद्य पदार्थों के टूटने पर बनने वाला अपशिष्ट। किडनी इसका ज़्यादातर हिस्सा बाहर निकालती है।"), "uric acid test")
test("egfr", "kidney", ("eGFR", "ಇಜಿಎಫ್‌ಆರ್", "ईजीएफआर"), ["egfr", "estimated gfr", "e-gfr", "egfr (ckd-epi)"],
     "mL/min/1.73m2", {"mL/min/1.73m2": 1, "mL/min/1.73 m2": 1, "mL/min/1.73m²": 1, "ml/min/1.73m2": 1},
     (1, 200), {"any": (90, N)}, None,
     ("An estimate of how well your kidneys filter your blood, worked out from creatinine, age and sex.",
      "ನಿಮ್ಮ ಮೂತ್ರಪಿಂಡಗಳು ರಕ್ತವನ್ನು ಎಷ್ಟು ಚೆನ್ನಾಗಿ ಶೋಧಿಸುತ್ತವೆ ಎಂಬುದರ ಅಂದಾಜು. ಇದನ್ನು ಕ್ರಿಯೇಟಿನಿನ್, ವಯಸ್ಸು ಮತ್ತು ಲಿಂಗದಿಂದ ಲೆಕ್ಕ ಹಾಕುತ್ತಾರೆ.",
      "आपकी किडनी खून को कितनी अच्छी तरह छानती है, इसका अनुमान। इसे क्रिएटिनिन, उम्र और लिंग से निकाला जाता है।"),
     "glomerular filtration rate test")
# ---------------------------------------------------------------- salts & minerals
test("na", "salts_minerals", ("Sodium", "ಸೋಡಿಯಂ", "सोडियम"),
     ["sodium", "serum sodium", "na+", "s. sodium", "sodium (na+)", "sodium (na)"], "mmol/L", MMOL, (80, 200),
     {"any": (135, 145)}, {"low": 120, "high": 160},
     ("A salt in your blood that helps control the water balance in your body.",
      "ದೇಹದಲ್ಲಿ ನೀರಿನ ಸಮತೋಲನ ನಿಯಂತ್ರಿಸಲು ಸಹಾಯ ಮಾಡುವ ರಕ್ತದಲ್ಲಿನ ಒಂದು ಲವಣ.",
      "खून में मौजूद एक लवण, जो शरीर में पानी का संतुलन बनाए रखने में मदद करता है।"), "sodium blood test")
test("k", "salts_minerals", ("Potassium", "ಪೊಟ್ಯಾಸಿಯಂ", "पोटैशियम"),
     ["potassium", "serum potassium", "k+", "s. potassium", "potassium (k+)", "potassium (k)"], "mmol/L", MMOL, (1, 10),
     {"any": (3.5, 5.1)}, {"low": 2.8, "high": 6.2},
     ("A mineral that helps your nerves, muscles and heart work properly.",
      "ನರಗಳು, ಸ್ನಾಯುಗಳು ಮತ್ತು ಹೃದಯ ಸರಿಯಾಗಿ ಕೆಲಸ ಮಾಡಲು ಸಹಾಯ ಮಾಡುವ ಖನಿಜ.",
      "एक खनिज जो नसों, मांसपेशियों और दिल को ठीक से काम करने में मदद करता है।"), "potassium blood test")
test("cl", "salts_minerals", ("Chloride", "ಕ್ಲೋರೈಡ್", "क्लोराइड"),
     ["chloride", "serum chloride", "cl-", "s. chloride", "chloride (cl-)", "chloride (cl)"], "mmol/L", MMOL, (50, 160),
     {"any": (98, 107)}, None,
     ("A salt that works with sodium to keep your body's fluids in balance.",
      "ದೇಹದ ದ್ರವಗಳನ್ನು ಸಮತೋಲನದಲ್ಲಿಡಲು ಸೋಡಿಯಂ ಜೊತೆ ಕೆಲಸ ಮಾಡುವ ಲವಣ.",
      "एक लवण जो सोडियम के साथ मिलकर शरीर के तरल को संतुलित रखता है।"), "chloride blood test")
test("ca", "salts_minerals", ("Calcium", "ಕ್ಯಾಲ್ಸಿಯಂ", "कैल्शियम"),
     ["calcium", "serum calcium", "total calcium", "s. calcium", "calcium, total", "calcium (total)"], "mg/dL",
     dict(MGDL, **{"mmol/L": 4.008}), (2, 20), {"any": (8.6, 10.2)}, {"low": 6.5, "high": 13.0},
     ("A mineral needed for strong bones and for your muscles, nerves and heart.",
      "ಮೂಳೆಗಳ ಬಲಕ್ಕೆ ಮತ್ತು ಸ್ನಾಯು, ನರ ಹಾಗೂ ಹೃದಯದ ಕಾರ್ಯಕ್ಕೆ ಅಗತ್ಯವಾದ ಖನಿಜ.",
      "मज़बूत हड्डियों और मांसपेशियों, नसों व दिल के लिए ज़रूरी खनिज।"), "calcium blood test")
test("phos", "salts_minerals", ("Phosphorus", "ಫಾಸ್ಫರಸ್", "फॉस्फोरस"),
     ["phosphorus", "inorganic phosphorus", "serum phosphorus", "phosphate", "s. phosphorus"], "mg/dL", MGDL, (0.3, 20),
     {"any": (2.5, 4.5)}, None,
     ("A mineral that works with calcium to build bones and teeth.",
      "ಮೂಳೆ ಮತ್ತು ಹಲ್ಲುಗಳನ್ನು ನಿರ್ಮಿಸಲು ಕ್ಯಾಲ್ಸಿಯಂ ಜೊತೆ ಕೆಲಸ ಮಾಡುವ ಖನಿಜ.",
      "एक खनिज जो कैल्शियम के साथ मिलकर हड्डियाँ और दाँत बनाता है।"), "phosphate in blood")
test("mg", "salts_minerals", ("Magnesium", "ಮೆಗ್ನೀಸಿಯಮ್", "मैग्नीशियम"),
     ["magnesium", "serum magnesium", "s. magnesium"], "mg/dL", dict(MGDL, **{"mmol/L": 2.43}), (0.2, 12),
     {"any": (1.7, 2.4)}, None,
     ("A mineral that helps your muscles, nerves and heart rhythm.",
      "ಸ್ನಾಯುಗಳು, ನರಗಳು ಮತ್ತು ಹೃದಯದ ಲಯಕ್ಕೆ ಸಹಾಯ ಮಾಡುವ ಖನಿಜ.",
      "एक खनिज जो मांसपेशियों, नसों और दिल की धड़कन की लय में मदद करता है।"), "magnesium blood test")
# ---------------------------------------------------------------- thyroid
test("tsh", "thyroid", ("TSH", "ಟಿಎಸ್‌ಎಚ್", "टीएसएच"),
     ["tsh", "thyroid stimulating hormone", "tsh (ultrasensitive)", "s. tsh", "tsh - ultrasensitive", "tsh ultrasensitive",
      "thyroid stimulating hormone (tsh)", "ultrasensitive tsh"],
     "µIU/mL", {"µIU/mL": 1, "uIU/mL": 1, "mIU/L": 1, "μIU/mL": 1}, (0.001, 500), {"any": (0.27, 4.20)}, None,
     ("A hormone from the brain that tells your thyroid gland how much thyroid hormone to make.",
      "ಥೈರಾಯ್ಡ್ ಗ್ರಂಥಿ ಎಷ್ಟು ಹಾರ್ಮೋನ್ ತಯಾರಿಸಬೇಕು ಎಂದು ಸೂಚಿಸುವ, ಮೆದುಳಿನಿಂದ ಬರುವ ಹಾರ್ಮೋನ್.",
      "दिमाग से आने वाला एक हार्मोन, जो थायरॉइड ग्रंथि को बताता है कि कितना हार्मोन बनाना है।"),
     "tsh thyroid stimulating hormone test")
test("t3", "thyroid", ("Total T3", "ಒಟ್ಟು T3", "कुल T3"),
     ["t3", "total t3", "triiodothyronine", "t3 total", "triiodothyronine (t3)", "t3, total", "total triiodothyronine"],
     "ng/mL", {"ng/mL": 1, "ng/dL": 0.01}, (0.1, 12), {"any": (0.8, 2.0)}, None,
     ("One of the main hormones made by your thyroid gland. It helps control how your body uses energy.",
      "ಥೈರಾಯ್ಡ್ ಗ್ರಂಥಿ ತಯಾರಿಸುವ ಮುಖ್ಯ ಹಾರ್ಮೋನ್‌ಗಳಲ್ಲಿ ಒಂದು. ದೇಹ ಶಕ್ತಿಯನ್ನು ಹೇಗೆ ಬಳಸುತ್ತದೆ ಎಂಬುದನ್ನು ಇದು ನಿಯಂತ್ರಿಸುತ್ತದೆ.",
      "थायरॉइड ग्रंथि द्वारा बनाए जाने वाले मुख्य हार्मोनों में से एक। यह नियंत्रित करता है कि शरीर ऊर्जा का उपयोग कैसे करे।"),
     "thyroid function tests")
test("t4", "thyroid", ("Total T4", "ಒಟ್ಟು T4", "कुल T4"),
     ["t4", "total t4", "thyroxine", "t4 total", "thyroxine (t4)", "t4, total", "total thyroxine"],
     "µg/dL", {"µg/dL": 1, "ug/dL": 1, "mcg/dL": 1}, (0.3, 40), {"any": (5.1, 14.1)}, None,
     ("The main hormone made by your thyroid gland. The body turns it into its active form as needed.",
      "ಥೈರಾಯ್ಡ್ ಗ್ರಂಥಿ ತಯಾರಿಸುವ ಮುಖ್ಯ ಹಾರ್ಮೋನ್. ಅಗತ್ಯವಿದ್ದಾಗ ದೇಹ ಇದನ್ನು ಸಕ್ರಿಯ ರೂಪಕ್ಕೆ ಬದಲಾಯಿಸುತ್ತದೆ.",
      "थायरॉइड ग्रंथि द्वारा बनाया जाने वाला मुख्य हार्मोन। ज़रूरत पड़ने पर शरीर इसे सक्रिय रूप में बदलता है।"),
     "thyroid function tests")
test("ft3", "thyroid", ("Free T3", "ಫ್ರೀ T3", "फ्री T3"), ["free t3", "ft3", "free triiodothyronine", "ft3 (free t3)"],
     "pg/mL", {"pg/mL": 1}, (0.2, 50), {"any": (2.0, 4.4)}, None,
     ("The free, active part of the T3 thyroid hormone in your blood.",
      "ರಕ್ತದಲ್ಲಿ ಮುಕ್ತವಾಗಿ ಮತ್ತು ಸಕ್ರಿಯವಾಗಿರುವ T3 ಥೈರಾಯ್ಡ್ ಹಾರ್ಮೋನ್‌ನ ಭಾಗ.",
      "खून में मुक्त और सक्रिय रूप में मौजूद T3 थायरॉइड हार्मोन का हिस्सा।"), "thyroid function tests")
test("ft4", "thyroid", ("Free T4", "ಫ್ರೀ T4", "फ्री T4"), ["free t4", "ft4", "free thyroxine", "ft4 (free t4)"],
     "ng/dL", {"ng/dL": 1}, (0.05, 12), {"any": (0.93, 1.70)}, None,
     ("The free, active part of the T4 thyroid hormone in your blood.",
      "ರಕ್ತದಲ್ಲಿ ಮುಕ್ತವಾಗಿ ಮತ್ತು ಸಕ್ರಿಯವಾಗಿರುವ T4 ಥೈರಾಯ್ಡ್ ಹಾರ್ಮೋನ್‌ನ ಭಾಗ.",
      "खून में मुक्त और सक्रिय रूप में मौजूद T4 थायरॉइड हार्मोन का हिस्सा।"), "thyroid function tests")
# ---------------------------------------------------------------- vitamins & iron
test("vitd", "vitamins_iron", ("Vitamin D", "ವಿಟಮಿನ್ ಡಿ", "विटामिन डी"),
     ["vitamin d", "25-oh vitamin d", "25 hydroxy vitamin d", "vitamin d total", "vit d", "25(oh) vitamin d",
      "vitamin d3", "vitamin d (25-oh)", "25-hydroxy vitamin d", "vitamin d, 25-hydroxy", "vitamin d (25 oh)"],
     "ng/mL", {"ng/mL": 1, "nmol/L": 0.4}, (1, 300), {"any": (30, 100)}, None,
     ("A vitamin your body makes from sunlight and gets from some foods. It keeps bones strong.",
      "ಸೂರ್ಯನ ಬೆಳಕಿನಿಂದ ದೇಹ ತಯಾರಿಸುವ ಮತ್ತು ಕೆಲವು ಆಹಾರಗಳಿಂದ ಸಿಗುವ ವಿಟಮಿನ್. ಇದು ಮೂಳೆಗಳನ್ನು ಬಲವಾಗಿಡುತ್ತದೆ.",
      "एक विटामिन जो शरीर धूप से बनाता है और कुछ खाद्य पदार्थों से मिलता है। यह हड्डियों को मज़बूत रखता है।"), "vitamin d test")
test("b12", "vitamins_iron", ("Vitamin B12", "ವಿಟಮಿನ್ ಬಿ12", "विटामिन बी12"),
     ["vitamin b12", "vit b12", "cyanocobalamin", "b12", "vitamin b-12", "vitamin b12 (cyanocobalamin)"],
     "pg/mL", {"pg/mL": 1, "pmol/L": 1.355}, (10, 15000), {"any": (200, 900)}, None,
     ("A vitamin needed to make red blood cells and keep nerves healthy.",
      "ಕೆಂಪು ರಕ್ತ ಕಣಗಳನ್ನು ತಯಾರಿಸಲು ಮತ್ತು ನರಗಳ ಆರೋಗ್ಯಕ್ಕೆ ಅಗತ್ಯವಾದ ವಿಟಮಿನ್.",
      "लाल रक्त कोशिकाएँ बनाने और नसों को स्वस्थ रखने के लिए ज़रूरी विटामिन।"), "vitamin b12 test")
UGDL = {"µg/dL": 1, "ug/dL": 1, "mcg/dL": 1}
test("iron", "vitamins_iron", ("Serum Iron", "ಸೀರಮ್ ಕಬ್ಬಿಣ", "सीरम आयरन"),
     ["serum iron", "iron", "s. iron", "iron, serum", "iron (serum)"], "µg/dL", UGDL, (3, 700),
     {"male": (65, 175), "female": (50, 170)}, None,
     ("The amount of iron in your blood. Iron is needed to make haemoglobin.",
      "ನಿಮ್ಮ ರಕ್ತದಲ್ಲಿರುವ ಕಬ್ಬಿಣದ ಅಂಶದ ಪ್ರಮಾಣ. ಹಿಮೋಗ್ಲೋಬಿನ್ ತಯಾರಿಸಲು ಕಬ್ಬಿಣ ಅಗತ್ಯ.",
      "आपके खून में आयरन की मात्रा। हीमोग्लोबिन बनाने के लिए आयरन ज़रूरी है।"), "iron tests")
test("ferritin", "vitamins_iron", ("Ferritin", "ಫೆರಿಟಿನ್", "फेरिटिन"), ["ferritin", "serum ferritin", "s. ferritin"],
     "ng/mL", {"ng/mL": 1, "µg/L": 1, "ug/L": 1}, (0.5, 50000), {"male": (30, 400), "female": (13, 150)}, None,
     ("A protein that stores iron. It shows how much iron your body has in reserve.",
      "ಕಬ್ಬಿಣವನ್ನು ಶೇಖರಿಸುವ ಪ್ರೋಟೀನ್. ದೇಹದಲ್ಲಿ ಎಷ್ಟು ಕಬ್ಬಿಣ ಮೀಸಲಿದೆ ಎಂಬುದನ್ನು ಇದು ತೋರಿಸುತ್ತದೆ.",
      "आयरन जमा करने वाला प्रोटीन। यह बताता है कि शरीर में कितना आयरन जमा है।"), "ferritin blood test")
test("tibc", "vitamins_iron", ("TIBC", "ಟಿಐಬಿಸಿ", "टीआईबीसी"), ["tibc", "total iron binding capacity"], "µg/dL", UGDL,
     (30, 1000), {"any": (250, 450)}, None,
     ("How much iron your blood is able to carry.", "ನಿಮ್ಮ ರಕ್ತ ಎಷ್ಟು ಕಬ್ಬಿಣವನ್ನು ಸಾಗಿಸಬಲ್ಲದು ಎಂಬುದು.",
      "आपका खून कितना आयरन ले जा सकता है।"), "iron tests")
test("tsat", "vitamins_iron", ("Transferrin Saturation", "ಟ್ರಾನ್ಸ್‌ಫೆರಿನ್ ಸ್ಯಾಚುರೇಶನ್", "ट्रांसफ़रिन सैचुरेशन"),
     ["transferrin saturation", "% saturation", "iron saturation", "tsat", "% transferrin saturation"], "%", PCT,
     (1, 100), {"any": (20, 50)}, None,
     ("How much of your blood's iron-carrying capacity is being used.",
      "ರಕ್ತದ ಕಬ್ಬಿಣ ಸಾಗಿಸುವ ಸಾಮರ್ಥ್ಯದಲ್ಲಿ ಎಷ್ಟು ಭಾಗ ಬಳಕೆಯಾಗುತ್ತಿದೆ ಎಂಬುದು.",
      "खून की आयरन ले जाने की क्षमता का कितना हिस्सा इस्तेमाल हो रहा है।"), "iron tests")
test("folate", "vitamins_iron", ("Folic Acid", "ಫೋಲಿಕ್ ಆಮ್ಲ", "फोलिक एसिड"),
     ["folic acid", "folate", "serum folate", "s. folate"], "ng/mL", {"ng/mL": 1}, (0.3, 60), {"any": (3.1, 20.5)}, None,
     ("A B vitamin needed to make healthy red blood cells.", "ಆರೋಗ್ಯಕರ ಕೆಂಪು ರಕ್ತ ಕಣಗಳನ್ನು ತಯಾರಿಸಲು ಅಗತ್ಯವಾದ ಬಿ ವಿಟಮಿನ್.",
      "स्वस्थ लाल रक्त कोशिकाएँ बनाने के लिए ज़रूरी एक बी विटामिन।"), "folic acid test")
# ---------------------------------------------------------------- inflammation, clotting, urine
test("crp", "inflammation", ("CRP", "ಸಿಆರ್‌ಪಿ", "सीआरपी"),
     ["crp", "c-reactive protein", "c reactive protein", "crp (quantitative)", "c-reactive protein (crp)"],
     "mg/L", {"mg/L": 1, "mg/l": 1, "mg/dL": 10}, (0, 600), {"any": (N, 5)}, None,
     ("A protein made by the liver that rises when there is inflammation in the body.",
      "ದೇಹದಲ್ಲಿ ಉರಿಯೂತ ಇದ್ದಾಗ ಹೆಚ್ಚಾಗುವ, ಯಕೃತ್ತು ತಯಾರಿಸುವ ಪ್ರೋಟೀನ್.",
      "लिवर द्वारा बनाया जाने वाला प्रोटीन, जो शरीर में सूजन होने पर बढ़ता है।"), "c-reactive protein test")
test("pt", "clotting", ("Prothrombin Time", "ಪ್ರೋಥ್ರಾಂಬಿನ್ ಸಮಯ", "प्रोथ्रोम्बिन टाइम"),
     ["prothrombin time", "pt", "pt (test)", "prothrombin time (pt)", "pt test"],
     "sec", {"sec": 1, "secs": 1, "seconds": 1}, (5, 150), {"any": (11.0, 13.5)}, None,
     ("How long your blood takes to clot, measured in seconds.", "ನಿಮ್ಮ ರಕ್ತ ಹೆಪ್ಪುಗಟ್ಟಲು ತೆಗೆದುಕೊಳ್ಳುವ ಸಮಯ, ಸೆಕೆಂಡುಗಳಲ್ಲಿ.",
      "आपके खून को जमने में लगने वाला समय, सेकंड में।"), "prothrombin time test and inr")
test("inr", "clotting", ("INR", "ಐಎನ್‌ಆರ್", "आईएनआर"),
     ["inr", "international normalized ratio", "pt-inr", "pt inr", "international normalised ratio"], "", {},
     (0.5, 20), {"any": (0.8, 1.1)}, {"high": 5.0},
     ("A standard way of reporting clotting time so results can be compared between labs.",
      "ಬೇರೆ ಬೇರೆ ಪ್ರಯೋಗಾಲಯಗಳ ಫಲಿತಾಂಶಗಳನ್ನು ಹೋಲಿಸಲು, ರಕ್ತ ಹೆಪ್ಪುಗಟ್ಟುವ ಸಮಯವನ್ನು ವರದಿ ಮಾಡುವ ಪ್ರಮಾಣಿತ ವಿಧಾನ.",
      "खून जमने के समय को बताने का एक मानक तरीका, ताकि अलग-अलग लैब के नतीजों की तुलना की जा सके।"),
     "prothrombin time test and inr")
test("usg", "urine", ("Urine Specific Gravity", "ಮೂತ್ರದ ಸಾಂದ್ರತೆ", "मूत्र विशिष्ट गुरुत्व"),
     ["urine specific gravity", "specific gravity", "sp. gravity", "sp gravity"], "", {}, (1.000, 1.060),
     {"any": (1.005, 1.030)}, None,
     ("How concentrated your urine is.", "ನಿಮ್ಮ ಮೂತ್ರ ಎಷ್ಟು ಸಾಂದ್ರವಾಗಿದೆ ಎಂಬುದು.", "आपका पेशाब कितना गाढ़ा है।"),
     "urinalysis")
test("uph", "urine", ("Urine pH", "ಮೂತ್ರದ pH", "मूत्र pH"), ["urine ph", "ph", "reaction (ph)", "ph (urine)"], "", {},
     (3, 10), {"any": (4.5, 8.0)}, None,
     ("How acidic or alkaline your urine is.", "ನಿಮ್ಮ ಮೂತ್ರ ಎಷ್ಟು ಆಮ್ಲೀಯ ಅಥವಾ ಕ್ಷಾರೀಯವಾಗಿದೆ ಎಂಬುದು.",
      "आपका पेशाब कितना अम्लीय या क्षारीय है।"), "urinalysis")

# ---------------------------------------------------------------- report terms (not tests)
TERMS = [
    ("fasting", ("Fasting", "ಉಪವಾಸ", "फ़ास्टिंग"), ["fasting", "empty stomach"],
     ("Not eating or drinking anything except water for a set time before a test.",
      "ಪರೀಕ್ಷೆಗೂ ಮೊದಲು ನಿಗದಿತ ಸಮಯದವರೆಗೆ ನೀರನ್ನು ಬಿಟ್ಟು ಬೇರೇನೂ ತಿನ್ನದೆ ಕುಡಿಯದೆ ಇರುವುದು.",
      "जाँच से पहले तय समय तक पानी के अलावा कुछ भी न खाना-पीना।"), "fasting for a blood test"),
    ("postprandial", ("Post-prandial", "ಊಟದ ನಂತರ", "खाने के बाद"), ["post prandial", "postprandial", "post-prandial"],
     ("After a meal.", "ಊಟದ ನಂತರ.", "खाना खाने के बाद।"), "blood glucose test"),
    ("serum", ("Serum", "ಸೀರಮ್", "सीरम"), ["serum"],
     ("The clear liquid part of blood after it has clotted. Many tests are done on it.",
      "ರಕ್ತ ಹೆಪ್ಪುಗಟ್ಟಿದ ನಂತರ ಉಳಿಯುವ ತಿಳಿಯಾದ ದ್ರವ ಭಾಗ. ಅನೇಕ ಪರೀಕ್ಷೆಗಳನ್ನು ಇದರ ಮೇಲೆ ಮಾಡುತ್ತಾರೆ.",
      "खून जमने के बाद बचा साफ़ तरल हिस्सा। कई जाँचें इसी पर की जाती हैं।"), "blood test"),
    ("plasma", ("Plasma", "ಪ್ಲಾಸ್ಮಾ", "प्लाज़्मा"), ["plasma"],
     ("The liquid part of blood that carries cells, nutrients and proteins.",
      "ಕಣಗಳು, ಪೋಷಕಾಂಶಗಳು ಮತ್ತು ಪ್ರೋಟೀನ್‌ಗಳನ್ನು ಸಾಗಿಸುವ ರಕ್ತದ ದ್ರವ ಭಾಗ.",
      "खून का तरल हिस्सा, जो कोशिकाओं, पोषक तत्वों और प्रोटीन को ले जाता है।"), "blood test"),
    ("reference_range", ("Reference range", "ಉಲ್ಲೇಖ ವ್ಯಾಪ್ತಿ", "संदर्भ सीमा"),
     ["reference range", "ref range", "biological reference interval", "biological ref. interval", "normal range",
      "reference interval", "bio. ref. interval", "biological reference range", "ref. range", "normal value"],
     ("The range of results the lab expects in most healthy people. Being slightly outside it does not always mean something is wrong.",
      "ಹೆಚ್ಚಿನ ಆರೋಗ್ಯವಂತರಲ್ಲಿ ಪ್ರಯೋಗಾಲಯ ನಿರೀಕ್ಷಿಸುವ ಫಲಿತಾಂಶಗಳ ವ್ಯಾಪ್ತಿ. ಇದರಿಂದ ಸ್ವಲ್ಪ ಹೊರಗಿದ್ದರೆ ಯಾವಾಗಲೂ ಸಮಸ್ಯೆ ಎಂದು ಅರ್ಥವಲ್ಲ.",
      "वह सीमा जिसकी लैब ज़्यादातर स्वस्थ लोगों में उम्मीद करती है। इससे थोड़ा बाहर होने का मतलब हमेशा कोई समस्या नहीं होता।"),
     "laboratory tests reference range"),
    ("anaemia", ("Anaemia", "ರಕ್ತಹೀನತೆ", "एनीमिया"), ["anaemia", "anemia"],
     ("A word doctors use when there are fewer red blood cells or less haemoglobin than expected.",
      "ಕೆಂಪು ರಕ್ತ ಕಣಗಳು ಅಥವಾ ಹಿಮೋಗ್ಲೋಬಿನ್ ನಿರೀಕ್ಷೆಗಿಂತ ಕಡಿಮೆ ಇದ್ದಾಗ ವೈದ್ಯರು ಬಳಸುವ ಪದ.",
      "जब लाल रक्त कोशिकाएँ या हीमोग्लोबिन उम्मीद से कम हो, तब डॉक्टर इस शब्द का उपयोग करते हैं।"), "anemia"),
    ("reactive", ("Reactive", "ರಿಯಾಕ್ಟಿವ್", "रिएक्टिव"), ["reactive", "positive"],
     ("On a test report, this usually means the test found what it was looking for.",
      "ವರದಿಯಲ್ಲಿ, ಪರೀಕ್ಷೆ ಹುಡುಕುತ್ತಿದ್ದುದು ಕಂಡುಬಂದಿದೆ ಎಂದು ಸಾಮಾನ್ಯವಾಗಿ ಇದರ ಅರ್ಥ.",
      "रिपोर्ट में इसका आमतौर पर मतलब होता है कि जाँच को वह चीज़ मिली जिसे वह ढूँढ रही थी।"), "understanding lab test results"),
    ("non_reactive", ("Non-reactive", "ನಾನ್-ರಿಯಾಕ್ಟಿವ್", "नॉन-रिएक्टिव"),
     ["non-reactive", "non reactive", "nonreactive", "negative"],
     ("On a test report, this usually means the test did not find what it was looking for.",
      "ವರದಿಯಲ್ಲಿ, ಪರೀಕ್ಷೆ ಹುಡುಕುತ್ತಿದ್ದುದು ಕಂಡುಬಂದಿಲ್ಲ ಎಂದು ಸಾಮಾನ್ಯವಾಗಿ ಇದರ ಅರ್ಥ.",
      "रिपोर्ट में इसका आमतौर पर मतलब होता है कि जाँच को वह चीज़ नहीं मिली जिसे वह ढूँढ रही थी।"), "understanding lab test results"),
    ("borderline", ("Borderline", "ಗಡಿರೇಖೆ", "बॉर्डरलाइन"), ["borderline", "borderline high", "borderline low"],
     ("A result close to the edge of the expected range.", "ನಿರೀಕ್ಷಿತ ವ್ಯಾಪ್ತಿಯ ಅಂಚಿಗೆ ಹತ್ತಿರವಿರುವ ಫಲಿತಾಂಶ.",
      "ऐसा नतीजा जो सामान्य सीमा के किनारे के पास हो।"), "understanding lab test results"),
    ("differential", ("Differential count", "ಡಿಫರೆನ್ಷಿಯಲ್ ಕೌಂಟ್", "डिफरेंशियल काउंट"),
     ["differential count", "differential leucocyte count", "dlc", "differential leukocyte count", "differential wbc count"],
     ("A breakdown of the different types of white blood cells.", "ಬೇರೆ ಬೇರೆ ಬಗೆಯ ಬಿಳಿ ರಕ್ತ ಕಣಗಳ ವಿಂಗಡಣೆ.",
      "अलग-अलग प्रकार की श्वेत रक्त कोशिकाओं का ब्योरा।"), "blood differential"),
    ("impression", ("Impression", "ಅಭಿಪ್ರಾಯ", "निष्कर्ष"), ["impression", "remarks", "interpretation", "clinical notes"],
     ("The doctor's or lab's short overall comment on the report. Discuss it with your doctor.",
      "ವರದಿಯ ಬಗ್ಗೆ ವೈದ್ಯರು ಅಥವಾ ಪ್ರಯೋಗಾಲಯ ನೀಡುವ ಸಂಕ್ಷಿಪ್ತ ಒಟ್ಟಾರೆ ಅಭಿಪ್ರಾಯ. ಇದನ್ನು ನಿಮ್ಮ ವೈದ್ಯರೊಂದಿಗೆ ಚರ್ಚಿಸಿ.",
      "रिपोर्ट पर डॉक्टर या लैब की संक्षिप्त कुल टिप्पणी। इस पर अपने डॉक्टर से बात करें।"), "understanding lab test results"),
    ("haemolysed", ("Haemolysed sample", "ಹಿಮೋಲೈಸ್ಡ್ ಮಾದರಿ", "हीमोलाइज़्ड नमूना"),
     ["haemolysed", "hemolysed", "hemolyzed", "haemolysis", "hemolysis", "sample haemolysed"],
     ("Some red blood cells in the sample broke open. This can affect some results, and the lab may ask for a new sample.",
      "ಮಾದರಿಯಲ್ಲಿನ ಕೆಲವು ಕೆಂಪು ರಕ್ತ ಕಣಗಳು ಒಡೆದಿವೆ. ಇದು ಕೆಲವು ಫಲಿತಾಂಶಗಳ ಮೇಲೆ ಪರಿಣಾಮ ಬೀರಬಹುದು. ಪ್ರಯೋಗಾಲಯ ಹೊಸ ಮಾದರಿ ಕೇಳಬಹುದು.",
      "नमूने की कुछ लाल रक्त कोशिकाएँ टूट गई हैं। इससे कुछ नतीजे प्रभावित हो सकते हैं, और लैब नया नमूना माँग सकती है।"),
     "hemolysis"),
]
terms = [dict(id=i, kind="term", category="term", name=dict(zip(("en", "kn", "hi"), n)), aliases=a,
              what=dict(zip(("en", "kn", "hi"), w)), source=src(q)) for i, n, a, w, q in TERMS]

entries = T + terms

# ---------------------------------------------------------------- validation
ids = [e["id"] for e in entries]
assert len(ids) == len(set(ids)), "duplicate ids"
digit = re.compile(r"(?<![A-Za-zऀ-ॿಀ-೿])\d")
for e in entries:
    for lang in ("en", "kn", "hi"):
        assert e["name"].get(lang), (e["id"], lang, "name")
        w = e["what"].get(lang)
        assert w, (e["id"], lang, "what")
        assert not digit.search(w), (e["id"], lang, "definitions must contain no numbers")
    if e["kind"] == "lab_test":
        lo, hi = e["plausible"]
        assert lo < hi
        for k, (a, b) in e["ranges"].items():
            assert k in ("male", "female", "any")
            assert a is not None or b is not None
            for v in (a, b):
                assert v is None or lo <= v <= hi, (e["id"], "range outside plausible bounds")

# LOINC codes (https://loinc.org) for interoperability: exports, FHIR, matching across labs. Filled from the
# author's knowledge of the common codes; eGFR is left out because labs use several formula-specific codes.
# Check every code at loinc.org before any clinical integration. LOINC is (c) Regenstrief Institute, used under
# the LOINC licence, which allows free use with attribution.
LOINC = {
    "hb": "718-7", "rbc": "789-8", "hct": "4544-3", "mcv": "787-2", "mch": "785-6", "mchc": "786-4",
    "rdw": "788-0", "wbc": "6690-2", "neut": "770-8", "lymph": "736-9", "mono": "5905-5", "eos": "713-8",
    "baso": "706-2", "plt": "777-3", "mpv": "32623-1", "esr": "30341-2", "fbs": "1558-6", "ppbs": "1521-4",
    "rbs": "2345-7", "hba1c": "4548-4", "tc": "2093-3", "hdl": "2085-9", "ldl": "13457-7", "vldl": "13458-5",
    "tg": "2571-8", "chol_hdl": "9830-1", "nonhdl": "43396-1", "tbil": "1975-2", "dbil": "1968-7",
    "ibil": "1971-1", "ast": "1920-8", "alt": "1742-6", "alp": "6768-6", "ggt": "2324-2", "tp": "2885-2",
    "alb": "1751-7", "glob": "10834-0", "ag": "1759-0", "urea": "3091-6", "bun": "3094-0", "creat": "2160-0",
    "ua": "3084-1", "na": "2951-2", "k": "2823-3", "cl": "2075-0", "ca": "17861-6", "phos": "2777-1",
    "mg": "19123-9", "tsh": "3016-3", "t3": "3053-6", "t4": "3026-2", "ft3": "3051-0", "ft4": "3024-7",
    "vitd": "62292-8", "b12": "2132-9", "iron": "2498-4", "ferritin": "2276-4", "tibc": "2500-7",
    "tsat": "2502-3", "folate": "2284-8", "crp": "1988-5", "pt": "5902-2", "inr": "6301-6", "usg": "5811-5",
    "uph": "5803-2",
}
for e in T:
    e["loinc"] = LOINC.get(e["id"])

data = {
    "meta": {
        "name": "Bharat Lab Glossary",
        "version": "1.0.0",
        "languages": ["en", "kn", "hi"],
        "lab_tests": len(T), "terms": len(terms),
        "licence": "CC BY 4.0",
        "units_note": "units maps each printed unit to a factor converting it to canonical_unit. Used only for "
                      "internal plausibility and critical checks; displayed values are never converted.",
        "ranges_note": "General adult ranges, used ONLY when a report prints no range, labelled as general. "
                       "The range printed on the user's own report always wins.",
        "critical_note": "Conservative critical thresholds adapted from common laboratory critical-value lists. "
                         "They trigger a 'see a doctor today' card, nothing more. Must be reviewed by a "
                         "clinician and the partner lab before any real deployment.",
        "loinc_note": "LOINC codes for 65 of 66 tests (eGFR left out: formula-specific). LOINC (c) Regenstrief "
                      "Institute, free to use with attribution. Verify at loinc.org before clinical integration.",
        "review_status": "Kannada and Hindi text drafted for this prototype and requires review by a native "
                         "speaker and a clinician before real-world use.",
    },
    "entries": entries,
}
OUT.write_text(json.dumps(data, ensure_ascii=False, indent=1), encoding="utf-8")
print(f"wrote {OUT.name}: {len(T)} lab tests + {len(terms)} terms = {len(entries)} entries")
