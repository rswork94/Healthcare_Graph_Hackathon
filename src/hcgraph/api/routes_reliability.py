"""Reliability endpoints (M11): SLOs, dependencies, draining, the incident lifecycle,
remediation approval, tenant usage and the repeated-attack flags.

Risky remediation (flush the cache, roll the graph back, change routing) is
never executed by the SRE agent: it proposes a dry run, and an operator
approves it here. A proposal made by an operator needs a second operator.
"""

from __future__ import annotations

from typing import TYPE_CHECKING, Annotated, Any, Literal

from fastapi import APIRouter, Depends, HTTPException, Query, status
from pydantic import Field

from hcgraph.agents.lifecycle import TransitionError
from hcgraph.agents.remediation import ApprovalError, to_json
from hcgraph.api.deps import AppState, State, require, sees_all_tenants
from hcgraph.reliability.slo import BURN_WINDOWS
from hcgraph.schemas import Incident, IncidentStatus, Record
from hcgraph.security import Principal, Scope
from hcgraph.storage.telemetry import json_safe

if TYPE_CHECKING:
    from hcgraph.graph.engine import QueryEngine

router = APIRouter(tags=["reliability"])

TelemetryCaller = Annotated[Principal, Depends(require(Scope.TELEMETRY_READ))]
OperatorCaller = Annotated[Principal, Depends(require(Scope.SRE_OPERATE))]


class TransitionRequest(Record):
    to: IncidentStatus
    note: str = Field(default="", max_length=2000)


class RemediationRequest(Record):
    action: Literal["flush_cache", "rollback_graph", "change_routing"]
    params: dict[str, Any] = Field(default_factory=dict)
    rationale: str = Field(min_length=3, max_length=500)
    incident_id: str | None = Field(default=None, max_length=64)


class DecisionRequest(Record):
    note: str = Field(default="", max_length=500)


class DrainRequest(Record):
    timeout_s: float = Field(default=20.0, ge=0.0, le=300.0)


def _audit(state: AppState, principal: Principal, action: str, target: str, **detail: Any) -> None:
    state.audit.append(
        actor=principal.key_id,
        role=principal.role.value,
        hospital_tenant_id=principal.hospital_tenant_id,
        action=action,
        target=target,
        detail=detail or None,
    )


def _remediation_params(body: RemediationRequest) -> dict[str, Any]:
    """Only the parameters each action understands, checked."""
    params = body.params
    if body.action in {"flush_cache", "rollback_graph"}:
        unknown = set(params) - {"tenant"}
        tenant = params.get("tenant")
        if unknown or (tenant is not None and not isinstance(tenant, str)):
            raise HTTPException(status.HTTP_422_UNPROCESSABLE_CONTENT, "params: only 'tenant' (a string)")
        return {"tenant": tenant}
    unknown = set(params) - {"mode", "duration_s"}
    mode = params.get("mode", "fallback")
    duration = params.get("duration_s", 900)
    if (
        unknown
        or mode not in {"fallback", "extractive"}
        or not isinstance(duration, int)
        or not 60 <= duration <= 3600
    ):
        raise HTTPException(
            status.HTTP_422_UNPROCESSABLE_CONTENT,
            "params: mode 'fallback' or 'extractive', duration_s an integer from 60 to 3600",
        )
    return {"mode": mode, "duration_s": duration}


# --- SLOs and dependencies ---------------------------------------------------------


@router.get("/slo")
async def slo(state: State, _: TelemetryCaller) -> dict[str, Any]:
    """Each SLO's error budget and burn rates, the burn alerts firing, and the alert windows."""
    engine = state.require_engine()
    return json_safe(
        {
            **engine.slo.describe(),
            "windows": [
                {"window": w.label, "burn_rate_factor": w.factor, "severity": w.severity}
                for w in BURN_WINDOWS
            ],
        }
    )


