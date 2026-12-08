"""Settings, the six-hyperparameter registry, and feature flags.

Every environment variable is prefixed ``HCGRAPH_`` on purpose: the developer
shell may export ``ANTHROPIC_BASE_URL`` for other tools, and this application
must never pick that up implicitly. SDK clients are always constructed with
explicit arguments taken from ``Settings``.
"""

from __future__ import annotations

import hashlib
import json
import os
from functools import lru_cache
from pathlib import Path
from typing import Any, Literal

import yaml
from pydantic import AliasChoices, BaseModel, ConfigDict, Field, SecretStr, field_validator, model_validator
from pydantic_settings import BaseSettings, SettingsConfigDict

REPO_ROOT = Path(__file__).resolve().parents[2]

# Published, fixed development credentials of the Microsoft emulators. They are
# not secrets: every Azurite and Cosmos emulator install uses the same values.
COSMOS_EMULATOR_KEY = (
    "C2y6yDjf5/R+ob0N8A7Cgv30VRDJIWEHLM+4QDU5DE2nQ9nDuVTqobD4b8mGGyPMbIZnqyMsEcaGQy67XIw/Jw=="
)
AZURITE_CONNECTION_STRING = (
    "DefaultEndpointsProtocol=http;AccountName=devstoreaccount1;"
    "AccountKey=Eby8vdM02xNOcqFlqUwJPLlmEtlCDXJ1OUzFT50uSRZ6IFsuFq2UVErCz4I6tq/K1SZFPTOtr/KBHBeksoGMGw==;"
    "BlobEndpoint=http://127.0.0.1:10000/devstoreaccount1;"
)


