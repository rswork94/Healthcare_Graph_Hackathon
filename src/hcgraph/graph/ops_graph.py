"""The ops graph: the SRE health check and, on an alert, the RCA subgraph.

    sre_health_check --(new alert)--> open_incident -> rca (collect_evidence -> correlate
                     |                                     -> hypothesize -> write_report)
                     +--(no new alert)--> update_incidents

A background task runs it every ``sre_tick_s`` seconds. One new incident is
opened per tick at most (the most severe new alert type); an alert type that
already has an open incident adds no second one. Incidents are marked mitigated
once their alert has been quiet for three checks, and resolved once the ladder
is back to normal as well.
"""

from __future__ import annotations

import time
from datetime import UTC, datetime
from typing import TYPE_CHECKING, Any

from langgraph.graph import END, START, StateGraph
from langgraph.graph.state import CompiledStateGraph

from hcgraph.agents import rca
from hcgraph.agents.sre import new_incident
from hcgraph.graph.state import OpsState
from hcgraph.mcp_servers.context import tenant_scope
from hcgraph.mcp_servers.hub import TELEMETRY
from hcgraph.mcp_servers.telemetry_store import SYSTEM_TENANT
from hcgraph.schemas import Alert, AlertType, BreakerState, Incident, IncidentStatus

if TYPE_CHECKING:
    from hcgraph.graph.engine import QueryEngine

_SEVERITY_ORDER = {
    AlertType.ERROR_RATE: 5,
    AlertType.LLM_RATE_LIMIT: 4,
    AlertType.LATENCY_SPIKE: 3,
    AlertType.COSMOS_THROTTLE: 2,
    AlertType.MCP_TIMEOUT: 2,
    AlertType.LOW_FAITHFULNESS: 1,
}
QUIET_TICKS_TO_MITIGATE = 3


