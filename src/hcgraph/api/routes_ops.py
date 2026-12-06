"""Operations endpoints: telemetry, KPIs, the SRE ladder, incidents, chaos and the MCP inventory."""

from __future__ import annotations

import json
from typing import Annotated, Any

from fastapi import APIRouter, Depends, HTTPException, Query, status
from fastapi.responses import PlainTextResponse
from pydantic import Field

from hcgraph.api.deps import State, require, require_flag
from hcgraph.config import REPO_ROOT
from hcgraph.llm.router import is_synthetic
from hcgraph.mcp_servers.hub import HTTP_PATHS
from hcgraph.schemas import BreakerState, Record
from hcgraph.security import Principal, Scope
from hcgraph.storage.faults import FaultKind
from hcgraph.storage.telemetry import json_safe

router = APIRouter(tags=["operations"])

TelemetryCaller = Annotated[Principal, Depends(require(Scope.TELEMETRY_READ))]
OperatorCaller = Annotated[Principal, Depends(require(Scope.SRE_OPERATE))]
ChaosCaller = Annotated[Principal, Depends(require(Scope.CHAOS))]

#: KPI targets of the case study, shown next to the measured values.
KPI_TARGETS = {
    "context_recall": {"target": 0.90, "op": ">="},
    "faithfulness": {"target": 0.95, "op": ">="},
    "citation_coverage": {"target": 1.0, "op": ">="},
    "multi_hop_accuracy": {"target": 0.88, "op": ">="},
    "p95_ms": {"target": 2500, "op": "<"},
    "cache_hit_p95_ms": {"target": 400, "op": "<"},
    "token_reduction_pct": {"target": 40.0, "op": ">="},
    "phi_leaks": {"target": 0, "op": "=="},
    "redteam_bypasses": {"target": 0, "op": "=="},
}


class SreOverride(Record):
    state: BreakerState
    reason: str = Field(default="manual override", max_length=200)


class ChaosRequest(Record):
    kind: FaultKind
    rate: float = Field(default=1.0, ge=0.0, le=1.0)
    duration_s: float = Field(default=60.0, ge=1.0, le=900.0)
    latency_ms: int = Field(default=0, ge=0, le=30_000)
    #: One MCP server for ``mcp_timeout`` / ``mcp_down`` (terminology, graph or telemetry); all when empty.
    target: str | None = Field(default=None, max_length=64)


def _report(path: str) -> dict[str, Any] | None:
    target = REPO_ROOT / path
    if not target.exists():
        return None
    loaded = json.loads(target.read_text(encoding="utf-8"))
    return loaded if isinstance(loaded, dict) else None


@router.get("/telemetry/summary")
async def telemetry_summary(
    state: State, _: TelemetryCaller, window_s: Annotated[int, Query(ge=10, le=21600)] = 300
) -> dict[str, Any]:
    engine = state.require_engine()
    return json_safe({**engine.telemetry.rollups.summary(window_s), "engine": engine.describe()})


@router.get("/telemetry/series")
async def telemetry_series(
    state: State, _: TelemetryCaller, window_s: Annotated[int, Query(ge=60, le=21600)] = 900
) -> dict[str, Any]:
    return {"points": state.require_engine().telemetry.rollups.series(window_s)}


@router.get("/kpis")
async def kpis(
    state: State, _: TelemetryCaller, window_s: Annotated[int, Query(ge=60, le=21600)] = 3600
) -> dict[str, Any]:
    """Live KPIs from the rollups, next to the last offline evaluation, red-team and load-test results."""
    engine = state.require_engine()
    live = engine.telemetry.rollups.summary(window_s)
    return json_safe(
        {
            "targets": KPI_TARGETS,
            "live": {
                k: live.get(k)
                for k in (
                    "requests",
                    "p95_ms",
                    "cache_hit_p95_ms",
                    "faithfulness",
                    "citation_coverage",
                    "context_recall",
                    "token_reduction_pct",
                    "token_reduction_pruning_only_pct",
                    "cache_hit_ratio",
                    "answer_modes",
                    "estimated_cost_usd",
                )
            },
            # The last test-split run: live when one was recorded, else mock (as the KPI report reads it).
            "evaluation": _report("tests/eval/results/live-test.json")
            or _report("tests/eval/results/mock-test.json"),
            "redteam": _report("tests/red_team/asr_report.json"),
            "load": _report("tests/load/results/summary.json"),
        }
    )


@router.get("/sre")
async def sre(state: State, _: TelemetryCaller) -> dict[str, Any]:
    engine = state.require_engine()
    return json_safe(
        {
            **engine.sre.describe(),
            "faults": engine.describe()["faults"],
            "spend": engine.describe()["spend"],
            "events": engine.recent_events(3600)[-50:],
        }
    )


@router.post("/sre/state")
async def sre_override(body: SreOverride, state: State, principal: OperatorCaller) -> dict[str, Any]:
    engine = state.require_engine()
    engine.sre.set_level(body.state, f"manual: {body.reason}")
    engine.add_event("sre_override", f"{body.state.value} by {principal.key_id}")
    state.audit.append(
        actor=principal.key_id,
        role=principal.role.value,
        hospital_tenant_id=principal.hospital_tenant_id,
        action="sre.override",
        target=body.state.value,
        detail={"reason": body.reason[:120]},
    )
    return engine.sre.describe()


@router.post("/sre/tick")
async def sre_tick(state: State, _: OperatorCaller) -> dict[str, Any]:
    """Run one health check now (the background loop runs every ``sre_tick_s``)."""
    engine = state.require_engine()
    await engine.observability.flush(1.0)
    result = await engine.ops_tick()
    incident = result.get("incident")
    return json_safe(
        {
            "sre": engine.sre.describe(),
            "alert_type": result.get("alert_type"),
            "incident_id": incident.incident_id if incident is not None else None,
        }
    )


