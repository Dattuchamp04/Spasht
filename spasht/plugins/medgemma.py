"""MedGemma 1.5 4B (GGUF, CPU via llama.cpp) - BUILD-TIME glossary rewording only.

It never sees a patient report. It rewords our English definitions into even simpler
English; every output passes Gate 2 (no digits, no units, no new test names) before
it is cached to glossary/paraphrase_cache.json. Use requires accepting Google's
Health AI Developer Foundations terms.
"""
from __future__ import annotations

import os
from functools import lru_cache

PROMPT = ("Rewrite this medical definition for a patient with no medical training. One or two short "
          "sentences, everyday words, no numbers, no advice, do not mention any other test.\n\n"
          "Definition: {d}\n\nRewritten:")


@lru_cache(maxsize=1)
def _llm():
    from llama_cpp import Llama
    path = os.environ["SPASHT_MEDGEMMA_GGUF"]
    return Llama(model_path=path, n_ctx=1024, n_threads=os.cpu_count() or 4, verbose=False)


def paraphrase(definition: str) -> str:
    out = _llm().create_chat_completion(messages=[{"role": "user", "content": PROMPT.format(d=definition)}],
                                        max_tokens=96, temperature=0.2)
    return out["choices"][0]["message"]["content"].strip()
