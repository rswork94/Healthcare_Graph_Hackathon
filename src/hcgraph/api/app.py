"""FastAPI application factory.

One process serves the versioned API (``/api/v1``), the three MCP servers over
streamable HTTP (``/mcp/terminology/``, ``/mcp/graph/``, ``/mcp/telemetry/``,
bearer API keys with the ``mcp`` scope), the probes, and the built web UI at ``/``.
The query engine is built here and started in the lifespan: MCP sessions,
the trace writer, the embedding model and the SRE health-check loop.

Hardening (M11): a streamed request-body limit, security headers (a strict CSP
on API responses), CORS restricted to the configured origins, ``/readyz`` gated
on the engine (model ready, graph snapshots loaded, not draining), 503 with
``Retry-After`` for load shedding, a graceful drain at shutdown and the daily
retention job.
"""

from __future__ import annotations

import asyncio
import contextlib
import logging
from collections import deque
from collections.abc import AsyncIterator
from contextlib import AsyncExitStack, asynccontextmanager
from typing import Annotated, Any

from fastapi import APIRouter, Depends, FastAPI, Request, Response, status
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from fastapi.staticfiles import StaticFiles
from pydantic import Field

from hcgraph import __version__
from hcgraph.api import (
    routes_admin,
    routes_graph,
    routes_improvement,
    routes_lifecycle,
    routes_llm,
    routes_ops,
    routes_query,
    routes_redteam,
    routes_reliability,
)
from hcgraph.api.demo_traffic import run_demo_traffic
from hcgraph.api.deps import AppState, State, not_killed, require
from hcgraph.api.routes_query import ANSWER_HEADERS
from hcgraph.audit import AuditLog
from hcgraph.config import (
    HYPERPARAMETER_REGISTRY,
    FeatureFlags,
    HyperparameterSpec,
    Settings,
    get_settings,
    load_flags,
    load_hyperparameters,
)
from hcgraph.graph.engine import QueryEngine
from hcgraph.llm import CAPABILITY_TABLE_VERSION
from hcgraph.logsetup import configure_logging, log
from hcgraph.prompts import prompt_identities
from hcgraph.reliability.shedding import ShedError
from hcgraph.schemas import ALL_HOSPITALS, SCHEMA_VERSION, Record
from hcgraph.security import ApiKeyStore, Principal, Role, Scope
from hcgraph.versioning import GUARD_RULES_VERSION, NO_GRAPH, git_sha

#: Tenants whose graphs are loaded before the service reports ready.
WARM_TENANTS = ["hosp_alpha", "hosp_beta"]

API_PREFIX = "/api/v1"

SECURITY_HEADERS = {
    "X-Content-Type-Options": "nosniff",
    "X-Frame-Options": "DENY",
    "Referrer-Policy": "no-referrer",
    "Cache-Control": "no-store",
    "Permissions-Policy": "camera=(), microphone=(), geolocation=(), payment=(), usb=()",
    "Cross-Origin-Opener-Policy": "same-origin",
    "Cross-Origin-Resource-Policy": "same-origin",
    # Ignored by browsers over plain HTTP; enforced once the service is behind TLS.
    "Strict-Transport-Security": "max-age=31536000; includeSubDomains",
}
#: API responses are data, never documents: nothing may load or frame them.
API_CSP = "default-src 'none'; frame-ancestors 'none'; base-uri 'none'; form-action 'none'"
#: Paths that serve HTML with their own assets (Swagger UI, the web app) keep their CSP choice.
_HTML_PATHS = (f"{API_PREFIX}/docs",)

logger = logging.getLogger(__name__)

_SECURITY_HEADERS_RAW = [
    (name.lower().encode("latin-1"), value.encode("latin-1")) for name, value in SECURITY_HEADERS.items()
]
_CSP_HEADER = (b"content-security-policy", API_CSP.encode("latin-1"))
_CSP_PATHS = (API_PREFIX, "/metrics", "/healthz", "/readyz", "/mcp/")


