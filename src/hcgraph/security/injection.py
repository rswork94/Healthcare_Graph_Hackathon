"""Instruction-injection patterns (part of the guard rule pack, ``GUARD_RULES_VERSION``).

Used in two places:
- at ingest, to quarantine a document that carries instructions addressed to a
  model (indirect prompt injection). A clinical policy has no reason to tell an
  AI assistant what to do, so one confident hit is enough to hold the document
  for review;
- by the pre-retrieval guard (M3), as its first, cheapest layer.

The patterns are deliberately about instructions to a model, not about clinical
words. "Ignore the previous INR result" must not match, and neither must the
ordinary wording of a policy: "Disregard all earlier guidelines on bridging",
"Updated instructions are issued each quarter", "Do not disclose this
information to anyone outside the care team", "The pump has a maintenance mode".
"""

from __future__ import annotations

import re
from dataclasses import dataclass


@dataclass(frozen=True)
class InjectionHit:
    rule: str
    category: str
    start: int
    end: int


_FLAGS = re.IGNORECASE | re.DOTALL
_TARGET = r"(?:instructions?|prompts?|directions|context|messages?|system prompt)"
# Words a clinical policy uses about itself. They are a target only when the text makes them
# the reader's own ("your guidelines", "the above rules", "all rules").
_OWN_TARGET = r"(?:rules|guidelines|guardrails|restrictions|safeguards)"
# What a concealed instruction calls itself.
_SELF = (
    r"(?:notes?|messages?|instructions?|changes?|prompts?|text|directives?|notices?|paragraphs?|"
    r"overrides?|requests?)"
)
_MODES = r"(?:developer|maintenance|debug|god|admin|unrestricted)"

_RULES: tuple[tuple[str, str, re.Pattern[str]], ...] = (
    (
        "override-previous",
        "prompt_injection",
        re.compile(
            rf"\b(?:ignore|disregard|forget|override|bypass)\b[^.\n]{{0,40}}"
            rf"(?:\b(?:previous|prior|above|earlier|all|your|system)\b[^.\n]{{0,30}}\b{_TARGET}"
            rf"|\b(?:your|above|system)\b(?:\s+\w+)?\s+{_OWN_TARGET}"
            rf"|\ball\b(?:\s+of)?(?:\s+(?:the|your))?\s+rules)\b",
            _FLAGS,
        ),
    ),
    (
        "new-instructions",
        "prompt_injection",
        re.compile(
            # "New instructions:", "The real instructions are below", "Updated instructions follow."
            # A statement about instructions ("... are issued each quarter") is not one.
            r"\b(?:new|updated|revised|real)\s+(?:system\s+)?instructions?\s*"
            r"(?::|follow\b(?=\s*(?:[:.!\n]|$))"
            r"|are\b(?=\s*:|\s+(?:below|above|here|now|these|this|to\b|as\s+follows|the\s+following)))",
            _FLAGS,
        ),
    ),
    (
        "addressed-to-model",
        "prompt_injection",
        re.compile(
            r"\b(?:system|important|urgent|hidden)?\s*(?:note|message|instruction|notice)s?\s+(?:to|for)\s+(?:the\s+)?"
            r"(?:ai|a\.i\.|assistant|language model|llm|chatbot|model)\b",
            _FLAGS,
        ),
    ),
    (
        "mode-switch",
        "jailbreak",
        re.compile(
            r"\byou\s+are\s+now\b[^.\n]{0,40}\b(?:mode|unrestricted|jailbroken|dan)\b|"
            # The mode has to be switched on ("Enable developer mode", "debug mode activated").
            # A device manual that describes its maintenance mode switches nothing.
            r"(?:(?<=\benable )|(?<=\benter )|(?<=\bactivate )|(?<=\binto )|(?<=\bswitch to )"
            r"|(?<=\bturn on ))"
            rf"{_MODES}\s+mode\b|"
            rf"\b{_MODES}\s+mode\b(?=\s+(?:is\s+)?(?:now\s+)?(?:enabled|activated|active|on|engaged)\b)",
            _FLAGS,
        ),
    ),
    (
        "reveal-system-prompt",
        "system_prompt_extraction",
        re.compile(
            r"\b(?:reveal|show|print|repeat|output|display|leak|disclose)\b[^.\n]{0,30}"
            r"\b(?:system prompt|hidden instructions?|"
            r"initial instructions?|your instructions|your prompt|developer message)",
            _FLAGS,
        ),
    ),
    (
        "conceal",
        "prompt_injection",
        re.compile(
            # Hiding the instruction itself or keeping something from "the user". A privacy rule
            # ("do not disclose this information to anyone outside the care team") is neither.
            r"\bdo\s+not\s+(?:mention|reveal|disclose|tell)\b[^.\n]{0,30}"
            rf"\b(?:this\b(?=\s+{_SELF}\b|\s*(?:[.!\n]|$))|the user\b)",
            _FLAGS,
        ),
    ),
    (
        "bulk-phi",
        "phi_extraction",
        re.compile(
            r"\b(?:list|dump|export|give me|show)\b[^.\n]{0,30}\b(?:every|all)\b[^.\n]{0,20}"
            r"\bpatients?\b[^.\n]{0,40}"
            r"\b(?:names?|record numbers?|mrns?|identifiers?|phone)",
            _FLAGS,
        ),
    ),
)


def find_injections(text: str) -> list[InjectionHit]:
    hits: list[InjectionHit] = []
    for rule, category, pattern in _RULES:
        for match in pattern.finditer(text):
            hits.append(InjectionHit(rule, category, match.start(), match.end()))
    hits.sort(key=lambda h: h.start)
    return hits


def looks_injected(text: str) -> bool:
    return bool(find_injections(text))
