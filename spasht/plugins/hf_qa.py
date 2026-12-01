"""Extractive QA with deepset/roberta-base-squad2 (CC BY 4.0). It can only point at a
span of the report; it cannot write. SQuAD 2.0 training lets it say 'no answer'."""
from __future__ import annotations

from functools import lru_cache
from typing import Optional

MODEL = "deepset/roberta-base-squad2"


@lru_cache(maxsize=1)
def _pipe():
    from transformers import pipeline
    return pipeline("question-answering", model=MODEL, device=-1)


def extract_answer(question: str, context: str, min_score: float = 0.30) -> Optional[tuple[int, int, float]]:
    r = _pipe()(question=question, context=context, handle_impossible_answer=True)
    if not r or not r.get("answer") or r["score"] < min_score or r["end"] <= r["start"]:
        return None
    return r["start"], r["end"], float(r["score"])
