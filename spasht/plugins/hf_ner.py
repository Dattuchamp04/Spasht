"""Biomedical NER with d4data/biomedical-ner-all (DistilBERT, Apache-2.0).
Adds diseases, drugs and symptoms the glossary does not cover. These terms are
highlighted but get NO generated explanation: the card says to ask the doctor."""
from __future__ import annotations

from functools import lru_cache

from ..record import Entity

MODEL = "d4data/biomedical-ner-all"
_TYPE = {"Disease_disorder": "disease", "Medication": "drug", "Sign_symptom": "symptom"}


@lru_cache(maxsize=1)
def _pipe():
    from transformers import pipeline
    return pipeline("token-classification", model=MODEL, aggregation_strategy="simple", device=-1)


def ner_entities(text: str, min_score: float = 0.70) -> list[Entity]:
    out = []
    for r in _pipe()(text):
        t = _TYPE.get(r.get("entity_group"))
        if t and r["score"] >= min_score and r["end"] > r["start"]:
            out.append(Entity(term=text[r["start"]:r["end"]], type=t, span=(r["start"], r["end"]),
                              glossary_id=None, confidence=float(r["score"]), source="ner_model"))
    return out
