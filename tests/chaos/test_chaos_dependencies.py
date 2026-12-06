"""M11 gate: one chaos test per dependency, in mock mode with the network blocked.

Each test takes a dependency down with the fault injector (the same path as
``POST /api/v1/chaos``), shows that questions are still answered through the
documented fallback while the dependency's circuit breaker opens and stops
calling it, then clears the fault and shows recovery: the breaker lets one trial
call through after ``breaker_open_s`` and closes on its success.

| Dependency | Fault | Fallback |
|---|---|---|
| LLM | ``llm_down``, ``llm_429`` | Sonnet fallback, then an extractive cited answer |
| cache | ``redis_down`` | the in-process cache |
| graph store | ``graph_store_down`` at partition load | the bundled snapshot partition |
| graph store | ``cosmos_throttle`` on traversal | the in-memory snapshot |
| each MCP server | ``mcp_down``, ``mcp_timeout`` (one target) | one retry, then the direct service call |
| telemetry sink | ``telemetry_down`` | traces spooled to disk, replayed on recovery |
"""

from __future__ import annotations

import asyncio
from collections.abc import AsyncIterator
from pathlib import Path
from typing import Any

import pytest
import yaml
from fastapi.testclient import TestClient

from hcgraph.config import Settings, get_settings, load_flags, load_hyperparameters
from hcgraph.graph.engine import QueryEngine
from hcgraph.mcp_servers.context import tenant_scope
from hcgraph.mcp_servers.hub import GRAPH, TELEMETRY, TERMINOLOGY
from hcgraph.reliability.breaker import BreakerState as DependencyState
from hcgraph.reliability.dependency import CACHE, GRAPH_STORE, LLM, TELEMETRY_SINK, mcp_dependency
from hcgraph.schemas import AnswerMode, QueryRequest, QueryResponse
from hcgraph.security import Principal, Role
from hcgraph.storage.faults import FaultKind

ALPHA = Principal(key_id="key_alpha", hospital_tenant_id="hosp_alpha", role=Role.OPERATOR)
QUESTION = "What prior authorization is required when clarithromycin is co-prescribed with apixaban?"
OPEN_S = 0.5


@pytest.fixture
def chaos_settings(isolated_settings: Settings) -> Settings:
    return isolated_settings.model_copy(
        update={
            "breaker_open_s": OPEN_S,
            "breaker_failure_threshold": 2,
            "breaker_failure_rate": 1.0,  # consecutive failures only: deterministic
            "breaker_window": 4,
            # A healthy first call takes 2 to 20 ms on a laptop; 250 ms leaves room for a shared CI
            # runner (60 ms timed a healthy call out under load). An injected timeout waits 2 x 250 ms.
            "mcp_timeout_ms": 250,
            "cache_warmup": False,
        }
    )


async def started(
    settings: Settings, faults: list[tuple[FaultKind, dict[str, Any]]] | None = None
) -> QueryEngine:
    engine = QueryEngine(settings, load_hyperparameters(), load_flags(), run_background=False)
    for kind, params in faults or []:
        engine.faults.inject(kind, **params)
    await engine.start(["hosp_alpha"])
    return engine


@pytest.fixture
async def engine(chaos_settings: Settings) -> AsyncIterator[QueryEngine]:
    built = await started(chaos_settings)
    yield built
    await built.close()


async def ask(engine: QueryEngine, n: int | str, tenant: Principal = ALPHA) -> QueryResponse:
    return await engine.answer(tenant, QueryRequest(query=f"{QUESTION} (case {n})"))


def state(engine: QueryEngine, name: str) -> DependencyState:
    return engine.deps[name].breaker.current()


def tripped(engine: QueryEngine, name: str) -> bool:
    """The breaker opened and has not closed (it may read half-open once ``OPEN_S`` passed)."""
    breaker = engine.deps[name].breaker
    return breaker.opened_total >= 1 and breaker.current() is not DependencyState.CLOSED


async def recover() -> None:
    await asyncio.sleep(OPEN_S + 0.05)


# --- LLM ------------------------------------------------------------------------------------------


