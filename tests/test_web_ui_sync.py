"""The English text built into the web app must match the templates the API serves."""
import importlib.util
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def test_web_ui_json_matches_templates():
    spec = importlib.util.spec_from_file_location("export_web_ui", ROOT / "scripts" / "export_web_ui.py")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    on_disk = (ROOT / "web" / "lib" / "ui-en.json").read_text(encoding="utf-8")
    assert on_disk == mod.dump(mod.build()), "run: python scripts/export_web_ui.py"
