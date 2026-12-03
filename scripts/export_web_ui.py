"""Write web/lib/ui-en.json: the English screen text built into the web app, so the page renders real words
before the API answers (first paint, search engines, and while a sleeping free server wakes up).
Run after editing spasht/render/templates/en.yaml:  python scripts/export_web_ui.py
"""
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from spasht.render import LANGUAGES, templates  # noqa: E402

OUT = ROOT / "web" / "lib" / "ui-en.json"


def build() -> dict:
    t = templates("en")
    return {"ui": t["ui"], "chat": t.get("chat", {}), "flags": t["flags"], "categories": t["categories"],
            "languages": LANGUAGES}


def dump(data: dict) -> str:
    return json.dumps(data, ensure_ascii=False, indent=1, sort_keys=True) + "\n"


if __name__ == "__main__":
    OUT.write_text(dump(build()), encoding="utf-8")
    print(f"wrote {OUT.relative_to(ROOT)}")
