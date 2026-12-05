"""The query engine: everything the query and ops graphs need, built once per process.

``QueryEngine`` owns the settings, the hyperparameters and flags in force, the
gazetteer, the embedding model, the per-tenant graph snapshots, the caches, the
three MCP servers, the guard, the chat router with its admission bucket and
spend ledger, the fault injector, the SRE controller, the Observability agent
and the RCA path. The API holds one engine; tests build their own.
"""

from __future__ import annotations

import asyncio
import contextlib
import hashlib
import json
import logging
import re
import time
import uuid
from collections import OrderedDict, deque
from collections.abc import AsyncIterator, Callable
from datetime import UTC, date, datetime
from typing import Any

import yaml
from langchain_core.messages import AIMessage, HumanMessage, SystemMessage
from langchain_core.tools import BaseTool
from pydantic import BaseModel, Field

from hcgraph import __version__
from hcgraph.agents import rca
from hcgraph.agents.guard import Category, Guard, SemanticLayer
from hcgraph.agents.memory import IncidentMemory
from hcgraph.agents.observability import ObservabilityAgent
from hcgraph.agents.sre import SreController
from hcgraph.cache.backend import build_cache_backend
from hcgraph.cache.layers import QueryCaches
from hcgraph.config import REPO_ROOT, FeatureFlags, Hyperparameters, Settings
from hcgraph.graph.costar import costar_prompt, prompt_sha256
from hcgraph.graph.ops_graph import build_ops_graph
from hcgraph.graph.query_graph import add_usage, build_query_graph, message_text, scrub_answer, usage_of
from hcgraph.graph.state import QueryState
from hcgraph.llm.capabilities import applied_temperature, estimate_cost_usd
from hcgraph.llm.embeddings import build_embeddings, embedding_model_id
from hcgraph.llm.mock import MOCK_MODEL_ID
from hcgraph.llm.router import ChatRouter
from hcgraph.llm.spend import SpendLedger
from hcgraph.logsetup import log
from hcgraph.mcp_servers.azure_cosmos_graph import GraphService
from hcgraph.mcp_servers.context import as_of_scope, tenant_scope
from hcgraph.mcp_servers.hub import TELEMETRY, McpHub
from hcgraph.prompts import load_prompt, prompt_identities
from hcgraph.retrieval.retriever import Retriever
from hcgraph.schemas import (
    CACHEABLE_MODES,
    SHARED_TENANT,
    AnswerMode,
    CacheStats,
    Citation,
    EvidenceHop,
    GraphQueryPlan,
    Incident,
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
from hcgraph.security import Principal
from hcgraph.storage.factory import build_blob_store, build_graph_store
from hcgraph.storage.faults import FaultInjector
from hcgraph.storage.lifecycle import GraphLifecycle
from hcgraph.storage.overrides import OverrideStore, apply_overrides, served_version
from hcgraph.storage.registry import SnapshotRegistry
from hcgraph.storage.snapshot import GraphSnapshot, PartitionRecords, load_partition
from hcgraph.storage.telemetry import LocalTelemetryStore
from hcgraph.terminology.gazetteer import load_gazetteer
from hcgraph.tools.citation_verifier import verify_answer
from hcgraph.tools.typed_tools import build_typed_tools, clinical_term_check
from hcgraph.versioning import GUARD_RULES_VERSION, cache_namespace, git_sha, provenance
from hcgraph.versioning.lifecycle import VersionRegistry

logger = logging.getLogger(__name__)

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
        self._embed_slots = asyncio.Semaphore(max(1, min(4, settings.embedding_threads)))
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
        self.caches = QueryCaches(build_cache_backend(settings), answer_ttl_s=settings.answer_cache_ttl_s)
        self.faults = FaultInjector()
        self.telemetry = LocalTelemetryStore(settings.var_dir / "telemetry")
        self.graph_service = GraphService(
            self.snapshots,
            store=self.store if settings.graph_backend == "store" else None,
            backend=settings.graph_backend,
            faults=self.faults,
        )
        self.hub = McpHub(
            gazetteer=self.gazetteer,
            graph=self.graph_service,
            telemetry=self.telemetry,
            faults=self.faults,
            timeout_ms=settings.mcp_timeout_ms,
        )
        self.tenant_names = _tenant_names(settings)
        self.guard = Guard(self.tenant_names)
        self.ledger = SpendLedger(settings.var_dir / "spend_ledger.jsonl", settings.llm_budget_usd_per_hour)
        self.router = ChatRouter(settings, self.ledger)
        self.sre = SreController(settings, hyperparameters)
        self.observability = ObservabilityAgent(self.telemetry, settings)
        self.retriever = Retriever(settings)
        self.costar = costar_prompt(settings.prompts_dir)
        self.prompt_ids = prompt_identities(settings.prompts_dir)
        self.typed_tools = build_typed_tools(self.gazetteer, self.hub)
        self.model_tools: list[BaseTool] = []
        self.tools_by_name: dict[str, BaseTool] = {}
        self.threads: OrderedDict[str, dict[str, Any]] = OrderedDict()
        self.events: deque[dict[str, Any]] = deque(maxlen=500)
        self.open_incidents: dict[str, Incident] = {}
        self.quiet_ticks: dict[str, int] = {}
        self.alert_types_seen: set[Any] = set()
        self.background: set[asyncio.Task[Any]] = set()
        self.gold: dict[str, dict[str, Any]] = {}
        self.embedding_mismatch = False
        self.started = False
        self.query_graph = build_query_graph(self)
        self.ops_graph = build_ops_graph(self)
        self._ops_task: asyncio.Task[None] | None = None
        self.ops_ticks = 0

    # --- lifecycle --------------------------------------------------------------

    async def start(self, warm_tenants: list[str] | None = None) -> None:
        if self.started:
            return
        await self.hub.start()
        self.model_tools = [*self.typed_tools, *self.hub.model_tools()]
        self.tools_by_name = {t.name: t for t in self.model_tools}
        self.observability.start()
        self._check_embedding_model()
        await asyncio.to_thread(self.embeddings.embed_query, "warm up")
        if self.flags.enabled("guard_semantic") and not self.embedding_model.startswith("hash"):
            # Layer 3 of the guard: a probe on real sentence embeddings. Hashed test vectors
            # carry no meaning, so the layer stays off with them.
            try:
                self.guard.semantic = await asyncio.to_thread(
                    SemanticLayer.from_bank, self.embeddings.embed_documents
                )
            except Exception as exc:
                log(logger, logging.ERROR, "guard semantic layer unavailable", error=type(exc).__name__)
        for tenant in warm_tenants or []:
            await self.snapshots.get(tenant)
        if self.run_background:
            self._ops_task = asyncio.create_task(self._ops_loop(), name="ops-loop")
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
        await self.hub.close()
        self.started = False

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
        return result

    # --- snapshots ------------------------------------------------------------------

    async def _partition(self, tenant: str) -> PartitionRecords | None:
        if tenant not in self.partitions:
            records, source = await load_partition(
                tenant, store=self.store, bundled_dir=self.settings.snapshot_dir
            )
            self.partitions[tenant] = records
            self.partition_sources[tenant] = source
        return self.partitions[tenant]

    async def _load_snapshot(self, tenant: str, as_of: date | None) -> GraphSnapshot | None:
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
            if lifecycle and parts:
                await self.lifecycle.bootstrap(tenant, parts, self.partition_sources.get(tenant, ""))
        if not parts:
            return None
        overrides = []
        if self.flags.enabled("curation") or tenant in self.pinned_overrides:
            overrides = self.overrides.effective(tenant, self.pinned_overrides.get(tenant))
            if overrides:
                parts = apply_overrides(parts, overrides)
        snapshot = await asyncio.to_thread(
            GraphSnapshot.build, tenant, parts, as_of=as_of, ef_search=self.settings.hnsw_ef_search
        )
        snapshot.graph_version = served_version(snapshot.graph_version, overrides)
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
        return cache_namespace(self.versions(self.router.model_id("primary"), graph_version), tenant)

    def retrieval_flags(self) -> str:
        return "".join(
            "1" if self.flags.enabled(f) else "0" for f in ("lexical_rank", "path_retrieval", "global_mode")
        )

    async def embed(self, text: str) -> list[float] | None:
        cached = await self.caches.get_embedding(self.embedding_model, text)
        if cached is not None:
            return cached
        try:
            async with self._embed_slots:
                vector = await asyncio.to_thread(self.embeddings.embed_query, text)
        except Exception as exc:
            log(logger, logging.ERROR, "embedding failed", error=type(exc).__name__)
            return None
        await self.caches.put_embedding(self.embedding_model, text, vector)
        return vector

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
        if not self.router.admit(model_id, 800, 80).admitted:
            return None
        prompt = load_prompt("guard", prompts_dir=self.settings.prompts_dir).text.replace(
            "{request}", text[:2000]
        )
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
        return category, float(parsed.confidence)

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
        if self.router.mock:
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

    def initial_state(self, principal: Principal, request: QueryRequest) -> QueryState:
        hp = self.hyperparameters.with_overrides(**request.overrides.model_dump(exclude={"schema_version"}))
        return {
            "trace_id": f"tr-{uuid.uuid4().hex[:20]}",
            "hospital_tenant_id": principal.hospital_tenant_id,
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

    async def answer(self, principal: Principal, request: QueryRequest) -> QueryResponse:
        state = self.initial_state(principal, request)
        self.observability.in_flight += 1
        try:
            with tenant_scope(principal.hospital_tenant_id), as_of_scope(request.as_of):
                final = await self.query_graph.ainvoke(state, {"recursion_limit": RECURSION_LIMIT})
            response: QueryResponse = final["response"]
            return response
        except Exception as exc:
            log(logger, logging.ERROR, "query failed", trace_id=state["trace_id"], error=type(exc).__name__)
            return self.record_failure(state, exc)
        finally:
            self.observability.in_flight -= 1

    async def stream(self, principal: Principal, request: QueryRequest) -> AsyncIterator[dict[str, Any]]:
        """Node-by-node progress (one event per finished node), then the response."""
        state = self.initial_state(principal, request)
        self.observability.in_flight += 1
        response: QueryResponse | None = None
        try:
            with tenant_scope(principal.hospital_tenant_id), as_of_scope(request.as_of):
                async for update in self.query_graph.astream(
                    state, {"recursion_limit": RECURSION_LIMIT}, stream_mode="updates"
                ):
                    for node, values in update.items():
                        events = (values or {}).get("trace") or []
                        for event in events:
                            yield {
                                "type": "node",
                                "trace_id": state["trace_id"],
                                **event.model_dump(mode="json"),
                            }
                        if node == "observability":
                            response = values["response"]
        except Exception as exc:
            response = self.record_failure(state, exc)
        finally:
            self.observability.in_flight -= 1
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
        rolling = self.telemetry.rollups.summary(300)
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
                embedding_hit=False,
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
                "calls": self.hub.calls_total,
                "timeouts": self.hub.timeouts_total,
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
                }
                for f in self.faults.active()
            ],
            "spend": {
                "last_hour_usd": round(self.ledger.last_hour_usd(), 4),
                "cap_usd_per_hour": self.ledger.cap_usd_per_hour,
                "admission_rejected": self.router.bucket.rejected,
            },
            "mock_llm": self.router.mock,
        }
