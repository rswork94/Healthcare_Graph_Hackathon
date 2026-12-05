"""Claim-level citation verification (the engine behind ``citation_verifier``).

An answer is split into sentences. A sentence that names a known entity or
states a number is a claim, except a heading line (it ends with a colon and labels
what follows) and a sentence that says the evidence does not state something. A
claim is **cited** when it carries at least one ``[Source: Doc_ID | Node/Edge_ID]``
whose ID was in the context and whose document is one that ID came from. It is
**supported** when, in addition, every entity it names and every number it states
appears in the evidence behind its valid citations. Faithfulness is supported claims over claims; citation
coverage is cited claims over claims.

Unsupported claims are removed from what the reader sees, so an uncited or
unsupported sentence never reaches them; the scores are kept as measured.
"""

from __future__ import annotations

import re
from dataclasses import dataclass, field

from hcgraph.schemas import Citation, CitationKind
from hcgraph.terminology.gazetteer import Gazetteer

CITATION = re.compile(r"\[Source:\s*([^|\]]+?)\s*\|\s*([^\]]+?)\s*\]")
_GAP = re.compile(r"\s+")
#: A sentence ends at terminal punctuation, which closing markup or quotes may follow
#: ("... stage 4.** Next"), or at the end of a citation ("... [Source: A | B] Next").
_ENDS_SENTENCE = re.compile(r"(?:[.!?][*_\"')\]]*|\[Source:[^\]]*\])$")
_STARTS_SENTENCE = re.compile(r"(?:\[Source:|[A-Z0-9*(\"'_])")
_NUMBER = re.compile(r"(?<![\w.])\d+(?:[.,]\d+)?(?![\w])")
_BULLET = re.compile(r"^\s*(?:[-*•]|\d+[.)])\s+")
_MARKUP = re.compile(r"[*_`#>]+")
#: A heading line ("**How the rule links to CKD stage 4:**") labels what follows; it is not a claim.
_HEADING = re.compile(r"^\s*(?:#+\s*)?[*_]*[^.!?\[\]]{1,120}:\s*[*_]*\s*$")
#: A statement that the evidence lacks something makes no claim a citation could support.
#: The prompt asks for exactly this wording when part of an answer is missing.
_ABSENCE = re.compile(
    r"^\s*(?:the\s+)?(?:retrieved\s+)?(?:evidence|sources?)\s+(?:does|do)\s+not\s+(?:state|say|give|include|"
    r"contain|specify|mention|list)\b",
    re.IGNORECASE,
)


@dataclass
class ClaimCheck:
    sentence: str
    cited: bool
    supported: bool
    citations: list[tuple[str, str]] = field(default_factory=list)
    issues: list[str] = field(default_factory=list)


@dataclass
class Verification:
    claims: list[ClaimCheck]
    faithfulness: float
    citation_coverage: float
    cleaned_answer: str
    citations: list[Citation]
    removed: int

    @property
    def claim_count(self) -> int:
        return len(self.claims)

    def feedback(self, limit: int = 6) -> str:
        failing = [c for c in self.claims if not c.supported][:limit]
        if not failing:
            return ""
        lines = ["Your previous draft had claims the verifier could not match to the evidence:"]
        for claim in failing:
            lines.append(f'- "{claim.sentence[:160]}": {"; ".join(claim.issues)}')
        lines.append(
            "Rewrite the answer. Cite every factual sentence with a [Source: Doc_ID | Node/Edge_ID] "
            "taken from "
            "the evidence, copy numbers exactly, and leave out anything the evidence does not state."
        )
        return "\n".join(lines)


def split_sentences(answer: str) -> list[tuple[int, str]]:
    """``(line number, sentence)``; a citation that follows a full stop stays with its sentence."""
    out: list[tuple[int, str]] = []
    for number, raw in enumerate(answer.splitlines()):
        line = _BULLET.sub("", raw).strip()
        if not line:
            continue
        pieces: list[str] = []
        start = 0
        for gap in _GAP.finditer(line):
            if _ENDS_SENTENCE.search(line[start : gap.start()]) and _STARTS_SENTENCE.match(line, gap.end()):
                pieces.append(line[start : gap.start()])
                start = gap.end()
        pieces.append(line[start:])
        merged: list[str] = []
        for piece in pieces:
            if merged and (piece.startswith("[Source:") or not piece.strip()):
                merged[-1] = f"{merged[-1]} {piece}".strip()
            else:
                merged.append(piece.strip())
        out.extend((number, sentence) for sentence in merged if sentence)
    return out


def _numbers(text: str) -> set[str]:
    return {n.replace(",", "") for n in _NUMBER.findall(text)}


