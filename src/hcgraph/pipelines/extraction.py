"""Step 1, second half: triples ``{head, relation, tail, provenance: chunk_id}`` and their validation.

Three sources of triples, all checked by the same validator:

- ``LlmExtractor``: the LCEL chain ``prompt | llm.with_structured_output(...)``
  over the versioned extraction prompt. Used for prose and tables.
- structured facts: coded FHIR fields mapped by the loader. Exact, no model call.
- ``RuleBasedExtractor``: trigger phrases and the ontology's type pairs. It is
  the mock-mode extractor (tests, CI, no API key) and the fallback when a model
  call fails. Its accuracy is reported separately from the model's.

Validation checks each triple against the ontology, checks that the evidence
span is a verbatim quote of the chunk, and checks that head and tail are named
in the chunk. Rejected triples go back to the extractor as feedback, at most
twice (the cycle of the ingestion graph).
"""

from __future__ import annotations

import asyncio
import hashlib
import json
import re
import time
from collections.abc import Callable, Iterable
from dataclasses import asdict, dataclass, field
from pathlib import Path
from typing import Any, Literal, Protocol, cast

from langchain_core.messages import SystemMessage
from langchain_core.prompts import ChatPromptTemplate
from pydantic import BaseModel, ConfigDict, Field

from hcgraph.config import Settings, get_settings
from hcgraph.llm.capabilities import capabilities, estimate_cost_usd
from hcgraph.llm.factory import build_chat_model
from hcgraph.llm.spend import SpendLedger
from hcgraph.llm.tokens import count_tokens
from hcgraph.pipelines.blocks import StructuredFact, normalize_ws
from hcgraph.pipelines.chunking import split_sentences
from hcgraph.prompts import Prompt, load_prompt
from hcgraph.schemas import Chunk, ChunkKind, NodeType, RelationType, Triple
from hcgraph.schemas.ontology import (
    ONTOLOGY,
    SYMMETRIC_RELATIONS,
    describe_ontology_violation,
    relation_allows,
)
from hcgraph.security.phi import contains_phi
from hcgraph.terminology.gazetteer import Gazetteer, Mention

EXTRACTOR_VERSION = "extractor-1"
MAX_EXTRACT_RETRIES = 2

#: Attribute keys that carry a canonical ID from a coded source to the normalizer.
HEAD_ID_KEY = "_head_id"
TAIL_ID_KEY = "_tail_id"
SOURCE_KEY = "_source"

Source = Literal["llm", "rules", "structured"]


# ----------------------------------------------------------------------------
# The schema the model fills in
# ----------------------------------------------------------------------------


class Attribute(BaseModel):
    model_config = ConfigDict(extra="forbid")

    key: str = Field(description="Qualifier name, e.g. severity, dose, threshold, management")
    value: str = Field(description="The qualifier's value, copied from the passage")


class ExtractedTriple(BaseModel):
    model_config = ConfigDict(extra="forbid")

    head: str = Field(description="Head entity as written in the passage")
    head_type: NodeType
    relation: RelationType
    tail: str = Field(description="Tail entity as written in the passage")
    tail_type: NodeType
    evidence_span: str = Field(
        description="Shortest verbatim quote from the passage that supports the triple"
    )
    confidence: float = Field(description="1.0 when stated outright, lower when hedged")
    attributes: list[Attribute] = Field(description="Qualifiers; empty when none")


class ExtractionResult(BaseModel):
    model_config = ConfigDict(extra="forbid")

    triples: list[ExtractedTriple]


@dataclass
class RawTriple:
    """A triple as an extractor produced it, before validation and normalization."""

    head: str
    head_type: NodeType
    relation: RelationType
    tail: str
    tail_type: NodeType
    evidence_span: str
    confidence: float = 1.0
    attributes: dict[str, str] = field(default_factory=dict)
    source: Source = "llm"
    head_id: str | None = None
    tail_id: str | None = None

    def label(self) -> str:
        return f"({self.head} -[{self.relation.value}]-> {self.tail})"


def to_triple(raw: RawTriple, chunk: Chunk) -> Triple:
    attributes = dict(raw.attributes)
    attributes[SOURCE_KEY] = raw.source
    if raw.head_id:
        attributes[HEAD_ID_KEY] = raw.head_id
    if raw.tail_id:
        attributes[TAIL_ID_KEY] = raw.tail_id
    return Triple(
        head=raw.head,
        relation=raw.relation,
        tail=raw.tail,
        provenance=chunk.chunk_id,
        head_type=raw.head_type,
        tail_type=raw.tail_type,
        confidence=min(1.0, max(0.0, raw.confidence)),
        evidence_span=raw.evidence_span,
        doc_id=chunk.doc_id,
        attributes=attributes,
    )


