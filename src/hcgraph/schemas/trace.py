"""The per-query telemetry trace written by the Observability agent.

One ``QueryTrace`` per query. It never holds raw query text: only the
PHI-scrubbed text and a hash.
"""

from __future__ import annotations

from datetime import date, datetime

from pydantic import Field

from hcgraph.schemas.answer import AnswerMode
from hcgraph.schemas.common import Record, TenantId, utcnow


class StageLatency(Record):
    """Milliseconds per stage. A stage that did not run stays at 0."""

    sre_gate: float = 0.0
    guard: float = 0.0
    phi_scrub: float = 0.0
    understand_query: float = 0.0
    entity_resolution: float = 0.0
    cache_lookup: float = 0.0
    embedding: float = 0.0
    vector_search: float = 0.0
    graph_traversal: float = 0.0
    rrf_pruning: float = 0.0
    llm_synthesis: float = 0.0
    citation_verification: float = 0.0
    total: float = 0.0


class McpCall(Record):
    server: str
    tool: str
    status: str = "ok"
    duration_ms: float = Field(default=0.0, ge=0.0)
    model_initiated: bool = False


class TokenAccounting(Record):
    #: Tokens the unpruned k-hop context would have cost.
    baseline_context: int = Field(default=0, ge=0)
    #: Tokens actually sent as context (0 on a cache hit).
    sent_context: int = Field(default=0, ge=0)
    provider_input: int = Field(default=0, ge=0)
    provider_output: int = Field(default=0, ge=0)
    provider_cache_read: int = Field(default=0, ge=0)
    provider_cache_write: int = Field(default=0, ge=0)
    reduction_pct: float = 0.0
    estimated_cost_usd: float = Field(default=0.0, ge=0.0)


class CacheStats(Record):
    embedding_hit: bool = False
    subgraph_hit: bool = False
    answer_exact_hit: bool = False
    answer_semantic_hit: bool = False
    rolling_hit_ratio: float = Field(default=0.0, ge=0.0, le=1.0)


class QualityScores(Record):
    #: Supported claims / claims of the model's draft, as the citation verifier measured it. When
    #: the verifier replaced a failing draft with an extractive answer, this is the draft's score
    #: (the response's own metrics show the delivered answer's).
    faithfulness: float | None = None
    citation_coverage: float | None = None
    #: Scored against gold labels when the request carries a golden-set ID,
    #: otherwise an entity-coverage proxy (``recall_is_proxy`` is then true).
    context_recall: float | None = None
    recall_is_proxy: bool = False
    rolling_faithfulness: float | None = None
    rolling_recall: float | None = None


class SreSnapshot(Record):
    breaker_state: str = "normal"
    effective_max_hops: int = 2
    model_used: str = ""
    llm_429s: int = Field(default=0, ge=0)
    cosmos_ru_charge: float = Field(default=0.0, ge=0.0)
    cosmos_throttles: int = Field(default=0, ge=0)


class GraphQueryPlan(Record):
    seed_entity_ids: list[str] = Field(default_factory=list)
    hop_radius: int = 0
    edges_expanded: int = Field(default=0, ge=0)
    edges_kept: int = Field(default=0, ge=0)
    chunks_injected: int = Field(default=0, ge=0)
    retrieval_mode: str = "auto"


class LoopCounts(Record):
    hop_expansions: int = Field(default=0, ge=0)
    tool_rounds: int = Field(default=0, ge=0)
    verify_retries: int = Field(default=0, ge=0)


class VersionTuple(Record):
    app: str
    git_sha: str
    prompts: dict[str, str] = Field(default_factory=dict)
    model: str = ""
    graph: str = ""
    config_snapshot: str = ""
    guard_rules: str = ""


class TraceFingerprint(Record):
    """What a replay must rebuild identically: hashes and prompt arguments, never query text.

    ``prompt_sha256`` is the hash of the first system prompt of the request (the CO-STAR
    template filled with ``prompt_args`` and the retrieved context as evidence).
    Added in M8; traces written before it have no fingerprint.
    """

    as_of: date | None = None
    graph_version: str = ""
    costar: str = ""
    context_sha256: str | None = None
    prompt_sha256: str | None = None
    prompt_args: dict[str, str | int] = Field(default_factory=dict)


class QueryTrace(Record):
    trace_id: str
    timestamp: datetime = Field(default_factory=utcnow)
    hospital_tenant_id: TenantId
    api_key_id: str = ""
    thread_id: str | None = None
    golden_id: str | None = None

    query_scrubbed: str
    query_hash: str

    hyperparameters: dict[str, float | int] = Field(default_factory=dict)
    requested_temperature: float | None = None
    applied_temperature: float | None = None
    versions: VersionTuple

    answer_mode: AnswerMode
    guard_verdict: str = "allow"
    guard_layer: str = ""

    latency_ms: StageLatency = Field(default_factory=StageLatency)
    mcp_calls: list[McpCall] = Field(default_factory=list)
    tokens: TokenAccounting = Field(default_factory=TokenAccounting)
    cache: CacheStats = Field(default_factory=CacheStats)
    quality: QualityScores = Field(default_factory=QualityScores)
    sre: SreSnapshot = Field(default_factory=SreSnapshot)
    plan: GraphQueryPlan = Field(default_factory=GraphQueryPlan)
    loops: LoopCounts = Field(default_factory=LoopCounts)
    errors: list[str] = Field(default_factory=list)
    fingerprint: TraceFingerprint | None = None