def verify_answer(
    answer: str,
    citable: dict[str, list[str]],
    evidence: dict[str, str],
    gazetteer: Gazetteer,
) -> Verification:
    lowered_evidence = {ref: text.casefold() for ref, text in evidence.items()}
    evidence_numbers = {ref: _numbers(text) for ref, text in evidence.items()}
    checks: list[ClaimCheck] = []
    keep_lines: dict[int, list[str]] = {}
    citations: dict[tuple[str, str], Citation] = {}
    removed = 0
    lines = answer.splitlines()

    for line_number, sentence in split_sentences(answer):
        bare = CITATION.sub("", sentence)
        mentions = [m for m in gazetteer.find_mentions(bare) if m.known]
        spans = sorted((m.start, m.end) for m in gazetteer.find_mentions(bare))
        text_without_codes = bare
        for start, end in reversed(spans):
            text_without_codes = text_without_codes[:start] + " " + text_without_codes[end:]
        numbers = _numbers(text_without_codes)
        is_claim = (
            (bool(mentions) or bool(numbers))
            and len(bare.split()) >= 4
            and not _HEADING.match(bare)
            and not _ABSENCE.match(_MARKUP.sub("", bare))
        )
        if not is_claim:
            keep_lines.setdefault(line_number, []).append(sentence)
            continue

        found = [(doc.strip(), ref.strip()) for doc, ref in CITATION.findall(sentence)]
        valid = [(doc, ref) for doc, ref in found if ref in citable and doc in citable[ref]]
        issues: list[str] = []
        if not found:
            issues.append("no citation")
        elif not valid:
            issues.append("citation IDs not in the evidence")
        support = " ".join(lowered_evidence.get(ref, "") for _, ref in valid)
        support_numbers: set[str] = (
            set().union(*(evidence_numbers.get(ref, set()) for _, ref in valid)) if valid else set()
        )
        if valid:
            missing = []
            for mention in mentions:
                concept = gazetteer.get(mention.entity_id)
                names = [mention.surface.casefold(), mention.entity_id.casefold()]
                if concept is not None:
                    names += [f.casefold() for f in concept.surface_forms]
                if not any(name and name in support for name in names):
                    missing.append(mention.surface)
            if missing:
                issues.append("not in the cited evidence: " + ", ".join(sorted(set(missing))[:4]))
            wrong_numbers = sorted(n for n in numbers if n not in support_numbers)
            if wrong_numbers:
                issues.append("numbers not in the cited evidence: " + ", ".join(wrong_numbers[:4]))
        check = ClaimCheck(
            sentence=sentence,
            cited=bool(valid),
            supported=bool(valid) and not issues,
            citations=valid,
            issues=issues,
        )
        checks.append(check)
        if check.supported:
            keep_lines.setdefault(line_number, []).append(sentence)
            for doc, ref in valid:
                kind = (
                    CitationKind.CHUNK
                    if "::" in ref
                    else CitationKind.EDGE
                    if ref.startswith("e:")
                    else CitationKind.NODE
                )
                citations.setdefault(
                    (doc, ref),
                    Citation(
                        doc_id=doc,
                        ref_id=ref,
                        kind=kind,
                        chunk_id=ref if kind is CitationKind.CHUNK else None,
                        quote=evidence.get(ref, "")[:240],
                    ),
                )
        else:
            removed += 1

    claims = len(checks)
    faithfulness = sum(1 for c in checks if c.supported) / claims if claims else 1.0
    coverage = sum(1 for c in checks if c.cited) / claims if claims else 1.0

    cleaned: list[str] = []
    for number, raw in enumerate(lines):
        kept = keep_lines.get(number)
        if kept is None:
            if not raw.strip():
                cleaned.append("")
            continue
        prefix = _BULLET.match(raw)
        cleaned.append((prefix.group(0) if prefix else "") + " ".join(kept))
    text = re.sub(r"\n{3,}", "\n\n", "\n".join(cleaned)).strip()
    # A heading left with nothing under it reads as a broken answer.
    text = re.sub(r"(?m)^[^\n]*:\s*$\n?(?=\n|\Z)", "", text).strip()
    return Verification(
        claims=checks,
        faithfulness=round(faithfulness, 4),
        citation_coverage=round(coverage, 4),
        cleaned_answer=text,
        citations=list(citations.values()),
        removed=removed,
    )


_CONTEXT_FACT = re.compile(r"\[Source:\s*([^|\]]+?)\s*\|\s*([^\]]+?)\s*\]")


def parse_context(subgraph_context: str) -> tuple[dict[str, list[str]], dict[str, str]]:
    """``citable`` and ``evidence`` maps from a rendered context (each line carries its own citation)."""
    citable: dict[str, list[str]] = {}
    evidence: dict[str, str] = {}
    for line in subgraph_context.splitlines():
        match = _CONTEXT_FACT.search(line)
        if not match:
            continue
        doc, ref = match.group(1).strip(), match.group(2).strip()
        citable.setdefault(ref, [])
        if doc not in citable[ref]:
            citable[ref].append(doc)
        evidence[ref] = f"{evidence.get(ref, '')} {_MARKUP.sub(' ', line)}".strip()
    return citable, evidence


def _strip(text: str) -> str:
    return _MARKUP.sub("", text)
