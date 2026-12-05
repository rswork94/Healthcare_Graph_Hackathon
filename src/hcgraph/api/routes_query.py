"""Query endpoints: answer, stream, compare with flat RAG, the DAG, traces, replay and feedback.

The three answering endpoints pass query admission first (rate limits, quota,
attack throttle: 429; draining: 503) and then load shedding (503 with
``Retry-After``). A client that disconnects cancels its request: ``/query``
watches the connection and cancels the graph, which cancels the in-flight
model call; a stream is cancelled by the server when its client goes away.
"""

from __future__ import annotations

import asyncio
import contextlib
import json
from collections.abc import AsyncIterator, Awaitable
from datetime import UTC, datetime
from typing import Annotated, Any, Protocol

from fastapi import APIRouter, Depends, HTTPException, Query, Request, status
from fastapi.responses import StreamingResponse
from pydantic import Field, ValidationError

from hcgraph.api.deps import Admitted, State, require, require_flag, sees_all_tenants
from hcgraph.graph.query_graph import NODE_STAGE
from hcgraph.reliability.shedding import ShedError
from hcgraph.schemas import QueryOverrides, QueryRequest, QueryResponse, Record, RetrievalMode
from hcgraph.security import Principal, Scope
from hcgraph.security.phi import scrub_phi
from hcgraph.storage.telemetry import json_safe, trace_digest

router = APIRouter(tags=["query"])

QueryCaller = Annotated[Principal, Depends(require(Scope.QUERY))]
TelemetryCaller = Annotated[Principal, Depends(require(Scope.TELEMETRY_READ))]


#: How often ``/query`` checks whether its client is still connected.
DISCONNECT_POLL_S = 0.25
#: Status recorded for a request whose client went away (nginx's convention; nobody receives it).
CLIENT_CLOSED_REQUEST = 499


class ClientGoneError(Exception):
    """The client disconnected; its work was cancelled."""


class Connection(Protocol):
    async def is_disconnected(self) -> bool: ...


async def unless_disconnected[T](connection: Connection, work: Awaitable[T]) -> T:
    """Run ``work``; cancel it (and so its in-flight model call) if the client disconnects."""
    task = asyncio.ensure_future(work)
    try:
        while True:
            done, _ = await asyncio.wait({task}, timeout=DISCONNECT_POLL_S)
            if done:
                return task.result()
            if await connection.is_disconnected():
                task.cancel()
                with contextlib.suppress(asyncio.CancelledError):
                    await task
                raise ClientGoneError
    finally:
        if not task.done():
            task.cancel()


class CompareResponse(Record):
    graph: QueryResponse
    flat: QueryResponse


class FeedbackRequest(Record):
    trace_id: str = Field(min_length=4, max_length=64)
    rating: int = Field(ge=-1, le=1)
    comment: str = Field(default="", max_length=1000)


class ReplayResponse(Record):
    original_trace_id: str
    replay: QueryResponse
    same_mode: bool
    same_citations: bool
    citation_overlap: float


def _check_overrides(state: State, request: QueryRequest) -> None:
    engine = state.require_engine()
    try:
        engine.hyperparameters.with_overrides(**request.overrides.model_dump(exclude={"schema_version"}))
    except (ValueError, ValidationError) as exc:
        raise HTTPException(status.HTTP_422_UNPROCESSABLE_CONTENT, f"invalid override: {exc}") from exc
    if request.as_of is not None and not state.flags.enabled("as_of_queries"):
        raise HTTPException(
            status.HTTP_422_UNPROCESSABLE_CONTENT, "as_of queries are switched off (flag as_of_queries)"
        )


@router.post("/query", response_model=QueryResponse)
async def query(request: QueryRequest, state: State, admission: Admitted, http: Request) -> Any:
    _check_overrides(state, request)
    engine = state.require_engine()
    try:
        return await unless_disconnected(
            http, engine.answer(admission.principal, request, priority=admission.priority)
        )
    except ClientGoneError:
        from fastapi.responses import Response

        return Response(status_code=CLIENT_CLOSED_REQUEST)


@router.post("/query/stream")
async def query_stream(request: QueryRequest, state: State, admission: Admitted) -> StreamingResponse:
    """Server-sent events: one ``node`` event per finished graph node, then the ``response``.

    A request refused by load shedding gets a single ``error`` event (status 503, ``retry_after_s``)."""
    _check_overrides(state, request)
    engine = state.require_engine()

    async def events() -> AsyncIterator[bytes]:
        try:
            async for event in engine.stream(admission.principal, request, priority=admission.priority):
                yield f"event: {event['type']}\ndata: {json.dumps(event, default=str)}\n\n".encode()
        except ShedError as exc:
            error = {"type": "error", "status": 503, "detail": str(exc), "retry_after_s": exc.retry_after_s}
            yield f"event: error\ndata: {json.dumps(error)}\n\n".encode()

    return StreamingResponse(events(), media_type="text/event-stream", headers={"Cache-Control": "no-store"})


@router.post("/query/compare", response_model=CompareResponse)
async def compare(request: QueryRequest, state: State, admission: Admitted) -> CompareResponse:
    """The same question through Graph RAG and through flat vector RAG (the baseline)."""
    _check_overrides(state, request)
    engine = state.require_engine()
    principal, priority = admission.principal, admission.priority
    graph = await engine.answer(principal, request, priority=priority)
    flat = await engine.answer(
        principal,
        request.model_copy(update={"retrieval_mode": RetrievalMode.FLAT_BASELINE}),
        priority=priority,
    )
    return CompareResponse(graph=graph, flat=flat)


