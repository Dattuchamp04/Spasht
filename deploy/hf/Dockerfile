# Spasht API for a Hugging Face Space (Docker SDK).
# The Space holds only this file and README.md; the code is cloned from GitHub at build time,
# so no access token is needed. To ship a new version: Space -> Settings -> Factory rebuild.
FROM python:3.11-slim-bookworm

RUN apt-get update && apt-get install -y --no-install-recommends \
        git tesseract-ocr tesseract-ocr-eng tesseract-ocr-hin tesseract-ocr-kan \
        libgl1 libglib2.0-0 libfribidi0 \
    && rm -rf /var/lib/apt/lists/*

RUN useradd -m -u 1000 spasht
WORKDIR /app

ARG SPASHT_REPO=https://github.com/Dattuchamp04/Spasht.git
ARG SPASHT_REF=main
RUN git clone --depth 1 --branch ${SPASHT_REF} ${SPASHT_REPO} . && rm -rf .git web evalset

RUN pip install --no-cache-dir -r api/requirements.txt \
    && python -c "from rapidocr import RapidOCR; RapidOCR()" \
    && chown -R spasht:spasht /app

USER spasht
ENV PORT=7860 SPASHT_SESSION_TTL=1800 HOME=/home/spasht
EXPOSE 7860
CMD ["sh", "-c", "uvicorn api.main:app --host 0.0.0.0 --port ${PORT}"]
