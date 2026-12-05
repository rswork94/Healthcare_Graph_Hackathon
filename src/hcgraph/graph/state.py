"""State of the three LangGraph graphs.

Rules that keep checkpoints and replays honest:
- Values are JSON-friendly (str, numbers, lists, dicts) or contract models from
  ``hcgraph.schemas``, so any checkpointer can store them.
- ``query_raw`` exists only until ``phi_scrub_in`` has run. No later node reads it,
  and it is never logged or put in a trace.
- Lists that several nodes append to use an ``operator.add`` reducer.
"""

from __future__ import annotations

import operator
from typing import Annotated, Any, TypedDict

from langchain_core.messages import AnyMessage
from langgraph.graph import add_messages

from hcgraph.schemas import (
    AnswerMode,
    Chunk,
    Citation,
    Community,
    DocumentRecord,
    Edge,
    Entity,
    EvidenceHop,
    HealthSample,
    Incident,
    IngestManifest,
    McpCall,
    SreState,
    StructuredAnswer,
    TraceEvent,
    Triple,
)


class RetrievedEdge(TypedDict):
    """An edge kept for the context, with what the reasoning node needs to cite it."""

    edge_id: str
    head_id: str
    head_name: str
    relation: str
    tail_id: str
    tail_name: str
    weight: float
    score: float
    hop: int
    doc_id: str
    chunk_ids: list[str]
    attributes: dict[str, str]


class QueryState(TypedDict, total=False):
    # --- request (set by the API before the graph starts) --------------------
    trace_id: str
    hospital_tenant_id: str
    api_key_id: str
    role: str
    thread_id: str | None
    golden_id: str | None
    query_raw: str
    retrieval_mode: str
    as_of: str | None
    hyperparameters: dict[str, float | int]

    # --- sre_gate ------------------------------------------------------------
    sre: SreState
    effective_max_hops: int
    model_id: str
    deadline_ms: int | None

    # --- red_team_guard ------------------------------------------------------
    guard_verdict: str  # allow | block | grey
    guard_layer: str
    guard_category: str

    # --- phi_scrub_in / understand_query -------------------------------------
    query_scrubbed: str
    query_hash: str
    phi_found: list[str]
    intent: str
    standalone_query: str

    # --- entity_resolve ------------------------------------------------------
    entity_ids: list[str]
    unresolved_mentions: list[str]
    ambiguous_mentions: dict[str, list[str]]

    # --- cache_lookup --------------------------------------------------------
    cache_hits: dict[str, bool]

    # --- hybrid_retrieve / sufficiency_check ---------------------------------
    seed_entity_ids: list[str]
    hop_radius: int
    edges: list[RetrievedEdge]
    chunk_ids: list[str]
    context_text: str
    baseline_context_tokens: int
    sent_context_tokens: int
    edges_expanded: int
    sufficient: bool

    # --- reason / tools ------------------------------------------------------
    messages: Annotated[list[AnyMessage], add_messages]
    draft_answer: str
    tool_rounds: int
    usage: dict[str, int]
    requested_temperature: float | None
    applied_temperature: float | None

    # --- citation_verify -----------------------------------------------------
    citations: list[Citation]
    faithfulness: float
    citation_coverage: float
    verifier_feedback: str
    verify_retries: int

    # --- final ---------------------------------------------------------------
    answer: str
    answer_mode: AnswerMode
    structured: StructuredAnswer | None
    evidence_path: list[EvidenceHop]
    clarification_options: list[str]
    degraded: bool

    # --- appended by many nodes ----------------------------------------------
    trace: Annotated[list[TraceEvent], operator.add]
    mcp_calls: Annotated[list[McpCall], operator.add]
    errors: Annotated[list[str], operator.add]
    hop_expansions: int


class IngestState(TypedDict, total=False):
    run_id: str
    hospital_tenant_id: str
    hyperparameters: dict[str, float | int]
    source_uris: list[str]

    documents: list[DocumentRecord]
    #: doc_id -> scrubbed text blocks with their header path and kind
    blocks: dict[str, list[dict[str, Any]]]
    quarantined_doc_ids: list[str]
    failed_doc_ids: Annotated[list[str], operator.add]

    chunks: list[Chunk]
    triples: list[Triple]
    #: chunk IDs whose triples failed validation, with the feedback given back to the extractor
    rejected_chunks: dict[str, str]
    extract_attempts: int

    entities: list[Entity]
    edges: list[Edge]
    communities: list[Community]
    #: level -> record id -> vector
    vectors: dict[str, dict[str, list[float]]]

    manifest: IngestManifest
    audit: dict[str, Any]
    trace: Annotated[list[TraceEvent], operator.add]
    errors: Annotated[list[str], operator.add]


class OpsState(TypedDict, total=False):
    tick: int
    sample: HealthSample
    sre: SreState
    alert_type: str | None
    incident: Incident | None
    # RCA subgraph
    evidence: dict[str, Any]
    correlations: list[str]
    hypothesis: str
    confidence: float
    messages: Annotated[list[AnyMessage], add_messages]
    mcp_calls: Annotated[list[McpCall], operator.add]
    errors: Annotated[list[str], operator.add]
