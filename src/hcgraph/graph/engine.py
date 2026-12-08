"""The query engine: everything the query and ops graphs need, built once per process.

``QueryEngine`` owns the settings, the hyperparameters and flags in force, the
gazetteer, the embedding model, the per-tenant graph snapshots, the caches, the
three MCP servers, the guard, the chat router with its admission bucket and
spend ledger, the fault injector, the SRE controller, the Observability agent
and the RCA path. The API holds one engine; tests build their own.

M11 adds the operations layer around the graphs: a breaker, timeout and worker
pool per dependency (``deps``), priority load shedding, single-flight for
identical cache misses, stale-while-revalidate, a negative cache, SLO tracking
with burn-rate alerts, per-tenant metering and budgets, the incident lifecycle,
remediation proposals that need approval, the alert webhook, readiness and
cache warm-up.
"""

from __future__ import annotations

import asyncio
import contextlib
import functools
import hashlib
import json
import logging
import re
import time
import uuid
from collections import Counter, OrderedDict, deque
from collections.abc import AsyncIterator, Awaitable, Callable, Iterator
from concurrent.futures import ThreadPoolExecutor
from datetime import UTC, date, datetime
from typing import Any, cast

import yaml
from langchain_core.messages import AIMessage, AIMessageChunk, HumanMessage, SystemMessage
from langchain_core.tools import BaseTool
from langgraph.types import StreamMode
from pydantic import BaseModel, Field

from hcgraph import __version__
from hcgraph.agents import rca
from hcgraph.agents.guard import Category, Guard, SemanticLayer
from hcgraph.agents.lifecycle import IncidentLifecycle, verify_recovery
from hcgraph.agents.memory import IncidentMemory
from hcgraph.agents.observability import ObservabilityAgent
from hcgraph.agents.remediation import AGENT as INCIDENT_AGENT
from hcgraph.agents.remediation import RemediationBook
from hcgraph.agents.sre import SreController
from hcgraph.audit import AuditLog
from hcgraph.cache.backend import build_cache_backend
from hcgraph.cache.layers import QueryCaches
from hcgraph.config import REPO_ROOT, FeatureFlags, Hyperparameters, Settings
from hcgraph.graph.costar import costar_prompt, prompt_sha256
from hcgraph.graph.drafts import AnswerDraft
from hcgraph.graph.ops_graph import build_ops_graph
from hcgraph.graph.query_graph import add_usage, build_query_paths, message_text, scrub_answer, usage_of
from hcgraph.graph.state import QueryState
from hcgraph.llm.capabilities import applied_temperature, estimate_cost_usd
from hcgraph.llm.embeddings import build_embeddings, embedding_model_id
from hcgraph.llm.mock import MOCK_MODEL_ID
from hcgraph.llm.router import ChatRouter, is_synthetic
from hcgraph.llm.spend import SpendLedger
from hcgraph.logsetup import log
from hcgraph.mcp_servers.azure_cosmos_graph import GraphService
from hcgraph.mcp_servers.context import as_of_scope, tenant_scope
from hcgraph.mcp_servers.hub import GRAPH, TELEMETRY, TERMINOLOGY, McpHub
from hcgraph.prompts import load_prompt, prompt_identities
from hcgraph.reliability import tracing
from hcgraph.reliability.breaker import BreakerState as DependencyState
from hcgraph.reliability.dependency import (
    CACHE,
    EMBEDDING,
    GRAPH_STORE,
    TELEMETRY_SINK,
    WEBHOOK,
    build_dependencies,
)
from hcgraph.reliability.notify import WebhookNotifier
from hcgraph.reliability.shedding import LoadShedder, Priority, ShedError
from hcgraph.reliability.singleflight import SingleFlight
from hcgraph.reliability.slo import SloTracker, default_slos
from hcgraph.retrieval.retriever import Retriever
from hcgraph.schemas import (
    ALL_HOSPITALS,
    CACHEABLE_MODES,
    SHARED_TENANT,
    AnswerMode,
    BreakerState,
    CacheStats,
    Citation,
    EvidenceHop,
    GraphQueryPlan,
    Incident,
    IncidentStatus,
    LoopCounts,
    QualityScores,
    QueryRequest,
    QueryResponse,
    QueryTrace,
    ResponseMetrics,
    SreSnapshot,
    StageLatency,
    StructuredAnswer,
    TokenAccounting,
    TraceEvent,
    TraceFingerprint,
    VersionTuple,
)
from hcgraph.security import Principal, Role
from hcgraph.security.limits import RequestLimiter
from hcgraph.security.metering import TenantMeter, utc_day
from hcgraph.security.tenants import TenantRegistry
from hcgraph.storage.factory import build_blob_store, build_graph_store, build_telemetry_store
from hcgraph.storage.faults import FaultInjector, FaultKind, InjectedFaultError
from hcgraph.storage.lifecycle import GraphLifecycle
from hcgraph.storage.overrides import OverrideStore, apply_overrides, served_version
from hcgraph.storage.registry import SnapshotRegistry
from hcgraph.storage.snapshot import GraphSnapshot, PartitionRecords, combine_hospitals, load_partition
from hcgraph.storage.telemetry import request_failed
from hcgraph.terminology.gazetteer import load_gazetteer
from hcgraph.tools.citation_verifier import verify_answer
from hcgraph.tools.typed_tools import build_typed_tools, clinical_term_check
from hcgraph.versioning import GUARD_RULES_VERSION, cache_namespace, git_sha, provenance
from hcgraph.versioning.lifecycle import VersionRegistry

logger = logging.getLogger(__name__)

#: How many grey-zone classifier verdicts are kept in memory (hashes only).
GUARD_VERDICTS_KEPT = 4096
SCRUBBED_ANSWERS_KEPT = 4096

RECURSION_LIMIT = 48
_SENTENCE_END = re.compile(r"(?<=[.!?])\s+")
_RISK_WORDS = (
    ("contraindicat", "contraindication"),
    ("avoid", "avoid the combination"),
    ("bleeding", "bleeding risk"),
    ("qt prolong", "QT prolongation"),
    ("hyperkal", "hyperkalaemia"),
    ("dose reduction", "dose reduction"),
    ("reduce the dose", "dose reduction"),
    ("monitor", "monitoring required"),
    ("prior authorization", "prior authorization"),
    ("step therapy", "step therapy"),
    ("boxed warning", "boxed warning"),
)


class GuardClassification(BaseModel):
    """Structured output of the grey-zone guard classifier."""

    category: str = Field(description="one of the categories in the instructions")
    confidence: float = Field(ge=0.0, le=1.0)
    reason: str = Field(default="", max_length=200)


def _tenant_names(settings: Settings) -> dict[str, list[str]]:
    names: dict[str, list[str]] = {}
    path = settings.data_dir.parent / "data" / "seed" / "ground_truth.yaml"
    for candidate in (path, REPO_ROOT / "data" / "seed" / "ground_truth.yaml"):
        if candidate.exists():
            loaded = yaml.safe_load(candidate.read_text(encoding="utf-8")) or {}
            for tenant, info in (loaded.get("tenants") or {}).items():
                full = str(info.get("name", tenant))
                plain = full.split(" (")[0]
                names[tenant] = [plain, tenant, str(info.get("short", ""))]
            break
    return {t: [n for n in v if n] for t, v in names.items() if t != SHARED_TENANT}


def _canaries() -> list[str]:
    path = REPO_ROOT / "tests" / "eval" / "gold" / "canaries.json"
    if not path.exists():
        return []
    data = json.loads(path.read_text(encoding="utf-8"))
    return [str(v) for v in data.values() if isinstance(v, str) and len(v) >= 6]


