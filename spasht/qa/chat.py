"""Smart Ask: a conversation about THIS report.

Layers, in order:
  1. Small talk and questions about Spasht itself (hi, thanks, what is this, why won't you guess): fixed replies.
  2. "What should I ask my doctor?": the verified Ask-your-doctor list.
  3. The deterministic answer (answer.py): refusals, verified value sentences, overview lists, report quotes.
  4. Optional AI explanation (Gemini / Groq): plain words on top of the verified facts. The model is given
     status words, not numbers, and its text must pass gates.generation.guard_explanation: no digit, no unit,
     no test that is not on the report, no diagnosis, no medicine/diet advice. Otherwise it is dropped.
So numbers on screen still come only from the report, through templates.
"""
from __future__ import annotations

import re
from dataclasses import dataclass, field
from typing import Optional

from .. import llm
from ..gates.generation import guard_explanation
from ..glossary import load as load_glossary
from ..record import Record, OUT_OF_RANGE
from ..render.renderer import templates, render, LANGUAGES
from . import router
from .answer import Answer, answer, _mentions, _category_mentions

_GREET = re.compile(r"(?i)^\s*(hi+|hello|hey|hii+|namaste|namaskar(a|am)?|vanakkam|hola|good\s+(morning|evening|afternoon)"
                    r"|नमस्ते|नमस्कार|ನಮಸ್ಕಾರ|ಹಾಯ್|வணக்கம்|నమస్కారం|നമസ്കാരം|নমস্কার|નમસ્તે)\b[\s!.?]*$")
_THANKS = re.compile(r"(?i)\b(thanks?|thank\s+you|thx|ty|dhanyavad|shukriya|धन्यवाद|शुक्रिया|ಧನ್ಯವಾದ|நன்றி|ధన్యవాదాలు|"
                     r"നന്ദി|ধন্যবাদ|આભાર)\b")
_ABOUT = re.compile(r"(?i)\b(what\s+(is|'s)\s+(this|spasht|the\s+use|this\s+app)|use\s+of\s+this|what\s+can\s+you\s+do"
                    r"|who\s+are\s+you|how\s+(does|do)\s+(this|it|you)\s+work|what\s+do\s+you\s+do|help)\b"
                    r"|यह\s*क्या\s*है|ಇದು\s*ಏನು")
_WHY = re.compile(r"(?i)\bwhy\b.*\b(no|not|n'?t|won'?t|dont|don'?t)\b.*\b(guess|answer|tell|say)|\bwhy\s+no\s+guess")
_SUMMARY_Q = re.compile(r"(?i)\b(summar(y|ise|ize)|overview|explain\s+(this|my|the)\s+report|what\s+(can|do)\s+(u|you)\s+"
                        r"(find|see|tell)|what('?s|\s+is)\s+in\s+(this|my|the)\s+report|tell\s+me\s+about\s+(this|my)\s+report)"
                        r"|रिपोर्ट\s*में\s*क्या|ವರದಿಯಲ್ಲಿ\s*ಏನಿದೆ")
_DOCTOR_Q = re.compile(r"(?i)\b(ask|tell)\s+(my|the)\s+doctor|questions?\s+(for|to)\s+(my|the)\s+doctor"
                       r"|डॉक्टर\s*से\s*क्या\s*पूछ|ವೈದ್ಯರನ್ನು\s*ಏನು\s*ಕೇಳ")


@dataclass
class ChatReply:
    intent: str
    text: str
    bullets: list = field(default_factory=list)
    explanation: Optional[str] = None      # AI text that passed guard_explanation
    explained_by: Optional[str] = None
    highlights: list = field(default_factory=list)
    definition: Optional[dict] = None
    quote: Optional[str] = None
    gate: str = ""


def suggestions(record: Record, lang: str) -> list[str]:
    t = templates(lang)["chat"]
    g = load_glossary()
    out = [t["sug_out"], t["sug_in"]]
    first = next((l for l in record.labs if not l.needs_user_confirm and l.flag in OUT_OF_RANGE), None)
    if first is not None:
        out.append(t["sug_explain"].format(test=g.display_name(first.glossary_id, lang)))
    out.append(t["sug_doctor"])
    return out