def structured_triples(facts: Iterable[StructuredFact]) -> list[RawTriple]:
    """Facts the FHIR loader read from coded fields."""
    return [
        RawTriple(
            head=f.head,
            head_type=NodeType(f.head_type),
            relation=RelationType(f.relation),
            tail=f.tail,
            tail_type=NodeType(f.tail_type),
            evidence_span=f.evidence_span,
            confidence=1.0,
            attributes=dict(f.attributes),
            source="structured",
            head_id=f.head_id,
            tail_id=f.tail_id,
        )
        for f in facts
    ]


# ----------------------------------------------------------------------------
# Validation
# ----------------------------------------------------------------------------


@dataclass
class Rejection:
    triple: RawTriple
    reason: str


@dataclass
class ValidationOutcome:
    accepted: list[RawTriple] = field(default_factory=list)
    rejected: list[Rejection] = field(default_factory=list)
    #: Triples whose direction was fixed by the validator (head and tail swapped to fit the ontology).
    repaired: int = 0

    @property
    def ok(self) -> bool:
        return not self.rejected


def _squash(text: str) -> str:
    return normalize_ws(text).casefold()


def validate_triples(
    chunk_text: str, triples: Iterable[RawTriple], gazetteer: Gazetteer
) -> ValidationOutcome:
    """Ontology, evidence and provenance checks for the triples of one chunk."""
    outcome = ValidationOutcome()
    passage = normalize_ws(chunk_text)
    passage_folded = passage.casefold()
    mentioned = {m.entity_id for m in gazetteer.find_mentions(chunk_text)}
    seen: set[tuple[str, str, str]] = set()

    def grounded(surface: str, canonical: str | None) -> bool:
        if _squash(surface) in passage_folded:
            return True
        return canonical is not None and canonical in mentioned

    for triple in triples:
        head, tail = normalize_ws(triple.head), normalize_ws(triple.tail)
        if not head or not tail:
            outcome.rejected.append(Rejection(triple, "head and tail must both be named"))
            continue
        if contains_phi(head) or contains_phi(tail) or "[REDACTED" in head or "[REDACTED" in tail:
            outcome.rejected.append(Rejection(triple, "a triple must not contain a personal identifier"))
            continue
        evidence = normalize_ws(triple.evidence_span)
        if not evidence or evidence not in passage:
            outcome.rejected.append(
                Rejection(
                    triple,
                    "evidence_span is not a verbatim quote of the passage; copy it character for character",
                )
            )
            continue
        head_res = gazetteer.resolve(head, triple.head_type)
        tail_res = gazetteer.resolve(tail, triple.tail_type)
        head_id = triple.head_id or head_res.entity_id
        tail_id = triple.tail_id or tail_res.entity_id
        if not grounded(head, head_id):
            outcome.rejected.append(Rejection(triple, f"head {head!r} is not named in the passage"))
            continue
        if not grounded(tail, tail_id):
            outcome.rejected.append(Rejection(triple, f"tail {tail!r} is not named in the passage"))
            continue
        # The gazetteer's type wins over the extractor's claim when the entity is known.
        head_type = head_res.type if head_res.resolved and head_res.type else triple.head_type
        tail_type = tail_res.type if tail_res.resolved and tail_res.type else triple.tail_type
        if head_id is not None and head_id == tail_id:
            outcome.rejected.append(Rejection(triple, "head and tail are the same entity"))
            continue
        if not relation_allows(triple.relation, head_type, tail_type):
            if relation_allows(triple.relation, tail_type, head_type):
                triple.head, triple.tail = triple.tail, triple.head
                triple.head_id, triple.tail_id = triple.tail_id, triple.head_id
                head_type, tail_type = tail_type, head_type
                head_id, tail_id = tail_id, head_id
                outcome.repaired += 1
            else:
                outcome.rejected.append(
                    Rejection(triple, describe_ontology_violation(triple.relation, head_type, tail_type))
                )
                continue
        triple.head_type, triple.tail_type = head_type, tail_type
        pair = (head_id or _squash(triple.head), tail_id or _squash(triple.tail))
        if triple.relation in SYMMETRIC_RELATIONS:
            pair = (min(pair), max(pair))
        key = (pair[0], triple.relation.value, pair[1])
        if key in seen:
            continue  # the same fact twice in one chunk is kept once, not rejected
        seen.add(key)
        outcome.accepted.append(triple)
    return outcome


