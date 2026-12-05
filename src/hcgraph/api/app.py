"""FastAPI application factory.

M0 ships the shell: versioned prefix, authentication, roles, health and
readiness, version information and the hyperparameter registry. Query,
graph, telemetry and agent routers are added by their milestones.
"""

from __future__ import annotations

from collections.abc import AsyncIterator, Awaitable, Callable
from contextlib import asynccontextmanager
from typing import Annotated

from fastapi import APIRouter, Depends, FastAPI, Request, Response, status
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from pydantic import Field

from hcgraph import __version__
from hcgraph.api.deps import AppState, State, not_killed, require
from hcgraph.audit import AuditLog
from hcgraph.config import (
    HYPERPARAMETER_REGISTRY,
    HyperparameterSpec,
    Settings,
    get_settings,
    load_flags,
    load_hyperparameters,
)
from hcgraph.llm import CAPABILITY_TABLE_VERSION
from hcgraph.logsetup import configure_logging
from hcgraph.prompts import prompt_identities
from hcgraph.schemas import SCHEMA_VERSION, Record
from hcgraph.security import ApiKeyStore, Principal, Scope
from hcgraph.versioning import GUARD_RULES_VERSION, NO_GRAPH, git_sha

API_PREFIX = "/api/v1"

SECURITY_HEADERS = {
    "X-Content-Type-Options": "nosniff",
    "X-Frame-Options": "DENY",
    "Referrer-Policy": "no-referrer",
    "Cache-Control": "no-store",
}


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
    return AppState(
        settings=cfg,
        hyperparameters=load_hyperparameters(cfg.hyperparameters_file),
        flags=load_flags(cfg.flags_file),
        keys=ApiKeyStore(cfg.api_keys_file),
        audit=AuditLog(cfg.var_dir / "audit" / "audit.jsonl"),
    )


def create_app(settings: Settings | None = None) -> FastAPI:
    cfg = settings or get_settings()
    configure_logging(cfg.log_level, cfg.log_json)

    @asynccontextmanager
    async def lifespan(app: FastAPI) -> AsyncIterator[None]:
        state: AppState = app.state.hc
        # M1 and M2 load the embedding model and the graph snapshot here before flipping ready.
        state.ready = True
        yield
        state.ready = False

    app = FastAPI(
        title="hcgraph: Healthcare Graph RAG",
        version=__version__,
        lifespan=lifespan,
        docs_url=f"{API_PREFIX}/docs",
        openapi_url=f"{API_PREFIX}/openapi.json",
        redoc_url=None,
    )
    app.state.hc = build_state(cfg)

    app.add_middleware(
        CORSMiddleware,
        allow_origins=[cfg.web_origin],
        allow_methods=["GET", "POST", "PUT", "DELETE"],
        allow_headers=["X-API-Key", "Authorization", "Content-Type"],
        allow_credentials=False,
    )

    @app.middleware("http")
    async def limits_and_headers(
        request: Request, call_next: Callable[[Request], Awaitable[Response]]
    ) -> Response:
        length = request.headers.get("content-length")
        if length and length.isdigit() and int(length) > cfg.max_request_bytes:
            return JSONResponse(
                {"detail": "request body too large"}, status_code=status.HTTP_413_CONTENT_TOO_LARGE
            )
        response = await call_next(request)
        for name, value in SECURITY_HEADERS.items():
            response.headers.setdefault(name, value)
        return response

    # --- unauthenticated probes ----------------------------------------------
    @app.get("/healthz", tags=["probes"])
    async def healthz() -> dict[str, str]:
        return {"status": "ok"}

    @app.get("/readyz", tags=["probes"])
    async def readyz(state: State, response: Response) -> dict[str, str | bool]:
        if not state.ready:
            response.status_code = status.HTTP_503_SERVICE_UNAVAILABLE
        return {"ready": state.ready, "kill_switch": state.settings.kill_switch}

    # --- versioned API -------------------------------------------------------
    v1 = APIRouter(prefix=API_PREFIX, dependencies=[Depends(not_killed)])

    @v1.get("/info", response_model=InfoResponse, tags=["meta"])
    async def info(
        state: State, _: Annotated[Principal, Depends(require(Scope.CONFIG_READ))]
    ) -> InfoResponse:
        return InfoResponse(
            app_version=__version__,
            git_sha=git_sha(),
            capability_table_version=CAPABILITY_TABLE_VERSION,
            guard_rules_version=GUARD_RULES_VERSION,
            graph_version=NO_GRAPH,
            config_snapshot_id=state.hyperparameters.snapshot_id(),
            prompts=prompt_identities(state.settings.prompts_dir),
            primary_model=state.settings.llm_primary_model,
            fallback_model=state.settings.llm_fallback_model,
            mock_llm=state.settings.mock_llm,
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

    app.include_router(v1)
    return app
