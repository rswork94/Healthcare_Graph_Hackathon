"""M11 reliability primitives: breakers, pools, single-flight, shedding, SLO burn rates,
limits, the webhook and OpenTelemetry spans."""

from __future__ import annotations

import asyncio
import hashlib
import hmac
import json
from pathlib import Path

import httpx
import pytest
from opentelemetry.sdk.trace.export.in_memory_span_exporter import InMemorySpanExporter

from hcgraph.config import Settings
from hcgraph.reliability import tracing
from hcgraph.reliability.breaker import BreakerState, CircuitBreaker
from hcgraph.reliability.dependency import (
    GRAPH_STORE,
    LLM,
    WEBHOOK,
    BulkheadFullError,
    Dependency,
    DependencyUnavailableError,
    build_dependencies,
    mcp_dependency,
)
from hcgraph.reliability.notify import WebhookNotifier
from hcgraph.reliability.ratelimit import KeyedRateLimiter
from hcgraph.reliability.shedding import LoadShedder, Priority, ShedError
from hcgraph.reliability.singleflight import SingleFlight
from hcgraph.reliability.slo import SloTracker, default_slos


class Clock:
    def __init__(self, start: float = 1_000_000.0) -> None:
        self.now = start

    def __call__(self) -> float:
        return self.now

    def advance(self, seconds: float) -> None:
        self.now += seconds


# --- circuit breaker ------------------------------------------------------------------------------


def test_breaker_opens_on_consecutive_failures_then_allows_one_trial() -> None:
    clock = Clock()
    moves: list[tuple[str, str]] = []
    breaker = CircuitBreaker(
        "llm",
        failure_threshold=3,
        open_s=10,
        clock=clock,
        on_transition=lambda _n, a, b, _r: moves.append((a.value, b.value)),
    )
    for _ in range(3):
        assert breaker.allow()
        breaker.record_failure("RateLimitError")
    assert breaker.current() is BreakerState.OPEN and not breaker.allow()
    assert breaker.short_circuits == 1 and breaker.retry_in_s == pytest.approx(10)
    clock.advance(10)
    assert breaker.current() is BreakerState.HALF_OPEN
    assert breaker.allow(), "one trial call is let through"
    assert not breaker.allow(), "only one at a time"
    breaker.record_failure("still failing")
    assert breaker.current() is BreakerState.OPEN, "a failed trial re-opens the breaker"
    clock.advance(10)
    assert breaker.allow()
    breaker.record_success()
    assert breaker.current() is BreakerState.CLOSED
    assert moves == [
        ("closed", "open"),
        ("open", "half_open"),
        ("half_open", "open"),
        ("open", "half_open"),
        ("half_open", "closed"),
    ]
    assert breaker.opened_total == 2


def test_breaker_opens_on_failure_rate_and_a_cancelled_trial_is_released() -> None:
    clock = Clock()
    breaker = CircuitBreaker(
        "cache", failure_threshold=100, failure_rate=0.5, window=10, min_calls=4, clock=clock
    )
    for ok in (True, False, True, False):
        breaker.record_success() if ok else breaker.record_failure("boom")
    assert breaker.current() is BreakerState.OPEN
    clock.advance(breaker.open_s)
    assert breaker.allow() and not breaker.allow()
    breaker.release_trial()
    assert breaker.allow(), "a cancelled trial does not wedge the breaker half-open"
    breaker.force(BreakerState.CLOSED, "operator")
    assert breaker.describe()["state"] == "closed"


# --- dependency: breaker + pool + timeout ---------------------------------------------------------


def dependency(**kwargs: object) -> Dependency:
    breaker = CircuitBreaker("dep", failure_threshold=2, open_s=60)
    params: dict[str, object] = {"timeout_s": 0.05, "max_concurrent": 1, "max_wait_s": 0.0} | kwargs
    return Dependency("dep", breaker=breaker, **params)  # type: ignore[arg-type]


async def test_dependency_times_out_counts_failures_and_short_circuits() -> None:
    dep = dependency()

    async def slow() -> str:
        await asyncio.sleep(1)
        return "late"

    for _ in range(2):
        with pytest.raises(TimeoutError):
            await dep.call(slow)
    assert dep.timeouts == 2 and dep.breaker.current() is BreakerState.OPEN
    with pytest.raises(DependencyUnavailableError, match="circuit breaker open"):
        await dep.call(slow)
    described = dep.describe()
    assert described["failures"] == 2 and described["breaker"]["state"] == "open"


