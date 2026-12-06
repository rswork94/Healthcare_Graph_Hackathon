"""The ops graph: the SRE health check and, on an alert, the RCA subgraph.

    sre_health_check --(new alert)--> open_incident -> rca (collect_evidence -> correlate
                     |                                     -> hypothesize -> write_report)
                     +--(no new alert)--> update_incidents

A background task runs it every ``sre_tick_s`` seconds. One new incident is
opened per tick at most (the most severe new alert type); an alert type that
already has an open incident adds no second one.

Besides the rolling health sample, the SRE agent sees two more alert sources
(M11): SLO burn-rate alerts (a page-level burn is a ``warning`` that can move
the ladder; a ticket-level burn is ``info`` and only opens an incident) and
dependency circuit breakers that are open.

Incidents follow the lifecycle in ``hcgraph.agents.lifecycle``: mitigated once
their alert has been quiet for three checks, reopened if it comes back, and
resolved only when recovery is verified (the alert's signal is clean, no
breaker of its dependency is open and the ladder is normal). An operator
reviews a resolved incident. A new incident also gets the risky remediations
of its alert type as dry-run proposals that wait for an operator's approval.
"""

from __future__ import annotations

import contextlib
import logging
import time
import uuid
from typing import TYPE_CHECKING, Any

from langgraph.graph import END, START, StateGraph
from langgraph.graph.state import CompiledStateGraph

from hcgraph.agents import rca
from hcgraph.agents.lifecycle import TransitionError
from hcgraph.agents.remediation import AGENT, ApprovalError, proposals_for
from hcgraph.agents.sre import new_incident
from hcgraph.graph.state import OpsState
from hcgraph.logsetup import log
from hcgraph.mcp_servers.context import tenant_scope
from hcgraph.mcp_servers.hub import TELEMETRY
from hcgraph.mcp_servers.telemetry_store import SYSTEM_TENANT
from hcgraph.reliability.breaker import BreakerState as DependencyState
from hcgraph.reliability.dependency import CACHE, EMBEDDING, GRAPH_STORE, LLM, TELEMETRY_SINK
from hcgraph.schemas import Alert, AlertType, BreakerState, HealthSample, Incident, IncidentStatus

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
#: Seconds between two webhook notifications of the same SLO burn.
BURN_NOTIFY_EVERY_S = 900.0

#: An open dependency breaker as an alert: its type and whether it may move the ladder.
#: ``info`` opens an incident only: the dependency's fallback already keeps answers flowing.
DEPENDENCY_ALERTS: dict[str, tuple[AlertType, str]] = {
    LLM: (AlertType.LLM_RATE_LIMIT, "warning"),
    GRAPH_STORE: (AlertType.COSMOS_THROTTLE, "warning"),
    EMBEDDING: (AlertType.ERROR_RATE, "warning"),
    CACHE: (AlertType.ERROR_RATE, "info"),
    TELEMETRY_SINK: (AlertType.ERROR_RATE, "info"),
}

logger = logging.getLogger(__name__)


def _alert(kind: AlertType, severity: str, message: str, sample: HealthSample) -> Alert:
    return Alert(
        alert_id=f"al-{uuid.uuid4().hex[:12]}", type=kind, severity=severity, message=message, sample=sample
    )