async def test_llm_down_falls_back_to_cited_extractive_answers_then_recovers(engine: QueryEngine) -> None:
    engine.faults.inject(FaultKind.LLM_DOWN, rate=1.0, duration_s=60)
    for n in range(2):
        down = await ask(engine, n)
        assert down.answer_mode is AnswerMode.EXTRACTIVE and down.degraded and down.citations
    assert tripped(engine, LLM)
    calls = engine.deps[LLM].calls
    short = await ask(engine, "short-circuit")
    assert short.answer_mode is AnswerMode.EXTRACTIVE and short.citations
    assert engine.deps[LLM].calls == calls, "an open breaker does not call the model at all"
    assert engine.deps[LLM].breaker.short_circuits >= 1

    engine.faults.clear()
    await recover()
    assert state(engine, LLM) is DependencyState.HALF_OPEN
    back = await ask(engine, "recovered")
    assert back.answer_mode is AnswerMode.LLM_PRIMARY and not back.degraded
    assert state(engine, LLM) is DependencyState.CLOSED


async def test_llm_429s_use_the_fallback_model_then_extractive_then_recover(engine: QueryEngine) -> None:
    engine.faults.inject(FaultKind.LLM_429, rate=1.0, duration_s=60)
    for n in range(2):
        limited = await ask(engine, n)
        assert limited.answer_mode is AnswerMode.EXTRACTIVE and limited.citations
        reason = next(e.detail for e in limited.trace if e.node == "reason")
        assert reason["why"] == "429"
    assert tripped(engine, LLM)
    engine.faults.clear()
    await recover()
    assert (await ask(engine, 2)).answer_mode is AnswerMode.LLM_PRIMARY
    assert state(engine, LLM) is DependencyState.CLOSED


# --- cache ----------------------------------------------------------------------------------------


async def test_cache_down_serves_from_the_in_process_cache_then_recovers(engine: QueryEngine) -> None:
    engine.faults.inject(FaultKind.REDIS_DOWN, rate=1.0, duration_s=60)
    first = await ask(engine, "cached")
    assert first.answer_mode is AnswerMode.LLM_PRIMARY
    again = await ask(engine, "cached")
    assert again.answer_mode is AnswerMode.CACHE_EXACT, "the fallback cache still serves verified answers"
    assert tripped(engine, CACHE)
    assert engine.deps[CACHE].fallbacks > 0 and engine.caches.backend.degraded  # type: ignore[attr-defined]

    engine.faults.clear()
    await recover()
    fresh = await ask(engine, "after")
    assert fresh.answer_mode is AnswerMode.LLM_PRIMARY
    assert state(engine, CACHE) is DependencyState.CLOSED
    assert (await ask(engine, "after")).answer_mode is AnswerMode.CACHE_EXACT


# --- graph store ----------------------------------------------------------------------------------


async def test_graph_store_down_at_load_serves_the_bundled_partition_then_rereads_the_store(
    chaos_settings: Settings,
) -> None:
    engine = await started(chaos_settings, [(FaultKind.GRAPH_STORE_DOWN, {"rate": 1.0, "duration_s": 60})])
    try:
        assert engine.partition_sources["hosp_alpha"].endswith("(store unavailable)")
        assert engine.readiness()["ready"], "the bundled snapshot keeps the service ready"
        answered = await ask(engine, 1)
        assert answered.answer_mode is AnswerMode.LLM_PRIMARY and answered.citations
        assert tripped(engine, GRAPH_STORE)
        assert engine.deps[GRAPH_STORE].fallbacks >= 2

        engine.faults.clear()
        await recover()
        # The next store read (another tenant's partition) is the trial call; its success
        # closes the breaker, and the partitions served from the bundle are re-read.
        beta = Principal(key_id="key_beta", hospital_tenant_id="hosp_beta", role=Role.VIEWER)
        assert (await ask(engine, 2, beta)).citations
        assert state(engine, GRAPH_STORE) is DependencyState.CLOSED
        assert "hosp_alpha" not in engine.partition_sources, "marked for a re-read"
        assert (await ask(engine, 3)).answer_mode is AnswerMode.LLM_PRIMARY
        assert not engine.partition_sources["hosp_alpha"].endswith("(store unavailable)")
    finally:
        await engine.close()