@router.get("/dag")
async def dag(state: State, _: QueryCaller) -> dict[str, Any]:
    """Both LangGraph graphs as Mermaid and as node/edge lists (for the DAG view)."""
    engine = state.require_engine()
    out: dict[str, Any] = {}
    for name, compiled in (("query", engine.query_graph), ("ops", engine.ops_graph)):
        drawable = compiled.get_graph()
        out[name] = {
            "mermaid": drawable.draw_mermaid(),
            "nodes": [n for n in drawable.nodes if not n.startswith("__")],
            "edges": [
                {"source": e.source, "target": e.target, "conditional": e.conditional, "label": e.data or ""}
                for e in drawable.edges
            ],
        }
    out["query"]["stages"] = NODE_STAGE
    return out


@router.get("/traces")
async def traces(
    state: State,
    principal: TelemetryCaller,
    minutes: Annotated[int, Query(ge=1, le=1440)] = 60,
    answer_mode: str | None = None,
    errors_only: bool = False,
    limit: Annotated[int, Query(ge=1, le=200)] = 50,
) -> dict[str, Any]:
    from datetime import timedelta

    engine = state.require_engine()
    await engine.observability.flush(1.0)
    tenant = None if sees_all_tenants(principal) else principal.hospital_tenant_id
    found = await engine.telemetry.query_traces(
        hospital_tenant_id=tenant,
        since=datetime.now(UTC) - timedelta(minutes=minutes),
        answer_mode=answer_mode,
        errors_only=errors_only,
        limit=limit,
    )
    return {"count": len(found), "traces": [trace_digest(t) for t in found]}


@router.get("/traces/{trace_id}")
async def trace_detail(trace_id: str, state: State, principal: TelemetryCaller) -> dict[str, Any]:
    engine = state.require_engine()
    stored = engine.observability.response(trace_id)
    trace = await engine.telemetry.get_trace(trace_id)
    tenant = trace.hospital_tenant_id if trace else (stored or {}).get("hospital_tenant_id")
    if tenant is None or (tenant != principal.hospital_tenant_id and not sees_all_tenants(principal)):
        raise HTTPException(status.HTTP_404_NOT_FOUND, "trace not found")
    return json_safe(
        {
            "trace": trace.model_dump(mode="json") if trace else None,
            "response": (stored or {}).get("response"),
            "edges": (stored or {}).get("edges", []),
            "seed_entity_ids": (stored or {}).get("seed_entity_ids", []),
            "entity_ids": (stored or {}).get("entity_ids", []),
            "paths": (stored or {}).get("paths", []),
            "context_text": (stored or {}).get("context_text", ""),
        }
    )


@router.post("/replay/{trace_id}", response_model=ReplayResponse)
async def replay(
    trace_id: str, state: State, principal: Annotated[Principal, Depends(require(Scope.REPLAY))]
) -> ReplayResponse:
    """Re-run a past request (its scrubbed text and its hyperparameters) against the current versions."""
    engine = state.require_engine()
    trace = await engine.telemetry.get_trace(trace_id)
    if trace is None or (
        trace.hospital_tenant_id != principal.hospital_tenant_id and not sees_all_tenants(principal)
    ):
        raise HTTPException(status.HTTP_404_NOT_FOUND, "trace not found")
    if not trace.query_scrubbed:
        raise HTTPException(status.HTTP_409_CONFLICT, "this trace has no replayable query (it was refused)")
    hp = trace.hyperparameters
    request = QueryRequest(
        query=trace.query_scrubbed,
        overrides=QueryOverrides(
            max_hops=int(hp.get("max_hops", 2)),
            prune_top_k_edges=int(hp.get("prune_top_k_edges", 15)),
            rrf_k=int(hp.get("rrf_k", 60)),
        ),
        retrieval_mode=RetrievalMode(trace.plan.retrieval_mode)
        if trace.plan.retrieval_mode in {m.value for m in RetrievalMode}
        else RetrievalMode.AUTO,
    )
    replay_principal = Principal(
        key_id=principal.key_id, hospital_tenant_id=trace.hospital_tenant_id, role=principal.role
    )
    result = await engine.answer(replay_principal, request)
    original = engine.observability.response(trace_id) or {}
    before = {c["ref_id"] for c in (original.get("response") or {}).get("citations", [])}
    after = {c.ref_id for c in result.citations}
    overlap = len(before & after) / len(before | after) if before | after else 1.0
    state.audit.append(
        actor=principal.key_id,
        role=principal.role.value,
        hospital_tenant_id=principal.hospital_tenant_id,
        action="trace.replay",
        target=trace_id,
    )
    return ReplayResponse(
        original_trace_id=trace_id,
        replay=result,
        same_mode=(original.get("response") or {}).get("answer_mode") == result.answer_mode.value,
        same_citations=before == after,
        citation_overlap=round(overlap, 4),
    )


@router.post("/feedback", dependencies=[Depends(require_flag("feedback"))])
async def feedback(
    body: FeedbackRequest,
    state: State,
    principal: Annotated[Principal, Depends(require(Scope.FEEDBACK_WRITE))],
) -> dict[str, Any]:
    path = state.settings.var_dir / "feedback" / "feedback.jsonl"
    path.parent.mkdir(parents=True, exist_ok=True)
    record = {
        "at": datetime.now(UTC).isoformat(),
        "trace_id": body.trace_id,
        "rating": body.rating,
        "comment": scrub_phi(body.comment).text,
        "hospital_tenant_id": principal.hospital_tenant_id,
        "key_id": principal.key_id,
    }
    with path.open("a", encoding="utf-8") as handle:
        handle.write(json.dumps(record) + "\n")
    return {"stored": True}
