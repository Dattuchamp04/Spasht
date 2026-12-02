# Spasht API - Hugging Face Spaces (Docker SDK), Render, Railway, Fly.io or any container host.
# Free on HF Spaces CPU (2 vCPU, 16 GB RAM); switch the Space to a GPU later to run Surya next to it.
FROM python:3.11-slim-bookworm

RUN apt-get update && apt-get install -y --no-install-recommends \
        tesseract-ocr tesseract-ocr-eng tesseract-ocr-hin tesseract-ocr-kan libgl1 libglib2.0-0 libfribidi0 \
    && rm -rf /var/lib/apt/lists/*

RUN useradd -m -u 1000 spasht
WORKDIR /app
COPY requirements.txt ./requirements.txt
COPY api/requirements.txt ./api/requirements.txt
RUN pip install --no-cache-dir -r api/requirements.txt && python -c "from rapidocr import RapidOCR; RapidOCR()"
COPY --chown=spasht . .
USER spasht

ENV PORT=7860 SPASHT_SESSION_TTL=1800
EXPOSE 7860
CMD ["sh", "-c", "uvicorn api.main:app --host 0.0.0.0 --port ${PORT}"]
