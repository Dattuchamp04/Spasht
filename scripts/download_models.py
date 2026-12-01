"""Pre-download the optional models so the demo never downloads on stage.
python scripts/download_models.py [--medgemma] [--indic-ocr]"""
import argparse

from huggingface_hub import snapshot_download

ap = argparse.ArgumentParser()
ap.add_argument("--medgemma", action="store_true", help="MedGemma 1.5 4B GGUF Q4 (~2.5 GB; accept HAI-DEF terms first)")
ap.add_argument("--indic-ocr", action="store_true", help="bodhan-ai/indic-ocr (gated: request access on Hugging Face first)")
a = ap.parse_args()

for repo in ("d4data/biomedical-ner-all", "deepset/roberta-base-squad2"):
    print("downloading", repo)
    snapshot_download(repo, allow_patterns=["*.json", "*.txt", "*.safetensors", "*.model", "merges.txt", "vocab*"])
if a.medgemma:
    p = snapshot_download("unsloth/medgemma-1.5-4b-it-GGUF", allow_patterns=["*Q4_K_M*.gguf"])
    print("MedGemma GGUF in", p, "-> set SPASHT_MEDGEMMA_GGUF to the .gguf file")
if a.indic_ocr:
    print("Indic-OCR in", snapshot_download("bodhan-ai/indic-ocr"))
print("done. Enable with: SPASHT_ENABLE_NER=1 SPASHT_ENABLE_HF_QA=1")