async def test_bulkhead_rejects_when_full_and_frees_the_slot_afterwards() -> None:
    dep = dependency(timeout_s=None)
    gate = asyncio.Event()

    async def held() -> str:
        await gate.wait()
        return "done"

    first = asyncio.create_task(dep.call(held))
    await asyncio.sleep(0)
    with pytest.raises(BulkheadFullError):
        await dep.call(held)
    assert dep.bulkhead.rejected == 1 and dep.bulkhead.in_use == 1
    gate.set()
    assert await first == "done"
    assert await dep.call(held) == "done"
    assert dep.bulkhead.peak == 1 and dep.breaker.current() is BreakerState.CLOSED


async def test_expected_errors_do_not_trip_the_breaker_and_blocking_work_runs_on_the_pool() -> None:
    dep = dependency(timeout_s=None, threads=1)

    async def not_found() -> None:
        raise KeyError("missing")

    for _ in range(5):
        with pytest.raises(KeyError):
            await dep.call(not_found, is_failure=lambda e: not isinstance(e, KeyError))
    assert dep.breaker.current() is BreakerState.CLOSED and dep.failures == 0
    assert await dep.run_blocking(sum, [1, 2, 3]) == 6
    dep.close()


def test_build_dependencies_gives_each_dependency_its_own_breaker_and_pool(
    isolated_settings: Settings,
) -> None:
    settings = isolated_settings.model_copy(update={"llm_max_concurrency": 7, "breaker_open_s": 3.0})
    deps = build_dependencies(settings, mcp_servers=["terminology", "graph"])
    names = deps.names()
    assert {LLM, GRAPH_STORE, WEBHOOK, mcp_dependency("terminology"), mcp_dependency("graph")} <= set(names)
    assert deps[LLM].bulkhead.max_concurrent == 7 and deps[LLM].breaker.open_s == 3.0
    assert deps[WEBHOOK].breaker.open_s >= 30, "the webhook backs off longer than the hot path"
    assert len({id(d.breaker) for d in deps}) == len(names)
    deps[LLM].breaker.force(BreakerState.OPEN, "test")
    assert [d.name for d in deps.open_breakers()] == [LLM]
    text = "\n".join(deps.prometheus())
    assert 'hcgraph_dependency_breaker_state{dependency="llm"} 2' in text
    deps.close()


# --- single-flight --------------------------------------------------------------------------------


async def test_single_flight_runs_the_work_once_for_concurrent_callers() -> None:
    flights: SingleFlight[int] = SingleFlight()
    calls = 0

    async def work() -> int:
        nonlocal calls
        calls += 1
        await asyncio.sleep(0.02)
        return 42

    results = await asyncio.gather(*(flights.do("k", work) for _ in range(5)))
    assert calls == 1
    assert [r for r, _ in results] == [42] * 5 and sum(shared for _, shared in results) == 4
    assert flights.stats() == {"in_flight": 0, "leaders": 1, "joined": 4}


async def test_a_follower_does_the_work_when_the_leaders_client_goes_away() -> None:
    flights: SingleFlight[str] = SingleFlight()
    started = asyncio.Event()

    async def slow() -> str:
        started.set()
        await asyncio.sleep(1)
        return "leader"

    async def fast() -> str:
        return "follower"

    leader = asyncio.create_task(flights.do("k", slow))
    await started.wait()
    follower = asyncio.create_task(flights.do("k", fast))
    await asyncio.sleep(0)
    leader.cancel()
    assert await follower == ("follower", False)


async def test_lead_wait_finish_for_multi_step_work() -> None:
    flights: SingleFlight[None] = SingleFlight()
    assert flights.lead("q") and not flights.lead("q")
    waiter = asyncio.create_task(flights.wait("q", timeout_s=1))
    await asyncio.sleep(0)
    flights.finish("q")
    assert await waiter is True
    assert await flights.wait("q", timeout_s=0.01) is False, "no leader, nothing to wait for"
    assert flights.lead("slow")
    assert await flights.wait("slow", timeout_s=0.01) is False, "a follower gives up after its timeout"
    flights.finish("slow")


# --- load shedding --------------------------------------------------------------------------------