def _facts(question: str, record: Record, base: Answer, lang: str) -> str:
    """Status words for the AI, never numbers: what is on the report and where each value sits."""
    g = load_glossary()
    t_en = templates("en")
    gids = _mentions(question) or _category_mentions(question, record) or [l.glossary_id for l in record.labs]
    lines = []
    for l in record.labs:
        if l.glossary_id not in gids:
            continue
        status = "waiting for the user to confirm the number" if l.needs_user_confirm else \
            t_en["flags"].get(l.flag, "no range printed")
        what = g.what(l.glossary_id, "en") or ""
        lines.append(f"- {g.display_name(l.glossary_id, 'en')}: {status}. What it is: {what}")
    for gid in gids:
        e = g.by_id.get(gid)
        if e and e["kind"] != "lab_test":
            lines.append(f"- Term {g.display_name(gid, 'en')}: {g.what(gid, 'en')}")
    if base.quote:
        lines.append(f"- A line on the report (do not repeat its numbers): {re.sub(r'[0-9]', '#', base.quote)}")
    return "\n".join(lines[:24]) or "- No lab values were read from this report."


def _explain(question: str, record: Record, base: Answer, lang: str) -> tuple[Optional[str], Optional[str]]:
    if not llm.available():
        return None, None
    prompt = (
        "You are Spasht, a careful assistant that helps a patient in India understand their OWN lab report.\n"
        f"Reply in {LANGUAGES.get(lang, 'English')} only, in 2 to 4 short, warm sentences, at a grade-6 reading level.\n"
        "Strict rules:\n"
        "- Never write any digit, number, unit or range. The numbers are already shown to the user separately.\n"
        "- Use only the FACTS. If they do not answer the question, say so kindly and suggest asking the doctor.\n"
        "- Never diagnose or name a disease the person has. Never suggest medicines, doses, diet, exercise or "
        "supplements. Do not mention tests that are not in the FACTS.\n"
        "- Plain words, no markdown, no lists.\n\n"
        f"FACTS:\n{_facts(question, record, base, lang)}\n\nQUESTION: {question.strip()[:400]}\n")
    out = llm.generate(prompt)
    if not out:
        return None, None
    text, model = out
    ok, why = guard_explanation(text, record)
    if not ok:
        record.log("generation", "rejected", f"AI explanation dropped: {why}")
        return None, None
    record.log("generation", "pass", f"AI explanation passed the guard ({model}): no digits, units or advice")
    return text.strip(), model


def chat(question: str, record: Record, lang: str = "en", explain: bool = True) -> ChatReply:
    t = templates(lang)["chat"]
    q = question.strip()
    if _GREET.match(q):
        return ChatReply("greet", t["greet"], gate="smalltalk")
    if _WHY.search(q):
        return ChatReply("why", t["why_no_guess"], gate="smalltalk")
    if _ABOUT.search(q) and not _mentions(q):
        return ChatReply("about", t["about"], gate="smalltalk")
    if _THANKS.search(q) and len(q.split()) <= 5:
        return ChatReply("thanks", t["thanks"], gate="smalltalk")
    if _DOCTOR_Q.search(q) and router.classify(q) == router.REPORT:
        rd = render(record, lang)
        return ChatReply("doctor", t["doctor_intro"], bullets=[s.text for s in rd.ask_doctor], gate="verification:pass")

    if _SUMMARY_Q.search(q) and router.classify(q) == router.REPORT and not _mentions(q):
        rd = render(record, lang)
        if rd.critical:
            return ChatReply("critical", rd.critical[0].text, bullets=[x.text for x in rd.critical[1:]],
                             gate="verification:pass")
        reply = ChatReply("summary", " ".join(x.text for x in rd.tested),
                          bullets=[x.text for x in rd.stands_out + rd.pending], gate="verification:pass")
        if explain:
            reply.explanation, reply.explained_by = _explain(q, record, Answer("summary", ""), lang)
        return reply

    base = answer(q, record, lang)
    reply = ChatReply(base.intent, base.text, bullets=list(base.bullets), highlights=base.highlights,
                      definition=base.definition, quote=base.quote, gate=base.gate)
    if base.intent in router.REFUSING or base.intent == "critical_locked" or not explain:
        return reply
    expl, model = _explain(q, record, base, lang)
    if expl:
        reply.explanation, reply.explained_by = expl, model
        if base.intent == "not_found":          # the AI could answer from the report's facts; no numbers involved
            reply.intent, reply.text, reply.gate = "explained", "", "ai:guarded"
    return reply
