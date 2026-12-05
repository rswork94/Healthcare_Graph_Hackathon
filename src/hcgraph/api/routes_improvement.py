"""Continuous improvement (M9): feedback triage, curation, gap and drift reports, FHIR audit export.

The tenant is always the caller's. Curators and admins triage feedback and decide
curation items; a triaged negative becomes a regression case, a curation decision
becomes an override applied whenever the tenant's graph is loaded.
"""

from __future__ import annotations

from typing import Annotated, Any

from fastapi import APIRouter, Depends, HTTPException, Query, status
from fastapi.responses import JSONResponse

from hcgraph.api.deps import State, require, require_flag, sees_all_tenants
from hcgraph.audit.fhir import fhir_bundle
from hcgraph.curation.queue import InvalidActionError, UnknownItemError, build_queue, find, validate
from hcgraph.improvement.feedback import FeedbackNotFoundError, FeedbackStore
from hcgraph.improvement.regression import add_case, free_text, parse_note
from hcgraph.improvement.reports import drift_report, gap_report
from hcgraph.schemas.lifecycle import (
    CurationDecisionRequest,
    CurationDecisionResult,
    CurationQueue,
    FeedbackItem,
    FeedbackStatus,
    ImprovementReport,
    TriageRequest,
    TriageResult,
)
from hcgraph.security import Principal, Scope
from hcgraph.security.phi import scrub_phi
from hcgraph.storage.overrides import STATUS_OF

router = APIRouter(tags=["improvement"])

Curator = Annotated[Principal, Depends(require(Scope.CURATION_WRITE))]
TelemetryReader = Annotated[Principal, Depends(require(Scope.TELEMETRY_READ))]
Auditor = Annotated[Principal, Depends(require(Scope.AUDIT_READ))]

#: The hospital tenants an admin's reports cover (the same list the app warms at start-up).
TENANTS = ("hosp_alpha", "hosp_beta")


def feedback_store(state: State) -> FeedbackStore:
    return FeedbackStore(state.settings.var_dir / "feedback" / "feedback.jsonl")


@router.get("/feedback", response_model=list[FeedbackItem])
async def list_feedback(state: State, principal: Curator) -> list[FeedbackItem]:
    """The triage queue, newest first: the caller's tenant (every tenant for an admin)."""
    tenant = None if sees_all_tenants(principal) else principal.hospital_tenant_id
    return [f.item for f in feedback_store(state).visible(tenant)]


@router.post("/feedback/{feedback_id}/triage", response_model=TriageResult)
async def triage_feedback(
    feedback_id: str, body: TriageRequest, state: State, principal: Curator
) -> TriageResult:
    """``regression``: the trace's question and the note's checks become a regression case."""
    store = feedback_store(state)
    try:
        found = store.get(feedback_id)
    except FeedbackNotFoundError as exc:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "feedback not found") from exc
    if found.hospital_tenant_id != principal.hospital_tenant_id and not sees_all_tenants(principal):
        raise HTTPException(status.HTTP_404_NOT_FOUND, "feedback not found")
    note = scrub_phi(body.note).text
    case_id: str | None = None
    if body.decision == "regression":
        trace = await state.require_engine().telemetry.get_trace(found.item.trace_id)
        # Feedback names its trace by ID: a trace of another tenant is treated as not stored.
        if trace is None or trace.hospital_tenant_id != found.hospital_tenant_id or not trace.query_scrubbed:
            raise HTTPException(
                status.HTTP_409_CONFLICT, "the trace is no longer stored or has no question to keep"
            )
        try:
            case = add_case(
                state.settings.regression_file,
                tenant=trace.hospital_tenant_id,
                question=trace.query_scrubbed,
                as_of=trace.fingerprint.as_of if trace.fingerprint else None,
                source=f"feedback {feedback_id} (trace {trace.trace_id})",
                note=free_text(note)[:500],
                **parse_note(note),
            )
        except ValueError as exc:
            raise HTTPException(status.HTTP_422_UNPROCESSABLE_CONTENT, str(exc)) from exc
        case_id = case.id
    new_status: FeedbackStatus = "regression" if body.decision == "regression" else "dismissed"
    store.triage(feedback_id, status=new_status, note=note, by=principal.key_id, regression_case=case_id)
    state.audit.append(
        actor=principal.key_id,
        role=principal.role.value,
        hospital_tenant_id=found.hospital_tenant_id,
        action="feedback.triaged",
        target=feedback_id,
        detail={"decision": body.decision, "regression_case": case_id or ""},
    )
    return TriageResult(feedback_id=feedback_id, status=new_status, regression_case=case_id)


