"""``TelemetryStore`` on Azure Cosmos DB: the Observability agent's durable trace and incident sink.

``HCGRAPH_TELEMETRY_SINK=cosmos`` selects it. It keeps everything the local
store keeps in memory (the rollups the SRE agent reads, the recent traces the
dashboards and ``mcp-telemetry-store`` read) and writes each trace and incident
as one item to a Cosmos container instead of to files:

    {"id": "<trace_id>", "hospital_tenant_id": ..., "kind": "trace", "timestamp": ...,
     "answer_mode": ..., "latency_ms": ..., "errors": n, "body": {<QueryTrace>}}

The partition key is the tenant (``/hospital_tenant_id``), as in the graph
container, so a tenant's traces are read with a single-partition query;
incidents are operational and live in the ``system`` partition. Items expire
after ``telemetry_ttl_days`` through the container's default TTL. Traces hold
scrubbed text and hashes only (``QueryTrace``), so nothing written here is PHI.

A failed write raises; the Observability agent then spools the batch to disk
and replays it once Cosmos answers again (the ``telemetry_sink`` dependency).
Older traces than those held in memory are read back from Cosmos.
"""

from __future__ import annotations

import asyncio
import logging
from collections.abc import AsyncIterator, Awaitable, Callable, Sequence
from datetime import datetime
from typing import Any, Protocol, cast

from hcgraph.logsetup import log
from hcgraph.schemas import Incident, QueryTrace
from hcgraph.storage.telemetry import LocalTelemetryStore

logger = logging.getLogger(__name__)

PARTITION_KEY_PATH = "/hospital_tenant_id"
SYSTEM_PARTITION = "system"
KIND_TRACE = "trace"
KIND_INCIDENT = "incident"
#: Upper bound on writes in flight for one batch.
MAX_CONCURRENCY = 16


class TelemetryContainer(Protocol):
    """The part of ``azure.cosmos.aio.ContainerProxy`` this store uses (a fake implements it in tests)."""

    async def upsert_item(self, body: dict[str, Any], **kwargs: Any) -> dict[str, Any]: ...

    def query_items(self, query: str, **kwargs: Any) -> AsyncIterator[dict[str, Any]]: ...


def trace_item(trace: QueryTrace) -> dict[str, Any]:
    return {
        "id": trace.trace_id,
        "hospital_tenant_id": trace.hospital_tenant_id,
        "kind": KIND_TRACE,
        "timestamp": trace.timestamp.isoformat(),
        "answer_mode": trace.answer_mode.value,
        "latency_ms": trace.latency_ms.total,
        "errors": len(trace.errors),
        "body": trace.model_dump(mode="json"),
    }


def incident_item(incident: Incident) -> dict[str, Any]:
    return {
        "id": incident.incident_id,
        "hospital_tenant_id": SYSTEM_PARTITION,
        "kind": KIND_INCIDENT,
        "opened_at": incident.opened_at.isoformat(),
        "status": incident.status.value,
        "body": incident.model_dump(mode="json"),
    }


async def open_container(
    endpoint: str, key: str, database: str, container: str, ttl_days: int
) -> tuple[Any, TelemetryContainer]:
    """Create (if needed) and return the client and the telemetry container."""
    from azure.cosmos import PartitionKey
    from azure.cosmos.aio import CosmosClient

    from hcgraph.storage.cosmos import sdk_logger

    client = CosmosClient(endpoint, credential=key, logger=sdk_logger)
    try:
        policy: dict[str, Any] = {
            "indexingMode": "consistent",
            "includedPaths": [{"path": "/*"}],
            "excludedPaths": [{"path": "/body/*"}, {"path": '/"_etag"/?'}],
        }
        db = await client.create_database_if_not_exists(database)
        proxy = await db.create_container_if_not_exists(
            id=container,
            partition_key=PartitionKey(path=PARTITION_KEY_PATH),
            default_ttl=ttl_days * 86_400 if ttl_days > 0 else None,
            indexing_policy=policy,
        )
    except BaseException:
        await client.close()
        raise
    return client, cast(TelemetryContainer, proxy)