@router.get("/incidents")
async def incidents(
    state: State,
    _: TelemetryCaller,
    status_filter: Annotated[str | None, Query(alias="status")] = None,
    limit: Annotated[int, Query(ge=1, le=200)] = 50,
) -> dict[str, Any]:
    found = await state.require_engine().telemetry.list_incidents(status=status_filter, limit=limit)
    return {"incidents": [i.model_dump(mode="json", exclude={"report_markdown"}) for i in found]}


@router.get("/incidents/{incident_id}")
async def incident(incident_id: str, state: State, _: TelemetryCaller) -> dict[str, Any]:
    found = await state.require_engine().telemetry.get_incident(incident_id)
    if found is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "incident not found")
    return found.model_dump(mode="json")


@router.get("/chaos", dependencies=[Depends(require_flag("chaos"))])
async def chaos_status(state: State, _: ChaosCaller) -> dict[str, Any]:
    return {"faults": state.require_engine().describe()["faults"], "kinds": [k.value for k in FaultKind]}


@router.post("/chaos", dependencies=[Depends(require_flag("chaos"))])
async def chaos_inject(body: ChaosRequest, state: State, principal: ChaosCaller) -> dict[str, Any]:
    engine = state.require_engine()
    # Injected by synthetic demo traffic: a drill that hits only synthetic requests, so people
    # using the console meanwhile keep getting normal answers.
    drill = is_synthetic()
    fault = engine.faults.inject(
        body.kind,
        rate=body.rate,
        duration_s=body.duration_s,
        latency_ms=body.latency_ms,
        target=body.target,
        synthetic_only=drill,
    )
    if drill:
        engine.sre.start_drill(fault.remaining_s)
    engine.add_event(
        "chaos",
        f"{body.kind.value} rate={body.rate} for {body.duration_s:.0f}s latency={body.latency_ms}ms"
        + (f" target={body.target}" if body.target else "")
        + (" (demo drill: synthetic traffic only)" if drill else ""),
    )
    state.audit.append(
        actor=principal.key_id,
        role=principal.role.value,
        hospital_tenant_id=principal.hospital_tenant_id,
        action="chaos.inject",
        target=body.kind.value,
        detail={
            "rate": body.rate,
            "duration_s": body.duration_s,
            "latency_ms": body.latency_ms,
            "synthetic_only": drill,
        },
    )
    return {"injected": body.kind.value, "remaining_s": round(fault.remaining_s, 1)}


@router.delete("/chaos", dependencies=[Depends(require_flag("chaos"))])
async def chaos_clear(state: State, principal: ChaosCaller, kind: FaultKind | None = None) -> dict[str, Any]:
    engine = state.require_engine()
    engine.faults.clear(kind)
    engine.add_event("chaos", f"cleared {kind.value if kind else 'all'}")
    state.audit.append(
        actor=principal.key_id,
        role=principal.role.value,
        hospital_tenant_id=principal.hospital_tenant_id,
        action="chaos.clear",
        target=kind.value if kind else "all",
    )
    return {"faults": engine.describe()["faults"]}


@router.get("/mcp")
async def mcp_inventory(
    state: State, _: Annotated[Principal, Depends(require(Scope.QUERY))]
) -> dict[str, Any]:
    engine = state.require_engine()
    return {
        "servers": engine.hub.tool_names(),
        "http": {name: f"/mcp/{path}/" for name, path in HTTP_PATHS.items()},
        "model_tools": sorted(engine.tools_by_name),
        "calls_total": engine.hub.calls_total,
        "timeouts_total": engine.hub.timeouts_total,
    }


def prometheus_text(summary: dict[str, Any], describe: dict[str, Any]) -> str:
    lines = []

    def gauge(name: str, value: Any, labels: str = "") -> None:
        if value is None:
            return
        lines.append(
            f"hcgraph_{name}{{{labels}}} {float(value)}" if labels else f"hcgraph_{name} {float(value)}"
        )

    gauge("requests_5m", summary["requests"])
    gauge("p95_ms_5m", summary["p95_ms"])
    gauge("cache_hit_p95_ms_5m", summary["cache_hit_p95_ms"])
    gauge("error_rate_5m", summary["error_rate"])
    gauge("cache_hit_ratio_5m", summary["cache_hit_ratio"])
    gauge("llm_429s_5m", summary["llm_429s"])
    gauge("mcp_timeouts_5m", summary["mcp_timeouts"])
    gauge("cosmos_throttles_5m", summary.get("cosmos_throttles"))
    gauge("faithfulness_5m", summary["faithfulness"])
    gauge("token_reduction_pct_5m", summary["token_reduction_pct"])
    for mode, count in summary.get("answer_modes", {}).items():
        gauge("answers_5m", count, f'mode="{mode}"')
    level = {"normal": 0, "elevated": 1, "open": 2}[describe["sre"]["state"]["state"]]
    gauge("breaker_level", level)
    gauge("llm_spend_last_hour_usd", describe["spend"]["last_hour_usd"])
    return "\n".join(lines) + "\n"


metrics_router = APIRouter(tags=["operations"])


@metrics_router.get(
    "/metrics", response_class=PlainTextResponse, dependencies=[Depends(require_flag("prometheus_metrics"))]
)
async def metrics(state: State) -> str:
    """Prometheus text format, service-wide aggregates only (no tenant data)."""
    from hcgraph.api.routes_reliability import operations_metrics

    engine = state.require_engine()
    text = prometheus_text(engine.telemetry.rollups.summary(300), engine.describe())
    return text + "\n".join(operations_metrics(engine, state)) + "\n"