class Settings(BaseSettings):
    # No ``env_file`` here on purpose. Only ``get_settings`` names the dotenv file, so a
    # ``Settings(...)`` built directly (as tests do) can never pick up the key in ``.env``.
    model_config = SettingsConfigDict(
        env_prefix="HCGRAPH_",
        env_file_encoding="utf-8",
        extra="ignore",
    )

    env: Literal["dev", "test", "prod"] = "dev"

    # --- LLM -----------------------------------------------------------------
    #: Mock mode: no network, deterministic rule-based "LLM". Costs nothing.
    mock_llm: bool = False
    anthropic_api_key: SecretStr | None = Field(
        default=None,
        validation_alias=AliasChoices("HCGRAPH_ANTHROPIC_API_KEY", "ANTHROPIC_API_KEY"),
    )
    #: Deliberately NOT aliased to ANTHROPIC_BASE_URL (see module docstring).
    anthropic_base_url: str = "https://api.anthropic.com"
    #: OpenRouter key for its Anthropic-compatible endpoint. A key typed in the console (held in
    #: memory only) takes precedence over the one configured here.
    openrouter_api_key: SecretStr | None = None
    #: Which provider answers: ``openrouter`` or ``anthropic``. Unset: OpenRouter, unless only
    #: HCGRAPH_ANTHROPIC_API_KEY is configured. The console can switch it at run time.
    llm_provider: Literal["openrouter", "anthropic"] | None = None
    #: OpenRouter's Anthropic Messages endpoint (the client appends /v1/messages).
    openrouter_base_url: str = "https://openrouter.ai/api"
    #: The model that answers questions; the console can switch it at run time.
    llm_primary_model: str = "claude-sonnet-5-5"
    #: The SRE ladder's elevated level and the 429 retry: the fastest model.
    llm_fallback_model: str = "claude-haiku-5-5"
    llm_guard_model: str = "claude-sonnet-5-5"
    #: Ingest extraction keeps the model its recorded answers were paid for
    #: (data/cache/extraction.jsonl is keyed by model): changing it re-pays every chunk.
    llm_extraction_model: str = "claude-opus-5-5"
    llm_effort_synthesis: Literal["low", "medium", "high"] = "low"
    llm_effort_extraction: Literal["low", "medium", "high"] = "low"
    llm_max_tokens: int = 1500
    llm_timeout_s: float = 30.0
    #: Hard spend cap enforced by the admission bucket.
    llm_budget_usd_per_hour: float = 5.0
    #: Admission bucket in front of every live call: sustained rate and burst.
    llm_admission_rate_per_s: float = 2.0
    llm_admission_burst: int = 6
    #: Simulated model time of the mock model (the load test sets it to imitate a live model).
    mock_llm_latency_ms: int = 0

    # --- storage -------------------------------------------------------------
    #: "local" = files under data/processed (tests, zero Docker);
    #: "azure" = Azure SDKs against the emulators, or real Azure by changing endpoints.
    storage_backend: Literal["local", "azure"] = "local"
    cosmos_endpoint: str = "http://127.0.0.1:8081"
    cosmos_key: SecretStr = SecretStr(COSMOS_EMULATOR_KEY)
    cosmos_database: str = "hcgraph"
    cosmos_container_graph: str = "kg"
    blob_connection_string: SecretStr = SecretStr(AZURITE_CONNECTION_STRING)
    blob_container_raw: str = "raw-docs"
    blob_container_snapshots: str = "graph-snapshots"
    #: Where the Observability agent keeps traces and incidents: files under var/telemetry ("local"),
    #: or a Cosmos DB container partitioned by tenant ("cosmos"; the endpoint and key above).
    telemetry_sink: Literal["local", "cosmos"] = "local"
    cosmos_container_telemetry: str = "telemetry"
    #: Default TTL of the Cosmos telemetry container; 0 keeps items forever.
    telemetry_ttl_days: int = Field(default=30, ge=0)
    redis_url: str | None = None  # None -> in-process fallback
    #: The semantic layer on Redis: RediSearch ``FT.*`` ("search"), Redis 8's built-in vector sets
    #: ("vset", no module needed), or whichever the server has ("auto": search, else vector sets).
    redis_vector_backend: Literal["auto", "search", "vset"] = "auto"

    # --- embeddings ----------------------------------------------------------
    #: "fastembed" = bge ONNX model; "hash" = deterministic hashed vectors (tests, no download).
    embedding_backend: Literal["fastembed", "hash"] = "fastembed"
    embedding_model: str = "BAAI/bge-base-en-v1.5"
    embedding_dim: int = 768
    embedding_cache_dir: Path = REPO_ROOT / ".cache" / "fastembed"
    embedding_threads: int = 4
    #: HNSW search breadth; 256 gave recall 0.9965 in spike 1 (64 gave 0.85).
    hnsw_ef_search: int = 256
    tiktoken_cache_dir: Path = REPO_ROOT / ".cache" / "tiktoken"

    # --- API -----------------------------------------------------------------
    api_host: str = "127.0.0.1"
    api_port: int = 8100
    web_origin: str = "http://127.0.0.1:5174"
    api_keys_file: Path = REPO_ROOT / "config" / "api_keys.yaml"
    max_request_bytes: int = 64_000

    # --- paths ---------------------------------------------------------------
    data_dir: Path = REPO_ROOT / "data"
    var_dir: Path = REPO_ROOT / "var"
    #: The built web UI (``make web``), served at ``/`` when its index.html exists.
    web_dist_dir: Path = REPO_ROOT / "web" / "dist"
    prompts_dir: Path = REPO_ROOT / "prompts"
    hyperparameters_file: Path = REPO_ROOT / "config" / "hyperparameters.yaml"
    flags_file: Path = REPO_ROOT / "config" / "flags.yaml"
    gazetteer_file: Path = REPO_ROOT / "data" / "terminology" / "gazetteer.yaml"
    #: Recorded LLM extraction answers, committed with the corpus: re-ingesting it costs nothing.
    extraction_cache_file: Path = REPO_ROOT / "data" / "cache" / "extraction.jsonl"
    #: Graph snapshot committed with the repo; served when no store has been ingested yet.
    snapshot_dir: Path = REPO_ROOT / "data" / "snapshot"
    #: Committed evaluation runs and the sweep (M8, M9); gate and shadow runs go to var_dir/eval.
    eval_results_dir: Path = REPO_ROOT / "tests" / "eval" / "results"
    #: Regression cases written by feedback triage and run by every evaluation (M9).
    regression_file: Path = REPO_ROOT / "tests" / "eval" / "regression.yaml"

    # --- ingest --------------------------------------------------------------
    #: A chunk is sent to the extractor only if it names at least this many known entities.
    extraction_min_mentions: int = 2
    extraction_concurrency: int = 4
    #: A document is quarantined as patient-level when it holds this many direct identifiers...
    quarantine_direct_identifiers: int = 5
    #: ...or this many PHI findings per 1,000 tokens.
    quarantine_phi_per_1k_tokens: float = 15.0

    # --- query path ----------------------------------------------------------
    #: Tokens of graph facts plus passages sent to the model.
    context_token_budget: int = 2200
    #: Passages (chunks) added after the graph facts.
    context_max_passages: int = 4
    #: Fixed-path MCP calls give up after this and use the direct fallback.
    mcp_timeout_ms: int = 800
    #: "snapshot" serves traversal from memory; "store" point-reads adjacency from the graph store.
    graph_backend: Literal["snapshot", "store"] = "snapshot"
    answer_cache_ttl_s: int = 6 * 3600
    #: An exact answer-cache hit runs the graph's nodes in order without the Pregel scheduler
    #: (``hcgraph.graph.query_graph``, edge path). False: every request runs the compiled graph.
    edge_cache: bool = True
    #: A semantic hit also writes an exact entry for the paraphrase that points at the same answer.
    semantic_alias: bool = True
    #: Deadline for a live answer when the SRE ladder is elevated; a late answer still fills the cache.
    elevated_deadline_ms: int = 1800

    # --- agents --------------------------------------------------------------
    sre_tick_s: float = 5.0
    sre_window_s: int = 60
    p95_target_ms: float = 2500.0
    faithfulness_target: float = 0.95
    #: Keep every trace below this request rate; above it keep a sample (and every error).
    trace_full_below_rps: float = 20.0
    trace_sample_rate: float = 0.1
    #: Demo mode: issue local demo API keys at start-up and hand them to the UI. Local use only.
    demo_mode: bool = False
    #: Demo mode only: synthetic traffic (config/demo_traffic.yaml) through the API at start-up,
    #: then one question every ``demo_traffic_interval_s`` (0: none), so every console panel has
    #: data. Always answered by the mock model: it costs nothing, even with a live key.
    demo_traffic: bool = False
    demo_traffic_file: Path = REPO_ROOT / "config" / "demo_traffic.yaml"
    demo_traffic_interval_s: float = Field(default=20.0, ge=0.0)

    # --- operations ----------------------------------------------------------
    #: Kill switch: when true the API answers 503 for every query endpoint.
    kill_switch: bool = False
    log_level: str = "INFO"
    log_json: bool = True

    # --- reliability (M11) ---------------------------------------------------
    #: A dependency's circuit breaker opens after this many consecutive failures...
    breaker_failure_threshold: int = Field(default=5, ge=1)
    #: ...or when this share of its last ``breaker_window`` calls failed.
    breaker_failure_rate: float = Field(default=0.5, gt=0.0, le=1.0)
    breaker_window: int = Field(default=20, ge=2)
    #: An open breaker refuses calls for this long, then lets one trial call through.
    breaker_open_s: float = Field(default=10.0, gt=0.0)
    #: Worker-pool sizes: one pool per dependency, so a slow one cannot starve the others.
    llm_max_concurrency: int = Field(default=32, ge=1)
    mcp_max_concurrency: int = Field(default=64, ge=1)
    graph_store_max_concurrency: int = Field(default=16, ge=1)
    #: Timeouts of the remote cache (Redis) and the graph store (in-process backends never wait).
    cache_timeout_ms: int = Field(default=150, ge=1)
    #: With Redis, each replica keeps what it wrote or read for this long in its in-process
    #: cache, so a Redis timeout serves the hit locally instead of a model call (0 turns it off).
    cache_near_ttl_s: int = Field(default=120, ge=0)
    graph_store_timeout_ms: int = Field(default=2000, ge=1)
    #: Queries in flight before interactive traffic is shed (batch at 50%, evaluation at 80%).
    max_in_flight: int = Field(default=1024, ge=1)
    shed_batch_share: float = Field(default=0.5, ge=0.0, le=1.0)
    shed_evaluation_share: float = Field(default=0.8, ge=0.0, le=1.0)
    #: Stale-while-revalidate: an answer older than this is served and refreshed in the background.
    answer_cache_fresh_s: int = Field(default=5 * 3600, ge=0)
    #: Short negative cache for "no evidence" abstentions.
    negative_cache_ttl_s: int = Field(default=120, ge=0)
    #: Warm the caches with these questions after start (retrieval only, never a model call).
    cache_warmup: bool = True
    warmup_questions_file: Path = REPO_ROOT / "config" / "warmup_questions.yaml"
    #: Graceful drain: how long shutdown waits for in-flight queries.
    drain_timeout_s: float = Field(default=20.0, ge=0.0)

    # --- SLOs (M11) ------------------------------------------------------------
    slo_availability: float = Field(default=0.995, gt=0.0, lt=1.0)
    slo_latency: float = Field(default=0.95, gt=0.0, lt=1.0)
    slo_faithfulness: float = Field(default=0.95, gt=0.0, lt=1.0)
    slo_period_days: float = Field(default=7.0, gt=0.0)
    #: >1 compresses every burn-rate window (60 turns an hour into a minute): demos and tests only.
    slo_time_scale: float = Field(default=1.0, gt=0.0)
    #: Fewest events in the short window before a burn-rate alert may fire.
    slo_min_events: int = Field(default=10, ge=1)

    # --- incidents and notification (M11) ---------------------------------------
    #: Optional generic webhook for operational events (off when unset).
    alert_webhook_url: str | None = None
    alert_webhook_secret: SecretStr | None = None
    alert_webhook_timeout_s: float = Field(default=3.0, gt=0.0)

    # --- OpenTelemetry (M11) -----------------------------------------------------
    otel_exporter: Literal["none", "console", "otlp"] = "none"
    otel_endpoint: str = "http://127.0.0.1:4318/v1/traces"
    otel_service_name: str = "hcgraph"

    # --- security hardening (M11) ------------------------------------------------
    #: Extra browser origins allowed by CORS, comma-separated (``web_origin`` is always allowed).
    cors_extra_origins: str = ""
    #: Default per-key rate limit (a key's own ``rate_limit_per_minute`` overrides it).
    rate_limit_per_key_per_minute: int = Field(default=120, ge=0)
    #: Default per-tenant rate limit and daily request quota (the tenant registry overrides them).
    rate_limit_per_tenant_per_minute: int = Field(default=600, ge=0)
    tenant_daily_request_quota: int = Field(default=50_000, ge=0)
    #: Default per-tenant LLM budget per UTC day; past it the tenant gets extractive answers only.
    tenant_budget_usd_per_day: float = Field(default=25.0, ge=0.0)
    #: ``load_test`` lifts the per-key and per-tenant rate limits and request quotas so a
    #: 1,000-VU run from a few demo keys measures the SRE ladder, not the limiter. Never in prod.
    load_profile: Literal["standard", "load_test"] = "standard"
    #: Repeated attacks: this many guard blocks from one key within the window flag the key...
    attack_flag_threshold: int = Field(default=5, ge=1)
    attack_window_s: int = Field(default=600, ge=1)
    #: ...and throttle it to this rate for the cool-down.
    attack_throttle_per_minute: int = Field(default=6, ge=1)
    attack_cooldown_s: int = Field(default=900, ge=1)
    #: Tenant registry (budgets, quotas, limits); defaults to ``var/tenants/registry.yaml``.
    tenants_file: Path | None = None

    # --- retention and backup (M11) ------------------------------------------------
    retention_traces_days: int = Field(default=30, ge=1)
    retention_incidents_days: int = Field(default=365, ge=1)
    retention_spend_days: int = Field(default=90, ge=1)
    retention_ingest_runs_days: int = Field(default=14, ge=1)
    retention_exports_days: int = Field(default=30, ge=1)
    retention_spool_days: int = Field(default=7, ge=1)
    retention_redteam_candidates_days: int = Field(default=90, ge=1)
    retention_metering_days: int = Field(default=400, ge=1)
    #: The server applies the retention policy this often (0 = never; use ``hcgraph retention apply``).
    retention_interval_s: float = Field(default=86400.0, ge=0.0)
    #: Backups kept by ``hcgraph backup create`` (older ones are pruned).
    backup_keep: int = Field(default=7, ge=1)
    #: Defaults to ``var/backups``.
    backup_dir: Path | None = None
    #: Recovery targets the backup drill is measured against.
    rpo_target_s: int = Field(default=3600, ge=1)
    rto_target_s: int = Field(default=300, ge=1)

    @field_validator("llm_provider", "openrouter_api_key", "anthropic_api_key", mode="before")
    @classmethod
    def _blank_is_unset(cls, value: object) -> object:
        """``HCGRAPH_LLM_PROVIDER=`` (as in .env.example) means unset, not an invalid choice."""
        if isinstance(value, str) and not value.strip():
            return None
        return value

    @model_validator(mode="after")
    def _live_mode_needs_key(self) -> Settings:
        if (
            not self.mock_llm
            and self.env == "prod"
            and self.anthropic_api_key is None
            and self.openrouter_api_key is None
        ):
            raise ValueError(
                "HCGRAPH_OPENROUTER_API_KEY or HCGRAPH_ANTHROPIC_API_KEY is required "
                "when mock_llm is false in prod"
            )
        return self

    @model_validator(mode="after")
    def _hardening_guards(self) -> Settings:
        if self.load_profile == "load_test" and self.env == "prod":
            raise ValueError("HCGRAPH_LOAD_PROFILE=load_test lifts rate limits and is refused in prod")
        if self.demo_mode and self.env == "prod":
            raise ValueError("HCGRAPH_DEMO_MODE issues local demo keys and is refused in prod")
        if "*" in self.cors_origins:
            raise ValueError("CORS origins must be listed explicitly; '*' is refused")
        return self

    @property
    def cors_origins(self) -> list[str]:
        extra = [o.strip().rstrip("/") for o in self.cors_extra_origins.split(",") if o.strip()]
        return list(dict.fromkeys([self.web_origin.rstrip("/"), *extra]))

    @property
    def tenants_path(self) -> Path:
        return self.tenants_file or self.var_dir / "tenants" / "registry.yaml"

    @property
    def backups_path(self) -> Path:
        return self.backup_dir or self.var_dir / "backups"


