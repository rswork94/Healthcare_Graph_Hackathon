"""M11 in the engine: negative cache, stale-while-revalidate, single-flight, cancellation, graceful
drain, metering, SLO burn alerts, the incident lifecycle driven by the SRE agent, webhook
notifications and OpenTelemetry spans for a query."""

from __future__ import annotations

import asyncio
import json
from collections.abc import AsyncIterator
from typing import Any

import httpx
import pytest
from opentelemetry.sdk.trace.export.in_memory_span_exporter import InMemorySpanExporter

from hcgraph.config import Settings, load_flags, load_hyperparameters
from hcgraph.graph.engine import QueryEngine
from hcgraph.reliability import tracing
from hcgraph.reliability.breaker import BreakerState as DependencyState
from hcgraph.reliability.dependency import LLM, WEBHOOK
from hcgraph.reliability.notify import WebhookNotifier
from hcgraph.retrieval.retriever import RetrievalRequest, RetrievalResult
from hcgraph.schemas import (
    AnswerMode,
    BreakerState,
    HealthSample,
    IncidentStatus,
    QueryRequest,
    QueryResponse,
)
from hcgraph.security import Principal, Role
from hcgraph.storage.faults import FaultKind

ALPHA = Principal(key_id="key_alpha", hospital_tenant_id="hosp_alpha", role=Role.OPERATOR)
QUESTION = "What prior authorization is required when clarithromycin is co-prescribed with apixaban?"


async def started(settings: Settings) -> QueryEngine:
    engine = QueryEngine(settings, load_hyperparameters(), load_flags(), run_background=False)
    await engine.start(["hosp_alpha"])
    return engine


@pytest.fixture
async def engine(isolated_settings: Settings) -> AsyncIterator[QueryEngine]:
    built = await started(isolated_settings)
    yield built
    await built.close()


def detail(response: QueryResponse, node: str) -> dict[str, Any]:
    return next(e.detail for e in response.trace if e.node == node)


async def ask(engine: QueryEngine, query: str = QUESTION, **kwargs: Any) -> QueryResponse:
    return await engine.answer(ALPHA, QueryRequest(query=query, **kwargs))


# --- caches ---------------------------------------------------------------------------------------


async def test_a_no_evidence_abstention_is_served_from_the_negative_cache(
    engine: QueryEngine, monkeypatch: pytest.MonkeyPatch
) -> None:
    calls = 0

    async def nothing(snapshot: Any, hub: Any, request: RetrievalRequest) -> RetrievalResult:
        nonlocal calls
        calls += 1
        return RetrievalResult(mode=request.mode)

    monkeypatch.setattr(engine.retriever, "retrieve", nothing)
    first = await ask(engine, "Which formulary covers the zorblax infusion?")
    assert first.answer_mode is AnswerMode.ABSTAINED
    assert detail(first, "cache_store")["negative"] is True
    retrievals = calls
    second = await ask(engine, "Which formulary covers the zorblax infusion?")
    assert second.answer_mode is AnswerMode.ABSTAINED and detail(second, "cache_lookup")["hit"] == "negative"
    assert calls == retrievals, "the negative cache spares the retrieval"


async def test_stale_answers_are_served_at_once_and_refreshed_in_the_background(
    isolated_settings: Settings,
) -> None:
    engine = await started(isolated_settings.model_copy(update={"answer_cache_fresh_s": 0}))
    try:
        first = await ask(engine)
        assert first.answer_mode is AnswerMode.LLM_PRIMARY
        llm_calls = engine.deps[LLM].calls
        stale = await ask(engine)
        assert stale.answer_mode is AnswerMode.CACHE_EXACT
        # A repeat is an exact hit, served by the edge path with the graph's own nodes.
        assert detail(stale, "cache_lookup") == {"hit": "exact", "stale": True, "path": "edge"}
        await asyncio.gather(*list(engine.background))
        assert engine.counters["swr_stale_served"] == 1 and engine.counters["swr_revalidations"] == 1
        assert engine.deps[LLM].calls > llm_calls, "the refresh asked the model again"
        await engine.observability.flush()
        traces = await engine.telemetry.query_traces(hospital_tenant_id="hosp_alpha")
        refresh = [t for t in traces if t.api_key_id == "system:revalidate"]
        assert len(refresh) == 1 and refresh[0].answer_mode is AnswerMode.LLM_PRIMARY
        assert engine.slo.counts("availability", 3600)[1] == 2, "a refresh is not user traffic"
    finally:
        await engine.close()