async def test_graph_store_throttling_serves_the_snapshot_then_recovers(engine: QueryEngine) -> None:
    engine.faults.inject(FaultKind.COSMOS_THROTTLE, rate=1.0, duration_s=60)
    for n in range(2):
        throttled = await ask(engine, n)
        assert throttled.answer_mode is AnswerMode.LLM_PRIMARY and throttled.citations
    assert tripped(engine, GRAPH_STORE)
    throttles = engine.graph_service.throttles
    bypass = await ask(engine, "bypass")
    assert bypass.citations and engine.graph_service.throttles == throttles, "the store is not touched"

    engine.faults.clear()
    await recover()
    assert (await ask(engine, "recovered")).citations
    assert state(engine, GRAPH_STORE) is DependencyState.CLOSED
    assert state(engine, mcp_dependency(GRAPH)) is DependencyState.CLOSED


# --- each MCP server ------------------------------------------------------------------------------

CALLS = {
    TERMINOLOGY: ("lookup_rxnorm", {"name": "apixaban"}),
    GRAPH: ("get_entity", {"entity_id": "drug:apixaban"}),
    TELEMETRY: ("query_metrics", {"window_s": 300}),
}


async def call_for(engine: QueryEngine, server: str) -> tuple[str, dict[str, Any]]:
    if server != GRAPH:
        return CALLS[server]
    snapshot = await engine.snapshot("hosp_alpha")
    assert snapshot is not None
    return "get_entity", {"entity_id": next(iter(snapshot.entities))}


@pytest.mark.parametrize("server", [TERMINOLOGY, GRAPH, TELEMETRY])
async def test_an_mcp_server_down_falls_back_to_the_direct_call_then_recovers(
    engine: QueryEngine, server: str
) -> None:
    tool, args = await call_for(engine, server)
    others = [s for s in CALLS if s != server]
    with tenant_scope("hosp_alpha"):
        healthy, call = await engine.hub.call(server, tool, args)
        assert call.status == "ok"
        engine.faults.inject(FaultKind.MCP_DOWN, rate=1.0, duration_s=60, target=server)
        down, call = await engine.hub.call(server, tool, args)
        assert call.status == "error" and down == healthy, "the direct call returns the same result"
        assert tripped(engine, mcp_dependency(server))
        bypassed, call = await engine.hub.call(server, tool, args)
        assert call.status == "bypassed" and bypassed == healthy
        for other in others:  # the fault is aimed at one server only
            other_tool, other_args = CALLS[other]
            assert (await engine.hub.call(other, other_tool, other_args))[1].status == "ok"
            assert state(engine, mcp_dependency(other)) is DependencyState.CLOSED

        engine.faults.clear()
        await recover()
        back, call = await engine.hub.call(server, tool, args)
        assert call.status == "ok" and back == healthy
        assert state(engine, mcp_dependency(server)) is DependencyState.CLOSED


@pytest.mark.parametrize("server", [TERMINOLOGY, GRAPH, TELEMETRY])
async def test_an_mcp_server_timing_out_is_retried_then_served_directly(
    engine: QueryEngine, server: str
) -> None:
    tool, args = await call_for(engine, server)
    with tenant_scope("hosp_alpha"):
        healthy, _ = await engine.hub.call(server, tool, args)
        engine.faults.inject(FaultKind.MCP_TIMEOUT, rate=1.0, duration_s=60, target=server)
        retries, timeouts = engine.hub.retries_total, engine.hub.timeouts_total
        slow, call = await engine.hub.call(server, tool, args)
        assert call.status == "timeout" and slow == healthy
        assert engine.hub.retries_total == retries + 1 and engine.hub.timeouts_total == timeouts + 2
        assert engine.deps[mcp_dependency(server)].timeouts == 2
        assert tripped(engine, mcp_dependency(server))
        engine.faults.clear()
        await recover()
        assert (await engine.hub.call(server, tool, args))[1].status == "ok"
        assert state(engine, mcp_dependency(server)) is DependencyState.CLOSED


