"""BUILD-TIME ONLY: reword English glossary definitions with MedGemma, gate every output
(Gate 2: no digits, no units, no new test names) and cache to glossary/paraphrase_cache.json.
No patient data is ever involved.   SPASHT_MEDGEMMA_GGUF=path python scripts/paraphrase_glossary.py"""
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from spasht.glossary import load  # noqa: E402
from spasht.gates import guard_model_text  # noqa: E402
from spasht.plugins.medgemma import paraphrase  # noqa: E402

g = load()
cache, rejected = {}, 0
for e in g.entries:
    src = e["what"]["en"]
    out = paraphrase(src)
    ok, why = guard_model_text(out, src, e["id"])
    if ok:
        cache[e["id"]] = out
    else:
        rejected += 1
        print(f"Gate 2 rejected {e['id']}: {why}")
(ROOT / "glossary" / "paraphrase_cache.json").write_text(json.dumps(cache, ensure_ascii=False, indent=1), encoding="utf-8")
print(f"cached {len(cache)}, rejected {rejected}")