def feedback_for(rejections: Iterable[Rejection]) -> str:
    """What the extractor is told on the retry."""
    lines = [f"- {r.triple.label()}: {r.reason}" for r in rejections]
    return "These triples from your previous answer were rejected:\n" + "\n".join(lines)


# ----------------------------------------------------------------------------
# Extractors
# ----------------------------------------------------------------------------


@dataclass
class ExtractionUsage:
    calls: int = 0
    cache_hits: int = 0
    failures: int = 0
    input_tokens: int = 0
    output_tokens: int = 0
    cache_read_tokens: int = 0
    cache_write_tokens: int = 0
    cost_usd: float = 0.0
    #: Replay mode only: questions with no recorded answer, answered by the rule-based extractor.
    not_recorded: int = 0

    def add(self, other: ExtractionUsage) -> None:
        for name, value in asdict(other).items():
            setattr(self, name, getattr(self, name) + value)


class Extractor(Protocol):
    name: str
    usage: ExtractionUsage

    async def extract(self, chunk: Chunk, feedback: str = "") -> list[RawTriple]: ...


# --- rule-based -------------------------------------------------------------

_N = NodeType
_R = RelationType
_DRUGLIKE = frozenset({_N.DRUG, _N.DRUG_CLASS})
_CONTRA = re.compile(
    r"contraindicated in|must be avoided in|must not be used in|do not use|avoid(?:ed)? in", re.IGNORECASE
)
_Mode = Literal["pairs", "unordered", "before_after", "after_before", "backward_run", "tail_then_heads"]


@dataclass(frozen=True)
class _Rule:
    relation: RelationType
    trigger: re.Pattern[str]
    mode: _Mode
    block: re.Pattern[str] | None = None
    heads: frozenset[NodeType] | None = None
    tails: frozenset[NodeType] | None = None


def _rx(pattern: str) -> re.Pattern[str]:
    return re.compile(pattern, re.IGNORECASE)


_SENTENCE_RULES: tuple[_Rule, ...] = (
    _Rule(
        _R.INTERACTS_WITH,
        _rx(r"\binteract|co-prescrib|contraindicated combination|must not be given with"),
        "unordered",
        heads=frozenset({_N.DRUG}),
        tails=frozenset({_N.DRUG}),
    ),
    _Rule(_R.CONTRAINDICATED_IN, _CONTRA, "before_after", tails=frozenset({_N.CONDITION})),
    _Rule(
        _R.TREATS,
        _rx(r"\btreats?\b|is used for|is an option|first[- ]line|drug of choice"),
        "pairs",
        block=_CONTRA,
    ),
    _Rule(
        _R.CAUSES,
        _rx(r"(?:can|may|might) cause|\bcauses\b"),
        "before_after",
        tails=frozenset({_N.ADVERSE_EVENT}),
    ),
    _Rule(
        _R.CAUSES,
        _rx(r"adverse effect of|side effect of"),
        "after_before",
        tails=frozenset({_N.ADVERSE_EVENT}),
    ),
    _Rule(_R.MONITORED_BY, _rx(r"\bmonitor"), "pairs", tails=frozenset({_N.LAB_TEST})),
    _Rule(_R.MEMBER_OF, _rx(r"\binclude\b|referred to in this document are|belongs? to the class"), "pairs"),
    _Rule(_R.INHIBITS, _rx(r"\binhibitors of\b"), "tail_then_heads"),
    _Rule(_R.INHIBITS, _rx(r"\binhibits?\b|inhibitor of\b"), "before_after"),
    _Rule(_R.INDUCES, _rx(r"\binducers of\b"), "tail_then_heads"),
    _Rule(_R.INDUCES, _rx(r"\binduces?\b|inducer of\b"), "before_after"),
    _Rule(
        _R.METABOLIZED_BY,
        _rx(r"(?:metaboli[sz]ed|cleared|transported|activated) by|substrates? of"),
        "before_after",
    ),
    _Rule(_R.GOVERNED_BY, _rx(r"governed by|required by|accordance with"), "before_after"),
    _Rule(_R.APPLIES_TO, _rx(r"applies to"), "before_after"),
    _Rule(_R.STEP_THERAPY_AFTER, _rx(r"after a trial of"), "before_after", tails=frozenset({_N.DRUG})),
    _Rule(_R.REQUIRES_PRIOR_AUTH, _rx(r"prior authori[sz]ation"), "backward_run"),
    _Rule(_R.REQUIRES_DOSE_ADJUSTMENT, _rx(r"dose|rule"), "backward_run"),
    _Rule(_R.COVERED_UNDER, _rx(r"covered under|\btier\b"), "backward_run"),
    _Rule(_R.CODED_AS, _rx(r"\bcod(?:e|ed|es|ing)\b|billed|\bCPT\b|\bHCPCS\b"), "pairs"),
)