@router.get("/dependencies")
async def dependencies(state: State, _: TelemetryCaller) -> dict[str, Any]:
    """Breaker state, pool use, timeouts and fallbacks of every dependency; shedding and readiness."""
    engine = state.require_engine()
    return json_safe(
        {
            "dependencies": engine.deps.describe(),
            "mcp": engine.hub.describe(),
            "shedder": engine.shedder.describe(),
            "singleflight": engine.flights.stats(),
            "readiness": engine.readiness(),
            "webhook": engine.notifier.describe(),
        }
    )


# --- draining and warm-up --------------------------------------------------------------


@router.post("/ops/drain")
async def drain(body: DrainRequest, state: State, principal: OperatorCaller) -> dict[str, Any]:
    """Graceful drain before a restart: ``/readyz`` turns 503, new queries get 503, in-flight ones finish."""
    engine = state.require_engine()
    left = await engine.drain(body.timeout_s)
    _audit(state, principal, "ops.drain", "engine", in_flight_left=left)
    return {"draining": True, "in_flight_left": left}


@router.post("/ops/resume")
async def resume(state: State, principal: OperatorCaller) -> dict[str, Any]:
    engine = state.require_engine()
    engine.draining = False
    engine.add_event("drain", f"resumed by {principal.key_id}")
    _audit(state, principal, "ops.resume", "engine")
    return {"draining": False, "readiness": engine.readiness()}


@router.post("/ops/warmup")
async def warmup(state: State, principal: OperatorCaller) -> dict[str, Any]:
    """Run the cache warm-up again (retrieval only; no model call, no cost)."""
    engine = state.require_engine()
    result = await engine.warm_up()
    _audit(state, principal, "ops.warmup", "cache", warmed=result.get("warmed", 0))
    return result


# --- incident lifecycle ------------------------------------------------------------------


async def _incident(engine: QueryEngine, incident_id: str) -> Incident:
    found = engine.open_incidents.get(incident_id) or await engine.telemetry.get_incident(incident_id)
    if found is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "incident not found")
    return found


@router.get("/incidents/{incident_id}/lifecycle")
async def incident_lifecycle(incident_id: str, state: State, _: TelemetryCaller) -> dict[str, Any]:
    engine = state.require_engine()
    incident = await _incident(engine, incident_id)
    return json_safe(
        {
            "incident_id": incident_id,
            "status": incident.status.value,
            "history": engine.incident_lifecycle.history(incident_id),
            "recovery_checks": engine.recovery_checks.get(incident_id),
            "remediations": [
                to_json(p) for p in engine.remediations.proposals(limit=200) if p.incident_id == incident_id
            ],
        }
    )


@router.post("/incidents/{incident_id}/transition")
async def incident_transition(
    incident_id: str, body: TransitionRequest, state: State, principal: OperatorCaller
) -> dict[str, Any]:
    """Move an incident: mitigate, resolve (only with recovery verified) or review (a note is required)."""
    engine = state.require_engine()
    incident = await _incident(engine, incident_id)
    try:
        event = await engine.transition_incident(incident, body.to, actor=principal.key_id, note=body.note)
    except TransitionError as exc:
        raise HTTPException(
            status.HTTP_409_CONFLICT, {"detail": str(exc), "checks": json_safe(exc.checks)}
        ) from exc
    _audit(state, principal, f"incident.{body.to.value}", incident_id)
    return json_safe({"incident_id": incident_id, "status": incident.status.value, "event": event})


# --- remediation: dry run, then human approval ----------------------------------------------


@router.get("/remediations")
async def remediations(
    state: State,
    _: TelemetryCaller,
    status_filter: Annotated[
        Literal["proposed", "rejected", "executed", "failed"] | None, Query(alias="status")
    ] = None,
    limit: Annotated[int, Query(ge=1, le=200)] = 50,
) -> dict[str, Any]:
    engine = state.require_engine()
    return {"remediations": [to_json(p) for p in engine.remediations.proposals(status_filter, limit)]}