@lru_cache(maxsize=1)
def get_settings() -> Settings:
    """Process-wide settings. ``HCGRAPH_ENV_FILE`` picks the dotenv file; empty means none (tests)."""
    env_file = os.environ.get("HCGRAPH_ENV_FILE", str(REPO_ROOT / ".env"))
    return Settings(_env_file=env_file or None)


# ----------------------------------------------------------------------------
# The six hyperparameters of the case study
# ----------------------------------------------------------------------------


class HyperparameterSpec(BaseModel):
    """Registry entry: range, when it applies, and whether a request may override it."""

    model_config = ConfigDict(frozen=True)

    name: str
    default: float | int
    minimum: float | int
    maximum: float | int
    applies: Literal["ingest", "query"]
    per_request: bool = False
    note: str = ""


class Hyperparameters(BaseModel):
    """Validated values. Ranges here must match ``HYPERPARAMETER_REGISTRY``."""

    model_config = ConfigDict(extra="forbid", frozen=True)

    # 1. chunking
    chunk_size_tokens: int = Field(default=500, ge=200, le=800)
    chunk_overlap_tokens: int = Field(default=50, ge=0, le=100)
    # 2. traversal radius
    max_hops: int = Field(default=2, ge=1, le=3)
    # 3. subgraph pruning
    prune_top_k_edges: int = Field(default=15, ge=5, le=50)
    # 4. reciprocal rank fusion
    rrf_k: int = Field(default=60, ge=1, le=200)
    # 5. temperature (requested; see docs/DECISIONS.md for what Claude applies)
    synthesis_temperature: float = Field(default=0.0, ge=0.0, le=1.0)
    extraction_temperature: float = Field(default=0.1, ge=0.0, le=1.0)
    # 6. semantic cache
    cache_cosine_threshold: float = Field(default=0.94, ge=0.80, le=0.99)

    # The ranges guarantee overlap (<= 100) is always smaller than the chunk size (>= 200).

    def snapshot_id(self) -> str:
        """Stable ID of this exact configuration, recorded in every trace."""
        payload = json.dumps(self.model_dump(), sort_keys=True).encode()
        return "cfg-" + hashlib.sha256(payload).hexdigest()[:12]

    def with_overrides(self, **overrides: float | int | None) -> Hyperparameters:
        """Apply per-request overrides. Only registry entries marked ``per_request`` are allowed."""
        clean = {k: v for k, v in overrides.items() if v is not None}
        illegal = [k for k in clean if not HYPERPARAMETER_REGISTRY[k].per_request]
        if illegal:
            raise ValueError(f"not overridable per request: {', '.join(sorted(illegal))}")
        return Hyperparameters.model_validate({**self.model_dump(), **clean})