def _distinct(mentions: Iterable[Mention]) -> list[Mention]:
    seen: set[str] = set()
    result: list[Mention] = []
    for mention in mentions:
        if mention.entity_id not in seen:
            seen.add(mention.entity_id)
            result.append(mention)
    return result


#: Verbs that make a table cell a statement of its own rather than a value of the row.
_CELL_VERB = re.compile(r"\b(?:inhibit|induc|metaboli[sz]|substrate of|transported by)\w*", re.IGNORECASE)


class RuleBasedExtractor:
    """Deterministic extraction from trigger phrases, table headers and the ontology's type pairs."""

    name = "rules-1"

    def __init__(self, gazetteer: Gazetteer, confidence: float = 0.6) -> None:
        self._gazetteer = gazetteer
        self._confidence = confidence
        self.usage = ExtractionUsage()

    async def extract(self, chunk: Chunk, feedback: str = "") -> list[RawTriple]:
        return self.extract_text(chunk.text, chunk.kind)

    def extract_text(self, text: str, kind: ChunkKind = ChunkKind.TEXT) -> list[RawTriple]:
        lines = text.splitlines()
        if lines and lines[0].startswith("["):
            lines = lines[1:]  # the header path names the section, it states no fact
        triples: list[RawTriple] = []
        table_lines = [ln for ln in lines if " | " in ln]
        prose_lines = [ln for ln in lines if " | " not in ln]
        for line in prose_lines:
            for sentence in split_sentences(line, self._gazetteer):
                triples.extend(self._from_sentence(sentence, sentence))
        if kind is ChunkKind.TABLE and len(table_lines) >= 2:
            header = [cell.strip() for cell in table_lines[0].split(" | ")]
            context = " ".join(prose_lines)
            for line in table_lines[1:]:
                triples.extend(self._from_row(header, line, context))
        unique: dict[tuple[str, str, str], RawTriple] = {}
        for triple in triples:
            unique.setdefault((triple.head.casefold(), triple.relation.value, triple.tail.casefold()), triple)
        return list(unique.values())

    def _emit(self, head: Mention, relation: RelationType, tail: Mention, evidence: str) -> RawTriple:
        return RawTriple(
            head=head.surface,
            head_type=head.type,
            relation=relation,
            tail=tail.surface,
            tail_type=tail.type,
            evidence_span=evidence,
            confidence=self._confidence,
            source="rules",
        )

    def _from_sentence(self, text: str, evidence: str) -> list[RawTriple]:
        mentions = self._gazetteer.find_mentions(text)
        if len({m.entity_id for m in mentions}) < 2:
            return []
        out: list[RawTriple] = []
        for rule in _SENTENCE_RULES:
            trigger = rule.trigger.search(text)
            if trigger is None or (rule.block is not None and rule.block.search(text)):
                continue
            allowed_heads, allowed_tails = ONTOLOGY[rule.relation]
            head_types = rule.heads or allowed_heads
            tail_types = rule.tails or allowed_tails
            heads = [m for m in mentions if m.type in head_types]
            tails = [m for m in mentions if m.type in tail_types]
            pairs: list[tuple[Mention, Mention]] = []
            if rule.mode == "unordered":
                drugs = _distinct(heads)
                if 2 <= len(drugs) <= 3:
                    pairs = [(a, b) for i, a in enumerate(drugs) for b in drugs[i + 1 :]]
            elif rule.mode == "pairs":
                pairs = [(h, t) for h in _distinct(heads) for t in _distinct(tails)]
            elif rule.mode == "before_after":
                after = [t for t in tails if t.start >= trigger.start()]
                clause_end = re.search(r"[;:]", text[after[0].end :]) if after else None
                limit = after[0].end + clause_end.start() if after and clause_end else len(text)
                after = [t for t in after if t.start < limit]
                if after:
                    before = [h for h in heads if h.start < after[0].start]
                    # The nearest head, plus any joined to it by "and" or a comma.
                    run: list[Mention] = []
                    for h in reversed(before):
                        if run and not re.fullmatch(r"[\s,]*(?:and|or)?\s*", text[h.end : run[-1].start]):
                            break
                        run.append(h)
                    pairs = [(h, t) for h in run for t in _distinct(after)]
            elif rule.mode == "after_before":
                before = [t for t in tails if t.end <= trigger.start()]
                after_heads = [h for h in heads if h.start >= trigger.end()]
                pairs = [(h, t) for h in after_heads[:1] for t in before[-1:]]
            elif rule.mode == "tail_then_heads":
                after = [t for t in tails if t.start >= trigger.end()]
                if after:
                    pairs = [(h, after[0]) for h in _distinct(heads) if h.start > after[0].end]
            elif rule.mode == "backward_run":
                tail_ids = {t.entity_id for t in tails}
                for position, mention in enumerate(mentions):
                    if mention.entity_id not in tail_ids:
                        continue
                    for earlier in reversed(mentions[:position]):
                        if earlier.type in tail_types:
                            joined = re.fullmatch(r"[\s,]*(?:and|or)?\s*", text[earlier.end : mention.start])
                            if joined:
                                continue
                            break
                        if earlier.type in head_types:
                            pairs.append((earlier, mention))
            for head, tail in pairs:
                if head.entity_id != tail.entity_id:
                    out.append(self._emit(head, rule.relation, tail, evidence))
        return out

    def _from_row(self, header: list[str], line: str, context: str) -> list[RawTriple]:
        cells = [cell.strip() for cell in line.split(" | ")]
        out: list[RawTriple] = []
        located: list[tuple[int, Mention]] = []
        for column, cell in enumerate(cells):
            mentions = self._gazetteer.find_mentions(cell)
            # A cell such as "Metronidazole inhibits CYP2C9" states its own fact about its
            # own subject. Its entities are read by the sentence rules and are not paired
            # with the row's subject, which would credit the mechanism to the wrong drug.
            states_fact = len({m.entity_id for m in mentions}) >= 2 and _CELL_VERB.search(cell) is not None
            if states_fact or len(cell) > 40:
                out.extend(self._from_sentence(cell, line))
            if not states_fact:
                located.extend((column, m) for m in mentions)
        if not located:
            return out
        subject_column, subject = located[0]
        row_text = f"{' '.join(header)} {line} {context}".casefold()
        for column, other in located[1:]:
            if column == subject_column or other.entity_id == subject.entity_id:
                continue
            name = header[column].casefold() if column < len(header) else ""
            relation = self._row_relation(subject.type, other.type, name, row_text)
            if relation is None:
                continue
            head, tail = (subject, other)
            if not relation_allows(relation, head.type, tail.type):
                head, tail = other, subject
            if relation_allows(relation, head.type, tail.type):
                out.append(self._emit(head, relation, tail, line))
        return out

    @staticmethod
    def _row_relation(subject: NodeType, other: NodeType, column: str, row_text: str) -> RelationType | None:
        pair = {subject, other}
        if subject is _N.DRUG and other is _N.DRUG:
            if re.search(r"step|try first", column):
                return _R.STEP_THERAPY_AFTER
            return _R.INTERACTS_WITH if re.search(r"drug b|interact", column) else None
        if pair == {_N.DRUG, _N.DRUG_CLASS}:
            return _R.MEMBER_OF if "class" in column else None
        if pair == {_N.DRUG, _N.ENZYME}:
            if re.search(r"substrate|metaboli|transported", row_text):
                return _R.METABOLIZED_BY
            if "inhibit" in row_text:
                return _R.INHIBITS
            return _R.INDUCES if "induc" in row_text else None
        if other is _N.FORMULARY_TIER and subject in (_N.DRUG, _N.PROCEDURE):
            return _R.COVERED_UNDER
        if other is _N.PRIOR_AUTH_RULE and subject in (_N.DRUG, _N.PROCEDURE):
            return _R.REQUIRES_PRIOR_AUTH
        if pair == {_N.DRUG, _N.DOSE_RULE}:
            return _R.REQUIRES_DOSE_ADJUSTMENT
        if subject in (_N.DOSE_RULE, _N.PRIOR_AUTH_RULE) and other in (_N.CONDITION, _N.LAB_TEST):
            return _R.APPLIES_TO if re.match(r"applies to|based on|diagnos", column) else None
        if subject is _N.BILLING_CODE and other is _N.CONDITION:
            return _R.BILLED_WITH if "diagnos" in column else None
        if subject is _N.BILLING_CODE and other is _N.BILLING_CODE:
            return _R.BILLED_WITH
        if other is _N.BILLING_CODE and subject in (_N.PROCEDURE, _N.LAB_TEST, _N.CONDITION):
            return _R.CODED_AS if "code" in column else None
        if subject in _DRUGLIKE and other is _N.CONDITION:
            if "contraindicat" in column:
                return _R.CONTRAINDICATED_IN
            return _R.TREATS if re.search(r"indication|treat", column) else None
        if subject in (_N.DRUG, _N.DRUG_CLASS, _N.CONDITION) and other is _N.LAB_TEST:
            return _R.MONITORED_BY if re.search(r"monitor|test|lab", column) else None
        if subject in _DRUGLIKE and other is _N.ADVERSE_EVENT:
            return _R.CAUSES if "adverse" in column else None
        if other is _N.REGULATION and subject is not _N.REGULATION:
            return _R.GOVERNED_BY
        return None