@router.post("/remediations", status_code=status.HTTP_201_CREATED)
async def propose_remediation(
    body: RemediationRequest, state: State, principal: OperatorCaller
) -> dict[str, Any]:
    """An operator's proposal: the dry run is returned; another operator must approve it."""
    engine = state.require_engine()
    try:
        proposal = engine.remediations.propose(
            body.action,
            _remediation_params(body),
            rationale=body.rationale,
            incident_id=body.incident_id,
            proposed_by=principal.key_id,
        )
    except ApprovalError as exc:
        raise HTTPException(status.HTTP_409_CONFLICT, str(exc)) from exc
    _audit(state, principal, "remediation.proposed", proposal.proposal_id, remediation=body.action)
    return to_json(proposal)


@router.post("/remediations/{proposal_id}/approve")
async def approve_remediation(
    proposal_id: str, body: DecisionRequest, state: State, principal: OperatorCaller
) -> dict[str, Any]:
    engine = state.require_engine()
    try:
        done = await engine.remediations.approve(proposal_id, approved_by=principal.key_id, note=body.note)
    except ApprovalError as exc:
        raise HTTPException(status.HTTP_409_CONFLICT, str(exc)) from exc
    except KeyError as exc:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "remediation not found") from exc
    _audit(
        state, principal, "remediation.approved", proposal_id, remediation=done.action, outcome=done.status
    )
    engine.notify(
        "remediation.executed",
        {"proposal_id": proposal_id, "action": done.action, "status": done.status, "by": principal.key_id},
    )
    return to_json(done)


@router.post("/remediations/{proposal_id}/reject")
async def reject_remediation(
    proposal_id: str, body: DecisionRequest, state: State, principal: OperatorCaller
) -> dict[str, Any]:
    engine = state.require_engine()
    try:
        done = engine.remediations.reject(proposal_id, rejected_by=principal.key_id, note=body.note)
    except ApprovalError as exc:
        raise HTTPException(status.HTTP_409_CONFLICT, str(exc)) from exc
    except KeyError as exc:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "remediation not found") from exc
    _audit(state, principal, "remediation.rejected", proposal_id, remediation=done.action)
    return to_json(done)


# --- tenants and security -------------------------------------------------------------------


@router.get("/tenants/usage")
async def tenant_usage(
    state: State, principal: TelemetryCaller, days: Annotated[int, Query(ge=1, le=90)] = 7
) -> dict[str, Any]:
    """Requests, model calls, tokens and estimated spend per tenant and UTC day, with the budgets."""
    engine = state.require_engine()
    tenant = None if sees_all_tenants(principal) else principal.hospital_tenant_id
    usage = engine.meter.usage(days, tenant)
    tenants = sorted({t for day in usage.values() for t in day} | ({tenant} if tenant else set()))
    budgets = {}
    for name in tenants:
        spent, budget, exhausted = engine.limits.budget(name)
        budgets[name] = {
            "spent_today_usd": round(spent, 6),
            "budget_usd_per_day": budget,
            "extractive_only": exhausted,
            **engine.limits.tenant_limits(name),
        }
    return json_safe({"usage": usage, "today": budgets, "load_profile": state.settings.load_profile})


@router.get("/security/limits")
async def security_limits(state: State, _: OperatorCaller) -> dict[str, Any]:
    """The rate-limit defaults, refusals by scope and the keys flagged for repeated attacks."""
    return json_safe(state.require_engine().limits.describe())


@router.post("/security/flagged-keys/{key_id}/clear")
async def clear_flag(key_id: str, state: State, principal: OperatorCaller) -> dict[str, Any]:
    engine = state.require_engine()
    engine.limits.attacks.clear(key_id)
    engine.add_event("security", f"flag on {key_id} cleared by {principal.key_id}")
    _audit(state, principal, "key.flag_cleared", key_id)
    return {"cleared": key_id}


# --- Prometheus ------------------------------------------------------------------------------