def _spec(name: str, applies: Literal["ingest", "query"], per_request: bool, note: str) -> HyperparameterSpec:
    field = Hyperparameters.model_fields[name]
    bounds: dict[str, float | int] = {}
    for meta in field.metadata:
        for attr in ("ge", "le"):
            if hasattr(meta, attr):
                bounds[attr] = getattr(meta, attr)
    return HyperparameterSpec(
        name=name,
        default=field.default,
        minimum=bounds["ge"],
        maximum=bounds["le"],
        applies=applies,
        per_request=per_request,
        note=note,
    )


HYPERPARAMETER_REGISTRY: dict[str, HyperparameterSpec] = {
    s.name: s
    for s in (
        _spec("chunk_size_tokens", "ingest", False, "Changing it needs a re-ingest"),
        _spec("chunk_overlap_tokens", "ingest", False, "Changing it needs a re-ingest"),
        _spec("max_hops", "query", True, "SRE agent throttles to 1 under load"),
        _spec("prune_top_k_edges", "query", True, "Per seed entity, by edge weight"),
        _spec("rrf_k", "query", True, "Rank fusion constant"),
        _spec("synthesis_temperature", "query", False, "Requested versus applied is logged"),
        _spec("extraction_temperature", "ingest", False, "Requested versus applied is logged"),
        _spec("cache_cosine_threshold", "query", False, "Semantic answer cache"),
    )
}


