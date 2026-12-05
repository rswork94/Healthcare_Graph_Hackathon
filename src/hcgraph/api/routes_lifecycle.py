"""Graph lifecycle and evaluation history (M8): versions, diff, promote, rollback, runs, KPIs, sweeps.

The tenant is always the caller's (from the API key). Promotion and rollback move the
tenant's active pointer; promotion needs a passed evaluation gate (``hcgraph graph gate``).
"""

from __future__ import annotations

from typing import Annotated, Any

from fastapi import APIRouter, Depends, HTTPException, Query, status

from hcgraph.api.deps import State, require, require_flag
from hcgraph.improvement.history import RunNotFoundError, kpi_history, list_runs, load_run
from hcgraph.improvement.sweep import latest_sweep
from hcgraph.schemas.lifecycle import (
    GRAPH_VERSION_PATTERN,
    EvalRunInfo,
    GraphDiff,
    KpiPoint,
    PointerMove,
    PromoteRequest,
    RollbackRequest,
    SweepResult,
    VersionsResponse,
)
from hcgraph.security import Principal, Scope
from hcgraph.versioning.lifecycle import GateNotPassedError, NothingToRollBackError, VersionNotFoundError

router = APIRouter(tags=["lifecycle"])

GraphReader = Annotated[Principal, Depends(require(Scope.GRAPH_READ))]
Promoter = Annotated[Principal, Depends(require(Scope.GRAPH_PROMOTE))]
TelemetryReader = Annotated[Principal, Depends(require(Scope.TELEMETRY_READ))]
VersionParam = Annotated[str | None, Query(pattern=GRAPH_VERSION_PATTERN)]


def _results_dirs(state: State) -> list[Any]:
    return [state.settings.eval_results_dir, state.settings.var_dir / "eval"]


@router.get("/versions", response_model=VersionsResponse)
async def versions(state: State, principal: GraphReader) -> VersionsResponse:
    """The tenant's graph versions: the active one, candidates waiting for the gate, retired ones."""
    engine = state.require_engine()
    tenant = principal.hospital_tenant_id
    await engine.snapshot(tenant)  # registers what is served today when the tenant has no registry yet
    await engine.lifecycle.sync(tenant)
    return engine.lifecycle.registry.describe(tenant)


@router.get("/versions/diff", response_model=GraphDiff)
async def versions_diff(
    state: State,
    principal: GraphReader,
    from_version: VersionParam = None,
    to_version: VersionParam = None,
) -> GraphDiff:
    """What changed between two versions of the tenant's view (default: active -> newest candidate)."""
    engine = state.require_engine()
    tenant = principal.hospital_tenant_id
    registry = await engine.lifecycle.sync(tenant)
    source = from_version or registry.active
    target = to_version or next(
        (
            v.graph_version
            for v in sorted(registry.versions, key=lambda v: v.created_at, reverse=True)
            if v.graph_version != source
        ),
        None,
    )
    if source is None or target is None:
        raise HTTPException(status.HTTP_422_UNPROCESSABLE_CONTENT, "name two versions to compare")
    try:
        return await engine.lifecycle.diff(tenant, source, target)
    except LookupError as exc:
        raise HTTPException(status.HTTP_404_NOT_FOUND, str(exc)) from exc


@router.post(
    "/versions/promote",
    response_model=PointerMove,
    dependencies=[Depends(require_flag("graph_promotion"))],
)
async def promote(body: PromoteRequest, state: State, principal: Promoter) -> PointerMove:
    """Serve ``graph_version`` to the tenant. Refused (409) unless its evaluation gate passed."""
    engine = state.require_engine()
    tenant = principal.hospital_tenant_id
    await engine.lifecycle.sync(tenant)
    try:
        active, previous = engine.lifecycle.registry.promote(
            tenant, body.graph_version, actor=principal.key_id
        )
    except VersionNotFoundError as exc:
        raise HTTPException(
            status.HTTP_404_NOT_FOUND, f"{body.graph_version} is not a version of {tenant}"
        ) from exc
    except GateNotPassedError as exc:
        state.audit.append(
            actor=principal.key_id,
            role=principal.role.value,
            hospital_tenant_id=tenant,
            action="graph.promote",
            target=body.graph_version,
            outcome="refused",
            detail={"reason": str(exc)},
        )
        raise HTTPException(status.HTTP_409_CONFLICT, f"{exc}: run `hcgraph graph gate` first") from exc
    engine.snapshots.invalidate(tenant)
    state.audit.append(
        actor=principal.key_id,
        role=principal.role.value,
        hospital_tenant_id=tenant,
        action="graph.promoted",
        target=active,
        detail={"previous": previous or ""},
    )
    return PointerMove(active=active, previous=previous)


@router.post(
    "/versions/rollback",
    response_model=PointerMove,
    dependencies=[Depends(require_flag("graph_promotion"))],
)
async def rollback(body: RollbackRequest, state: State, principal: Promoter) -> PointerMove:
    """Serve the version the current one replaced, in one step."""
    del body
    engine = state.require_engine()
    tenant = principal.hospital_tenant_id
    try:
        active, previous = engine.lifecycle.registry.rollback(tenant, actor=principal.key_id)
    except NothingToRollBackError as exc:
        raise HTTPException(status.HTTP_409_CONFLICT, str(exc)) from exc
    engine.snapshots.invalidate(tenant)
    state.audit.append(
        actor=principal.key_id,
        role=principal.role.value,
        hospital_tenant_id=tenant,
        action="graph.rolled_back",
        target=active,
        detail={"previous": previous or ""},
    )
    return PointerMove(active=active, previous=previous)


@router.get("/eval/runs", response_model=list[EvalRunInfo])
async def eval_runs(state: State, _: TelemetryReader) -> list[EvalRunInfo]:
    """Stored evaluation, gate and shadow runs: live-model runs first, then newest first."""
    return list_runs(_results_dirs(state))


@router.get("/eval/runs/{name}")
async def eval_run(name: str, state: State, _: TelemetryReader) -> dict[str, Any]:
    """One stored run as written. Names are looked up in the run list, never used as paths."""
    try:
        return load_run(_results_dirs(state), name)
    except RunNotFoundError as exc:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "run not found") from exc


@router.get("/kpis/history", response_model=list[KpiPoint])
async def kpis_history(state: State, _: TelemetryReader) -> list[KpiPoint]:
    """One point per stored run, oldest first."""
    return kpi_history(_results_dirs(state))


@router.get("/sweeps/latest", response_model=SweepResult)
async def sweeps_latest(state: State, _: TelemetryReader) -> SweepResult:
    found = latest_sweep(state.settings.eval_results_dir)
    if found is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "no sweep has been run: make sweep")
    return found
