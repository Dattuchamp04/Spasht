# What others built, where it goes wrong, and what Spasht does instead

Survey done in December 2026 of lab-report explainers: consumer apps, Indian startups, open-source projects and the
research on asking chatbots about lab results. The goal was to keep what users clearly want and remove the failure
modes.

## What users clearly want (and Spasht now has)

| Seen in | Feature | In Spasht |
| --- | --- | --- |
| ReportSense (Bengaluru), Sehat24, SaralReport | Plain-language explanation for Indian users, in Hindi | 8 languages: EN, HI, KN complete; TA, TE, ML, BN, GU beta |
| ReportSense | Urgency / severity signal | `urgency`: *Contact a doctor today* / *Discuss at your next visit* / *Check the marked numbers first* / *Routine*, decided only from the flags printed on the report |
| ReportSense, MedExplain | Questions to ask the doctor; positive findings | Ask-your-doctor list; "What is within range?" answer |
| SaralReport, PharmEasy Swasth.AI | WhatsApp sharing for family | WhatsApp button in the chosen language; family share card |
| SaralReport (Family Health Vault), Cindi (trends) | Keep reports, see changes over time, for parents too | **Health vault on the device**: profiles (Me, Mother, ...), timeline sparkline per test, export/import file |
| MedExplain | Downloadable PDF | One-page PDF for the doctor, in English plus the patient's language |
| ReportSense | Personal details removed before AI | PII masked on device; photo redacted (painted over) before any cloud reader |

## Where they go wrong, and the fix

| Failure mode | Evidence | Spasht's answer |
| --- | --- | --- |
| The LLM reads the numbers off the image or text and writes the summary | Most open-source "medical report analyzer" Spaces send the image or OCR text straight to Gemini/Groq and print what comes back. EFLM's assessment found ChatGPT's lab interpretations "rather superficial, not always correct". Adversarial hallucination rates of 50-82% across models (Commun Med 2025). | No model ever writes a digit. Values come from OCR spans, sentences from templates, and Gate 3 checks every sentence. AI (Gemini/Groq) may only *explain*, and its text is rejected if it contains a digit, unit, unknown test, diagnosis or advice. |
| Invented reference ranges | Chatbots asked without a range produce inconsistent intervals and overestimate abnormality (Frontiers in AI 2025: 726,000 requests). | The range printed on the report always wins. A general range is used only when none is printed, from a cited glossary, and labelled as general. |
| Diagnosis and medicine suggestions | Gemini competition "Medical Report Analyzer" lists possible diseases and medication suggestions; MedExplain gives diet and exercise plans; several apps sell "personalized health advice". | Deterministic refusal router (EN/HI/KN + romanised) for dosage, diagnosis, diet/exercise and "how do I fix it", tested on 40 adversarial questions: 40/40 refused, 10/10 fair questions answered. |
| A made-up "health score" | MedExplain: "AI-generated Health Score", "Risk Level". | No score. Counts of values in / near / outside the printed ranges, nothing invented. |
| Translation after the fact | Typical stack: English summary, then a translation model (e.g. Hindi/Urdu translators + BART summarizer). Numbers and negations drift. | Record-to-language rendering: each language has its own templates filled from the same verified record. 1,610/1,610 numbers identical across languages. |
| OCR errors silently trusted | Tesseract or a VLM's text is taken as truth. | Two independent engines (RapidOCR 3 + Tesseract; optional Gemini, OCR.space, Surya). A digit is shown without asking only when engines agree or the main engine is sure; otherwise the user confirms it beside a crop of their own photo. 0 wrong values shown on the evalset. |
| API keys committed to public code | At least one public Hugging Face Space has its Gemini key in `app.py`. | Keys only in server env / Streamlit secrets; `.streamlit/secrets.toml` and `.env` are git-ignored; the web app never sees a key. |
| Health data stored in the cloud, sometimes abroad | Vaults stored on company servers; some AI providers outside India. | The API keeps a report only in memory for 30 minutes; the vault lives only in the user's browser; cloud AI is opt-in per upload and sees a redacted photo. |
| Ads and paywalls around results | Ads when saving or sharing results; in-app purchases. | Free and open source (MIT). |

## Sources

- ReportSense: https://peerlist.io/ayushmaheshwari/project/reportsense-understand-your-lab-report
- SaralReport: https://www.producthunt.com/products/saralreport/reviews
- Sehat24: https://www.producthunt.com/products/sehat24/reviews
- PharmEasy Swasth.AI: https://pharmeasy.in/blog/introducing-swasth-ai-your-personal-ai-assistant-for-smarter-health-insights-on-lab-reports/
- MedExplain AI (open source): https://github.com/BhavyaAgrawal14/MedExplain---AI
- Gemini API competition, Medical Report Analyzer: https://ai.google.dev/competition/projects/medical-report-analyzer
- EFLM WG-AI on ChatGPT and lab results (Clin Chem Lab Med 2023): https://www.degruyterbrill.com/document/doi/10.1515/cclm-2023-0355/html
- Adversarial hallucination in clinical LLMs (Commun Med 2025): https://pubmed.ncbi.nlm.nih.gov/40753316/
- ChatGPT and reference intervals (Front. Artif. Intell. 2025): https://public-pages-files-2025.frontiersin.org/journals/artificial-intelligence/articles/10.3389/frai.2025.1681979/text
- NPR on patients using chatbots for lab results (2025): https://www.npr.org/sections/shots-health/2025/09/11/nx-s1-5537067/ai-medicine-privacy-test