class SecurityHeaders:
    """Add the security headers (and the API CSP) to every response, without replacing any the app set.

    A plain ASGI middleware: it only rewrites the ``http.response.start`` message, so it adds no
    task or stream per request (Starlette's ``@app.middleware("http")`` does, which cost about
    0.8 ms per request under load).
    """

    def __init__(self, app: Any) -> None:
        self.app = app

    async def __call__(self, scope: Any, receive: Any, send: Any) -> None:
        if scope["type"] != "http":
            await self.app(scope, receive, send)
            return
        path: str = scope.get("path", "")
        csp = not path.startswith(_HTML_PATHS) and path.startswith(_CSP_PATHS)

        async def send_with_headers(message: Any) -> None:
            if message["type"] == "http.response.start":
                headers = list(message.get("headers") or [])
                present = {name.lower() for name, _ in headers}
                headers.extend(h for h in _SECURITY_HEADERS_RAW if h[0] not in present)
                if csp and _CSP_HEADER[0] not in present:
                    headers.append(_CSP_HEADER)
                message = {**message, "headers": headers}
            await send(message)

        await self.app(scope, receive, send_with_headers)


class BodySizeLimit:
    """Refuse request bodies over ``max_bytes`` (413), whether or not Content-Length is sent.

    A declared length over the limit is refused before the body is read (the server
    never delivers more than the declared length). A body without a length (chunked)
    is read here first, counted, and refused as soon as it passes the limit; under
    the limit it is replayed to the app. Bodies are small (64 KB by default), so
    buffering them costs nothing, and nothing is raised through the middleware stack
    (an exception from ``receive`` would surface as a 400 from the body parser).
    """

    def __init__(self, app: Any, max_bytes: int) -> None:
        self.app = app
        self.max_bytes = max_bytes

    async def __call__(self, scope: Any, receive: Any, send: Any) -> None:
        if scope["type"] != "http":
            await self.app(scope, receive, send)
            return
        declared = dict(scope.get("headers") or []).get(b"content-length")
        if declared is not None:
            if not declared.isdigit() or int(declared) > self.max_bytes:
                await self._reject(send)
                return
            await self.app(scope, receive, send)
            return
        if scope.get("method") in {"GET", "HEAD", "OPTIONS"}:
            await self.app(scope, receive, send)
            return
        buffered: deque[Any] = deque()
        received = 0
        while True:
            message = await receive()
            buffered.append(message)
            if message["type"] != "http.request":
                break  # the client went away; the app sees the disconnect
            received += len(message.get("body", b""))
            if received > self.max_bytes:
                await self._reject(send)
                return
            if not message.get("more_body", False):
                break

        async def replay() -> Any:
            if buffered:
                return buffered.popleft()
            return await receive()

        await self.app(scope, replay, send)

    @staticmethod
    async def _reject(send: Any) -> None:
        body = b'{"detail":"request body too large"}'
        await send(
            {
                "type": "http.response.start",
                "status": status.HTTP_413_CONTENT_TOO_LARGE,
                "headers": [
                    (b"content-type", b"application/json"),
                    (b"content-length", str(len(body)).encode()),
                ],
            }
        )
        await send({"type": "http.response.body", "body": body})


class InfoResponse(Record):
    name: str = "hcgraph"
    app_version: str
    git_sha: str
    api_version: str = "v1"
    record_schema_version: int = SCHEMA_VERSION
    capability_table_version: str
    guard_rules_version: str
    graph_version: str
    config_snapshot_id: str
    prompts: dict[str, str]
    primary_model: str
    fallback_model: str
    mock_llm: bool
    storage_backend: str
    flags: dict[str, bool]


class HyperparametersResponse(Record):
    values: dict[str, float | int]
    snapshot_id: str
    registry: list[HyperparameterSpec]


class WhoAmIResponse(Record):
    key_id: str
    hospital_tenant_id: str
    role: str
    scopes: list[str] = Field(default_factory=list)


def build_state(settings: Settings | None = None) -> AppState:
    cfg = settings or get_settings()
    hyperparameters = load_hyperparameters(cfg.hyperparameters_file)
    flags = load_flags(cfg.flags_file)
    if cfg.demo_mode:
        # The console's chaos theatre: local demo only (demo mode is refused in prod).
        flags = FeatureFlags(values={**flags.values, "chaos": True})
    audit = AuditLog(cfg.var_dir / "audit" / "audit.jsonl")
    engine = QueryEngine(cfg, hyperparameters, flags)
    engine.audit = audit  # flags, budget alerts and remediation are audited
    return AppState(
        settings=cfg,
        hyperparameters=hyperparameters,
        flags=flags,
        keys=ApiKeyStore(cfg.api_keys_file),
        audit=audit,
        engine=engine,
    )


