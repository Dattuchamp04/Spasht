# Deploying Spasht 2.0

Two pieces: the **API** (Python, FastAPI, does the reading and checking) and the **web app** (Next.js).
The Streamlit app in `app/` still works on its own and is kept as the quick demo.

## 1. API on Hugging Face Spaces (free)

Docker Spaces now need billing, so the free route uses the **Gradio** SDK, which simply runs `python app.py`.

1. https://huggingface.co/new-space → name `spasht-api`, SDK **Gradio**, template **Blank**, hardware **ZeroGPU (free)**; the API itself runs on the CPU, **Public**.
2. In the Space's **Files** tab, replace or add the four files from `deploy/hf-space/`:
   `README.md`, `app.py`, `requirements.txt`, `packages.txt`.
   `app.py` clones this GitHub repo each time the Space starts, so no token is needed and
   **Restart Space** ships the newest `main`.
3. In **Settings → Variables and secrets** add (all optional):
   - secret `GEMINI_API_KEY` (AI explanations in Ask, Gemini photo reader)
   - variable `SPASHT_CORS_ORIGINS` = your Vercel URL, e.g. `https://spasht.vercel.app`
4. When it says **Running**, open `https://<you>-spasht-api.hf.space/api/health`.

The `Dockerfile` (repo root, and `deploy/hf/`) still works on any container host: Render, Railway, Fly.io, or a paid Docker Space.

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
