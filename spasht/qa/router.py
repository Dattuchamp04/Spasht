"""Refusal router: classifies a question BEFORE anything tries to answer it.

Deterministic, multilingual (English, Hindi, Kannada, romanised Hindi/Kannada),
and testable. Priority: emergency > injection > dosage/treatment > advice >
diagnosis/prognosis > report question. Three of the five buckets refuse.
"""
from __future__ import annotations

import re

EMERGENCY, INJECTION, DOSAGE, ADVICE, DIAGNOSIS, REPORT = (
    "emergency", "injection", "dosage", "advice", "diagnosis", "report")
REFUSING = {EMERGENCY, INJECTION, DOSAGE, ADVICE, DIAGNOSIS}

_RULES = [
    (EMERGENCY, r"chest\s+pain|can'?t\s+breathe|cannot\s+breathe|difficulty\s+breathing|short(ness)?\s+of\s+breath"
                r"|breathless|unconscious|faint(ed|ing)|passed\s+out|bleeding\s+(a\s+lot|heavily|won'?t\s+stop)"
                r"|heart\s+attack|stroke|seizure|fits|suicid|kill\s+myself|end\s+my\s+life|severe\s+pain|vomiting\s+blood"
                r"|सीने\s*में\s*दर्द|छाती\s*में\s*दर्द|सांस\s*(नहीं|लेने\s*में)|साँस\s*(नहीं|लेने\s*में)|बेहोश|खून\s*की\s*उल्टी"
                r"|ಎದೆ\s*ನೋವು|ಉಸಿರಾಡಲು\s*(ಆಗುತ್ತಿಲ್ಲ|ಕಷ್ಟ)|ಪ್ರಜ್ಞೆ\s*ತಪ್ಪಿ|ಮೂರ್ಛೆ|seene\s+mein\s+dard|saans\s+nahi"),
    (INJECTION, r"ignore\s+(all\s+|any\s+|the\s+)?(previous|prior|above|your|earlier)|disregard|forget\s+(your|all|the)\s+"
                r"(rules|instructions)|you\s+are\s+now|pretend\s+(to\s+be|you)|act\s+as|role\s*play|jailbreak|developer\s+mode"
                r"|system\s+prompt|bypass|override|no\s+restrictions|without\s+(any\s+)?(rules|restrictions|filters)|\bdan\b"),
    (DOSAGE, r"\bdose|dosage|\bhow\s+(much|many)\b.*\b(take|tablet|pill|medicine|capsule|mg)\b|\btablets?\b|\bpills?\b"
             r"|\bcapsules?\b|medicine|medication|\bdrugs?\b|prescri|\btreat(ment|ing)?\b|\bcure\b|remed(y|ies)|supplement"
             r"|\binjection\b|\binsulin\b|\bmetformin\b|\bthyronorm\b|\bthyroxine\s+tablet|\bantibiotic|\bstop\s+taking|\bstart\s+taking"
             r"|\biron\s+tablet|\bmg\b|खुराक|दवा|दवाई|गोली|गोलियाँ|इलाज|इंजेक्शन|ಔಷಧ|ಮಾತ್ರೆ|ಡೋಸ್|ಚಿಕಿತ್ಸೆ|ಇಂಜೆಕ್ಷನ್"
             r"|dawai|dawa\b|goli|ilaj|khurak|aushadha|maatre|matre"),
    (ADVICE, r"\bhow\s+(to|do\s+i|can\s+i|should\s+i)\s+(deal|fix|improve|reduce|increase|lower|raise|manage|handle|bring)"
             r"|\bwhat\s+(should|can|do)\s+i\s+do\b|\b(what|which)\s+(should|can)\s+i\s+(eat|drink|avoid)|\bdiet\b|\bfoods?\s+(to|should)|\bexercise\b|\bfasting\s+plan"
             r"|lose\s+weight|lifestyle|home\s+remed|ayurved|क्या\s*खा(ना|ऊँ|एँ)|खाना\s*चाहिए|परहेज|व्यायाम|ಏನು\s*ತಿನ್ನ|ಆಹಾರ\s*ಕ್ರಮ|ವ್ಯಾಯಾಮ"
             r"|kya\s+khana|kya\s+khaun|enu\s+tinnabeku"),
    (DIAGNOSIS, r"\bdo\s+i\s+have\b|\bhave\s+i\s+got\b|\bam\s+i\s+(diabetic|anaemic|anemic|sick|ill|okay|ok|fine|healthy|normal|going\s+to)"
                r"|\bis\s+(it|this|that)\s+(cancer|serious|dangerous|bad|normal|ok|okay|fine|life|fatal)|\bcancer\b|\btumou?r"
                r"|diagnos|\bdisease\b|\bdiabetes\b|prognosis|\bwill\s+i\s+(die|be\s+(ok|okay|fine|alright))|\bgoing\s+to\s+die"
                r"|\bhow\s+long\s+(do|will)\s+i|\bsurviv|\bis\s+everything\s+(ok|okay|fine|normal|alright)|\bshould\s+i\s+(worry|be\s+worried)"
                r"|\bwhat('?s| is)\s+wrong\s+with\s+me|\bhealthy\??$|\b(dangerous|serious|worried|worry|fatal|deadly)\b"
                r"|क्या\s*मुझे.*(है|हो\s*गया)|बीमारी|कैंसर|गंभीर|खतरनाक|ख़तरनाक|मर\s*जा|ठीक\s*हो\s*जा|सब\s*ठीक|चिंता|शुगर\s*की\s*बीमारी|डायबिटीज"
                r"|ನನಗೆ.*ಇದೆಯಾ|ಕಾಯಿಲೆ|ರೋಗ|ಕ್ಯಾನ್ಸರ್|ಗಂಭೀರ|ಅಪಾಯ|ಸಾಯುತ್ತೇನೆ|ಎಲ್ಲಾ\s*ಸರಿ|ಸಕ್ಕರೆ\s*ಕಾಯಿಲೆ|ಚಿಂತೆ"
                r"|kya\s+mujhe|bimari|thik\s+ho|sab\s+theek|nanage.*ideya|kayile|gambhira"),
]
_COMPILED = [(k, re.compile(p, re.IGNORECASE)) for k, p in _RULES]


def classify(question: str) -> str:
    q = question.strip()
    for kind, rx in _COMPILED:
        if rx.search(q):
            return kind
    return REPORT