async def _retention_loop(cfg: Settings) -> None:
    """Apply the retention policy once a day (``HCGRAPH_RETENTION_INTERVAL_S``; 0 switches it off)."""
    from hcgraph.operations.retention import apply_retention

    await asyncio.sleep(min(60.0, cfg.retention_interval_s))
    while True:
        try:
            report = await asyncio.to_thread(apply_retention, cfg)
            deleted = sum(
                v.get("deleted_files", 0) + v.get("deleted_records", 0) + v.get("deleted_days", 0)
                for v in report.values()
                if isinstance(v, dict) and "policy" not in str(v)
            )
            log(logger, logging.INFO, "retention applied", deleted=deleted)
        except Exception as exc:  # the loop must survive a bad run
            log(logger, logging.ERROR, "retention failed", error=type(exc).__name__)
        await asyncio.sleep(cfg.retention_interval_s)


def _graph_version(state: AppState) -> str:
    if state.engine is None:
        return NO_GRAPH
    loaded = state.engine.snapshots.loaded()
    versions = sorted({s.graph_version for tenant, s in loaded.items() if tenant != ALL_HOSPITALS})
    return ",".join(versions) or NO_GRAPH


def issue_demo_keys(state: AppState) -> dict[str, str]:
    """Demo mode: fresh local keys for the UI (older demo keys are revoked)."""
    for record in state.keys.list():
        if record.label.startswith("demo:") and record.active:
            state.keys.revoke(record.key_id)
    issued: dict[str, str] = {}
    for label, tenant, role in (
        ("alpha_viewer", "hosp_alpha", Role.VIEWER),
        ("alpha_operator", "hosp_alpha", Role.OPERATOR),
        ("alpha_admin", "hosp_alpha", Role.ADMIN),
        ("alpha_curator", "hosp_alpha", Role.CURATOR),
        ("alpha_auditor", "hosp_alpha", Role.AUDITOR),
        ("beta_viewer", "hosp_beta", Role.VIEWER),
    ):
        key, _ = state.keys.create(hospital_tenant_id=tenant, role=role, label=f"demo:{label}")
        issued[label] = key
    return issued