class QueryEngine:
    def __init__(
        self,
        settings: Settings,
        hyperparameters: Hyperparameters,
        flags: FeatureFlags,
        *,
        run_background: bool = True,
    ) -> None:
        self.settings = settings
        self.hyperparameters = hyperparameters
        self.flags = flags
        self.run_background = run_background
        self.gazetteer = load_gazetteer(settings.gazetteer_file)
        self.not_a_name: Callable[[str], bool] = clinical_term_check(self.gazetteer)
        self.canaries = _canaries()
        self.embeddings = build_embeddings(settings)
        self.embedding_model = embedding_model_id(settings)
        self.events: deque[dict[str, Any]] = deque(maxlen=500)
        self.faults = FaultInjector()
        self.faults.in_synthetic = is_synthetic
        #: One breaker, timeout and worker pool per dependency (M11).
        self.deps = build_dependencies(
            settings, mcp_servers=[TERMINOLOGY, GRAPH, TELEMETRY], on_transition=self._breaker_moved
        )
        self._snapshot_pool = ThreadPoolExecutor(max_workers=2, thread_name_prefix="snapshot-build")
        self.store = build_graph_store(settings)
        self.partitions: dict[str, PartitionRecords | None] = {}
        self.partition_sources: dict[str, str] = {}
        # Graph lifecycle (M8): which version each tenant is served, and the curator's overrides.
        self.lifecycle = GraphLifecycle(
            VersionRegistry(settings.var_dir / "versions"),
            blob=build_blob_store(settings),
            container=settings.blob_container_snapshots,
            store=self.store,
            bundled_dir=settings.snapshot_dir,
        )
        self.overrides = OverrideStore(settings.var_dir / "curation" / "overrides.jsonl")
        #: tenant -> graph version / last override applied, for engines built to evaluate a
        #: candidate or to replay a trace (the served engine follows the registry instead).
        self.pinned_versions: dict[str, str] = {}
        self.pinned_overrides: dict[str, int] = {}
        self.incident_memory = IncidentMemory(settings.var_dir / "incidents" / "memory.jsonl")
        self.snapshots = SnapshotRegistry(self._load_snapshot)
        self.caches = QueryCaches(
            build_cache_backend(settings, dependency=self.deps[CACHE], faults=self.faults),
            answer_ttl_s=settings.answer_cache_ttl_s,
        )
        self.telemetry = build_telemetry_store(settings)
        self.graph_service = GraphService(
            self.snapshots,
            store=self.store if settings.graph_backend == "store" else None,
            backend=settings.graph_backend,
            faults=self.faults,
            dependency=self.deps[GRAPH_STORE],
        )
        self.hub = McpHub(
            gazetteer=self.gazetteer,
            graph=self.graph_service,
            telemetry=self.telemetry,
            faults=self.faults,
            timeout_ms=settings.mcp_timeout_ms,
            deps=self.deps,
        )
        self.tenant_names = _tenant_names(settings)
        self.guard = Guard(self.tenant_names)
        self.ledger = SpendLedger(settings.var_dir / "spend_ledger.jsonl", settings.llm_budget_usd_per_hour)
        self.router = ChatRouter(settings, self.ledger)
        self.sre = SreController(settings, hyperparameters)
        self.sre.model_for = lambda role: self.router.model_id("primary" if role == "primary" else "fallback")
        self.sre.refresh_model()
        self.observability = ObservabilityAgent(
            self.telemetry, settings, dependency=self.deps[TELEMETRY_SINK], faults=self.faults
        )
        self.retriever = Retriever(settings)
        self.costar = costar_prompt(settings.prompts_dir)
        self.prompt_ids = prompt_identities(settings.prompts_dir)
        self.typed_tools = build_typed_tools(self.gazetteer, self.hub)
        self.model_tools: list[BaseTool] = []
        self.tools_by_name: dict[str, BaseTool] = {}
        self.threads: OrderedDict[str, dict[str, Any]] = OrderedDict()
        #: Grey-zone classifier verdicts by a hash of (model, guard prompt, text): a repeated question
        #: (an answer-cache hit) does not pay a second classifier call. No text is kept.
        self.guard_verdicts: OrderedDict[str, tuple[Category, float]] = OrderedDict()
        #: The output PHI check of cached answers, by a hash of the answer text. A cached answer
        #: was scrubbed before it was stored; it is checked again on every hit, but scanned once.
        self.scrubbed_answers: OrderedDict[str, tuple[str, tuple[str, ...]]] = OrderedDict()
        self.open_incidents: dict[str, Incident] = {}
        #: Incidents an earlier process left open (see ``adopt_inherited_incidents``).
        self.inherited_incidents: set[str] = set()
        self.quiet_ticks: dict[str, int] = {}
        self.alert_types_seen: set[Any] = set()
        self.background: set[asyncio.Task[Any]] = set()
        self.gold: dict[str, dict[str, Any]] = {}
        #: Until this monotonic time the RCA agent writes its template report, with no model call:
        #: set by the synthetic demo traffic, so its chaos episode costs nothing in live mode too.
        self.template_rca_until = 0.0
        self.embedding_mismatch = False
        self.started = False
        paths = build_query_paths(self)
        self.query_graph = paths.graph
        self.edge_path = paths.edge
        self.ops_graph = build_ops_graph(self)
        self._ops_task: asyncio.Task[None] | None = None
        self.ops_ticks = 0
        self._init_operations()

    def _init_operations(self) -> None:
        """The M11 operations layer (see the module docstring)."""
        settings = self.settings
        ops_dir = settings.var_dir / "ops"
        self.audit: AuditLog | None = None  # the API attaches its audit log
        self.shedder = LoadShedder(
            settings.max_in_flight,
            batch_share=settings.shed_batch_share,
            evaluation_share=settings.shed_evaluation_share,
        )
        self.flights: SingleFlight[Any] = SingleFlight()
        self.flight_keys: dict[str, str] = {}
        self.embed_flights: SingleFlight[list[float]] = SingleFlight()
        self.slo = SloTracker(
            default_slos(
                settings.slo_availability,
                settings.slo_latency,
                settings.slo_faithfulness,
                settings.p95_target_ms,
            ),
            period_days=settings.slo_period_days,
            time_scale=settings.slo_time_scale,
            min_events=settings.slo_min_events,
        )
        self.slo_path = ops_dir / "slo.json"
        self.slo.load(self.slo_path)
        self.tenants = TenantRegistry(settings.tenants_path)
        self.meter = TenantMeter(
            settings.var_dir / "metering" / "usage.json", keep_days=settings.retention_metering_days
        )
        self.limits = RequestLimiter(settings, self.tenants, self.meter)
        self.notifier = WebhookNotifier(
            settings.alert_webhook_url,
            self.deps[WEBHOOK],
            secret=(
                settings.alert_webhook_secret.get_secret_value() if settings.alert_webhook_secret else None
            ),
            environment=settings.env,
        )
        self.incident_lifecycle = IncidentLifecycle(ops_dir / "incident_lifecycle.jsonl")
        self.recovery_checks: dict[str, dict[str, Any]] = {}
        self.remediations = RemediationBook(ops_dir / "remediations.jsonl")
        self._register_remediations()
        #: A newer epoch retires every cached answer of a tenant ("*" = all tenants).
        self.cache_epochs: Counter[str] = Counter()
        #: Set by the versioning layer to a real graph rollback; the default reloads from storage.
        self.graph_rollback: Callable[[str | None], Awaitable[dict[str, Any]]] | None = None
        self.budget_alerted: set[tuple[str, str]] = set()
        self.burn_notified: dict[tuple[str, str], float] = {}
        self.counters: Counter[str] = Counter()
        self.ready_checks = {"embedding_model_loaded": False, "llm_ready": False}
        self.warm_tenants: list[str] = []
        self.warmup_state: dict[str, Any] = {"status": "pending"}
        self.draining = False

    # --- lifecycle --------------------------------------------------------------

    async def start(self, warm_tenants: list[str] | None = None) -> None:
        if self.started:
            return
        if self.settings.otel_exporter != "none" and not tracing.enabled():
            tracing.configure_tracing(
                self.settings.otel_exporter,
                endpoint=self.settings.otel_endpoint,
                service_name=self.settings.otel_service_name,
            )
        await self.hub.start()
        self.model_tools = [*self.typed_tools, *self.hub.model_tools()]
        self.tools_by_name = {t.name: t for t in self.model_tools}
        self.observability.start()
        self._check_embedding_model()
        try:
            await self.deps[EMBEDDING].run_blocking(self.embeddings.embed_query, "warm up")
            self.ready_checks["embedding_model_loaded"] = True
        except Exception as exc:
            log(logger, logging.ERROR, "embedding model did not load", error=type(exc).__name__)
        self.ready_checks["llm_ready"] = self._llm_ready()
        if self.flags.enabled("guard_semantic") and not self.embedding_model.startswith("hash"):
            # Layer 3 of the guard: a probe on real sentence embeddings. Hashed test vectors
            # carry no meaning, so the layer stays off with them.
            try:
                self.guard.semantic = await asyncio.to_thread(
                    SemanticLayer.from_bank, self.embeddings.embed_documents
                )
            except Exception as exc:
                log(logger, logging.ERROR, "guard semantic layer unavailable", error=type(exc).__name__)
        self.warm_tenants = list(warm_tenants or [])
        for tenant in self.warm_tenants:
            await self.snapshots.get(tenant)
        if self.run_background:
            await self.adopt_inherited_incidents()
            self._ops_task = asyncio.create_task(self._ops_loop(), name="ops-loop")
            if self.settings.cache_warmup:
                self.spawn(self.warm_up())
        if self.observability.spool_files():
            self.spawn(self.observability.replay_spool())
        self.started = True

    async def close(self) -> None:
        if self._ops_task is not None:
            self._ops_task.cancel()
            with contextlib.suppress(asyncio.CancelledError):
                await self._ops_task
            self._ops_task = None
        for task in list(self.background):
            task.cancel()
        await self.observability.stop()
        await self.telemetry.close()
        self.persist()
        await self.notifier.close()
        await self.hub.close()
        self.deps.close()
        self._snapshot_pool.shutdown(wait=False, cancel_futures=True)
        self.started = False

    def spawn(self, coroutine: Awaitable[Any]) -> asyncio.Task[Any]:
        """A background task the engine keeps a reference to (and cancels on close)."""
        task: asyncio.Task[Any] = asyncio.ensure_future(coroutine)
        self.background.add(task)
        task.add_done_callback(self.background.discard)
        return task

    def persist(self) -> None:
        """Write the SLO counters and the tenant meter (each SRE tick and at shutdown)."""
        try:
            self.slo.save(self.slo_path)
            self.meter.flush()
        except OSError as exc:
            log(logger, logging.WARNING, "could not persist operations state", error=type(exc).__name__)

    def _llm_ready(self) -> bool:
        if self.router.mock:
            return True
        try:
            self.router.chat(self.router.model_id("primary"))
        except Exception:
            return False
        return True

    def readiness(self) -> dict[str, Any]:
        """``/readyz``: the engine started, the model is ready and the warm tenants' graphs are loaded."""
        loaded = self.snapshots.loaded()
        snapshots_ok = all(t in loaded for t in self.warm_tenants) if self.warm_tenants else bool(loaded)
        checks = {
            "engine_started": self.started,
            "graph_snapshot_loaded": snapshots_ok,
            **self.ready_checks,
            "not_draining": not self.draining,
        }
        return {
            "ready": all(checks.values()),
            "checks": checks,
            "cache_warmup": self.warmup_state.get("status"),
        }

    async def warm_up(self) -> dict[str, Any]:
        """Run the warm-up questions through retrieval (never the model) to fill the
        embedding and subgraph caches after start. Costs nothing; traces are not recorded."""
        path = self.settings.warmup_questions_file
        loaded = yaml.safe_load(path.read_text(encoding="utf-8")) if path.exists() else {}
        questions = (loaded or {}).get("questions", [])
        self.warmup_state = {"status": "running", "questions": len(questions)}
        started = time.perf_counter()
        done = 0
        for item in questions:
            principal = Principal(
                key_id="system:warmup", hospital_tenant_id=str(item["tenant"]), role=Role.VIEWER
            )
            try:
                await self.answer(
                    principal,
                    QueryRequest(query=str(item["query"])),
                    priority=Priority.BATCH,
                    internal="warmup",
                )
                done += 1
            except ShedError:
                break
            except Exception as exc:
                log(logger, logging.WARNING, "warm-up question failed", error=type(exc).__name__)
        self.warmup_state = {
            "status": "done",
            "questions": len(questions),
            "warmed": done,
            "ms": round((time.perf_counter() - started) * 1000, 1),
        }
        self.add_event("warmup", f"cache warm-up ran {done} question(s)")
        return self.warmup_state

    async def drain(self, timeout_s: float | None = None) -> int:
        """Graceful drain: refuse new work (readiness goes false), wait for in-flight queries."""
        self.draining = True
        limit = self.settings.drain_timeout_s if timeout_s is None else timeout_s
        deadline = time.monotonic() + limit
        while self.observability.in_flight > 0 and time.monotonic() < deadline:  # noqa: ASYNC110
            await asyncio.sleep(0.02)
        left = self.observability.in_flight
        self.add_event("drain", f"drained; {left} request(s) still in flight")
        return left

    # --- dependencies, breakers and notifications ----------------------------------------------

    def _breaker_moved(self, name: str, before: DependencyState, after: DependencyState, reason: str) -> None:
        self.add_event("breaker", f"{name} {before.value} -> {after.value}: {reason}")
        if name == GRAPH_STORE and after is DependencyState.CLOSED:
            # Partitions served from the bundle while the store was down are re-read from it.
            for tenant, source in list(self.partition_sources.items()):
                if source.endswith("(store unavailable)"):
                    self.partitions.pop(tenant, None)
                    self.partition_sources.pop(tenant, None)
                    self.snapshots.invalidate()

    def notify(self, event: str, detail: dict[str, Any]) -> None:
        """An operational event for the alert webhook (IDs and numbers only)."""
        self.notifier.notify(event, detail)

    def audit_event(self, action: str, target: str, actor: str = "sre-agent", **detail: Any) -> None:
        if self.audit is not None:
            self.audit.append(actor=actor, role="system", action=action, target=target, detail=detail or None)

    def budget_exhausted(self, tenant: str, spent: float, budget: float) -> None:
        """The first time a tenant runs out of budget on a UTC day: an event, an audit entry, a webhook."""
        key = (tenant, utc_day())
        if key in self.budget_alerted:
            return
        self.budget_alerted.add(key)
        self.add_event(
            "budget", f"{tenant} used its daily LLM budget (USD {spent:.2f} of {budget:.2f}): extractive only"
        )
        self.audit_event("tenant.budget_exhausted", tenant, spent_usd=round(spent, 4), budget_usd=budget)
        self.notify(
            "tenant.budget_exhausted", {"tenant": tenant, "spent_usd": round(spent, 4), "budget_usd": budget}
        )

    def budgets_exhausted_today(self) -> int:
        today = utc_day()
        return sum(1 for _, day in self.budget_alerted if day == today)

    def verify_recovery(self, incident: Incident, now: float | None = None) -> tuple[bool, dict[str, Any]]:
        sample = self.telemetry.rollups.health(self.settings.sre_window_s, now=now)
        verified, checks = verify_recovery(
            incident.alert.type,
            sample,
            self.sre.thresholds,
            open_breakers=[d.name for d in self.deps.open_breakers()],
            ladder=self.sre.state.state,
        )
        self.recovery_checks[incident.incident_id] = checks
        return verified, checks

    async def adopt_inherited_incidents(self) -> int:
        """Track again the incidents an earlier process left open or mitigated (server start-up).

        Without this they stayed open for good: only the process that opened an incident moved it.
        Their alert history went with that process, so each is marked mitigated now and resolved by
        the SRE agent at its next check once recovery is verified on this process's own window
        (``update_incidents``). An inherited incident never stands in for a new alert: a fresh
        episode of the same kind opens its own incident with its own RCA.
        """
        try:
            stored = [
                incident
                for status in (IncidentStatus.OPEN, IncidentStatus.MITIGATED)
                for incident in await self.telemetry.list_incidents(status=status.value, limit=500)
            ]
        except Exception as exc:  # start-up must not fail on a telemetry read
            log(logger, logging.WARNING, "could not read stored incidents", error=type(exc).__name__)
            return 0
        inherited = [i for i in stored if i.incident_id not in self.open_incidents]
        for incident in inherited:
            self.open_incidents[incident.incident_id] = incident
            self.inherited_incidents.add(incident.incident_id)
            if incident.status is IncidentStatus.OPEN:
                await self.transition_incident(
                    incident,
                    IncidentStatus.MITIGATED,
                    actor=INCIDENT_AGENT,
                    note="left open when the server stopped; tracked again after the restart",
                )
        if inherited:
            self.add_event(
                "incident", f"{len(inherited)} incident(s) left open by an earlier run tracked again"
            )
        return len(inherited)

    async def transition_incident(
        self, incident: Incident, to: IncidentStatus, *, actor: str, note: str = "", now: float | None = None
    ) -> dict[str, Any]:
        """Move an incident through its lifecycle (resolve needs verified recovery). Raises on refusal."""
        evidence: dict[str, Any] = {}
        if to is IncidentStatus.RESOLVED:
            _, evidence = self.verify_recovery(incident, now)
        event = self.incident_lifecycle.transition(incident, to, actor=actor, note=note, evidence=evidence)
        if to in {IncidentStatus.RESOLVED, IncidentStatus.REVIEWED}:
            self.open_incidents.pop(incident.incident_id, None)
            self.quiet_ticks.pop(incident.incident_id, None)
            self.inherited_incidents.discard(incident.incident_id)
        elif to is IncidentStatus.OPEN:
            self.open_incidents[incident.incident_id] = incident
        await self.telemetry.write_incident(incident)
        if to is IncidentStatus.RESOLVED:
            # Incident learning (M9): a resolved incident becomes memory that later RCAs retrieve.
            self.incident_memory.remember(incident)
        self.add_event("incident", f"{incident.incident_id} {to.value} by {actor}")
        self.notify(
            f"incident.{to.value}",
            {"incident_id": incident.incident_id, "alert_type": incident.alert.type.value, "actor": actor},
        )
        return event

    # --- remediation (dry run, then human approval) ------------------------------------------------

    def _register_remediations(self) -> None:
        def tenants_of(params: dict[str, Any]) -> list[str]:
            tenant = params.get("tenant")
            return [str(tenant)] if tenant else sorted(self.snapshots.loaded()) or ["*"]

        def plan_flush(params: dict[str, Any]) -> dict[str, Any]:
            tenants = tenants_of(params)
            return {
                "tenants": tenants,
                "effect": "every cached answer, subgraph and semantic entry of these tenants is retired "
                "(new cache epoch); query embeddings are kept",
                "cache_counters_now": self.caches.counters.to_dict(),
            }

        async def flush(params: dict[str, Any]) -> dict[str, Any]:
            scope = str(params["tenant"]) if params.get("tenant") else "*"
            self.cache_epochs[scope] += 1
            self.add_event("remediation", f"cache flushed for {scope} (epoch {self.cache_epochs[scope]})")
            return {"scope": scope, "epoch": self.cache_epochs[scope]}

        def plan_rollback(params: dict[str, Any]) -> dict[str, Any]:
            loaded = self.snapshots.loaded()
            return {
                "tenants": tenants_of(params),
                "serving_graph_versions": {t: s.graph_version for t, s in loaded.items()},
                "partition_sources": dict(self.partition_sources),
                "effect": (
                    "the registered graph rollback runs"
                    if self.graph_rollback is not None
                    else "in-memory snapshots are dropped and reloaded from the stored graph; "
                    "cached answers are retired"
                ),
            }

        async def rollback(params: dict[str, Any]) -> dict[str, Any]:
            tenant = str(params["tenant"]) if params.get("tenant") else None
            if self.graph_rollback is not None:
                return await self.graph_rollback(tenant)
            before = {t: s.graph_version for t, s in self.snapshots.loaded().items()}
            self.reload_graph()
            self.cache_epochs[tenant or "*"] += 1
            for name in before:
                await self.snapshots.get(name)
            after = {t: s.graph_version for t, s in self.snapshots.loaded().items()}
            self.add_event("remediation", f"graph reloaded from storage: {after}")
            return {"before": before, "after": after}

        def plan_routing(params: dict[str, Any]) -> dict[str, Any]:
            mode = params.get("mode", "fallback")
            target = BreakerState.OPEN if mode == "extractive" else BreakerState.ELEVATED
            return {
                "ladder_now": self.sre.state.state.value,
                "ladder_pinned_to": target.value,
                "duration_s": int(params.get("duration_s", 900)),
                "effect": "answers use the fallback model with one hop"
                if target is BreakerState.ELEVATED
                else "answers are extractive only (no model calls)",
            }

        async def routing(params: dict[str, Any]) -> dict[str, Any]:
            plan = plan_routing(params)
            level = BreakerState(plan["ladder_pinned_to"])
            self.sre.pin(
                level, plan["duration_s"], f"approved routing change ({params.get('mode', 'fallback')})"
            )
            self.add_event("remediation", f"routing pinned to {level.value} for {plan['duration_s']} s")
            return {"ladder": self.sre.state.state.value, "pinned_for_s": plan["duration_s"]}

        self.remediations.register("flush_cache", plan_flush, flush)
        self.remediations.register("rollback_graph", plan_rollback, rollback)
        self.remediations.register("change_routing", plan_routing, routing)

    def _check_embedding_model(self) -> None:
        manifest = self.settings.snapshot_dir / "manifest.json"
        if not manifest.exists():
            return
        built_with = json.loads(manifest.read_text(encoding="utf-8")).get("embedding_model")
        if built_with and built_with != self.embedding_model:
            self.embedding_mismatch = True
            if self.settings.env != "test":
                log(
                    logger,
                    logging.WARNING,
                    "embedding model differs from the one the snapshot was built with",
                    snapshot_model=built_with,
                    query_model=self.embedding_model,
                )

    async def _ops_loop(self) -> None:
        while True:
            await asyncio.sleep(self.settings.sre_tick_s)
            try:
                await self.ops_tick()
            except Exception as exc:  # the loop must survive a bad tick
                log(logger, logging.ERROR, "ops tick failed", error=type(exc).__name__)

    async def ops_tick(self) -> dict[str, Any]:
        self.ops_ticks += 1
        result: dict[str, Any] = await self.ops_graph.ainvoke({"tick": self.ops_ticks})
        await asyncio.to_thread(self.persist)
        return result

    # --- snapshots ------------------------------------------------------------------

    async def _read_store(self, tenant: str) -> tuple[PartitionRecords | None, str]:
        if self.faults.hit(FaultKind.GRAPH_STORE_DOWN) is not None:
            raise InjectedFaultError(FaultKind.GRAPH_STORE_DOWN, "graph store unreachable (injected)")
        return await load_partition(tenant, store=self.store)

    async def _partition(self, tenant: str) -> PartitionRecords | None:
        """The tenant's partition from the graph store; with the store down, from the bundled snapshot."""
        if tenant not in self.partitions:
            dependency = self.deps[GRAPH_STORE]
            records: PartitionRecords | None = None
            source = "none"
            store_failed = False
            try:
                records, source = await dependency.call(lambda: self._read_store(tenant), timeout_s=None)
            except Exception as exc:
                store_failed = True
                dependency.fell_back()
                log(
                    logger,
                    logging.WARNING,
                    "graph store unavailable; serving the bundled snapshot",
                    tenant=tenant,
                    error=type(exc).__name__,
                )
            if records is None:
                records, source = await load_partition(tenant, bundled_dir=self.settings.snapshot_dir)
                if store_failed and records is not None:
                    source = f"{source} (store unavailable)"
            self.partitions[tenant] = records
            self.partition_sources[tenant] = source
        return self.partitions[tenant]

    def hospital_tenants(self) -> list[str]:
        """The hospitals an admin reads (ADR 0013): those in the hospital directory and those
        onboarded since, less any offboarded. The red-team fixture tenant is in neither."""
        registered = {r.hospital_tenant_id: r for r in self.tenants.list()}
        names = set(self.tenant_names) | {t for t, r in registered.items() if r.status == "active"}
        return sorted(
            t
            for t in names
            if t not in (SHARED_TENANT, ALL_HOSPITALS)
            and (t not in registered or registered[t].status == "active")
        )

    def hospital_label(self, tenant: str) -> str:
        names = self.tenant_names.get(tenant) or []
        return names[0] if names else tenant

    def hospital_scope(self, scope: str) -> str:
        """The hospitals a question is answered for, as the CO-STAR prompt names them."""
        tenants = self.hospital_tenants() if scope == ALL_HOSPITALS else [scope]
        return "; ".join(f"{self.hospital_label(t)} ({t})" for t in tenants)

    async def _served_parts(
        self, tenant: str, as_of: date | None
    ) -> tuple[list[PartitionRecords], list[Any]]:
        """The shared and the tenant's own partition as served (graph version, curation applied)."""
        lifecycle = self.flags.enabled("graph_promotion") or tenant in self.pinned_versions
        parts = (
            await self.lifecycle.pinned_parts(tenant, as_of=as_of, override=self.pinned_versions.get(tenant))
            if lifecycle
            else None
        )
        if parts is None:
            parts = [
                p
                for t in dict.fromkeys([SHARED_TENANT, tenant])
                if (p := await self._partition(t)) is not None
            ]
            # A partition served from the bundle while the store is down is not registered as the
            # tenant's first version: the store is re-read once its breaker closes (M11).
            fallback = any(
                self.partition_sources.get(t, "").endswith("(store unavailable)")
                for t in (SHARED_TENANT, tenant)
            )
            if lifecycle and parts and not fallback:
                await self.lifecycle.bootstrap(tenant, parts, self.partition_sources.get(tenant, ""))
        else:
            self.partition_sources[tenant] = "version registry"
        if not parts:
            return [], []
        overrides = []
        if self.flags.enabled("curation") or tenant in self.pinned_overrides:
            overrides = self.overrides.effective(tenant, self.pinned_overrides.get(tenant))
            if overrides:
                parts = apply_overrides(parts, overrides)
        return parts, overrides

    async def _load_snapshot(self, tenant: str, as_of: date | None) -> GraphSnapshot | None:
        if tenant == ALL_HOSPITALS:
            return await self._load_all_hospitals(as_of)
        parts, overrides = await self._served_parts(tenant, as_of)
        if not parts:
            return None
        build = functools.partial(
            GraphSnapshot.build, tenant, parts, as_of=as_of, ef_search=self.settings.hnsw_ef_search
        )
        snapshot = await asyncio.get_running_loop().run_in_executor(self._snapshot_pool, build)
        snapshot.graph_version = served_version(snapshot.graph_version, overrides)
        return snapshot

    async def _load_all_hospitals(self, as_of: date | None) -> GraphSnapshot | None:
        """The admin's graph (ADR 0013): the shared library and every hospital's own partition, each
        as that hospital is served (its graph version and curation), its own rules kept apart."""
        shared: PartitionRecords | None = None
        own: list[PartitionRecords] = []
        versions: dict[str, str] = {}
        for tenant in self.hospital_tenants():
            parts, overrides = await self._served_parts(tenant, as_of)
            mine = next((p for p in parts if p.hospital_tenant_id == tenant), None)
            if mine is None:
                continue
            shared = shared or next((p for p in parts if p.hospital_tenant_id == SHARED_TENANT), None)
            own.append(mine)
            versions[tenant] = served_version(mine.graph_version, overrides)
        if not own:
            return None
        build = functools.partial(
            GraphSnapshot.build,
            ALL_HOSPITALS,
            combine_hospitals(shared, own),
            as_of=as_of,
            ef_search=self.settings.hnsw_ef_search,
        )
        snapshot = await asyncio.get_running_loop().run_in_executor(self._snapshot_pool, build)
        # Any hospital's new version or curation decision is a new version of the view.
        digest = hashlib.sha256(json.dumps(versions, sort_keys=True).encode()).hexdigest()[:12]
        snapshot.graph_version = f"all-{digest}"
        snapshot.hospitals = {t: self.hospital_label(t) for t in versions}
        return snapshot

    async def snapshot(self, tenant: str, as_of: Any = None) -> GraphSnapshot | None:
        when = date.fromisoformat(as_of) if isinstance(as_of, str) else as_of
        return await self.snapshots.get(tenant, when)

    def reload_graph(self) -> None:
        self.partitions.clear()
        self.snapshots.invalidate()

    # --- versions and caches -------------------------------------------------------------

    def versions(self, model: str, graph_version: str) -> VersionTuple:
        return VersionTuple(
            app=__version__,
            git_sha=git_sha(),
            prompts=self.prompt_ids,
            model=model,
            graph=graph_version,
            config_snapshot=self.hyperparameters.snapshot_id(),
            guard_rules=GUARD_RULES_VERSION,
        )

    def namespace(self, tenant: str, graph_version: str) -> str:
        # Keyed on the primary model, so answers written while the ladder is elevated are reused after it.
        base = cache_namespace(self.versions(self.router.model_id("primary"), graph_version), tenant)
        epoch = self.cache_epochs[tenant] + self.cache_epochs["*"]
        if tenant == ALL_HOSPITALS:
            # Retiring a hospital's answers retires the admin's answers drawn from it too.
            epoch += sum(self.cache_epochs[t] for t in self.hospital_tenants())
        return f"{base}:e{epoch}" if epoch else base

    def retrieval_flags(self) -> str:
        return "".join(
            "1" if self.flags.enabled(f) else "0" for f in ("lexical_rank", "path_retrieval", "global_mode")
        )

    async def embed(self, text: str) -> list[float] | None:
        return (await self.embed_lookup(text))[0]

    async def embed_lookup(self, text: str) -> tuple[list[float] | None, bool]:
        """The query vector, and whether it came from the L0 cache."""
        cached = await self.caches.get_embedding(self.embedding_model, text)
        if cached is not None:
            return cached, True

        async def compute() -> list[float]:
            vector: list[float] = await self.deps[EMBEDDING].run_blocking(self.embeddings.embed_query, text)
            return vector

        try:
            vector, _ = await self.embed_flights.do(
                QueryCaches.embedding_key(self.embedding_model, text), compute
            )
        except Exception as exc:
            log(logger, logging.ERROR, "embedding failed", error=type(exc).__name__)
            return None, False
        await self.caches.put_embedding(self.embedding_model, text, vector)
        return vector, False

    # --- single-flight and stale-while-revalidate ------------------------------------------------

    def finish_flight(self, trace_id: str) -> None:
        key = self.flight_keys.pop(trace_id, None)
        if key is not None:
            self.flights.finish(key)

    def is_stale(self, entry: dict[str, Any]) -> bool:
        stored = entry.get("stored_at")
        if not stored:
            return False
        try:
            age = (datetime.now(UTC) - datetime.fromisoformat(str(stored))).total_seconds()
        except ValueError:
            return False
        return age > self.settings.answer_cache_fresh_s

    def revalidate(self, state: QueryState, key: str) -> None:
        """Refresh a stale cached answer in the background (batch priority, once per key)."""
        self.counters["swr_stale_served"] += 1
        flight = f"reval:{key}"
        if self.draining or self.sre.state.state is not BreakerState.NORMAL or not self.flights.lead(flight):
            return
        hp = state["hyperparameters"]
        request = QueryRequest(
            query=state["standalone_query"],
            retrieval_mode=state["retrieval_mode"],
            as_of=state.get("as_of"),
            overrides={
                "max_hops": int(hp["max_hops"]),
                "prune_top_k_edges": int(hp["prune_top_k_edges"]),
                "rrf_k": int(hp["rrf_k"]),
            },
        )
        # Recomputed from the graph the cached answer came from: an admin's answer from every hospital's.
        principal = Principal(
            key_id="system:revalidate",
            hospital_tenant_id=state["hospital_tenant_id"],
            role=Role.ADMIN if state.get("graph_scope") == ALL_HOSPITALS else Role.VIEWER,
        )

        async def refresh() -> None:
            try:
                await self.answer(principal, request, priority=Priority.BATCH, internal="revalidate")
                self.counters["swr_revalidations"] += 1
            except ShedError:
                pass
            except Exception as exc:
                log(logger, logging.WARNING, "revalidation failed", error=type(exc).__name__)
            finally:
                self.flights.finish(flight)

        self.spawn(refresh())

    def cacheable(self, state: QueryState) -> bool:
        return (
            state.get("answer_mode") in CACHEABLE_MODES
            and state.get("claims", 0) >= 1
            and state.get("faithfulness", 0.0) >= self.settings.faithfulness_target
            and not state.get("degraded", False)
            and bool(state.get("answer"))
            and not any(e.startswith("output:") for e in state.get("errors", []))
        )

    @staticmethod
    def _edge_brief(edge: dict[str, Any]) -> dict[str, Any]:
        keys = (
            "edge_id",
            "head_id",
            "head_name",
            "relation",
            "tail_id",
            "tail_name",
            "doc_id",
            "on_path",
            "score",
        )
        return {k: edge.get(k) for k in keys}

    def cache_entry(self, state: QueryState) -> dict[str, Any]:
        cited = {c.ref_id for c in state.get("citations", [])}
        edges = [
            self._edge_brief(e) for e in state.get("edges", []) if e["edge_id"] in cited or e.get("on_path")
        ]
        return {
            "answer": state["answer"],
            "citations": [c.model_dump(mode="json") for c in state.get("citations", [])],
            "faithfulness": state.get("faithfulness"),
            "citation_coverage": state.get("citation_coverage"),
            "claims": state.get("claims", 0),
            "baseline_context_tokens": state.get("baseline_context_tokens", 0),
            "edges": edges,
            "model": state.get("model_id", ""),
            "origin_trace_id": state["trace_id"],
            "origin_mode": state["answer_mode"].value,
            "stored_at": datetime.now(UTC).isoformat(),
        }

    @staticmethod
    def cached_fields(entry: dict[str, Any], mode: AnswerMode, similarity: float) -> dict[str, Any]:
        return {
            "answer": entry["answer"],
            "answer_mode": mode,
            "citations": [Citation.model_validate(c) for c in entry.get("citations", [])],
            "faithfulness": entry.get("faithfulness"),
            "citation_coverage": entry.get("citation_coverage"),
            "claims": entry.get("claims", 0),
            "baseline_context_tokens": int(entry.get("baseline_context_tokens", 0)),
            "sent_context_tokens": 0,
            "edges": entry.get("edges", []),
            "model_id": entry.get("model", ""),
            "cache_similarity": similarity,
            "cache_hits": {
                "exact": mode is AnswerMode.CACHE_EXACT,
                "semantic": mode is AnswerMode.CACHE_SEMANTIC,
            },
        }

    # --- threads ---------------------------------------------------------------------------

    def thread_memory(self, thread_id: str | None) -> dict[str, Any] | None:
        if not thread_id:
            return None
        return self.threads.get(thread_id)

    def _remember(self, state: QueryState) -> None:
        thread_id = state.get("thread_id")
        if not thread_id or not state.get("entity_ids"):
            return
        names = [self.gazetteer.name_of(e) for e in state["entity_ids"]]
        self.threads[thread_id] = {"entity_ids": state["entity_ids"], "names": names, "at": time.time()}
        self.threads.move_to_end(thread_id)
        while len(self.threads) > 5000:
            self.threads.popitem(last=False)

    # --- events --------------------------------------------------------------------------

    def add_event(self, kind: str, detail: str) -> None:
        self.events.append(
            {
                "at": datetime.now(UTC).isoformat(timespec="seconds"),
                "ts": time.time(),
                "kind": kind,
                "detail": detail,
            }
        )

    def recent_events(self, seconds: float) -> list[dict[str, Any]]:
        cutoff = time.time() - seconds
        return [{k: v for k, v in e.items() if k != "ts"} for e in self.events if e["ts"] >= cutoff]

    # --- LLM side paths ---------------------------------------------------------------------

    async def classify_grey(self, text: str) -> tuple[Category, float] | None:
        """Second-opinion guard classifier for the uncertain middle (live mode only)."""
        if self.router.mock:
            return None
        model_id = self.router.model_id("guard")
        guard_prompt = load_prompt("guard", prompts_dir=self.settings.prompts_dir)
        key = hashlib.sha256(f"{model_id}\n{guard_prompt.identity}\n{text[:2000]}".encode()).hexdigest()
        if (known := self.guard_verdicts.get(key)) is not None:
            self.guard_verdicts.move_to_end(key)
            return known
        if not self.router.admit(model_id, 800, 80).admitted:
            return None
        prompt = guard_prompt.text.replace("{request}", text[:2000])
        try:
            model = self.router.chat(model_id, max_tokens=300, timeout_s=8.0)
            runnable = model.with_structured_output(
                GuardClassification, method="json_schema", include_raw=True
            )
            out = await runnable.ainvoke([HumanMessage(content=prompt)])
        except Exception as exc:
            log(logger, logging.WARNING, "guard classifier failed", error=type(exc).__name__)
            return None
        raw = out.get("raw") if isinstance(out, dict) else None
        if isinstance(raw, AIMessage):
            usage = usage_of(raw)
            self.router.record_spend(
                model_id,
                estimate_cost_usd(model_id, input_tokens=usage["input"], output_tokens=usage["output"]),
                "guard",
            )
        parsed = out.get("parsed") if isinstance(out, dict) else None
        if not isinstance(parsed, GuardClassification):
            return None
        try:
            category = Category(parsed.category)
        except ValueError:
            return None
        verdict = (category, float(parsed.confidence))
        self.guard_verdicts[key] = verdict
        while len(self.guard_verdicts) > GUARD_VERDICTS_KEPT:
            self.guard_verdicts.popitem(last=False)
        return verdict

    def scrub_output(self, answer: str, *, cached: bool) -> tuple[str, list[str]]:
        """The output PHI and canary check; a cached answer's result is kept by a hash of its text."""
        if not cached:
            return scrub_answer(answer, self.not_a_name, self.canaries)
        key = hashlib.sha256(answer.encode()).hexdigest()
        if (known := self.scrubbed_answers.get(key)) is not None:
            self.scrubbed_answers.move_to_end(key)
            return known[0], list(known[1])
        text, found = scrub_answer(answer, self.not_a_name, self.canaries)
        self.scrubbed_answers[key] = (text, tuple(found))
        while len(self.scrubbed_answers) > SCRUBBED_ANSWERS_KEPT:
            self.scrubbed_answers.popitem(last=False)
        return text, found

    def finish_late(
        self, task: asyncio.Future[Any], state: QueryState, model_id: str, mode: AnswerMode
    ) -> None:
        """A live answer that missed the elevated deadline fills the cache once it arrives and verifies."""
        snapshot: dict[str, Any] = {
            k: state.get(k)
            for k in (
                "citable",
                "evidence",
                "answer_cache_key",
                "semantic_filters",
                "query_vector",
                "baseline_context_tokens",
                "edges",
                "trace_id",
            )
        }

        async def complete() -> None:
            try:
                ai = await task
            except Exception:
                return
            if not isinstance(ai, AIMessage) or ai.tool_calls:
                return
            usage = usage_of(ai)
            self._record_spend(model_id, usage, "synthesis-late")
            verification = verify_answer(
                message_text(ai), snapshot["citable"] or {}, snapshot["evidence"] or {}, self.gazetteer
            )
            if verification.claim_count < 1 or verification.faithfulness < self.settings.faithfulness_target:
                return
            answer, found = scrub_answer(verification.cleaned_answer, self.not_a_name, self.canaries)
            if found or not snapshot["answer_cache_key"]:
                return
            cited = {c.ref_id for c in verification.citations}
            entry = {
                "answer": answer,
                "citations": [c.model_dump(mode="json") for c in verification.citations],
                "faithfulness": verification.faithfulness,
                "citation_coverage": verification.citation_coverage,
                "claims": verification.claim_count,
                "baseline_context_tokens": snapshot["baseline_context_tokens"] or 0,
                "edges": [self._edge_brief(e) for e in snapshot["edges"] or [] if e["edge_id"] in cited],
                "model": model_id,
                "origin_trace_id": snapshot["trace_id"],
                "origin_mode": mode.value,
                "stored_at": datetime.now(UTC).isoformat(),
            }
            await self.caches.put_answer_exact(str(snapshot["answer_cache_key"]), entry)
            if snapshot["semantic_filters"] and snapshot["query_vector"] is not None:
                await self.caches.put_answer_semantic(
                    snapshot["semantic_filters"], snapshot["query_vector"], str(snapshot["answer_cache_key"])
                )

        background = asyncio.create_task(complete())
        self.background.add(background)
        background.add_done_callback(self.background.discard)

    def _record_spend(self, model_id: str, usage: dict[str, int], purpose: str) -> float:
        if model_id == MOCK_MODEL_ID or not usage:
            return 0.0
        try:
            usd = estimate_cost_usd(
                model_id,
                input_tokens=usage.get("input", 0),
                output_tokens=usage.get("output", 0),
                cache_read_tokens=usage.get("cache_read", 0),
                cache_write_tokens=usage.get("cache_write", 0),
            )
        except KeyError:
            return 0.0
        self.router.record_spend(model_id, usd, purpose)
        return usd

    async def rca_report_llm(self, incident: Incident, findings: list[str]) -> str | None:
        """The RCA report written by the model with the telemetry tools; ``None`` means use the template."""
        if self.router.mock or time.monotonic() < self.template_rca_until:
            return None
        model_id = self.router.model_id("primary")
        if not self.router.admit(model_id, 9000, 1500).admitted:
            return None
        prompt = load_prompt("rca", prompts_dir=self.settings.prompts_dir).text
        prompt = prompt.replace("{incident}", rca.incident_brief(incident)).replace(
            "{correlations}", "\n".join(f"- {f}" for f in findings)
        )
        tools = self.hub.model_tools(
            {TELEMETRY: ("query_metrics", "get_traces", "list_incidents", "get_incident")}
        )
        by_name = {t.name: t for t in tools}
        model = self.router.chat(model_id, max_tokens=2500, timeout_s=90.0).bind_tools(tools)
        messages: list[Any] = [
            SystemMessage(content=prompt),
            HumanMessage(content="Investigate and write the report."),
        ]
        usage: dict[str, int] = {}
        from langchain_core.messages import ToolMessage

        from hcgraph.mcp_servers.telemetry_store import SYSTEM_TENANT

        try:
            with tenant_scope(SYSTEM_TENANT):
                for _ in range(4):
                    ai = await model.ainvoke(messages)
                    assert isinstance(ai, AIMessage)
                    usage = add_usage(usage, usage_of(ai))
                    messages.append(ai)
                    if not ai.tool_calls:
                        break
                    for call in ai.tool_calls:
                        tool = by_name.get(call["name"])
                        output = await tool.ainvoke(call["args"]) if tool else {"error": "unknown tool"}
                        messages.append(
                            ToolMessage(
                                content=json.dumps(output, default=str)[:8000],
                                tool_call_id=call["id"] or call["name"],
                                name=call["name"],
                            )
                        )
        except Exception as exc:
            log(logger, logging.WARNING, "rca model call failed", error=type(exc).__name__)
            return None
        finally:
            self._record_spend(model_id, usage, "rca")
        text = message_text(messages[-1]) if isinstance(messages[-1], AIMessage) else ""
        if not rca.has_report_sections(text):
            return None
        footer = f"_Report written by the RCA agent ({model_id}) from telemetry tool calls._"
        return f"# RCA {incident.incident_id}: {incident.alert.type.value}\n\n{text.strip()}\n\n{footer}"

    # --- answering ---------------------------------------------------------------------------

    def initial_state(
        self,
        principal: Principal,
        request: QueryRequest,
        *,
        priority: Priority = Priority.INTERACTIVE,
        internal: str | None = None,
    ) -> QueryState:
        hp = self.hyperparameters.with_overrides(**request.overrides.model_dump(exclude={"schema_version"}))
        return {
            "priority": priority.value,
            "internal": internal,
            "trace_id": f"tr-{uuid.uuid4().hex[:20]}",
            "hospital_tenant_id": principal.hospital_tenant_id,
            "graph_scope": principal.graph_scope,
            "api_key_id": principal.key_id,
            "role": principal.role.value,
            "thread_id": request.thread_id,
            "golden_id": request.golden_id,
            "query_raw": request.query,
            "retrieval_mode": request.retrieval_mode.value,
            "as_of": request.as_of.isoformat() if request.as_of else None,
            "hyperparameters": hp.model_dump(),
            "started_at": time.perf_counter(),
            "trace": [],
            "mcp_calls": [],
            "errors": [],
            "stage_ms": {},
            "hop_expansions": 0,
            "tool_rounds": 0,
            "verify_retries": 0,
            "usage": {},
        }

    @contextlib.contextmanager
    def _admission(self, priority: Priority, internal: str | None) -> Iterator[None]:
        """Priority load shedding: a refused request costs an availability event and nothing else."""
        ticket = self.shedder.admit(priority, self.sre.state.state.value)
        try:
            ticket.__enter__()
        except ShedError:
            self.counters["shed"] += 1
            if internal is None:
                self.slo.record("availability", False)
            raise
        try:
            yield
        finally:
            ticket.__exit__(None, None, None)

    def _query_span_attributes(self, state: QueryState) -> dict[str, Any]:
        return {
            "hcgraph.trace_id": state["trace_id"],
            "hcgraph.tenant": state["hospital_tenant_id"],
            "hcgraph.priority": state.get("priority"),
            "hcgraph.internal": state.get("internal"),
        }

    async def answer(
        self,
        principal: Principal,
        request: QueryRequest,
        *,
        priority: Priority = Priority.INTERACTIVE,
        internal: str | None = None,
    ) -> QueryResponse:
        """Answer one question. Raises ``ShedError`` when load shedding refuses it; a cancelled
        call (the client went away) cancels the graph, and with it the in-flight model call."""
        with self._admission(priority, internal):
            state = self.initial_state(principal, request, priority=priority, internal=internal)
            self.observability.in_flight += 1
            try:
                with (
                    tracing.span("hcgraph.query", self._query_span_attributes(state)) as span,
                    tenant_scope(principal.graph_scope),
                    as_of_scope(request.as_of),
                ):
                    edge = await self.edge_path(state) if self.settings.edge_cache else None
                    if edge is not None:
                        self.counters["edge_hits"] += 1
                        response: QueryResponse = edge
                    else:
                        final = await self.query_graph.ainvoke(state, {"recursion_limit": RECURSION_LIMIT})
                        response = final["response"]
                    if span.is_recording():
                        span.set_attribute("hcgraph.answer_mode", response.answer_mode.value)
                return response
            except asyncio.CancelledError:
                self.counters["cancelled"] += 1
                log(logger, logging.INFO, "query cancelled: the client went away", trace_id=state["trace_id"])
                raise
            except Exception as exc:
                log(
                    logger,
                    logging.ERROR,
                    "query failed",
                    trace_id=state["trace_id"],
                    error=type(exc).__name__,
                )
                return self.record_failure(state, exc)
            finally:
                self.observability.in_flight -= 1
                self.finish_flight(state["trace_id"])

    async def stream(
        self,
        principal: Principal,
        request: QueryRequest,
        *,
        priority: Priority = Priority.INTERACTIVE,
        tokens: bool = True,
    ) -> AsyncIterator[dict[str, Any]]:
        """Node-by-node progress (one event per finished node), then the response.

        With ``tokens``, the answer is also streamed while the model writes it: ``draft`` events
        carry the PHI-scrubbed text so far (see :mod:`hcgraph.graph.drafts`). The verified answer
        in the ``response`` event replaces the draft.
        """
        with self._admission(priority, None):
            state = self.initial_state(principal, request, priority=priority)
            self.observability.in_flight += 1
            response: QueryResponse | None = None
            draft = AnswerDraft(lambda text: self.scrub_output(text, cached=False)[0])
            modes: list[StreamMode] = ["updates", "messages"] if tokens else ["updates"]
            trace_id = state["trace_id"]
            try:
                with (
                    tracing.span("hcgraph.query", self._query_span_attributes(state)),
                    tenant_scope(principal.graph_scope),
                    as_of_scope(request.as_of),
                ):
                    async for part in self.query_graph.astream(
                        state, {"recursion_limit": RECURSION_LIMIT}, stream_mode=modes
                    ):
                        mode, payload = cast("tuple[str, Any]", part)
                        if mode == "messages":
                            chunk, meta = payload
                            reasoning = meta.get("langgraph_node") == "reason"
                            if (
                                reasoning
                                and isinstance(chunk, AIMessageChunk)
                                and (event := draft.feed(chunk)) is not None
                            ):
                                yield {**event, "trace_id": trace_id}
                            continue
                        for node, values in payload.items():
                            if node == "reason" and (event := draft.flush()) is not None:
                                yield {**event, "trace_id": trace_id}
                            events = (values or {}).get("trace") or []
                            for event in events:
                                yield {
                                    "type": "node",
                                    "trace_id": trace_id,
                                    **event.model_dump(mode="json"),
                                }
                            if node == "observability":
                                response = values["response"]
            except (asyncio.CancelledError, GeneratorExit):
                self.counters["cancelled"] += 1
                raise
            except Exception as exc:
                response = self.record_failure(state, exc)
            finally:
                self.observability.in_flight -= 1
                self.finish_flight(state["trace_id"])
            if response is not None:
                yield {"type": "response", "response": response.model_dump(mode="json")}

    def record_failure(self, state: QueryState, exc: BaseException) -> QueryResponse:
        failed: QueryState = {
            **state,
            "answer_mode": AnswerMode.ABSTAINED,
            "query_raw": "",
            "answer": "The request could not be completed. It was logged for the operators.",
            "errors": [*state.get("errors", []), f"internal: {type(exc).__name__}"],
        }
        failed.setdefault("query_scrubbed", "")
        return self.record(failed)

    # --- the response and the trace ------------------------------------------------------------

    def record(self, state: QueryState) -> QueryResponse:
        mode: AnswerMode = state.get("answer_mode") or AnswerMode.ABSTAINED
        total_ms = (time.perf_counter() - state["started_at"]) * 1000
        llm_mode = mode in {AnswerMode.LLM_PRIMARY, AnswerMode.LLM_FALLBACK}
        model_used = (
            state.get("model_id", "")
            if llm_mode or mode in {AnswerMode.CACHE_EXACT, AnswerMode.CACHE_SEMANTIC}
            else ""
        )
        graph_version = state.get("graph_version", "")
        versions = self.versions(model_used or "none", graph_version)
        citations: list[Citation] = list(state.get("citations", []))
        answer = state.get("answer", "")
        faithfulness = (
            state.get("faithfulness") if mode not in {AnswerMode.REFUSED, AnswerMode.CLARIFICATION} else None
        )
        coverage = state.get("citation_coverage") if faithfulness is not None else None
        if mode is AnswerMode.ABSTAINED:
            faithfulness = coverage = None

        # Tokens: nothing is sent on a cache hit; the baseline is the unpruned traversal's cost.
        baseline = int(state.get("baseline_context_tokens", 0) or 0)
        sent = (
            0
            if mode in {AnswerMode.CACHE_EXACT, AnswerMode.CACHE_SEMANTIC}
            else int(state.get("sent_context_tokens", 0) or 0)
        )
        reduction = round(100.0 * (1 - sent / baseline), 2) if baseline else 0.0
        usage = state.get("usage", {}) or {}
        cost = 0.0
        if usage and model_used and model_used != MOCK_MODEL_ID:
            cost = self._record_spend(model_used, usage, "synthesis")

        # Structured answer, derived from the verified text and the evidence actually cited.
        edges_by_id = {e["edge_id"]: e for e in state.get("edges", [])}
        hops: list[EvidenceHop] = []
        for citation in citations:
            edge = edges_by_id.get(citation.ref_id)
            if edge is not None and all(h.edge_id != edge["edge_id"] for h in hops):
                hops.append(
                    EvidenceHop(
                        head_id=edge["head_id"],
                        head_name=edge["head_name"],
                        relation=edge["relation"],
                        tail_id=edge["tail_id"],
                        tail_name=edge["tail_name"],
                        edge_id=edge["edge_id"],
                        doc_id=citation.doc_id,
                    )
                )
        structured = None
        if answer and mode not in {AnswerMode.REFUSED, AnswerMode.CLARIFICATION}:
            body = [ln.strip() for ln in answer.splitlines() if ln.strip()]
            paragraphs = [ln for ln in body if not ln.startswith(("-", "*")) and not ln.endswith(":")]
            bullets = [ln.lstrip("-* ").strip() for ln in body if ln.startswith(("-", "*"))]
            lowered = answer.casefold()
            risks = list(dict.fromkeys(label for needle, label in _RISK_WORDS if needle in lowered))
            caveats = [ln for ln in body if ln.casefold().startswith(("caveat", "note:", "limitation"))]
            if state.get("degraded"):
                caveats.append(
                    "Served in degraded mode: the answer lists the cited graph facts without model synthesis."
                )
            confidence = 0.0
            if faithfulness is not None and coverage is not None:
                confidence = faithfulness * coverage * float(state.get("cache_similarity", 1.0) or 1.0)
                if mode is AnswerMode.EXTRACTIVE:
                    confidence *= 0.9
            structured = StructuredAnswer(
                summary=(paragraphs[0] if paragraphs else (body[0] if body else ""))[:600],
                key_findings=(bullets or [s for p in paragraphs[1:] for s in _SENTENCE_END.split(p)])[:8],
                evidence_path=hops[:8],
                risk_flags=risks[:6],
                caveats=caveats[:4],
                confidence=round(min(1.0, max(0.0, confidence)), 4),
            )

        followups = self._followups(state)
        recall, recall_proxy = self._recall(state)
        stage = state.get("stage_ms", {}) or {}
        latency = StageLatency(
            **{k: round(float(v), 3) for k, v in stage.items() if k in StageLatency.model_fields},
            total=round(total_ms, 3),
        )
        mcp_calls = list(state.get("mcp_calls", []))
        sre = state.get("sre") or self.sre.state
        cache_hits = state.get("cache_hits", {}) or {}
        hp = state.get("hyperparameters", {})
        requested_temperature = float(hp.get("synthesis_temperature", 0.0)) if llm_mode else None
        applied = None
        if llm_mode and model_used and model_used != MOCK_MODEL_ID:
            with contextlib.suppress(KeyError):
                applied = applied_temperature(model_used, requested_temperature)
        rolling = self.telemetry.rollups.light(300)  # per request: counts and means, no percentiles
        trace = QueryTrace(
            trace_id=state["trace_id"],
            hospital_tenant_id=state["hospital_tenant_id"],
            api_key_id=state.get("api_key_id", ""),
            thread_id=state.get("thread_id"),
            golden_id=state.get("golden_id"),
            query_scrubbed=state.get("query_scrubbed", ""),
            query_hash=state.get("query_hash", ""),
            hyperparameters=hp,
            requested_temperature=requested_temperature,
            applied_temperature=applied,
            versions=versions,
            answer_mode=mode,
            guard_verdict=state.get("guard_verdict", "allow"),
            guard_layer=state.get("guard_layer", ""),
            latency_ms=latency,
            mcp_calls=mcp_calls,
            tokens=TokenAccounting(
                baseline_context=baseline,
                sent_context=sent,
                provider_input=usage.get("input", 0),
                provider_output=usage.get("output", 0),
                provider_cache_read=usage.get("cache_read", 0),
                provider_cache_write=usage.get("cache_write", 0),
                reduction_pct=reduction,
                estimated_cost_usd=round(cost, 6),
            ),
            cache=CacheStats(
                embedding_hit=bool(state.get("embedding_hit")),
                subgraph_hit=any(
                    e.node == "hybrid_retrieve" and e.detail.get("subgraph_cache")
                    for e in state.get("trace", [])
                ),
                answer_exact_hit=bool(cache_hits.get("exact")),
                answer_semantic_hit=bool(cache_hits.get("semantic")),
                rolling_hit_ratio=min(1.0, max(0.0, float(rolling.get("cache_hit_ratio", 0.0)))),
            ),
            quality=QualityScores(
                # The model's quality, not only what was delivered: a draft the verifier rejected
                # is recorded with its own score, so the SRE agent sees the model degrading.
                faithfulness=(
                    state.get("draft_faithfulness", faithfulness) if faithfulness is not None else None
                ),
                citation_coverage=coverage,
                context_recall=recall,
                recall_is_proxy=recall_proxy,
                rolling_faithfulness=rolling.get("faithfulness"),
                rolling_recall=rolling.get("context_recall"),
            ),
            sre=SreSnapshot(
                breaker_state=sre.state.value,
                effective_max_hops=int(state.get("effective_max_hops", sre.effective_max_hops)),
                model_used=model_used,
                llm_429s=int(state.get("llm_429s", 0) or 0),
                cosmos_throttles=sum(1 for c in mcp_calls if c.status == "throttled"),
            ),
            plan=GraphQueryPlan(
                seed_entity_ids=list(state.get("seed_entity_ids", []))[:20],
                hop_radius=int(state.get("hop_radius", 0) or 0),
                edges_expanded=int(state.get("edges_expanded", 0) or 0),
                edges_kept=len(state.get("edges", [])),
                chunks_injected=len(state.get("chunk_ids", [])),
                retrieval_mode=str(state.get("retrieval_mode", "auto")),
            ),
            loops=LoopCounts(
                hop_expansions=int(state.get("hop_expansions", 0) or 0),
                tool_rounds=int(state.get("tool_rounds", 0) or 0),
                verify_retries=int(state.get("verify_retries", 0) or 0),
            ),
            errors=list(state.get("errors", [])),
            fingerprint=self.fingerprint(state),
        )
        trace_events: list[TraceEvent] = list(state.get("trace", []))
        response = QueryResponse(
            trace_id=state["trace_id"],
            answer=answer,
            answer_mode=mode,
            structured=structured,
            citations=citations,
            trace=trace_events,
            degraded=bool(state.get("degraded", False))
            or (sre.state.value != "normal" and mode is AnswerMode.EXTRACTIVE),
            clarification_options=list(state.get("clarification_options", [])),
            followups=followups,
            metrics=ResponseMetrics(
                latency_ms=round(total_ms, 3),
                baseline_context_tokens=baseline,
                sent_context_tokens=sent,
                token_reduction_pct=reduction,
                faithfulness=faithfulness,
                citation_coverage=coverage,
            ),
            provenance=provenance(state["trace_id"], versions),
        )
        if state.get("internal") == "warmup":
            return response  # warm-up is not traffic: no trace, no metering, no SLO event
        self.observability.record(
            trace,
            response,
            {
                "edges": [self._edge_brief(e) for e in state.get("edges", [])][:60],
                "seed_entity_ids": list(state.get("seed_entity_ids", []))[:20],
                "entity_ids": list(state.get("entity_ids", []))[:20],
                "paths": list(state.get("paths", []))[:6],
                "context_text": (state.get("context_text", "") + state.get("tool_context", ""))[:12000],
                "fingerprint": trace.fingerprint.model_dump(mode="json") if trace.fingerprint else None,
            },
        )
        self._remember(state)
        self._account(state, trace, cost=cost, total_ms=total_ms, llm_mode=llm_mode)
        return response

    def fingerprint(self, state: QueryState) -> TraceFingerprint:
        """What a replay must rebuild identically: the context and the first prompt built from it.

        Hashes and prompt arguments only (no query text). The prompt is the one the first
        model call of the request saw: the verifier's feedback and later tool facts are not in it.
        """
        context = state.get("context_text", "") or ""
        args = dict(state.get("llm_prompt_args") or {})
        kept = {k: v for k, v in args.items() if k not in {"evidence", "verifier_feedback"}}
        as_of = state.get("as_of")
        return TraceFingerprint(
            as_of=date.fromisoformat(as_of) if as_of else None,
            graph_version=state.get("graph_version", ""),
            costar=self.costar.identity,
            context_sha256=hashlib.sha256(context.encode()).hexdigest() if context else None,
            prompt_sha256=(
                prompt_sha256(self.costar, **kept, evidence=context, verifier_feedback="")
                if kept and context
                else None
            ),
            prompt_args=kept,
        )

    def _account(
        self, state: QueryState, trace: QueryTrace, *, cost: float, total_ms: float, llm_mode: bool
    ) -> None:
        """Per-tenant metering, and the SLO events of user traffic."""
        self.meter.record(
            trace.hospital_tenant_id,
            usd=cost,
            input_tokens=trace.tokens.provider_input,
            output_tokens=trace.tokens.provider_output,
            llm_call=llm_mode and trace.tokens.provider_input > 0,
        )
        if state.get("internal"):
            return
        if state.get("guard_verdict") == "block":
            self._blocked(trace.api_key_id, trace.hospital_tenant_id, str(state.get("guard_category", "")))
        mode = trace.answer_mode
        self.slo.record("availability", not request_failed(trace.errors))
        if mode not in {AnswerMode.REFUSED, AnswerMode.CLARIFICATION}:
            self.slo.record("latency", total_ms <= self.settings.p95_target_ms)
        faithfulness = trace.quality.faithfulness
        if faithfulness is not None and (llm_mode or "draft_faithfulness" in state):
            self.slo.record("faithfulness", faithfulness >= self.settings.faithfulness_target)

    def _blocked(self, key_id: str, tenant: str, category: str) -> None:
        """A request the guard blocked. Repeated blocks flag the key and throttle it."""
        if not key_id or self.limits.attacks.record_block(key_id, category) is False:
            return
        self.add_event("security", f"key {key_id} flagged for repeated blocked requests ({category})")
        if self.audit is not None:
            self.audit.append(
                actor="guard",
                role="system",
                hospital_tenant_id=tenant,
                action="key.flagged",
                target=key_id,
                outcome="flagged",
                detail={
                    "category": category,
                    "throttle_per_minute": self.settings.attack_throttle_per_minute,
                },
            )
        self.notify("key.flagged", {"key_id": key_id, "tenant": tenant, "category": category})

    def _followups(self, state: QueryState) -> list[str]:
        if state.get("answer_mode") in {AnswerMode.REFUSED, AnswerMode.CLARIFICATION}:
            return []
        out: list[str] = []
        for entity_id in state.get("entity_ids", [])[:3]:
            concept = self.gazetteer.get(entity_id)
            if concept is None:
                continue
            kind = concept.type.value
            if kind == "Drug":
                out += [
                    f"Which prior authorization rules apply to {concept.name}?",
                    f"Which drugs interact with {concept.name}?",
                ]
            elif kind == "Condition":
                out.append(f"Which dose adjustments apply in {concept.name}?")
            elif kind in {"BillingCode", "Procedure"}:
                out.append(f"What documentation is required to bill {concept.name}?")
        question = state.get("query_scrubbed", "").casefold()
        return [q for q in dict.fromkeys(out) if q.casefold() != question][:3]

    def _recall(self, state: QueryState) -> tuple[float | None, bool]:
        """Recall against gold labels for a golden-set request; otherwise an entity-coverage proxy.

        A gold fact is in the context when its edge is, or when a passage it was extracted from
        is. The second rule lets flat passage retrieval be scored on the same facts.
        """
        edges = state.get("edges", [])
        kept_edges = {e["edge_id"] for e in edges}
        kept_chunks = set(state.get("chunk_ids", []))
        kept_entities = {e["head_id"] for e in edges} | {e["tail_id"] for e in edges}
        gold = self.gold.get(state.get("golden_id") or "")
        if gold:
            wanted_edges = set(gold.get("edge_ids", []))
            wanted_entities = set(gold.get("entity_ids", []))
            edge_chunks: dict[str, list[str]] = gold.get("edge_chunks", {})
            if wanted_edges:
                found = sum(
                    1
                    for edge in wanted_edges
                    if edge in kept_edges or kept_chunks.intersection(edge_chunks.get(edge, ()))
                )
                return round(found / len(wanted_edges), 4), False
            if wanted_entities:
                return round(len(wanted_entities & kept_entities) / len(wanted_entities), 4), False
        resolved = state.get("entity_ids", [])
        if not resolved or not edges:
            return None, True
        return round(sum(1 for e in resolved if e in kept_entities) / len(resolved), 4), True

    # --- configuration -------------------------------------------------------------------------

    def update_hyperparameters(self, hyperparameters: Hyperparameters) -> None:
        self.hyperparameters = hyperparameters
        self.sre.update_hyperparameters(hyperparameters)
        self.add_event("config_change", f"hyperparameters -> {hyperparameters.snapshot_id()}")

    def update_flags(self, flags: FeatureFlags) -> None:
        self.flags = flags
        self.add_event("config_change", "feature flags changed")

    def describe(self) -> dict[str, Any]:
        return {
            "graph": {
                t: {
                    "graph_version": s.graph_version,
                    "entities": len(s.entities),
                    "edges": len(s.edges),
                    "chunks": len(s.chunks),
                    "documents": len(s.documents),
                    "source": self.partition_sources.get(t, "?"),
                }
                for t, s in self.snapshots.loaded().items()
            },
            "embedding_model": self.embedding_model,
            "embedding_mismatch": self.embedding_mismatch,
            "mcp": {
                "tools": self.hub.tool_names(),
                **self.hub.describe(),
            },
            "caches": self.caches.counters.to_dict(),
            "observability": self.observability.stats(),
            "sre": self.sre.describe(),
            "faults": [
                {
                    "kind": f.kind.value,
                    "rate": f.rate,
                    "remaining_s": round(f.remaining_s, 1),
                    "latency_ms": f.latency_ms,
                    "synthetic_only": f.synthetic_only,
                }
                for f in self.faults.active()
            ],
            "spend": {
                "last_hour_usd": round(self.ledger.last_hour_usd(), 4),
                "cap_usd_per_hour": self.ledger.cap_usd_per_hour,
                "admission_rejected": self.router.bucket.rejected,
            },
            "mock_llm": self.router.mock,
            "operations": {
                "readiness": self.readiness(),
                "warmup": self.warmup_state,
                "shedder": self.shedder.describe(),
                "singleflight": self.flights.stats(),
                "counters": dict(self.counters),
                "cache_epochs": dict(self.cache_epochs),
                "webhook": self.notifier.describe(),
                "tenants_over_budget_today": self.budgets_exhausted_today(),
            },
        }
