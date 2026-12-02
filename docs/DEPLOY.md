# Deploying Spasht 2.0

Two pieces: the **API** (Python, FastAPI, does the reading and checking) and the **web app** (Next.js).
The Streamlit app in `app/` still works on its own and is kept as the quick demo.

## 1. API on Hugging Face Spaces (free: 2 vCPU, 16 GB RAM)

1. Create a Space at https://huggingface.co/new-space: SDK **Docker**, template **Blank**, hardware **CPU basic (free)**.
2. Push this repository to the Space, with the Space's README taken from `deploy/hf/README.md`:
   ```bash
   git clone https://huggingface.co/spaces/<you>/spasht-api hf-space
   rsync -a --exclude .git --exclude web/node_modules ./ hf-space/   # or copy the files
   cp deploy/hf/README.md hf-space/README.md
   cd hf-space && git add -A && git commit -m "Spasht API" && git push
   ```
3. In the Space's **Settings → Variables and secrets** add (all optional):
   - `GEMINI_API_KEY` (AI explanations in Ask, Gemini photo reader)
   - `SPASHT_CORS_ORIGINS` = your Vercel URL, e.g. `https://spasht.vercel.app`
4. When it says **Running**, open `https://<you>-spasht-api.hf.space/api/health`.

Later, to run Surya OCR: switch the Space hardware to a GPU, install `requirements-models.txt`, set `SPASHT_SURYA=1`.

## 2. Web app on Vercel (free)

1. https://vercel.com/new → import the GitHub repo → **Root directory: `web`**.
2. Environment variable `NEXT_PUBLIC_API_URL` = `https://<you>-spasht-api.hf.space`.
3. Deploy. Every push to `main` redeploys.

## Local

```bash
uvicorn api.main:app --reload --port 8000          # API, docs at http://localhost:8000/docs
cd web && npm install && npm run dev                # web app at http://localhost:3000
streamlit run app/streamlit_app.py                  # the original Streamlit app
```
On Windows use `.\.venv\Scripts\python.exe -m uvicorn api.main:app --port 8000`.
