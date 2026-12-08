"""``CosmosTelemetryStore`` and ``HCGRAPH_TELEMETRY_SINK=cosmos``, against an in-memory fake container.

The fake keeps items by partition and answers the two query shapes the store
sends; a real Cosmos account or emulator is not needed. Covered: one item per
trace in the tenant's partition and per incident in ``system``, the in-memory
view the SRE agent and dashboards read, older traces read back from Cosmos, a
failed write that leaves memory untouched (so the Observability agent's spool
and replay neither lose nor double a trace), and the engine wiring.
"""

from __future__ import annotations

import asyncio
from collections.abc import AsyncIterator
from datetime import UTC, datetime, timedelta
from typing import Any

from hcgraph.agents.observability import ObservabilityAgent
from hcgraph.config import Settings
from hcgraph.schemas import Alert, AlertType, AnswerMode, Incident, QueryTrace, StageLatency, VersionTuple
from hcgraph.storage.cosmos_telemetry import KIND_INCIDENT, KIND_TRACE, SYSTEM_PARTITION, CosmosTelemetryStore
from hcgraph.storage.factory import build_telemetry_store
from hcgraph.storage.telemetry import LocalTelemetryStore

NOW = datetime(2026, 12, 8, 12, 0, tzinfo=UTC)


class FakeContainer:
    def __init__(self) -> None:
        self.items: dict[tuple[str, str], dict[str, Any]] = {}
        self.queries: list[tuple[str, dict[str, Any]]] = []
        self.fail = False

    async def upsert_item(self, body: dict[str, Any], **_: Any) -> dict[str, Any]:
        if self.fail:
            raise ConnectionError("cosmos unreachable")
        self.items[(body["hospital_tenant_id"], body["id"])] = body
        return body

    async def query_items(self, query: str, **kwargs: Any) -> AsyncIterator[dict[str, Any]]:
        self.queries.append((query, kwargs))
        params = {p["name"]: p["value"] for p in kwargs.get("parameters", [])}
        rows = [
            item
            for (partition, _), item in self.items.items()
            if ("partition_key" not in kwargs or partition == kwargs["partition_key"])
            and item["kind"] == params["@kind"]
            and ("@id" not in params or item["id"] == params["@id"])
            and ("@since" not in params or item["timestamp"] >= params["@since"])
            and ("@until" not in params or item["timestamp"] < params["@until"])
            and ("@mode" not in params or item["answer_mode"] == params["@mode"])
            and ("c.errors > 0" not in query or item["errors"] > 0)
        ]
        rows.sort(key=lambda r: r.get("timestamp", ""), reverse=True)
        for row in rows[: params.get("@n", len(rows))]:
            yield {"body": row["body"]}


def trace(trace_id: str, tenant: str = "hosp_alpha", minutes_ago: int = 0, **fields: Any) -> QueryTrace:
    return QueryTrace(
        trace_id=trace_id,
        timestamp=NOW - timedelta(minutes=minutes_ago),
        hospital_tenant_id=tenant,
        query_scrubbed="Is warfarin on the formulary?",
        query_hash="h" + trace_id,
        versions=VersionTuple(app="0.1.0", git_sha="abc"),
        answer_mode=fields.pop("answer_mode", AnswerMode.LLM_PRIMARY),
        latency_ms=StageLatency(total=120.0),
        **fields,
    )


def store(container: FakeContainer, max_traces: int = 100) -> CosmosTelemetryStore:
    async def opener() -> tuple[None, FakeContainer]:
        return None, container

    return CosmosTelemetryStore(opener, max_traces=max_traces)


async def test_traces_and_incidents_land_in_their_partitions() -> None:
    container = FakeContainer()
    sink = store(container)
    await sink.write_traces([trace("t1"), trace("t2", "hosp_beta", errors=["llm:timeout"])])
    assert set(container.items) == {("hosp_alpha", "t1"), ("hosp_beta", "t2")}
    item = container.items[("hosp_beta", "t2")]
    assert item["kind"] == KIND_TRACE and item["errors"] == 1 and item["latency_ms"] == 120.0
    assert QueryTrace.model_validate(item["body"]) == await sink.get_trace("t2")
    assert "warfarin" in item["body"]["query_scrubbed"] and "query_raw" not in item["body"]

    incident = Incident(
        incident_id="inc-1",
        alert=Alert(
            alert_id="a1", type=AlertType.LATENCY_SPIKE, message="p95 high", sample=sink.rollups.health(60)
        ),
    )
    await sink.write_incident(incident)
    assert container.items[(SYSTEM_PARTITION, "inc-1")]["kind"] == KIND_INCIDENT
    assert await sink.get_incident("inc-1") == incident
    assert [i.incident_id for i in await sink.list_incidents()] == ["inc-1"]


async def test_old_traces_are_read_back_from_cosmos() -> None:
    container = FakeContainer()
    sink = store(container, max_traces=2)
    await sink.write_traces([trace(f"t{i}", minutes_ago=10 - i) for i in range(6)])
    # Memory holds the newest two; the rest are only in Cosmos.
    assert {t.trace_id for t in sink._traces} == {"t4", "t5"}
    assert await sink.get_trace("t0") is not None

    window = await sink.query_traces(hospital_tenant_id="hosp_alpha", since=NOW - timedelta(minutes=30))
    assert [t.trace_id for t in window] == ["t5", "t4", "t3", "t2", "t1", "t0"]
    assert container.queries[-1][1]["partition_key"] == "hosp_alpha"
    assert await sink.query_traces(hospital_tenant_id="hosp_beta", since=NOW - timedelta(minutes=30)) == []

    # A window memory covers is answered without a Cosmos query.
    queries = len(container.queries)
    recent = await sink.query_traces(since=NOW - timedelta(minutes=5, seconds=30))
    assert [t.trace_id for t in recent] == ["t5"]
    assert len(container.queries) == queries


async def test_a_failed_write_keeps_memory_clean_and_the_agent_spools_and_replays(
    isolated_settings: Settings,
) -> None:
    container = FakeContainer()
    sink = store(container)
    agent = ObservabilityAgent(sink, isolated_settings)
    container.fail = True
    assert not await agent.write([trace("t1")])
    assert await sink.get_trace("t1") is None and agent.spooled == 1 and agent.spool_files()

    container.fail = False
    assert await agent.write([trace("t2")])
    assert {key[1] for key in container.items} == {"t1", "t2"}
    assert agent.replayed == 1 and not agent.spool_files()
    assert len(sink._traces) == 2


async def test_the_setting_selects_the_sink(isolated_settings: Settings) -> None:
    local = build_telemetry_store(isolated_settings)
    assert type(local) is LocalTelemetryStore
    cosmos = build_telemetry_store(isolated_settings.model_copy(update={"telemetry_sink": "cosmos"}))
    assert isinstance(cosmos, CosmosTelemetryStore)
    await cosmos.close()  # never opened: nothing to release, and no connection was attempted
    await asyncio.sleep(0)