async def test_identical_concurrent_misses_share_one_model_call(engine: QueryEngine) -> None:
    before = engine.deps[LLM].calls
    one, two = await asyncio.gather(ask(engine), ask(engine))
    pair = engine.deps[LLM].calls - before
    assert sorted([one.answer_mode.value, two.answer_mode.value]) == ["cache_exact", "llm_primary"]
    follower = one if one.answer_mode is AnswerMode.CACHE_EXACT else two
    assert detail(follower, "cache_lookup").get("single_flight") is True
    before = engine.deps[LLM].calls
    alone = await ask(engine, f"{QUESTION} (asked once)")
    assert alone.answer_mode is AnswerMode.LLM_PRIMARY
    assert pair == engine.deps[LLM].calls - before, "two identical questions cost one answer"
    assert engine.flights.stats()["joined"] >= 1 and engine.flights.stats()["in_flight"] == 0


# --- cancellation and drain -----------------------------------------------------------------------


async def test_a_cancelled_request_cancels_its_model_call_and_frees_everything(engine: QueryEngine) -> None:
    engine.faults.inject(FaultKind.LLM_LATENCY, rate=1.0, duration_s=30, latency_ms=5000)
    task = asyncio.create_task(ask(engine))
    for _ in range(200):
        await asyncio.sleep(0.01)
        if engine.deps[LLM].bulkhead.in_use:
            break
    assert engine.deps[LLM].bulkhead.in_use == 1, "the model call is under way"
    task.cancel()
    with pytest.raises(asyncio.CancelledError):
        await task
    await asyncio.sleep(0)
    assert engine.counters["cancelled"] == 1
    assert engine.deps[LLM].bulkhead.in_use == 0 and engine.shedder.in_flight == 0
    assert engine.flights.stats()["in_flight"] == 0, "the follower of a cancelled leader is not stuck"
    assert engine.deps[LLM].breaker.current() is DependencyState.CLOSED, "a cancel is not a failure"
    engine.faults.clear()
    assert (await ask(engine)).answer_mode is AnswerMode.LLM_PRIMARY


async def test_graceful_drain_waits_for_in_flight_queries(engine: QueryEngine) -> None:
    engine.faults.inject(FaultKind.LLM_LATENCY, rate=1.0, duration_s=30, latency_ms=300)
    task = asyncio.create_task(ask(engine))
    await asyncio.sleep(0.05)
    left = await engine.drain(timeout_s=5)
    assert left == 0 and task.done() and task.result().answer_mode is AnswerMode.LLM_PRIMARY
    assert engine.readiness()["ready"] is False and engine.readiness()["checks"]["not_draining"] is False


# --- metering and SLOs ----------------------------------------------------------------------------


async def test_answers_are_metered_per_tenant_and_recorded_against_the_slos(engine: QueryEngine) -> None:
    await ask(engine)
    usage = engine.meter.today("hosp_alpha")
    assert usage["llm_calls"] >= 1 and usage["input_tokens"] > 0
    for slo in ("availability", "latency", "faithfulness"):
        good, total = engine.slo.counts(slo, 3600)
        assert total >= 1 and good == total, slo
    engine.persist()
    assert (engine.settings.var_dir / "ops" / "slo.json").exists()
    assert (engine.settings.var_dir / "metering" / "usage.json").exists()


async def test_an_slo_burn_opens_an_incident_and_notifies_the_webhook(engine: QueryEngine) -> None:
    received: list[dict[str, Any]] = []

    def handler(request: httpx.Request) -> httpx.Response:
        received.append(json.loads(request.content))
        return httpx.Response(204)

    engine.notifier = WebhookNotifier(
        "https://hooks.example.test/hcgraph",
        engine.deps[WEBHOOK],
        secret="test-secret",
        transport=httpx.MockTransport(handler),
    )
    engine.slo.record("latency", False, count=40)
    result = await engine.ops_tick()
    incident = result["incident"]
    assert incident is not None and incident.alert.type.value == "latency_spike"
    assert "SLO burn: latency" in incident.alert.message
    await engine.notifier.drain()
    events = [r["event"] for r in received]
    assert "slo.burn" in events and "incident.open" in events
    burn = next(r for r in received if r["event"] == "slo.burn")
    assert burn["detail"]["slo"] == "latency" and burn["detail"]["severity"] == "page"
    assert all(QUESTION not in json.dumps(r) for r in received), "no query text leaves the service"
    await engine.ops_tick()
    await engine.notifier.drain()
    assert [r["event"] for r in received].count("slo.burn") == 1, "a burn is notified once per 15 minutes"


# --- incident lifecycle driven by the SRE agent ---------------------------------------------------


