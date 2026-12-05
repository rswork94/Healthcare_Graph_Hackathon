"""``mcp-telemetry-store``: metrics, traces and incidents for the RCA agent and operators.

An operator key over HTTP sees every tenant's telemetry; an in-process call
from the RCA agent runs under the ``system`` tenant, which also sees all. Any
other tenant sees only its own traces.
"""

from __future__ import annotations

from datetime import UTC, datetime, timedelta
from typing import Any

from fastmcp import FastMCP

from hcgraph.mcp_servers.context import current_tenant
from hcgraph.storage.telemetry import METRICS, LocalTelemetryStore, json_safe, trace_digest

SERVER_NAME = "mcp-telemetry-store"
SYSTEM_TENANT = "system"


def _scope(tenant: str) -> str | None:
    return None if tenant == SYSTEM_TENANT else tenant


def query_metrics(
    telemetry: LocalTelemetryStore, tenant: str, window_s: int, metrics: list[str] | None
) -> dict[str, Any]:
    window = max(10, min(int(window_s), 6 * 3600))
    summary = telemetry.rollups.summary(window)
    wanted = [m for m in (metrics or list(METRICS)) if m in METRICS]
    result: dict[str, Any] = {"window_s": window, "metrics": {m: summary.get(m) for m in wanted}}
    if _scope(tenant) is not None:
        result["note"] = "metrics are service-wide; traces are limited to your tenant"
    series = telemetry.rollups.series(window)
    result["series"] = [
        {
            k: point[k]
            for k in (
                "t",
                "requests",
                "p95_ms",
                "cache_hit_ratio",
                "llm_429s",
                "cosmos_throttles",
                "mcp_timeouts",
                "faithfulness",
            )
        }
        for point in series[-30:]
    ]
    return json_safe(result)


async def get_traces(
    telemetry: LocalTelemetryStore,
    tenant: str,
    minutes: int,
    answer_mode: str | None,
    errors_only: bool,
    limit: int,
) -> dict[str, Any]:
    since = datetime.now(UTC) - timedelta(minutes=max(1, min(int(minutes), 24 * 60)))
    traces = await telemetry.query_traces(
        hospital_tenant_id=_scope(tenant),
        since=since,
        answer_mode=answer_mode or None,
        errors_only=errors_only,
        limit=max(1, min(int(limit), 100)),
    )
    return {"count": len(traces), "traces": [trace_digest(t) for t in traces]}


async def list_incidents(telemetry: LocalTelemetryStore, status: str | None, limit: int) -> dict[str, Any]:
    incidents = await telemetry.list_incidents(status=status or None, limit=max(1, min(int(limit), 50)))
    return {
        "count": len(incidents),
        "incidents": [
            {
                "incident_id": i.incident_id,
                "status": i.status.value,
                "alert_type": i.alert.type.value,
                "severity": i.alert.severity,
                "message": i.alert.message,
                "opened_at": i.opened_at.isoformat(),
                "root_cause": i.root_cause[:300],
            }
            for i in incidents
        ],
    }


async def get_incident(telemetry: LocalTelemetryStore, incident_id: str) -> dict[str, Any]:
    incident = await telemetry.get_incident(incident_id)
    if incident is None:
        return {"found": False, "incident_id": incident_id[:80]}
    data = incident.model_dump(mode="json")
    data["report_markdown"] = data.get("report_markdown", "")[:4000]
    return {"found": True, **data}


def build_server(telemetry: LocalTelemetryStore, auth: Any = None) -> FastMCP:
    server = FastMCP(SERVER_NAME, auth=auth)

    @server.tool(name="query_metrics")
    def _query_metrics(window_s: int = 300, metrics: list[str] | None = None) -> dict[str, Any]:
        """Service metrics over the last window_s seconds: latency percentiles (total and per stage),
        error rate, answer-mode mix, cache hit ratio, LLM 429s, Cosmos throttles, MCP timeouts,
        faithfulness, token reduction and cost, plus a 10-second series."""
        return query_metrics(telemetry, current_tenant(), window_s, metrics)

    @server.tool(name="get_traces")
    async def _get_traces(
        minutes: int = 15, answer_mode: str | None = None, errors_only: bool = False, limit: int = 20
    ) -> dict[str, Any]:
        """Recent per-query traces (no query text): stage latencies, answer mode, breaker state,
        cache hits, faithfulness, loop counts, versions and errors."""
        return await get_traces(telemetry, current_tenant(), minutes, answer_mode, errors_only, limit)

    @server.tool(name="list_incidents")
    async def _list_incidents(status: str | None = None, limit: int = 10) -> dict[str, Any]:
        """Incidents opened by the SRE agent, newest first, optionally filtered by status."""
        current_tenant()
        return await list_incidents(telemetry, status, limit)

    @server.tool(name="get_incident")
    async def _get_incident(incident_id: str) -> dict[str, Any]:
        """One incident with its alert, health sample, root cause, remediation and report."""
        current_tenant()
        return await get_incident(telemetry, incident_id)

    return server