def test_priority_shedding_by_class_and_ladder_state() -> None:
    shedder = LoadShedder(10, batch_share=0.5, evaluation_share=0.8)
    assert shedder.limit_for(Priority.BATCH) == 5 and shedder.limit_for(Priority.EVALUATION) == 8
    assert shedder.limit_for(Priority.BATCH, "open") == 0
    tickets = [shedder.admit(Priority.INTERACTIVE) for _ in range(5)]
    for ticket in tickets:
        ticket.__enter__()
    with pytest.raises(ShedError) as shed, shedder.admit(Priority.BATCH):
        pass
    assert shed.value.limit == 5 and shed.value.retry_after_s > 0
    with shedder.admit(Priority.EVALUATION):
        assert shedder.in_flight == 6
    with pytest.raises(ShedError), shedder.admit(Priority.EVALUATION, "open"):
        pass
    for ticket in tickets:
        ticket.__exit__(None, None, None)
    assert shedder.in_flight == 0 and shedder.shed == {"batch": 1, "evaluation": 1}
    assert shedder.describe()["peak"] == 6


def test_a_caller_can_lower_its_priority_but_never_raise_it() -> None:
    assert Priority.resolve("batch", Priority.INTERACTIVE) is Priority.BATCH
    assert Priority.resolve("interactive", Priority.BATCH) is Priority.BATCH
    assert Priority.resolve("nonsense", Priority.EVALUATION) is Priority.EVALUATION
    assert Priority.resolve(None, Priority.INTERACTIVE) is Priority.INTERACTIVE


# --- SLOs and burn rates --------------------------------------------------------------------------


def tracker(clock: Clock, *, time_scale: float = 1.0) -> SloTracker:
    return SloTracker(default_slos(0.99, 0.95, 0.95, 4000), time_scale=time_scale, min_events=10, clock=clock)


def test_a_fast_burn_pages_and_a_slow_burn_files_a_ticket() -> None:
    clock = Clock()
    slo = tracker(clock)
    slo.record("availability", True, count=200)
    assert slo.evaluate() == []
    slo.record("availability", False, count=40)  # 40/240 = 16.7% errors = 16.7x a 1% budget
    (alert,) = slo.evaluate()
    assert alert.slo == "availability" and alert.severity == "page" and alert.window == "1h/5m"
    assert alert.alert_type == "error_rate" and alert.burn_short >= 14.4
    budget = slo.budget("availability")
    assert budget["total"] == 240 and budget["error_budget_remaining"] < 0

    slow = tracker(clock)
    # 4% errors spread over two days: 4x the budget, past the 3x ticket line, under the page lines.
    for hour in range(48):
        slow.record("availability", True, at=clock.now - hour * 3600, count=96)
        slow.record("availability", False, at=clock.now - hour * 3600, count=4)
    (ticket,) = slow.evaluate()
    assert ticket.severity == "ticket" and ticket.window == "1d/2h"


def test_burn_alerts_need_both_windows_and_enough_events() -> None:
    clock = Clock()
    slo = tracker(clock)
    slo.record("latency", False, count=5)
    assert slo.evaluate() == [], "too few events to page anyone"
    # An old burst: the long window still burns, the short window is clean, so it does not fire.
    slo.record("latency", False, at=clock.now - 1800, count=50)
    slo.record("latency", True, count=100)
    burn_long, _ = slo.burn_rate("latency", 3600)
    burn_short, _ = slo.burn_rate("latency", 300)
    assert burn_long > 6 and burn_short < 14.4
    assert all(a.window != "1h/5m" for a in slo.evaluate())


def test_time_scale_compresses_windows_and_state_survives_a_restart(tmp_path: Path) -> None:
    clock = Clock()
    fast = tracker(clock, time_scale=60)
    assert fast.scaled(3600) == 60 and fast.bucket_s == 1
    fast.record("faithfulness", False, count=30)
    (alert,) = fast.evaluate()
    assert alert.alert_type == "low_faithfulness"
    text = "\n".join(fast.prometheus())
    assert 'hcgraph_slo_burn_alert{slo="faithfulness",severity="page"} 1' in text
    path = tmp_path / "slo.json"
    fast.save(path)
    restored = tracker(clock, time_scale=60)
    assert restored.load(path) >= 1 and restored.counts("faithfulness", 60) == (0, 30)
    assert tracker(clock).load(path) == 0, "a different bucket size is not mixed in"


# --- rate limits ----------------------------------------------------------------------------------


def test_token_bucket_refuses_with_a_retry_after_and_refills() -> None:
    clock = Clock()
    limiter = KeyedRateLimiter(clock=clock)
    assert all(limiter.check("k", 60)[0] for _ in range(60))
    allowed, retry = limiter.check("k", 60)
    assert not allowed and retry == pytest.approx(1.0)
    clock.advance(1.0)
    assert limiter.check("k", 60)[0]
    assert limiter.check("other", 0) == (True, 0.0), "zero means unlimited"