async def test_the_agent_mitigates_reopens_and_resolves_only_with_recovery_verified(
    engine: QueryEngine, monkeypatch: pytest.MonkeyPatch
) -> None:
    engine.faults.inject(FaultKind.LLM_429, rate=1.0, duration_s=60)
    for n in range(6):
        await ask(engine, f"{QUESTION} case {n}")
    await engine.observability.flush()
    incident = (await engine.ops_tick())["incident"]
    assert incident is not None and incident.alert.type.value == "llm_rate_limit"
    engine.faults.clear()

    clean = HealthSample(window_s=300, requests=20)
    noisy = HealthSample(window_s=300, requests=20, llm_429s=6)
    sample = {"now": clean}
    monkeypatch.setattr(engine.telemetry.rollups, "health", lambda *a, **k: sample["now"])
    for dep in engine.deps:
        dep.breaker.force(DependencyState.CLOSED, "test")

    for _ in range(3):
        await engine.ops_tick()
    assert incident.status is IncidentStatus.MITIGATED
    sample["now"] = noisy
    await engine.ops_tick()
    assert incident.status is IncidentStatus.OPEN, "the alert came back"
    sample["now"] = clean
    engine.sre.set_level(BreakerState.NORMAL, "test")
    for _ in range(6):
        await engine.ops_tick()
        engine.sre.set_level(BreakerState.NORMAL, "test")
    assert incident.status is IncidentStatus.RESOLVED
    history = engine.incident_lifecycle.history(incident.incident_id)
    assert [h["to"] for h in history] == ["open", "mitigated", "open", "mitigated", "resolved"]
    assert history[-1]["evidence"]["verified"] is True and history[-1]["actor"] == "sre-agent"
    assert incident.incident_id not in engine.open_incidents
    stored = await engine.telemetry.get_incident(incident.incident_id)
    assert stored is not None and stored.status is IncidentStatus.RESOLVED


# --- OpenTelemetry --------------------------------------------------------------------------------


async def test_a_query_emits_query_node_and_gen_ai_spans(engine: QueryEngine) -> None:
    exporter = InMemorySpanExporter()
    tracing.configure_tracing("none", span_exporter=exporter)
    try:
        await ask(engine)
    finally:
        tracing.shutdown_tracing()
    spans = exporter.get_finished_spans()
    names = [s.name for s in spans]
    assert "hcgraph.query" in names and "hcgraph.node reason" in names
    chat = next(s for s in spans if s.name.startswith("chat "))
    attrs = dict(chat.attributes or {})
    assert attrs["gen_ai.provider.name"] == "anthropic" and attrs["gen_ai.operation.name"] == "chat"
    assert chat.name == f"chat {attrs['gen_ai.request.model']}" and attrs["gen_ai.response.model"]
    assert attrs["gen_ai.usage.input_tokens"] > 0
    query = next(s for s in spans if s.name == "hcgraph.query")
    assert QUESTION not in json.dumps({k: str(v) for k, v in (query.attributes or {}).items()})
    assert {s.context.trace_id for s in spans if s.context} == {query.context.trace_id}  # type: ignore[union-attr]


async def test_incidents_left_open_by_an_earlier_process_are_settled_after_a_restart(
    isolated_settings: Settings,
) -> None:
    first = await started(isolated_settings)
    first.faults.inject(FaultKind.LLM_429, rate=1.0, duration_s=60)
    for n in range(6):
        await ask(first, f"{QUESTION} case {n}")
    await first.observability.flush()
    left_open = (await first.ops_tick())["incident"]
    assert left_open is not None and left_open.status is IncidentStatus.OPEN
    await first.close()  # the server stops with the incident open

    second = QueryEngine(isolated_settings, load_hyperparameters(), load_flags(), run_background=True)
    second.settings = second.settings.model_copy(update={"sre_tick_s": 3600.0})  # ticks driven here
    try:
        await second.start(["hosp_alpha"])
        stored = await second.telemetry.get_incident(left_open.incident_id)
        assert stored is not None and stored.status is IncidentStatus.MITIGATED
        assert left_open.incident_id in second.inherited_incidents

        # The same alert in the new process opens its own incident: the inherited one stands in for nothing.
        second.faults.inject(FaultKind.LLM_429, rate=1.0, duration_s=60)
        for n in range(6):
            await ask(second, f"{QUESTION} again {n}")
        await second.observability.flush()
        fresh = (await second.ops_tick())["incident"]
        assert fresh is not None and fresh.incident_id != left_open.incident_id
        assert stored.status is IncidentStatus.MITIGATED, "not resolved while the 429s go on"

        second.faults.clear()
        clean = HealthSample(window_s=300, requests=20)
        second.telemetry.rollups.health = lambda *a, **k: clean  # type: ignore[method-assign]
        for dep in second.deps:
            dep.breaker.force(DependencyState.CLOSED, "test")
        second.sre.set_level(BreakerState.NORMAL, "test")
        await second.ops_tick()
        assert stored.status is IncidentStatus.RESOLVED
        history = second.incident_lifecycle.history(left_open.incident_id)
        assert [h["to"] for h in history] == ["open", "mitigated", "resolved"]
        assert history[-1]["evidence"]["verified"] is True
        assert left_open.incident_id not in {*second.open_incidents, *second.inherited_incidents}
    finally:
        await second.close()