@router.get("/curation/queue", response_model=CurationQueue, dependencies=[Depends(require_flag("curation"))])
async def curation_queue(state: State, principal: Curator) -> CurationQueue:
    """Low-confidence triples, merge candidates and contradictions in the tenant's view."""
    engine = state.require_engine()
    tenant = principal.hospital_tenant_id
    snapshot = await engine.snapshot(tenant)
    return CurationQueue(items=build_queue(snapshot, engine.overrides.decided(tenant)))


@router.post(
    "/curation/decisions",
    response_model=CurationDecisionResult,
    dependencies=[Depends(require_flag("curation"))],
)
async def curation_decision(
    body: CurationDecisionRequest, state: State, principal: Curator
) -> CurationDecisionResult:
    """Record a decision as a versioned override; the tenant's graph is rebuilt with it."""
    engine = state.require_engine()
    tenant = principal.hospital_tenant_id
    snapshot = await engine.snapshot(tenant)
    try:
        item = find(build_queue(snapshot, engine.overrides.decided(tenant)), body.item_id)
        validate(item, body.action)
    except UnknownItemError as exc:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "no such curation item") from exc
    except InvalidActionError as exc:
        raise HTTPException(status.HTTP_422_UNPROCESSABLE_CONTENT, str(exc)) from exc
    override = engine.overrides.append(
        item_id=item.item_id,
        kind=item.kind,
        action=body.action,
        hospital_tenant_id=tenant,
        edge_ids=item.edge_ids,
        entity_ids=item.entity_ids,
        summary=item.summary,
        note=scrub_phi(body.note).text,
        decided_by=principal.key_id,
    )
    engine.snapshots.invalidate(tenant)
    rebuilt = await engine.snapshot(tenant)
    state.audit.append(
        actor=principal.key_id,
        role=principal.role.value,
        hospital_tenant_id=tenant,
        action="curation.decided",
        target=item.item_id,
        detail={"action": body.action, "kind": item.kind, "override_seq": override.seq},
        versions={"graph": rebuilt.graph_version if rebuilt else ""},
    )
    return CurationDecisionResult(
        item_id=item.item_id,
        status=STATUS_OF[body.action],
        override_seq=override.seq,
        graph_version=rebuilt.graph_version if rebuilt else "",
    )


@router.get("/reports/gaps", response_model=ImprovementReport)
async def report_gaps(
    state: State, principal: TelemetryReader, days: Annotated[int, Query(ge=1, le=90)] = 7
) -> ImprovementReport:
    engine = state.require_engine()
    tenant = None if sees_all_tenants(principal) else principal.hospital_tenant_id
    return await gap_report(engine, tenant=tenant, tenants=TENANTS, feedback=feedback_store(state), days=days)


@router.get("/reports/drift", response_model=ImprovementReport)
async def report_drift(state: State, principal: TelemetryReader) -> ImprovementReport:
    engine = state.require_engine()
    tenant = None if sees_all_tenants(principal) else principal.hospital_tenant_id
    return await drift_report(
        engine,
        tenant=tenant,
        tenants=TENANTS,
        results_dirs=[state.settings.eval_results_dir, state.settings.var_dir / "eval"],
    )


@router.get("/audit/export", response_class=JSONResponse)
async def audit_export(
    state: State,
    principal: Auditor,
    format: Annotated[str, Query(pattern="^fhir$")] = "fhir",
) -> JSONResponse:
    """The audit log as a FHIR R4 Bundle of AuditEvent and Provenance (with the hash chain)."""
    del format
    entries = list(state.audit.entries())
    if principal.role.value != "admin":  # the same rule as GET /audit
        entries = [e for e in entries if e.hospital_tenant_id in {principal.hospital_tenant_id, ""}]
    bundle: dict[str, Any] = fhir_bundle(entries, state.audit.verify(), exported_by=principal.key_id)
    state.audit.append(
        actor=principal.key_id,
        role=principal.role.value,
        hospital_tenant_id=principal.hospital_tenant_id,
        action="audit.exported",
        target="fhir",
        detail={"entries": len(entries)},
    )
    return JSONResponse(bundle, media_type="application/fhir+json")