# --- webhook --------------------------------------------------------------------------------------


def webhook_dependency() -> Dependency:
    return Dependency(
        WEBHOOK, breaker=CircuitBreaker(WEBHOOK, failure_threshold=2), timeout_s=1, max_concurrent=2
    )


async def test_webhook_posts_signed_json_without_query_text() -> None:
    received: list[httpx.Request] = []

    def handler(request: httpx.Request) -> httpx.Response:
        received.append(request)
        return httpx.Response(204)

    notifier = WebhookNotifier(
        "https://hooks.example.test/hcgraph",
        webhook_dependency(),
        secret="s3cret",
        environment="test",
        transport=httpx.MockTransport(handler),
    )
    notifier.notify("incident.open", {"incident_id": "inc-1", "alert_type": "error_rate"})
    await notifier.drain()
    (request,) = received
    body = request.content
    expected = hmac.new(b"s3cret", body, hashlib.sha256).hexdigest()
    assert request.headers["X-HCGraph-Signature"] == f"sha256={expected}"
    payload = json.loads(body)
    assert payload["event"] == "incident.open" and payload["detail"]["incident_id"] == "inc-1"
    assert set(payload) == {"event", "at", "service", "environment", "detail"}
    assert notifier.describe()["sent"] == 1
    await notifier.close()


async def test_a_dead_webhook_receiver_trips_its_own_breaker_and_never_raises() -> None:
    calls = 0

    def handler(request: httpx.Request) -> httpx.Response:
        nonlocal calls
        calls += 1
        return httpx.Response(500)

    dep = webhook_dependency()
    notifier = WebhookNotifier("http://127.0.0.1:9/hook", dep, transport=httpx.MockTransport(handler))
    for _ in range(4):
        assert await notifier.send("slo.burn", {"slo": "latency"}) is False
    assert calls == 2 and dep.breaker.current() is BreakerState.OPEN and notifier.failed == 4
    await notifier.close()
    off = WebhookNotifier(None, webhook_dependency())
    off.notify("incident.open", {})
    assert not off.enabled and await off.send("x", {}) is False
    with pytest.raises(ValueError, match="http or https"):
        WebhookNotifier("file:///etc/passwd", webhook_dependency())


# --- OpenTelemetry GenAI spans --------------------------------------------------------------------


def test_llm_and_tool_spans_carry_gen_ai_attributes_and_no_content() -> None:
    exporter = InMemorySpanExporter()
    assert tracing.configure_tracing("none", span_exporter=exporter)
    try:
        with tracing.span("hcgraph.query", {"hcgraph.tenant_hash": "abc", "skip": None}):
            with tracing.llm_span("claude-opus-5-5", max_tokens=1024) as llm:
                tracing.record_usage(
                    llm, response_model="claude-opus-5-5", usage={"input": 900, "output": 120}
                )
            with tracing.tool_span("lookup_code", "terminology", model_initiated=True) as tool:
                tracing.record_error(tool, TimeoutError("slow"))
        spans = {s.name: s for s in exporter.get_finished_spans()}
        assert set(spans) == {"hcgraph.query", "chat claude-opus-5-5", "execute_tool lookup_code"}
        chat = dict(spans["chat claude-opus-5-5"].attributes or {})
        assert chat["gen_ai.operation.name"] == "chat" and chat["gen_ai.provider.name"] == "anthropic"
        assert chat["gen_ai.request.model"] == "claude-opus-5-5" and chat["gen_ai.request.max_tokens"] == 1024
        assert chat["gen_ai.usage.input_tokens"] == 900 and chat["gen_ai.usage.output_tokens"] == 120
        tool_attrs = dict(spans["execute_tool lookup_code"].attributes or {})
        assert tool_attrs["gen_ai.tool.name"] == "lookup_code" and tool_attrs["error.type"] == "TimeoutError"
        assert "skip" not in dict(spans["hcgraph.query"].attributes or {})
        parent = spans["hcgraph.query"].context
        assert parent is not None
        assert spans["chat claude-opus-5-5"].parent is not None
        assert spans["chat claude-opus-5-5"].parent.span_id == parent.span_id
        for item in spans.values():
            assert not any("prompt" in k or "completion" in k for k in (item.attributes or {}))
    finally:
        tracing.shutdown_tracing()
    assert not tracing.enabled()
