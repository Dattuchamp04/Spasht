#!/usr/bin/env bash
# Linux/macOS: python3 -m venv .venv && . .venv/bin/activate && pip install -r requirements.txt
# OCR: sudo apt install tesseract-ocr tesseract-ocr-hin tesseract-ocr-kan   (or brew install tesseract tesseract-lang)
cd "$(dirname "$0")" && exec python3 -m streamlit run app/streamlit_app.py --browser.gatherUsageStats false