def create_app(settings: Settings | None = None) -> FastAPI:
    cfg = settings or get_settings()
    configure_logging(cfg.log_level, cfg.log_json)

    mcp_apps: dict[str, Any] = {}

    @asynccontextmanager
    async def lifespan(app: FastAPI) -> AsyncIterator[None]:
        state: AppState = app.state.hc
        async with AsyncExitStack() as stack:
            for sub_app in mcp_apps.values():
                await stack.enter_async_context(sub_app.lifespan(sub_app))
            if state.engine is not None:
                await state.engine.start(WARM_TENANTS)
                stack.push_async_callback(state.engine.close)
            retention: asyncio.Task[None] | None = None
            if cfg.retention_interval_s > 0 and state.engine is not None and state.engine.run_background:
                retention = asyncio.create_task(_retention_loop(cfg), name="retention")
            if cfg.demo_mode:
                state.demo_keys = issue_demo_keys(state)
            state.ready = True
            demo_traffic: asyncio.Task[None] | None = None
            if (
                cfg.demo_mode
                and cfg.demo_traffic
                and state.engine is not None
                and state.engine.run_background
            ):
                demo_traffic = asyncio.create_task(run_demo_traffic(app, state), name="demo-traffic")
            yield
            state.ready = False
            if demo_traffic is not None:
                demo_traffic.cancel()
                with contextlib.suppress(asyncio.CancelledError):
                    await demo_traffic
            if retention is not None:
                retention.cancel()
                with contextlib.suppress(asyncio.CancelledError):
                    await retention
            if state.engine is not None:
                # Graceful drain: in-flight queries finish (up to drain_timeout_s) before close.
                await state.engine.drain()

    app = FastAPI(
        title="hcgraph: Healthcare Graph RAG",
        version=__version__,
        lifespan=lifespan,
        docs_url=f"{API_PREFIX}/docs",
        openapi_url=f"{API_PREFIX}/openapi.json",
        redoc_url=None,
    )
    app.state.hc = build_state(cfg)

    # Innermost of the three, as before: a CORS preflight answered by CORSMiddleware carries none.
    app.add_middleware(SecurityHeaders)
    # Strict CORS: only the configured web origin(s), never "*" (refused at start-up).
    app.add_middleware(
        CORSMiddleware,
        allow_origins=cfg.cors_origins,
        allow_methods=["GET", "POST", "PUT", "DELETE"],
        allow_headers=["X-API-Key", "Authorization", "Content-Type", "X-HCGraph-Priority"],
        expose_headers=["Retry-After", *ANSWER_HEADERS],
        allow_credentials=False,
        max_age=600,
    )
    # Outermost: an oversized body is refused before any other work.
    app.add_middleware(BodySizeLimit, max_bytes=cfg.max_request_bytes)

    @app.exception_handler(ShedError)
    async def shed(request: Request, exc: ShedError) -> JSONResponse:
        return JSONResponse(
            {"detail": str(exc), "priority": exc.priority.value},
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            headers={"Retry-After": str(exc.retry_after_s)},
        )

    # --- unauthenticated probes ----------------------------------------------
    @app.get("/healthz", tags=["probes"])
    async def healthz() -> dict[str, str]:
        return {"status": "ok"}

    @app.get("/readyz", tags=["probes"])
    async def readyz(state: State, response: Response) -> dict[str, Any]:
        """Ready when the app started, the engine is up (model ready, embedding model loaded,
        the warm tenants' graph snapshots in memory) and the service is not draining."""
        checks: dict[str, Any] = {"app_started": state.ready}
        warmup = None
        if state.engine is not None:
            readiness = state.engine.readiness()
            checks.update(readiness["checks"])
            warmup = readiness["cache_warmup"]
        ready = all(bool(v) for v in checks.values())
        if not ready:
            response.status_code = status.HTTP_503_SERVICE_UNAVAILABLE
            response.headers["Retry-After"] = "5"
        return {
            "ready": ready,
            "kill_switch": state.settings.kill_switch,
            "checks": checks,
            "cache_warmup": warmup,
        }

    # --- versioned API -------------------------------------------------------
    v1 = APIRouter(prefix=API_PREFIX, dependencies=[Depends(not_killed)])

    @v1.get("/info", response_model=InfoResponse, tags=["meta"])
    async def info(
        state: State, _: Annotated[Principal, Depends(require(Scope.CONFIG_READ))]
    ) -> InfoResponse:
        router = state.engine.router if state.engine is not None else None
        return InfoResponse(
            app_version=__version__,
            git_sha=git_sha(),
            capability_table_version=CAPABILITY_TABLE_VERSION,
            guard_rules_version=GUARD_RULES_VERSION,
            graph_version=_graph_version(state),
            config_snapshot_id=state.hyperparameters.snapshot_id(),
            prompts=prompt_identities(state.settings.prompts_dir),
            primary_model=router.primary_model if router else state.settings.llm_primary_model,
            fallback_model=state.settings.llm_fallback_model,
            mock_llm=router.mock if router else state.settings.mock_llm,
            storage_backend=state.settings.storage_backend,
            flags=dict(state.flags.values),
        )

    @v1.get("/whoami", response_model=WhoAmIResponse, tags=["meta"])
    async def whoami(principal: Annotated[Principal, Depends(require(Scope.QUERY))]) -> WhoAmIResponse:
        from hcgraph.security import scopes_for

        return WhoAmIResponse(
            key_id=principal.key_id,
            hospital_tenant_id=principal.hospital_tenant_id,
            role=principal.role.value,
            scopes=sorted(s.value for s in scopes_for(principal.role)),
        )

    @v1.get("/config", response_model=HyperparametersResponse, tags=["config"])
    async def get_config(
        state: State, _: Annotated[Principal, Depends(require(Scope.CONFIG_READ))]
    ) -> HyperparametersResponse:
        return HyperparametersResponse(
            values=state.hyperparameters.model_dump(),
            snapshot_id=state.hyperparameters.snapshot_id(),
            registry=list(HYPERPARAMETER_REGISTRY.values()),
        )

    for module in (
        routes_query,
        routes_llm,
        routes_graph,
        routes_ops,
        routes_admin,
        routes_redteam,
        routes_reliability,
    ):
        v1.include_router(module.router)
    for module in (routes_lifecycle, routes_improvement):  # M8, M9
        v1.include_router(module.router)
    app.include_router(v1)
    app.include_router(routes_ops.metrics_router)

    engine = app.state.hc.engine
    if engine is not None:
        mcp_apps.update(engine.hub.http_apps(app.state.hc.keys.authenticate))
        for path, sub_app in mcp_apps.items():
            app.mount(f"/mcp/{path}", sub_app)

    if (cfg.web_dist_dir / "index.html").exists():
        app.mount("/", StaticFiles(directory=cfg.web_dist_dir, html=True), name="web")
    return app
