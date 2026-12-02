"""Spasht API on a free Hugging Face Space.

The Space uses the Gradio SDK only because it is the free one: it simply runs `python app.py`.
Gradio itself is not used. On start this file fetches the latest Spasht code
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

# Free Spaces run on ZeroGPU hardware, which refuses to start unless the app declares one GPU function
# and reports start-up (Gradio normally does that on launch). Spasht never uses the GPU: it reads on CPU.
try:
    import spaces  # noqa: E402

    @spaces.GPU(duration=5)
    def gpu_available() -> bool:
        return True

    if spaces.zero.zerogpu_mode_enabled():
        spaces.zero.startup()
except ImportError:  # not on a ZeroGPU Space
    pass

from api.main import app  # noqa: E402

if __name__ == "__main__":
    uvicorn.run(app, host="0.0.0.0", port=int(os.environ.get("GRADIO_SERVER_PORT", "7860")))
