"""Text generation with Google Gemini (or Groq), for plain-language explanations only.

The model never states a number: its output passes gates.generation.guard_explanation, which rejects any digit,
unit, unknown test name, diagnosis or treatment advice. Numbers always come from Spasht's templates.
Keys: GEMINI_API_KEY and/or GROQ_API_KEY (env or Streamlit secrets). Without a key, Spasht answers without it.
"""
from __future__ import annotations

import os
from typing import Optional

from .ingest import vision_llm as _v


def available() -> bool:
    return _v.gemini_available() or _v.groq_available()


def generate(prompt: str, max_tokens: int = 400) -> Optional[tuple[str, str]]:
    """(text, model) from the first provider that answers, or None."""
    if _v.gemini_available():
        try:
            def call(model):
                return _v._post_json(
                    f"https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent",
                    {"contents": [{"parts": [{"text": prompt}]}],
                     "generationConfig": {"temperature": 0.3, "maxOutputTokens": max_tokens}},
                    {"x-goog-api-key": _v._key("GEMINI_API_KEY")})
            data, model = _v._try_models(_v._models("SPASHT_GEMINI_TEXT_MODEL", _v.GEMINI_MODELS), call)
            text = "".join(p.get("text", "") for p in data["candidates"][0]["content"]["parts"]).strip()
            if text:
                return text, f"gemini:{model}"
        except Exception as e:  # network, quota, safety block: fall through
            print(f"[spasht] Gemini text failed: {type(e).__name__}: {str(e)[:160]}")
    if _v.groq_available():
        try:
            def call(model):
                return _v._post_json("https://api.groq.com/openai/v1/chat/completions",
                                     {"model": model, "temperature": 0.3, "max_tokens": max_tokens,
                                      "messages": [{"role": "user", "content": prompt}]},
                                     {"Authorization": f"Bearer {_v._key('GROQ_API_KEY')}"})
            models = [os.environ.get("SPASHT_GROQ_TEXT_MODEL", "").strip() or "llama-3.3-70b-versatile"]
            data, model = _v._try_models(models, call)
            text = data["choices"][0]["message"]["content"].strip()
            if text:
                return text, f"groq:{model}"
        except Exception as e:
            print(f"[spasht] Groq text failed: {type(e).__name__}: {str(e)[:160]}")
    return None
