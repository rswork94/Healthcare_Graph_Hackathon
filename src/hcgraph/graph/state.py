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
from collections.abc import Callable
from typing import Annotated, Any, TypedDict, get_args, get_origin, get_type_hints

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
    QueryResponse,
    SreState,
    StructuredAnswer,
    TraceEvent,
    Triple,
)


def add_stage_ms(left: dict[str, float] | None, right: dict[str, float] | None) -> dict[str, float]:
    """Reducer: stage timings from several nodes add up (two tool rounds are two syntheses)."""
    merged = dict(left or {})
    for stage, value in (right or {}).items():
        merged[stage] = round(merged.get(stage, 0.0) + value, 3)
    return merged


def state_reducers(schema: type) -> dict[str, Callable[[Any, Any], Any]]:
    """The reducer of every ``Annotated`` key of a state schema, as LangGraph reads them.

    The query graph's edge path applies node updates itself and must merge them exactly
    as the compiled graph's channels would.
    """
    reducers: dict[str, Callable[[Any, Any], Any]] = {}
    for name, hint in get_type_hints(schema, include_extras=True).items():
        if get_origin(hint) is Annotated:
            reducer = get_args(hint)[1]
            if callable(reducer):
                reducers[name] = reducer
    return reducers


def apply_update(
    state: dict[str, Any], update: dict[str, Any], reducers: dict[str, Callable[[Any, Any], Any]]
) -> dict[str, Any]:
    """A new state with ``update`` merged in: reducer keys are combined, the others replaced."""
    merged = dict(state)
    for key, value in update.items():
        reducer = reducers.get(key)
        merged[key] = reducer(merged[key], value) if reducer is not None and key in merged else value
    return merged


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
    #: The graph the question is answered from: the caller's hospital, or ``all_hospitals`` for
    #: an admin (ADR 0013). Billing, quotas and audit stay with ``hospital_tenant_id``.
    graph_scope: str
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
    #: Kept edges: the ``RetrievedEdge`` keys plus traversal extras (types, on_path, doc_ids).
    edges: list[dict[str, Any]]
    chunk_ids: list[str]
    context_text: str
    baseline_context_tokens: int
    sent_context_tokens: int
    edges_expanded: int
    sufficient: bool

    # --- reason / tools ------------------------------------------------------
    messages: Annotated[list[AnyMessage], add_messages]
    #: The arguments of the system prompt a model conversation started with. A tool round
    #: reuses them: thinking blocks are bound to the exact prefix they were created under.
    llm_prompt_args: dict[str, Any]
    #: Facts a tool call added. They reach the model in the tool result, are citable at once,
    #: and join the system prompt's evidence only when a new conversation starts (a retry).
    tool_context: str
    draft_answer: str
    tool_rounds: int
    usage: dict[str, int]
    requested_temperature: float | None
    applied_temperature: float | None

    # --- citation_verify -----------------------------------------------------
    citations: list[Citation]
    faithfulness: float
    #: The failing draft's faithfulness when the verifier replaced it with an extractive answer.
    #: Traces and the SRE agent's rolling faithfulness use it, so a degrading model is seen.
    draft_faithfulness: float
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

    # --- bookkeeping of the query graph (M2) ---------------------------------
    #: ``time.perf_counter()`` when the request entered the graph.
    started_at: float
    #: Milliseconds per trace stage; nodes add to it.
    stage_ms: Annotated[dict[str, float], add_stage_ms]
    graph_version: str
    namespace: str
    query_vector: list[float] | None
    #: Whether the request's first query embedding (the guard's probe, else ``cache_lookup``'s)
    #: came from the L0 cache.
    embedding_hit: bool
    answer_cache_key: str
    #: ``(answer cache key, entry)`` found by the edge path's check, so ``cache_lookup`` does not
    #: read the same entry twice. Never set when the compiled graph runs on its own.
    prefetched_answer: tuple[str, dict[str, Any]] | None
    semantic_filters: dict[str, str]
    cache_similarity: float
    #: ref ID -> documents it may be cited with; ref ID -> text behind it.
    citable: dict[str, list[str]]
    evidence: dict[str, str]
    paths: list[list[str]]
    community_ids: list[str]
    claims: int
    removed_claims: int
    guard_reasons: list[str]
    llm_429s: int
    late_answer: bool
    followups: list[str]
    #: The finished response, set by the ``observability`` node.
    response: QueryResponse

    # --- operations (M11) ----------------------------------------------------
    #: Load-shedding class of the request: interactive | evaluation | batch.
    priority: str
    #: Engine-internal work ("warmup", "revalidate"): never calls the model for warm-up,
    #: records no SLO event, and warm-up writes no trace.
    internal: str | None
    #: The cached answer served is past its freshness window (refreshed in the background).
    cache_stale: bool
    #: ``sufficiency_check`` found no evidence at all: ``cache_store`` writes a negative entry.
    no_evidence: bool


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