async def mcp_statuses(engine: QueryEngine, response: QueryResponse) -> set[str]:
    await engine.observability.flush()
    trace = await engine.telemetry.get_trace(response.trace_id)
    assert trace is not None
    return {c.status for c in trace.mcp_calls}


async def test_a_query_survives_every_mcp_server_down(engine: QueryEngine) -> None:
    engine.faults.inject(FaultKind.MCP_DOWN, rate=1.0, duration_s=60)
    answered = await ask(engine, "mcp down")
    assert answered.answer_mode is AnswerMode.LLM_PRIMARY and answered.citations
    statuses = await mcp_statuses(engine, answered)
    assert statuses and statuses <= {"error", "bypassed"}
    engine.faults.clear()
    await recover()
    assert await mcp_statuses(engine, await ask(engine, "mcp back")) == {"ok"}


# --- telemetry sink -------------------------------------------------------------------------------


async def test_telemetry_sink_down_spools_traces_and_replays_them_on_recovery(engine: QueryEngine) -> None:
    engine.faults.inject(FaultKind.TELEMETRY_DOWN, rate=1.0, duration_s=60)
    lost: list[str] = []
    for n in range(2):
        answered = await ask(engine, n)
        assert answered.answer_mode is AnswerMode.LLM_PRIMARY
        lost.append(answered.trace_id)
        await engine.observability.flush()
    assert tripped(engine, TELEMETRY_SINK)
    assert len(engine.observability.spool_files()) == 2
    assert [await engine.telemetry.get_trace(t) for t in lost] == [None, None]
    assert engine.telemetry.rollups.summary(300)["requests"] >= 2, "the SRE agent still sees the traffic"

    engine.faults.clear()
    await recover()
    after = await ask(engine, "after")
    await engine.observability.flush()
    assert state(engine, TELEMETRY_SINK) is DependencyState.CLOSED
    assert engine.observability.spool_files() == []
    assert engine.observability.replayed == 2
    for trace_id in [*lost, after.trace_id]:
        assert await engine.telemetry.get_trace(trace_id) is not None


# --- through the API ------------------------------------------------------------------------------


def test_chaos_endpoint_targets_one_mcp_server_and_dependencies_show_the_breaker(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    from hcgraph.api.app import API_PREFIX, create_app

    flags = tmp_path / "flags.yaml"
    flags.write_text(yaml.safe_dump({"chaos": True}), encoding="utf-8")
    for name, value in {
        "FLAGS_FILE": str(flags),
        "SRE_TICK_S": "3600",
        "CACHE_WARMUP": "false",
        "BREAKER_OPEN_S": str(OPEN_S),
        "BREAKER_FAILURE_THRESHOLD": "2",
    }.items():
        monkeypatch.setenv(f"HCGRAPH_{name}", value)
    get_settings.cache_clear()
    app = create_app(get_settings())
    with TestClient(app) as client:
        plaintext, _ = app.state.hc.keys.create(hospital_tenant_id="hosp_alpha", role=Role.ADMIN)
        admin = {"X-API-Key": plaintext}
        injected = client.post(
            f"{API_PREFIX}/chaos",
            json={"kind": "mcp_down", "rate": 1.0, "duration_s": 60, "target": GRAPH},
            headers=admin,
        )
        assert injected.status_code == 200, injected.text
        body = client.post(f"{API_PREFIX}/query", json={"query": QUESTION}, headers=admin).json()
        assert body["answer_mode"] == "llm_primary" and body["citations"]
        deps = client.get(f"{API_PREFIX}/dependencies", headers=admin).json()["dependencies"]
        assert deps[mcp_dependency(GRAPH)]["breaker"]["state"] == "open"
        assert deps[mcp_dependency(TERMINOLOGY)]["breaker"]["state"] == "closed"
        assert deps[mcp_dependency(GRAPH)]["fallbacks"] >= 1
        assert client.delete(f"{API_PREFIX}/chaos", headers=admin).status_code == 200