class CosmosTelemetryStore(LocalTelemetryStore):
    """Traces and incidents in Cosmos DB, with the local store's in-memory view and rollups."""

    def __init__(
        self,
        opener: Callable[[], Awaitable[tuple[Any, TelemetryContainer]]],
        *,
        max_traces: int = 20_000,
    ) -> None:
        super().__init__(None, max_traces=max_traces)
        self._opener = opener
        self._client: Any = None
        self._container: TelemetryContainer | None = None
        self._open_lock = asyncio.Lock()
        self.written_items = 0

    async def _open(self) -> TelemetryContainer:
        if self._container is not None:
            return self._container
        async with self._open_lock:
            if self._container is None:
                self._client, self._container = await self._opener()
                log(logger, logging.INFO, "cosmos telemetry sink ready")
            return self._container

    async def _upsert(self, items: Sequence[dict[str, Any]]) -> None:
        container = await self._open()
        gate = asyncio.Semaphore(MAX_CONCURRENCY)

        async def one(item: dict[str, Any]) -> None:
            async with gate:
                await container.upsert_item(item)

        try:
            async with asyncio.TaskGroup() as group:
                for item in items:
                    group.create_task(one(item))
        except ExceptionGroup as failures:
            raise failures.exceptions[0] from None
        self.written_items += len(items)

    # --- TelemetryStore -------------------------------------------------------

    async def write_traces(self, traces: Sequence[QueryTrace]) -> None:
        if not traces:
            return
        # Cosmos first: a failure leaves memory untouched, so the agent's replay does not double-count.
        await self._upsert([trace_item(t) for t in traces])
        for trace in traces:
            self._remember(trace)

    async def get_trace(self, trace_id: str) -> QueryTrace | None:
        found = await super().get_trace(trace_id)
        if found is not None:
            return found
        container = await self._open()
        query = "SELECT c.body FROM c WHERE c.id = @id AND c.kind = @kind"
        parameters = [{"name": "@id", "value": trace_id}, {"name": "@kind", "value": KIND_TRACE}]
        async for row in container.query_items(query, parameters=parameters):
            return QueryTrace.model_validate(row["body"])
        return None

    async def query_traces(
        self,
        *,
        hospital_tenant_id: str | None = None,
        since: datetime | None = None,
        until: datetime | None = None,
        answer_mode: str | None = None,
        errors_only: bool = False,
        limit: int = 200,
    ) -> list[QueryTrace]:
        recent = await super().query_traces(
            hospital_tenant_id=hospital_tenant_id,
            since=since,
            until=until,
            answer_mode=answer_mode,
            errors_only=errors_only,
            limit=limit,
        )
        oldest_held = self._traces[0].timestamp if self._traces else None
        if len(recent) >= limit or since is None or (oldest_held is not None and since >= oldest_held):
            return recent
        # The window reaches back past what memory holds: read the rest from Cosmos.
        clauses = ["c.kind = @kind", "c.timestamp >= @since"]
        parameters: list[dict[str, Any]] = [
            {"name": "@kind", "value": KIND_TRACE},
            {"name": "@since", "value": since.isoformat()},
        ]
        upper = (
            min(until, oldest_held) if until is not None and oldest_held is not None else until or oldest_held
        )
        if upper is not None:
            clauses.append("c.timestamp < @until")
            parameters.append({"name": "@until", "value": upper.isoformat()})
        if answer_mode is not None:
            clauses.append("c.answer_mode = @mode")
            parameters.append({"name": "@mode", "value": answer_mode})
        if errors_only:
            clauses.append("c.errors > 0")
        # The clauses are fixed text; every value goes in as a parameter.
        query = f"SELECT TOP @n c.body FROM c WHERE {' AND '.join(clauses)} ORDER BY c.timestamp DESC"  # noqa: S608
        parameters.append({"name": "@n", "value": limit - len(recent)})
        container = await self._open()
        kwargs: dict[str, Any] = {"parameters": parameters}
        if hospital_tenant_id is not None:
            kwargs["partition_key"] = hospital_tenant_id
        older = [
            QueryTrace.model_validate(row["body"]) async for row in container.query_items(query, **kwargs)
        ]
        return recent + older

    async def write_incident(self, incident: Incident) -> None:
        await self._upsert([incident_item(incident)])
        self._incidents[incident.incident_id] = incident

    async def close(self) -> None:
        client, self._client, self._container = self._client, None, None
        if client is not None:
            await client.close()