def _read_yaml(path: Path) -> dict[str, Any]:
    if not path.exists():
        return {}
    loaded = yaml.safe_load(path.read_text(encoding="utf-8")) or {}
    if not isinstance(loaded, dict):
        raise ValueError(f"{path} must contain a mapping")
    return loaded


def load_hyperparameters(path: Path | None = None) -> Hyperparameters:
    """Defaults, overlaid with ``config/hyperparameters.yaml`` when present."""
    target = path or get_settings().hyperparameters_file
    return Hyperparameters.model_validate(_read_yaml(target))


# ----------------------------------------------------------------------------
# Feature flags (every Tier 2 feature sits behind one)
# ----------------------------------------------------------------------------

DEFAULT_FLAGS: dict[str, bool] = {
    # Tier 1 retrieval options, switched by the M4 ablation
    "lexical_rank": True,
    "path_retrieval": True,
    "global_mode": True,
    # Red-team guard layer 3: the semantic probe on the query embedding (M3)
    "guard_semantic": True,
    # Tier 2 (M8-M11); off until their milestone lands
    "answer_streaming": True,
    "feedback": False,
    "shadow_challenger": False,
    "graph_promotion": False,
    "as_of_queries": False,
    "curation": False,
    "ask_the_graph": False,
    "chaos": False,
    # M11: /metrics for a local Prometheus (service-wide aggregates, no tenant data)
    "prometheus_metrics": True,
}


class FeatureFlags(BaseModel):
    model_config = ConfigDict(frozen=True)

    values: dict[str, bool] = Field(default_factory=lambda: dict(DEFAULT_FLAGS))

    def enabled(self, name: str) -> bool:
        if name not in DEFAULT_FLAGS:
            raise KeyError(f"unknown feature flag: {name}")
        return self.values.get(name, DEFAULT_FLAGS[name])


def load_flags(path: Path | None = None) -> FeatureFlags:
    target = path or get_settings().flags_file
    overrides = _read_yaml(target)
    unknown = set(overrides) - set(DEFAULT_FLAGS)
    if unknown:
        raise ValueError(f"unknown feature flags in {target}: {', '.join(sorted(unknown))}")
    return FeatureFlags(values={**DEFAULT_FLAGS, **{k: bool(v) for k, v in overrides.items()}})
