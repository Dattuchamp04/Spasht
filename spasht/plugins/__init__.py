"""Optional model plug-ins. Every one is OFF by default and has a tested fallback,
so the core app runs on a laptop with no GPU and no internet.

  SPASHT_ENABLE_NER=1     d4data/biomedical-ner-all (adds disease/drug/symptom terms)
  SPASHT_ENABLE_HF_QA=1   deepset/roberta-base-squad2 (extractive answers for free-form questions)
  SPASHT_OCR=indic        bodhan-ai/indic-ocr (gated on Hugging Face; request access first)
  SPASHT_MEDGEMMA_GGUF=/path/to/medgemma-1.5-4b-it-Q4_K_M.gguf  (build-time glossary rewording only)
"""