def operations_metrics(engine: QueryEngine, state: AppState) -> list[str]:
    """M11 metric families for ``/metrics`` (service-wide aggregates, no tenant labels)."""
    lines: list[str] = []

    def family(name: str, kind: str, help_text: str, samples: list[tuple[str, float]]) -> None:
        lines.append(f"# HELP hcgraph_{name} {help_text}")
        lines.append(f"# TYPE hcgraph_{name} {kind}")
        for labels, value in samples:
            lines.append(
                f"hcgraph_{name}{{{labels}}} {float(value)}" if labels else f"hcgraph_{name} {float(value)}"
            )

    lines += engine.deps.prometheus()
    lines += engine.shedder.prometheus()
    lines += engine.slo.prometheus()
    counters = engine.caches.counters.to_dict()
    layers = [(k, v) for k, v in counters.items() if isinstance(v, dict)]
    family(
        "cache_hits_total",
        "counter",
        "Cache hits by layer.",
        [(f'layer="{k}"', v["hits"]) for k, v in layers],
    )
    family(
        "cache_misses_total",
        "counter",
        "Cache misses by layer.",
        [(f'layer="{k}"', v["misses"]) for k, v in layers],
    )
    ops = engine.counters
    family(
        "cache_stale_served_total",
        "counter",
        "Stale answers served while revalidating.",
        [("", ops["swr_stale_served"])],
    )
    family(
        "cache_revalidations_total",
        "counter",
        "Background revalidations completed.",
        [("", ops["swr_revalidations"])],
    )
    flights = engine.flights.stats()
    family(
        "singleflight_joined_total",
        "counter",
        "Requests that waited for an identical in-flight miss.",
        [("", flights["joined"])],
    )
    family(
        "requests_cancelled_total",
        "counter",
        "Requests cancelled because the client went away.",
        [("", ops["cancelled"])],
    )
    family("in_flight", "gauge", "Query requests in flight.", [("", engine.observability.in_flight)])
    refused = engine.limits.refused
    family(
        "requests_refused_total",
        "counter",
        "Requests refused by rate limits, quotas or the attack throttle.",
        [(f'scope="{s}"', refused[s]) for s in ("key", "tenant", "quota", "attack")],
    )
    family(
        "flagged_keys",
        "gauge",
        "API keys flagged for repeated blocked requests.",
        [("", len(engine.limits.attacks.flagged()))],
    )
    family(
        "tenants_over_budget",
        "gauge",
        "Tenants answered extractively today (daily LLM budget used).",
        [("", engine.budgets_exhausted_today())],
    )
    stats = engine.observability.stats()
    family(
        "telemetry_spooled_total",
        "counter",
        "Traces buffered to disk while the sink was down.",
        [("", stats["spooled"])],
    )
    family(
        "telemetry_replayed_total",
        "counter",
        "Buffered traces replayed to the sink.",
        [("", stats["replayed"])],
    )
    family(
        "telemetry_spool_files", "gauge", "Spool files waiting for the sink.", [("", stats["spool_files"])]
    )
    hub = engine.hub.describe()
    family("mcp_retries_total", "counter", "MCP calls retried.", [("", hub["retries"])])
    family(
        "mcp_direct_total", "counter", "MCP calls served by the direct service call.", [("", hub["direct"])]
    )
    webhook = engine.notifier.describe()
    family("webhook_sent_total", "counter", "Alert webhook deliveries.", [("", webhook["sent"])])
    family("webhook_failed_total", "counter", "Alert webhook failures.", [("", webhook["failed"])])
    family("incidents_open", "gauge", "Incidents not yet resolved.", [("", len(engine.open_incidents))])
    family(
        "remediations_pending",
        "gauge",
        "Remediation proposals waiting for approval.",
        [("", len(engine.remediations.pending()))],
    )
    readiness = engine.readiness()
    family(
        "ready",
        "gauge",
        "1 when /readyz reports ready.",
        [("", 1.0 if readiness["ready"] and state.ready else 0.0)],
    )
    family("draining", "gauge", "1 while the service drains.", [("", 1.0 if engine.draining else 0.0)])
    from hcgraph.operations.backup import latest_backup_age_s

    age = latest_backup_age_s(state.settings)
    if age is not None:
        family("backup_age_seconds", "gauge", "Seconds since the newest verified backup.", [("", age)])
    return lines
