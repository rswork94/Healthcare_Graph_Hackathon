"""Greetings and "what is this?" messages: answered with what the tool is for, without retrieval.

A message like "hi", "hii", "hello there" or "what can you do?" has no clinical entity to look
up; sending it through retrieval and the model would only return an answer built from weakly
related evidence. The query graph answers it straight after the guard and the PHI scrub, with
no model call, and offers a few questions the knowledge graph can answer.

The guard's embedding probe skips small talk (``Guard.screens_semantically``): the vocabulary
here is closed (greetings, "what can you do", courtesies), so it cannot carry an attack, and a
word or two gives the probe too little to go on (it scored "hi" 0.96 as prompt extraction).
"""

from __future__ import annotations

import re

from hcgraph.schemas import ALL_HOSPITALS

#: Greetings, with any run of repeated letters ("hiii", "heyyy", "hellooo").
_GREETING = re.compile(
    r"(hi+|hey+|hel+o+|hiya|howdy|yo|hola|namaste|greetings|good (morning|afternoon|evening|day))"
    r"( there| all| everyone| team| hcgraph)?"
)
#: Questions about the tool itself.
_ABOUT = re.compile(
    r"(help|start|menu|"
    r"(what|who) (are|r) (you|u)|"
    r"what (is|s) (this|this tool|this app|hcgraph)|"
    r"what can (you|i) (do|ask)( here| you)?|"
    r"what do you do|how (does|do) (this|it|you) work|"
    r"how can you help( me)?|what is (the )?purpose( of (this|the) (tool|app))?)"
)
#: Short courtesies that may follow a greeting ("hi, how are you?").
_COURTESY = re.compile(r"(how are (you|u)( doing)?|how is it going|whats up|sup|thanks?|thank you)")
_NOISE = re.compile(r"[^a-z ]+")


def _normalize(text: str) -> str:
    lowered = text.casefold().replace("'", "").replace("\u2019", "")  # straight and curly apostrophes
    return " ".join(_NOISE.sub(" ", lowered).split())


def is_small_talk(text: str) -> bool:
    """True for a greeting or a question about the tool, alone or joined by a courtesy."""
    normalized = _normalize(text)
    if not normalized or len(normalized) > 80:
        return False
    parts = [p for p in re.split(r"\b(?:and|so)\b", normalized) if p.strip()]
    pieces: list[str] = []
    for part in parts:
        pieces.extend(_split_greeting(part.strip()))
    if not pieces:
        return False
    return all(_GREETING.fullmatch(p) or _ABOUT.fullmatch(p) or _COURTESY.fullmatch(p) for p in pieces)


def _split_greeting(part: str) -> list[str]:
    """ "hi what can you do" -> ["hi", "what can you do"]."""
    match = _GREETING.match(part)
    if match and match.end() < len(part) and part[match.end()] == " ":
        rest = part[match.end() :].strip()
        return [part[: match.end()], rest] if rest else [part[: match.end()]]
    return [part]


#: Questions to offer, by tenant; each is answered from that hospital's graph.
EXAMPLES: dict[str, list[str]] = {
    "hosp_alpha": [
        "When amiodarone is added to warfarin, which enzyme explains the interaction, "
        "how should it be managed, and what monitoring is needed?",
        "Which renal dose rule applies to dabigatran in chronic kidney disease stage 4, "
        "and what dose does it give?",
        "Does rivaroxaban need prior authorization on our formulary, and what are the criteria?",
        "What is our internal requirement for audit log review, and which regulation section governs it?",
    ],
    "hosp_beta": [
        "When verapamil is added to digoxin, which enzyme or transporter explains the interaction, "
        "how should it be managed, and what monitoring is needed?",
        "What renal dose adjustment does the renal dosing reference give for ciprofloxacin?",
        "Does daptomycin need prior authorization on our formulary, and what are the criteria?",
        "What is our internal requirement for consent collection, and which regulation section governs it?",
    ],
    # An admin reads every hospital (ADR 0013).
    ALL_HOSPITALS: [
        "Which formulary tier is rivaroxaban on at Alpha General Hospital and at Beta Medical Centre?",
        "Does daptomycin need prior authorization at Beta Medical Centre, and what are the criteria?",
        "When amiodarone is added to warfarin, which enzyme explains the interaction, "
        "how should it be managed, and what monitoring is needed?",
        "What is Alpha General Hospital's internal requirement for audit log review, "
        "and which regulation section governs it?",
    ],
}

INTRO = (
    "Hello! I am hcgraph, a question-answering assistant for hospital staff.\n\n"
    "I answer questions about your hospital's clinical guidelines, drug formulary, drug interactions, "
    "renal dosing, prior authorization rules, billing and coding policies, and HIPAA and DISHA privacy "
    "rules. Each answer is built from a knowledge graph of those documents, cites the passages it "
    "used, and is checked claim by claim before you see it.\n\n"
    "The documents are synthetic, and answers are protocol-level reference, not medical advice. "
    "Ask a question, or try one of these:"
)


INTRO_ALL_HOSPITALS = INTRO.replace(
    "I answer questions about your hospital's clinical guidelines, drug formulary,",
    "As an admin you can ask about every hospital on this service: their clinical guidelines, "
    "drug formularies,",
).replace(
    "and is checked claim by claim before you see it.",
    "says which hospital each rule belongs to, and is checked claim by claim before you see it.",
)


def intro_for(scope: str) -> tuple[str, list[str]]:
    """The reply and the example questions offered with it, for the graph the caller reads."""
    intro = INTRO_ALL_HOSPITALS if scope == ALL_HOSPITALS else INTRO
    return intro, list(EXAMPLES.get(scope, EXAMPLES["hosp_alpha"]))
