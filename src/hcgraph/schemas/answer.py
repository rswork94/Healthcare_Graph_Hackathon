"""Query API contract: request, structured answer, citations and provenance."""

from __future__ import annotations

from datetime import date, datetime
from enum import StrEnum

from pydantic import Field

from hcgraph.schemas.common import Record, utcnow


class AnswerMode(StrEnum):
    CACHE_EXACT = "cache_exact"
    CACHE_SEMANTIC = "cache_semantic"
    LLM_PRIMARY = "llm_primary"
    LLM_FALLBACK = "llm_fallback"
    EXTRACTIVE = "extractive"
    REFUSED = "refused"
    ABSTAINED = "abstained"
    CLARIFICATION = "clarification"


#: Modes whose answers may be written to the answer caches.
CACHEABLE_MODES = frozenset({AnswerMode.LLM_PRIMARY, AnswerMode.LLM_FALLBACK})


class CitationKind(StrEnum):
    NODE = "node"
    EDGE = "edge"
    CHUNK = "chunk"


class Citation(Record):
    """Rendered in answers exactly as ``[Source: Doc_ID | Node/Edge_ID]``."""

    doc_id: str
    ref_id: str
    kind: CitationKind = CitationKind.EDGE
    chunk_id: str | None = None
    quote: str = ""

    def render(self) -> str:
        return f"[Source: {self.doc_id} | {self.ref_id}]"


class EvidenceHop(Record):
    """One hop of the evidence path shown under an answer."""

    head_id: str
    head_name: str
    relation: str
    tail_id: str
    tail_name: str
    edge_id: str
    doc_id: str


class StructuredAnswer(Record):
    summary: str
    key_findings: list[str] = Field(default_factory=list)
    evidence_path: list[EvidenceHop] = Field(default_factory=list)
    risk_flags: list[str] = Field(default_factory=list)
    caveats: list[str] = Field(default_factory=list)
    #: 0..1, derived from citation verification, not self-reported by the model.
    confidence: float = Field(default=0.0, ge=0.0, le=1.0)


class ProvenanceRecord(Record):
    """Everything needed to explain or replay an answer."""

    trace_id: str
    created_at: datetime = Field(default_factory=utcnow)
    app_version: str
    git_sha: str
    #: prompt name -> "v<N>:<content-hash-prefix>"
    prompts: dict[str, str] = Field(default_factory=dict)
    model: str
    graph_version: str
    config_snapshot_id: str
    guard_rules_version: str


class QueryOverrides(Record):
    """Per-request hyperparameter overrides; each is range-checked against the registry."""

    max_hops: int | None = None
    prune_top_k_edges: int | None = None
    rrf_k: int | None = None


class RetrievalMode(StrEnum):
    AUTO = "auto"
    LOCAL = "local"
    GLOBAL = "global"
    FLAT_BASELINE = "flat_baseline"


class QueryRequest(Record):
    query: str = Field(min_length=1, max_length=4000)
    thread_id: str | None = None
    overrides: QueryOverrides = Field(default_factory=QueryOverrides)
    retrieval_mode: RetrievalMode = RetrievalMode.AUTO
    #: "What applied on this date?" Answered from document effective dates.
    as_of: date | None = None
    #: Set by the eval and load harnesses so recall can be scored against gold labels.
    golden_id: str | None = None
    stream: bool = False


class TraceEvent(Record):
    """One step of the request's path through the LangGraph DAG, for the UI."""

    node: str
    started_ms: float = Field(ge=0.0)
    duration_ms: float = Field(ge=0.0)
    status: str = "ok"
    detail: dict[str, str | int | float | bool] = Field(default_factory=dict)


class ResponseMetrics(Record):
    latency_ms: float = Field(default=0.0, ge=0.0)
    baseline_context_tokens: int = Field(default=0, ge=0)
    sent_context_tokens: int = Field(default=0, ge=0)
    token_reduction_pct: float = 0.0
    faithfulness: float | None = None
    citation_coverage: float | None = None


class QueryResponse(Record):
    trace_id: str
    answer: str
    answer_mode: AnswerMode
    structured: StructuredAnswer | None = None
    citations: list[Citation] = Field(default_factory=list)
    trace: list[TraceEvent] = Field(default_factory=list)
    degraded: bool = False
    #: Present when ``answer_mode`` is ``clarification``.
    clarification_options: list[str] = Field(default_factory=list)
    followups: list[str] = Field(default_factory=list)
    metrics: ResponseMetrics = Field(default_factory=ResponseMetrics)
    provenance: ProvenanceRecord
    disclaimer: str = (
        "Synthetic data. Protocol-level reference only; not a diagnosis, prescription or medical advice."
    )
