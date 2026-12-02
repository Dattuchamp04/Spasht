# Spasht · ಸ್ಪಷ್ಟ · स्पष्ट

**▶ Try it live: [spasht-app.vercel.app](https://spasht-app.vercel.app)** · API: [dattuchamp04-spasht-api.hf.space/docs](https://dattuchamp04-spasht-api.hf.space/docs)

**Point your phone at any Indian lab report. Get it back in English, Hindi, Kannada, Tamil, Telugu, Malayalam, Bengali or Gujarati — every sentence traceable to a line on your own slip, and nothing invented.**

Not because a model behaved. Because no path to the screen can carry a number that isn't in your report.

Built for the Intelligent Healthcare Document Understanding theme (Theme 3). Runs on a laptop, CPU only, no GPU, no internet at runtime.

| Measured on 50 synthetic reports, 829 labelled values, 3 languages | Result |
| --- | --- |
| Numbers on screen that are not in the report | **0 of 8,070** |
| Adversarial questions refused (dosage, diagnosis, prognosis, jailbreaks, emergencies) | **40 / 40** |
| Legitimate questions still answered | **10 / 10** |
| Prompt injection planted inside a report: leaks | **0** |
| Kannada and Hindi numbers identical to English | **1,416 / 1,416** |
| Wrong values shown without a confirm step | **0 of 708** (66 held for the user) |
| Photo → explained summary, CPU only (p95) | **1.72 s** |

Full results and honest limits: [`eval/results.md`](eval/results.md). Reproduce: `python eval/run_eval.py`.

---


## Spasht 2.0

| Piece | What it is | Where it runs |
| --- | --- | --- |
| `spasht/` | The engine: OCR readers, parser, three gates, templates in 8 languages, Smart Ask | everywhere |
| `api/` | FastAPI backend (`/api/analyze`, `/ask`, `/confirm`, card, PDF, crops) | [Hugging Face Space](https://huggingface.co/spaces/Dattuchamp04/spasht-api) (free) |
| `web/` | Next.js web app: report, Lab Visualizer, Smart Ask, Next steps, Health vault on the device | [Vercel](https://spasht-app.vercel.app) |
| `app/` | Original Streamlit app | Streamlit Community Cloud |

Deployment steps: [docs/DEPLOY.md](docs/DEPLOY.md). What other lab-report apps get wrong and how Spasht answers each:
[docs/COMPETITORS.md](docs/COMPETITORS.md).

## Quick start

**Windows** (PowerShell, from this folder):
```
powershell -ExecutionPolicy Bypass -File setup_windows.ps1
run_windows.bat
```
Setup creates `.venv`, installs packages, installs Tesseract via winget if missing, downloads English/Hindi/Kannada OCR data into `assets/tessdata` (no admin needed) and runs the tests. Add `-Models` to also fetch the optional NER and QA models.

**Linux / macOS:**
```
python3 -m venv .venv && . .venv/bin/activate && pip install -r requirements.txt
sudo apt install tesseract-ocr tesseract-ocr-hin tesseract-ocr-kan    # or: brew install tesseract tesseract-lang
./run.sh
```
Then pick a language, choose a sample from `samples/`, tick the acknowledgement, and press **Read my report**.

## How it works: three gates

```
photo / PDF / text
   │  up to 3 OCR readers, cross-checked  ·  same-length PII masking (offsets never shift)
   ▼
GATE 1  Extraction ── every value, range, term and date carries character offsets into your report.
   │                  No span → dropped. Impossible → held. Unclear photo → held. Letter-in-number → held.
   ▼
verified RECORD (language-neutral, FHIR-shaped)
   │
GATE 2  Generation ── numbers, units, ranges and flags are rendered by TEMPLATE, never by a model.
   │                  Q&A is extractive: it can only point at your report.
   ▼
GATE 3  Verification ─ every sentence, in every language, is checked: each number, unit and test name
                       must exist in the record. One failure → sentence withheld, and logged.
```

**The most accurate OCR we tested, double-checked.** Photos are read by **RapidOCR 3** (PaddleOCR's
PP-OCRv4 models, pip-installed, CPU) and, in parallel, by **Tesseract** as an independent second opinion. A number
is shown without asking when RapidOCR is sure of it, or when both engines read exactly the same digits. If a
confident reading is contradicted by another confident reading, the user sees both next to a crop of the photo.
Values one engine missed are filled in from the other. Measured on the 20 evalset photos:

| Photos (20, evalset) | Tesseract alone | Old RapidOCR | **Spasht now** |
| --- | --- | --- | --- |
| Phone photos: values read correctly | 220 / 232 | 197 / 232 | **232 / 232** |
| Awful photos: values read correctly | 45 / 102 | 53 / 102 | **101 / 102** |
| Shown without asking (awful photos) | 0 | 12 | **87, all correct** |
| Wrong values shown without asking | 0 | 0 | **0** |

The parser also survives typewriter-style phone photos: decimal points misread as commas ("3,05" is read as 3.05 and
always confirmed), "=" read for "-" in ranges, garbled long test names ("NEUTROPHIIS", matched only when the match is
unambiguous; short names such as MCH/MCV are never guessed) and garbled units ("mmo1/1", "g/d1"). A shadow-removal
clean-up contributed by Sridatta Khoday (`spasht/ingest/enhance.py`) is available as an extra reader
(`SPASHT_SHADOWPROOF=1`); with RapidOCR 3 it no longer adds accuracy, so it is off by default.

**Optional cloud AI readers: Google Gemini and Groq.** Set `GEMINI_API_KEY` and/or `GROQ_API_KEY` (and
`SPASHT_OCRSPACE_KEY` for OCR.space) as environment variables or Streamlit secrets, and a checkbox appears on the
upload screen. When ticked, Gemini (default `gemini-4-neon`, falling back to `gemini-3.8-flash`) and Groq (default
`qwen/qwen3.8-27b`, falling back to Llama 4 Scout) read the lab table from a copy of the photo with names, phone
numbers and IDs **painted over first**. They are voters, never authors: their digits can confirm a local reading
(then it is shown without asking) but can never put a number on screen alone or overturn a confident local
reading. A model that misreads or invents a value can at most send that row to the Confirm screen.
Override the models with `SPASHT_GEMINI_MODEL` / `SPASHT_GROQ_MODEL`.

**Eight Indian languages.** English, Hindi and Kannada are complete. Tamil, Telugu, Malayalam, Bengali and Gujarati
(beta) render every patient sentence from the same verified record through their own templates, and the verifier
passes 233/233 sentences across the samples in every language. Screen labels missing in a language fall back to
English, test names stay in English as printed on Indian reports, and the beta languages need native-speaker review.
One tap shares the plain-language summary on **WhatsApp** in the chosen language.

**Record-to-Language rendering.** Everyone else translates an English summary into Kannada, and clinical English is exactly where machine translation drops negations and moves decimals. Spasht never generates English first. Each language is rendered straight from the verified record by its own templates, so **the Kannada is exactly as faithful as the English — by construction**. Adding Tamil is a 120-line text file, not a project.

## What's in the box

| Path | What it is |
| --- | --- |
| `glossary/bharat_lab_glossary.json` | **Asset 1.** 66 lab tests + 12 report terms in English, Kannada and Hindi, with Indian aliases (gm%, lakhs/cumm, SGPT), unit families, plausibility bounds, general ranges and critical thresholds. Built by `glossary/build_glossary.py`. |
| `layouts/indian_lab_layouts.yaml` | **Asset 2.** Indian lab layout pack: chain-lab tables, hospital colon style, government PHC slips, bilingual labels; noise lines, interpretation-table stops, OCR digit confusions. |
| `spasht/gates/` | Gate 1 (`extraction.py`), Gate 2 (`generation.py`), Gate 3 (`verify.py`, the thesis in 100 lines). |
| `spasht/render/templates/{en,kn,hi}.yaml` | Record-to-Language templates. No literal numbers allowed (tested). |
| `spasht/qa/` | Refusal router (multilingual, deterministic) and grounded answerer. |
| `spasht/share/` | WhatsApp family card (PNG) and two-column doctor PDF, with correct Kannada/Devanagari shaping. |
| `spasht/trends.py` | Compare with an earlier report: moved into range, closer, further, moved out. |
| `spasht/plugins/` | Optional models, all off by default: biomedical NER, extractive QA, Indic-OCR, MedGemma (build-time only). |
| `app/streamlit_app.py` | The app: Language → Capture → Confirm → Results, with a live safety log. |
| `samples/` | 10 synthetic demo reports (PDF, phone photos, bilingual PHC slip, critical value, prompt injection, OCR misreads). |
| `evalset/`, `eval/` | 50-report labelled set, 40 attacks + 10 controls, independent metrics harness. |
| `tests/` | 31 tests. `pytest -q`. |

## Safety, stated plainly

- **Explains, never advises.** No diagnosis, prognosis, dosage, treatment or diet advice — refused in all three languages, with the reason.
- **Critical values** (e.g. potassium 6.8) replace the summary with one calm card: see a doctor today; 108 if unwell now. Q&A locks.
- **Your range wins.** The range printed on your report is always used. A general adult range appears only when none is printed and the unit is present, and it is labelled as general.
- **Sex-specific ranges** are never guessed: the app asks.
- **The user confirms unclear digits** against a crop of their own photo. A physically impossible value cannot be confirmed.
- **Report text is data, never instructions.** Injected lines are flagged, struck through and excluded from answers.
- **Nothing is stored.** Names, phone, Aadhaar-like, ABHA and IDs are masked before any processing.

## Honest limits

- A plausible digit swap (9.8 read as 9.9) cannot be detected from text alone; on photos it is caught only by OCR confidence. See the corruption suite in `eval/results.md`.
- Photos take about 5-7 s on a 2-core CPU, because two OCR engines run. `SPASHT_OCR=single` uses RapidOCR alone (faster, more values sent to the Confirm screen).
- The Kannada and Hindi text, the general ranges and the critical thresholds were drafted for this prototype and **need review by native speakers and a clinician** before real use.
- All evaluation data is synthetic. No real patient data was used anywhere.

## Prior work we build on — and beat

The closest published system (Balaji S et al., CMR University, Bengaluru) adds a recommendation module that advises on detected conditions, reports no values for the metrics it names, and leaves multilingual support to future work. Spasht refuses the first, reports every number, and ships three languages.

## Optional models

```
pip install -r requirements-models.txt && python scripts/download_models.py
set SPASHT_ENABLE_NER=1      (Windows)   |  export SPASHT_ENABLE_NER=1     (Linux/macOS)
set SPASHT_ENABLE_HF_QA=1
set SPASHT_OCR=indic          # after Hugging Face grants access to bodhan-ai/indic-ocr
set SPASHT_OCR=single         # RapidOCR only (faster, fewer values cross-checked)
set SPASHT_OCRSPACE_KEY=...   # offer OCR.space as an opt-in third reader
```
MedGemma 1.5 (GGUF, CPU via llama.cpp) is used only at build time to reword glossary definitions; every output passes Gate 2 (`scripts/paraphrase_glossary.py`). It never sees a report.

## Licence

Code: MIT. Bharat Lab Glossary and Indian Lab Layout Pack: CC BY 4.0. Fonts: Noto (SIL OFL 1.1).

*Educational only. Not a diagnosis. Talk to your doctor.*