# --- cache --------------------------------------------------------------------


class ExtractionCache:
    """Recorded extraction results, one JSON line each, keyed by chunk content, prompt and model.

    The file is committed with the corpus, so re-ingesting an unchanged corpus
    replays the recorded answers and costs nothing. Editing a document, the
    prompt or the model changes the key, and only those chunks are extracted again.

    The field that holds the key is called ``digest``: a field called ``key`` next to
    64 hex characters is what a secret scanner looks for, and this file is committed.
    """

    def __init__(self, path: Path) -> None:
        self._path = path
        self._entries: dict[str, list[dict[str, Any]]] = {}
        if path.exists():
            for line in path.read_text(encoding="utf-8").splitlines():
                try:
                    row = json.loads(line)
                    # "key" is the field's first name; lines written under it are still read.
                    self._entries[row.get("digest") or row["key"]] = row["triples"]
                except (ValueError, KeyError, TypeError, AttributeError):
                    continue

    def __len__(self) -> int:
        return len(self._entries)

    @staticmethod
    def key(*, model: str, prompt: str, effort: str, content_hash: str, feedback: str) -> str:
        payload = "\x1f".join([EXTRACTOR_VERSION, model, prompt, effort, content_hash, feedback])
        return hashlib.sha256(payload.encode()).hexdigest()

    def get(self, key: str) -> list[RawTriple] | None:
        rows = self._entries.get(key)
        if rows is None:
            return None
        return [
            RawTriple(
                head=r["head"],
                head_type=NodeType(r["head_type"]),
                relation=RelationType(r["relation"]),
                tail=r["tail"],
                tail_type=NodeType(r["tail_type"]),
                evidence_span=r["evidence_span"],
                confidence=float(r["confidence"]),
                attributes=dict(r["attributes"]),
                source="llm",
            )
            for r in rows
        ]

    def put(self, key: str, triples: list[RawTriple], *, chunk_id: str) -> None:
        rows = [
            {
                "head": t.head,
                "head_type": t.head_type.value,
                "relation": t.relation.value,
                "tail": t.tail,
                "tail_type": t.tail_type.value,
                "evidence_span": t.evidence_span,
                "confidence": t.confidence,
                "attributes": t.attributes,
            }
            for t in triples
        ]
        self._entries[key] = rows
        self._path.parent.mkdir(parents=True, exist_ok=True)
        with self._path.open("a", encoding="utf-8") as handle:
            handle.write(
                json.dumps({"digest": key, "chunk_id": chunk_id, "triples": rows}, ensure_ascii=False) + "\n"
            )