def build_ops_graph(engine: QueryEngine) -> CompiledStateGraph[Any, Any, Any, Any]:
    rt = engine

    async def sre_health_check(state: OpsState) -> dict[str, Any]:
        sample = rt.telemetry.rollups.health(rt.settings.sre_window_s, in_flight=rt.observability.in_flight)
        alerts, transition = rt.sre.tick(sample)
        if transition:
            rt.add_event("ladder", transition)
        open_types = {i.alert.type for i in rt.open_incidents.values()}
        fresh = sorted(
            (a for a in alerts if a.type not in open_types),
            key=lambda a: (-(a.severity == "critical"), -_SEVERITY_ORDER[a.type]),
        )
        rt.alert_types_seen = {a.type for a in alerts}
        return {
            "sample": sample,
            "sre": rt.sre.state,
            "alert_type": fresh[0].type.value if fresh else None,
            "incident": new_incident(fresh[0]) if fresh else None,
        }

    async def update_incidents(state: OpsState) -> dict[str, Any]:
        active = rt.alert_types_seen
        for incident in list(rt.open_incidents.values()):
            quiet = rt.quiet_ticks.get(incident.incident_id, 0)
            quiet = 0 if incident.alert.type in active else quiet + 1
            rt.quiet_ticks[incident.incident_id] = quiet
            changed = False
            if incident.status is IncidentStatus.OPEN and quiet >= QUIET_TICKS_TO_MITIGATE:
                incident.status = IncidentStatus.MITIGATED
                incident.mitigated_at = datetime.now(UTC)
                changed = True
            if (
                incident.status is IncidentStatus.MITIGATED
                and rt.sre.state.state is BreakerState.NORMAL
                and quiet >= 2 * QUIET_TICKS_TO_MITIGATE
            ):
                incident.status = IncidentStatus.RESOLVED
                incident.resolved_at = datetime.now(UTC)
                rt.open_incidents.pop(incident.incident_id, None)
                rt.quiet_ticks.pop(incident.incident_id, None)
                changed = True
            if changed:
                await rt.telemetry.write_incident(incident)
                rt.add_event("incident", f"{incident.incident_id} {incident.status.value}")
                if incident.status is IncidentStatus.RESOLVED:
                    # Incident learning (M9): a resolved incident becomes memory later RCAs retrieve.
                    rt.incident_memory.remember(incident)
        return {}

    async def open_incident(state: OpsState) -> dict[str, Any]:
        incident = state["incident"]
        assert incident is not None
        rt.open_incidents[incident.incident_id] = incident
        await rt.telemetry.write_incident(incident)
        rt.add_event("incident", f"{incident.incident_id} opened for {incident.alert.type.value}")
        return {}

    async def collect_evidence(state: OpsState) -> dict[str, Any]:
        incident = state["incident"]
        assert incident is not None
        window = rt.settings.sre_window_s
        now = time.time()
        calls = []
        with tenant_scope(SYSTEM_TENANT):
            metrics, call = await rt.hub.call(TELEMETRY, "query_metrics", {"window_s": max(120, window * 2)})
            calls.append(call)
            traces, call = await rt.hub.call(
                TELEMETRY, "get_traces", {"minutes": 10, "errors_only": True, "limit": 10}
            )
            calls.append(call)
            incidents, call = await rt.hub.call(TELEMETRY, "list_incidents", {"limit": 5})
            calls.append(call)
        evidence = {
            "current": rt.telemetry.rollups.summary(window, now),
            "previous": rt.telemetry.rollups.summary(window, now - window),
            "metrics": metrics,
            "traces": traces.get("traces", []),
            "incidents": incidents.get("incidents", []),
            "events": rt.recent_events(1800),
            "transitions": list(rt.sre.transitions)[-6:],
        }
        trace_ids = [t["trace_id"] for t in evidence["traces"] if "trace_id" in t][:10]
        incident.trace_ids = trace_ids
        return {"evidence": evidence, "mcp_calls": calls}

    async def correlate(state: OpsState) -> dict[str, Any]:
        incident = state["incident"]
        assert incident is not None
        findings = rca.correlate(incident.alert, _evidence(state["evidence"]))
        return {"correlations": [*findings, *rt.incident_memory.findings(incident.alert)]}

    async def hypothesize(state: OpsState) -> dict[str, Any]:
        incident = state["incident"]
        assert incident is not None
        hypothesis = rca.hypothesize(incident.alert, _evidence(state["evidence"]))
        incident.root_cause = hypothesis.root_cause
        incident.confidence = hypothesis.confidence
        incident.remediation = hypothesis.remediation
        return {"hypothesis": hypothesis.root_cause, "confidence": hypothesis.confidence}

    async def write_report(state: OpsState) -> dict[str, Any]:
        incident = state["incident"]
        assert incident is not None
        evidence = _evidence(state["evidence"])
        findings = state.get("correlations", [])
        report = await rt.rca_report_llm(incident, findings)
        if not report:
            hypothesis = rca.Hypothesis(incident.root_cause, incident.confidence, incident.remediation)
            report = rca.template_report(incident, evidence, findings, hypothesis)
        incident.report_markdown = report
        rt.open_incidents[incident.incident_id] = incident
        await rt.telemetry.write_incident(incident)
        return {"incident": incident}

    graph: StateGraph[OpsState, Any, Any, Any] = StateGraph(OpsState)
    graph.add_node("sre_health_check", sre_health_check)
    graph.add_node("update_incidents", update_incidents)
    graph.add_node("open_incident", open_incident)
    graph.add_node("collect_evidence", collect_evidence)
    graph.add_node("correlate", correlate)
    graph.add_node("hypothesize", hypothesize)
    graph.add_node("write_report", write_report)
    graph.add_edge(START, "sre_health_check")
    graph.add_edge("sre_health_check", "update_incidents")
    graph.add_conditional_edges(
        "update_incidents",
        lambda s: "rca" if s.get("incident") is not None else "done",
        {"rca": "open_incident", "done": END},
    )
    graph.add_edge("open_incident", "collect_evidence")
    graph.add_edge("collect_evidence", "correlate")
    graph.add_edge("correlate", "hypothesize")
    graph.add_edge("hypothesize", "write_report")
    graph.add_edge("write_report", END)
    return graph.compile(name="hcgraph-ops")


def _evidence(data: dict[str, Any]) -> rca.Evidence:
    return rca.Evidence(
        current=data.get("current", {}),
        previous=data.get("previous", {}),
        metrics=data.get("metrics", {}),
        traces=data.get("traces", []),
        incidents=data.get("incidents", []),
        events=data.get("events", []),
        transitions=data.get("transitions", []),
    )


def incident_for(alert: Alert) -> Incident:
    return new_incident(alert)
