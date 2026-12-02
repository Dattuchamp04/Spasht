"""Spasht API on a free Hugging Face Space.

The Space uses the Gradio SDK only because it is the free one: it runs `python app.py` on CPU Basic
(2 vCPU, 16 GB RAM). Gradio itself is not used. On start this file fetches the latest Spasht code
from GitHub and serves its FastAPI app on port 7860, so "Restart Space" ships the newest version.
"""
import os
import shutil
import subprocess
import sys

REPO = os.environ.get("SPASHT_REPO", "https://github.com/Dattuchamp04/Spasht.git")
REF = os.environ.get("SPASHT_REF", "main")
DEST = "/tmp/spasht"

shutil.rmtree(DEST, ignore_errors=True)
subprocess.run(["git", "clone", "--depth", "1", "--branch", REF, REPO, DEST], check=True)
sys.path.insert(0, DEST)
os.chdir(DEST)

import uvicorn  # noqa: E402

from api.main import app  # noqa: E402

if __name__ == "__main__":
    uvicorn.run(app, host="0.0.0.0", port=int(os.environ.get("GRADIO_SERVER_PORT", "7860")))