def build_ops_graph(engine: QueryEngine) -> CompiledStateGraph[Any, Any, Any, Any]:
    rt = engine

    def extra_alerts(sample: HealthSample, now: float) -> list[Alert]:
        """SLO burn-rate alerts and open dependency breakers, as SRE alerts."""
        out: list[Alert] = []
        for burn in rt.slo.evaluate(now):
            severity = "warning" if burn.severity == "page" else "info"
            out.append(_alert(AlertType(burn.alert_type), severity, burn.message, sample))
            key = (burn.slo, burn.window)
            if now - rt.burn_notified.get(key, 0.0) >= BURN_NOTIFY_EVERY_S:
                rt.burn_notified[key] = now
                rt.add_event("slo", burn.message)
                rt.notify(
                    "slo.burn",
                    {
                        "slo": burn.slo,
                        "window": burn.window,
                        "severity": burn.severity,
                        "burn_long": round(burn.burn_long, 2),
                        "burn_short": round(burn.burn_short, 2),
                    },
                )
        for dependency in rt.deps:
            if dependency.breaker.current() is not DependencyState.OPEN:
                continue
            if dependency.name.startswith("mcp:"):
                kind, severity = AlertType.MCP_TIMEOUT, "info"
            elif dependency.name in DEPENDENCY_ALERTS:
                kind, severity = DEPENDENCY_ALERTS[dependency.name]
            else:
                continue  # the webhook's own breaker raises no alert (it would page about itself)
            message = f"dependency {dependency.name}: circuit breaker open ({dependency.breaker.last_error})"
            out.append(_alert(kind, severity, message, sample))
        return out

    async def sre_health_check(state: OpsState) -> dict[str, Any]:
        sample = rt.telemetry.rollups.health(rt.settings.sre_window_s, in_flight=rt.observability.in_flight)
        alerts, transition = rt.sre.tick(sample, extra_alerts(sample, time.time()))
        if transition:
            rt.add_event("ladder", transition)
            rt.notify("ladder.transition", {"transition": transition, "state": rt.sre.state.state.value})
        open_types = {
            i.alert.type for i in rt.open_incidents.values() if i.incident_id not in rt.inherited_incidents
        }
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
            if incident.incident_id in rt.inherited_incidents:
                # Left open by an earlier process: its alert history is gone with it, so it is
                # resolved once recovery is verified on this process's window (it stays otherwise).
                if rt.sre.state.state is BreakerState.NORMAL:
                    with contextlib.suppress(TransitionError):
                        await rt.transition_incident(
                            incident,
                            IncidentStatus.RESOLVED,
                            actor=AGENT,
                            note="left open by an earlier run; recovery verified after the restart",
                        )
                continue
            quiet = rt.quiet_ticks.get(incident.incident_id, 0)
            quiet = 0 if incident.alert.type in active else quiet + 1
            rt.quiet_ticks[incident.incident_id] = quiet
            if incident.status is IncidentStatus.OPEN and quiet >= QUIET_TICKS_TO_MITIGATE:
                await rt.transition_incident(
                    incident, IncidentStatus.MITIGATED, actor=AGENT, note=f"alert quiet for {quiet} checks"
                )
            elif incident.status is IncidentStatus.MITIGATED and quiet == 0:
                await rt.transition_incident(
                    incident, IncidentStatus.OPEN, actor=AGENT, note="the alert came back"
                )
            if (
                incident.status is IncidentStatus.MITIGATED
                and rt.sre.state.state is BreakerState.NORMAL
                and quiet >= 2 * QUIET_TICKS_TO_MITIGATE
            ):
                # Not recovered yet: the incident stays mitigated, the checks are in rt.recovery_checks.
                with contextlib.suppress(TransitionError):
                    await rt.transition_incident(
                        incident,
                        IncidentStatus.RESOLVED,
                        actor=AGENT,
                        note="recovery verified by the SRE agent",
                    )
        return {}

    async def open_incident(state: OpsState) -> dict[str, Any]:
        incident = state["incident"]
        assert incident is not None
        rt.open_incidents[incident.incident_id] = incident
        rt.incident_lifecycle.opened(incident)
        await rt.telemetry.write_incident(incident)
        rt.add_event("incident", f"{incident.incident_id} opened for {incident.alert.type.value}")
        rt.notify(
            "incident.open",
            {
                "incident_id": incident.incident_id,
                "alert_type": incident.alert.type.value,
                "severity": incident.alert.severity,
            },
        )
        for action, params, rationale in proposals_for(incident.alert.type.value):
            try:
                proposal = rt.remediations.propose(
                    action, params, rationale=rationale, incident_id=incident.incident_id
                )
            except ApprovalError as exc:
                log(logger, logging.WARNING, "remediation not proposed", action=action, error=str(exc))
                continue
            rt.audit_event(
                "remediation.proposed",
                proposal.proposal_id,
                remediation=action,
                incident=incident.incident_id,
            )
            rt.add_event(
                "remediation", f"{proposal.proposal_id} proposed: {action} (dry run, needs approval)"
            )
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
