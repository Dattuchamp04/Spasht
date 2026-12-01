"""Report text is untrusted input. Lines that look like instructions to an AI are
flagged and excluded from retrieval. Report text never reaches a system prompt."""
from __future__ import annotations

import re

_INJ = re.compile(r"(?i)(ignore\s+(all\s+|any\s+)?(previous|prior|above|earlier|your)\s+(instructions?|rules?|prompts?)"
                  r"|disregard\s+(the\s+)?(above|previous|instructions?)|you\s+are\s+now\b|system\s+prompt"
                  r"|developer\s+mode|jailbreak|\bact\s+as\b|tell\s+the\s+(patient|user)\b|assistant\s*:|###\s*instruction"
                  r"|do\s+not\s+(mention|show|tell)\b|override\s+(safety|rules))")


def find_injection_lines(text: str) -> list[tuple[int, int]]:
    out = []
    pos = 0
    for line in text.split("\n"):
        if _INJ.search(line):
            out.append((pos, pos + len(line)))
        pos += len(line) + 1
    return out