# --- LLM ----------------------------------------------------------------------

_HUMAN_TEMPLATE = "Passage ID: {chunk_id}\n\n<passage>\n{passage}\n</passage>{feedback}"
# Constants of the estimate printed before a paid run. Measured on Claude Opus 5.5 with
# extraction prompt v2 (five calls, 2026-12-05): the cached prefix was 3,678 tokens, a
# call wrote about 115 output tokens per triple, and no thinking tokens at low effort.
#: Claude tokens per tiktoken token for this kind of text.
EST_TOKENIZER_FACTOR = 1.3
#: Tokens the output schema and the structured-output instructions add to the cached prefix.
EST_SCHEMA_TOKENS = 1730
EST_OUTPUT_TOKENS_PER_TRIPLE = 115
#: The provider keeps a cached prompt for five minutes after its last use.
PROMPT_CACHE_IDLE_S = 240.0


class LlmExtractor:
    """``prompt | llm.with_structured_output(ExtractionResult, method="json_schema")``.

    With ``replay_only`` no model client is built: the extractor answers from the recorded
    answers alone, so it needs no API key and cannot spend. Its name, and therefore the graph
    version, is the same as the live extractor's, because the answers are the same.
    """

    def __init__(
        self,
        *,
        settings: Settings | None = None,
        gazetteer: Gazetteer,
        cache: ExtractionCache | None = None,
        ledger: SpendLedger | None = None,
        requested_temperature: float | None = None,
        concurrency: int = 4,
        max_tokens: int = 8000,
        timeout_s: float = 240.0,
        on_wait: Callable[[float], None] | None = None,
        replay_only: bool = False,
    ) -> None:
        self._settings = settings or get_settings()
        self.replay_only = replay_only
        self._prompt: Prompt = load_prompt("extraction", prompts_dir=self._settings.prompts_dir)
        self._model_id = self._settings.llm_extraction_model
        self._effort = self._settings.llm_effort_extraction
        self.name = f"llm:{self._model_id}:{self._prompt.name}.v{self._prompt.version}"
        self.usage = ExtractionUsage()
        self._cache = cache
        self._ledger = ledger
        self._on_wait = on_wait
        self._semaphore = asyncio.Semaphore(concurrency)
        self._fallback = RuleBasedExtractor(gazetteer)
        self._primed: asyncio.Event | None = None
        self._last_call = 0.0
        self._chain: Any = None
        self.requested_temperature: float | None = requested_temperature
        self.applied_temperature: float | None = None
        if replay_only:
            return
        built = build_chat_model(
            self._model_id,
            effort=self._effort,
            requested_temperature=requested_temperature,
            max_tokens=max_tokens,
            timeout_s=timeout_s,
            settings=self._settings,
        )
        self.requested_temperature = built.requested_temperature
        self.applied_temperature = built.applied_temperature
        method = capabilities(self._model_id).structured_output_method
        template = ChatPromptTemplate.from_messages(
            [
                # The static instructions come first and carry the cache marker.
                SystemMessage(
                    content=[
                        {"type": "text", "text": self._prompt.text, "cache_control": {"type": "ephemeral"}}
                    ]
                ),
                ("human", _HUMAN_TEMPLATE),
            ]
        )
        self._chain = template | built.model.with_structured_output(
            ExtractionResult, method=method, include_raw=True
        )

    @property
    def prompt_identity(self) -> str:
        return self._prompt.identity

    @property
    def model_id(self) -> str:
        return self._model_id

    def cache_key(self, chunk: Chunk, feedback: str) -> str:
        return ExtractionCache.key(
            model=self._model_id,
            prompt=self._prompt.identity,
            effort=self._effort,
            content_hash=chunk.content_hash,
            feedback=feedback,
        )

    def is_cached(self, chunk: Chunk, feedback: str = "") -> bool:
        return self._cache is not None and self._cache.get(self.cache_key(chunk, feedback)) is not None

    def estimate_cost(self, chunks: Iterable[Chunk], expected_triples: int | None = None) -> dict[str, float]:
        """Estimated spend for the chunks that are not in the cache. Printed before a paid run.

        The number of triples a passage will yield is taken from the rule-based
        extractor's count for it. The low figure assumes one call per chunk; the
        high figure allows for validation retries and longer answers.
        """
        pending = [c for c in chunks if not self.is_cached(c)]
        if not pending or self.replay_only:
            return {"calls": 0.0, "low_usd": 0.0, "high_usd": 0.0}
        prefix = round(count_tokens(self._prompt.text) * EST_TOKENIZER_FACTOR) + EST_SCHEMA_TOKENS
        passage = sum(round(c.token_count * EST_TOKENIZER_FACTOR) + 60 for c in pending)
        triples = (
            expected_triples
            if expected_triples is not None
            else sum(max(2, len(self._fallback.extract_text(c.text, c.kind))) for c in pending)
        )
        output_tokens = triples * EST_OUTPUT_TOKENS_PER_TRIPLE + 40 * len(pending)
        # The first call writes the static prefix to the provider's cache; the others read it.
        low = estimate_cost_usd(
            self._model_id,
            input_tokens=prefix * len(pending) + passage,
            output_tokens=output_tokens,
            cache_read_tokens=prefix * (len(pending) - 1),
            cache_write_tokens=prefix,
        )
        return {"calls": float(len(pending)), "low_usd": round(low, 2), "high_usd": round(low * 1.35, 2)}

    async def _invoke(self, request: dict[str, str]) -> Any:
        """One model call. The first call runs alone, so the ones after it read the cached prompt.

        Calls that all start cold each pay the full input price: measured at
        USD 0.042 a call against USD 0.017 once the prefix is cached.
        """
        now = time.monotonic()
        if self._primed is not None and self._primed.is_set() and now - self._last_call > PROMPT_CACHE_IDLE_S:
            self._primed = None
        if self._primed is None:
            self._primed = primed = asyncio.Event()
            try:
                return await self._chain.ainvoke(request)
            finally:
                self._last_call = time.monotonic()
                primed.set()
        await self._primed.wait()
        self._last_call = time.monotonic()
        return await self._chain.ainvoke(request)

    async def extract(self, chunk: Chunk, feedback: str = "") -> list[RawTriple]:
        key = self.cache_key(chunk, feedback)
        if self._cache is not None:
            cached = self._cache.get(key)
            if cached is not None:
                self.usage.cache_hits += 1
                return cached
        if self.replay_only:
            # A retry the recording run got no answer to. It fell back to the rules then, and does now.
            self.usage.not_recorded += 1
            return self._fallback.extract_text(chunk.text, chunk.kind)
        async with self._semaphore:
            triples = await self._call(chunk, feedback)
        if triples is None:
            self.usage.failures += 1
            return self._fallback.extract_text(chunk.text, chunk.kind)
        if self._cache is not None:
            self._cache.put(key, triples, chunk_id=chunk.chunk_id)
        return triples

    async def _call(self, chunk: Chunk, feedback: str) -> list[RawTriple] | None:
        request = {
            "chunk_id": chunk.chunk_id,
            "passage": chunk.text,
            "feedback": f"\n\nValidator feedback on this passage:\n{feedback}" if feedback else "",
        }
        # What the spend ledger must have room for before this call may start.
        expected = estimate_cost_usd(
            self._model_id, input_tokens=4000 + chunk.token_count, output_tokens=600 + 4 * chunk.token_count
        )
        for attempt in range(4):
            if self._ledger is not None:
                await self._ledger.wait_for_room(expected, self._on_wait)
            try:
                result = await self._invoke(request)
            except Exception as exc:
                # Rate limits, overload and timeouts are retried with a pause;
                # the model object itself has retries off.
                status = getattr(exc, "status_code", None)
                transient = (
                    status in (408, 409, 429, 500, 502, 503, 504, 529)
                    or "timeout" in type(exc).__name__.lower()
                )
                if not transient or attempt == 3:
                    return None
                await asyncio.sleep(2.0 * 2**attempt)
                continue
            # include_raw=True makes the chain return {"raw", "parsed", "parsing_error"}.
            answer = cast(dict[str, Any], result)
            self._account(answer.get("raw"))
            parsed = answer.get("parsed")
            if isinstance(parsed, ExtractionResult):
                return [
                    RawTriple(
                        head=t.head,
                        head_type=t.head_type,
                        relation=t.relation,
                        tail=t.tail,
                        tail_type=t.tail_type,
                        evidence_span=t.evidence_span,
                        confidence=min(1.0, max(0.0, t.confidence)),
                        attributes={a.key: a.value for a in t.attributes if a.key and a.value},
                        source="llm",
                    )
                    for t in parsed.triples
                ]
            # A refusal or a truncated answer parses to nothing: do not pay for the same failure again.
            return None
        return None

    def _account(self, raw: Any) -> None:
        metadata = getattr(raw, "usage_metadata", None) or {}
        details = metadata.get("input_token_details") or {}
        usage = ExtractionUsage(
            calls=1,
            input_tokens=int(metadata.get("input_tokens", 0)),
            output_tokens=int(metadata.get("output_tokens", 0)),
            cache_read_tokens=int(details.get("cache_read", 0) or 0),
            cache_write_tokens=int(details.get("cache_creation", 0) or 0),
        )
        usage.cost_usd = estimate_cost_usd(
            self._model_id,
            input_tokens=usage.input_tokens,
            output_tokens=usage.output_tokens,
            cache_read_tokens=usage.cache_read_tokens,
            cache_write_tokens=usage.cache_write_tokens,
        )
        self.usage.add(usage)
        if self._ledger is not None:
            self._ledger.record(usage.cost_usd, model=self._model_id, purpose="ingest.extract")


def from_triple(triple: Triple) -> RawTriple:
    """Back from the stored form to the form the validator works on."""
    attributes = dict(triple.attributes)
    source = attributes.pop(SOURCE_KEY, "llm")
    return RawTriple(
        head=triple.head,
        head_type=triple.head_type,
        relation=triple.relation,
        tail=triple.tail,
        tail_type=triple.tail_type,
        evidence_span=triple.evidence_span,
        confidence=triple.confidence,
        attributes=attributes,
        source="structured" if source == "structured" else ("rules" if source == "rules" else "llm"),
        head_id=attributes.pop(HEAD_ID_KEY, None),
        tail_id=attributes.pop(TAIL_ID_KEY, None),
    )
