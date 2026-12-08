"""Request dependencies: application state, authentication, scope checks, kill switch,
and query admission (rate limits, quotas, the repeated-attack throttle, the priority class).

Every dependency is ``async``: they do in-memory checks only, and a synchronous dependency
would cost each request a hop to FastAPI's thread pool (several per request).
"""

from __future__ import annotations

import math
from collections.abc import Awaitable, Callable
from dataclasses import dataclass, field
from typing import TYPE_CHECKING, Annotated, Any

from fastapi import Depends, Header, HTTPException, Request, status

from hcgraph.audit import AuditLog
from hcgraph.config import FeatureFlags, Hyperparameters, Settings
from hcgraph.reliability.shedding import Priority
from hcgraph.security import ApiKeyStore, Principal, Role, Scope, has_scope

if TYPE_CHECKING:
    from hcgraph.graph.engine import QueryEngine


@dataclass
class AppState:
    """Built once in the app factory and attached to ``app.state.hc``."""

    settings: Settings
    hyperparameters: Hyperparameters
    flags: FeatureFlags
    keys: ApiKeyStore
    audit: AuditLog
    ready: bool = False
    engine: QueryEngine | None = None
    #: Plaintext demo keys, only in demo mode and only for the local UI.
    demo_keys: dict[str, str] = field(default_factory=dict)
    config_history: list[dict[str, Any]] = field(default_factory=list)
    #: The red-team run started from the API, if any: its progress and its last report.
    redteam: dict[str, Any] = field(default_factory=dict)

    def require_engine(self) -> QueryEngine:
        if self.engine is None or not self.engine.started:
            raise HTTPException(status.HTTP_503_SERVICE_UNAVAILABLE, "the query engine is still starting")
        return self.engine


async def get_state(request: Request) -> AppState:
    state: AppState = request.app.state.hc
    return state


State = Annotated[AppState, Depends(get_state)]


async def get_principal(
    state: State,
    x_api_key: Annotated[str | None, Header(alias="X-API-Key")] = None,
    authorization: Annotated[str | None, Header()] = None,
) -> Principal:
    presented = x_api_key
    if presented is None and authorization and authorization.lower().startswith("bearer "):
        presented = authorization[7:].strip()
    principal = state.keys.authenticate(presented)
    if principal is None:
        raise HTTPException(status.HTTP_401_UNAUTHORIZED, "missing or invalid API key")
    return principal


Caller = Annotated[Principal, Depends(get_principal)]


def require(scope: Scope) -> Callable[[Principal, AppState], Awaitable[Principal]]:
    """Dependency factory: the caller's role must grant ``scope``. Denials are audited."""

    async def checker(principal: Caller, state: State) -> Principal:
        if not has_scope(principal.role, scope):
            state.audit.append(
                actor=principal.key_id,
                role=principal.role.value,
                hospital_tenant_id=principal.hospital_tenant_id,
                action="access.denied",
                target=scope.value,
                outcome="denied",
            )
            raise HTTPException(
                status.HTTP_403_FORBIDDEN, f"role {principal.role.value!r} lacks scope {scope.value!r}"
            )
        return principal

    return checker


def sees_all_tenants(principal: Principal) -> bool:
    """Operators and admins read every tenant's telemetry; other roles only their own."""
    return principal.role in {Role.OPERATOR, Role.ADMIN}


def require_flag(name: str) -> Callable[[AppState], Awaitable[None]]:
    async def checker(state: State) -> None:
        if not state.flags.enabled(name):
            raise HTTPException(status.HTTP_404_NOT_FOUND, f"feature {name!r} is switched off")

    return checker


@dataclass(frozen=True)
class Admission:
    principal: Principal
    priority: Priority


async def admit_query(
    state: State,
    principal: Annotated[Principal, Depends(require(Scope.QUERY))],
    x_priority: Annotated[
        str | None,
        Header(
            alias="X-HCGraph-Priority",
            description="interactive, evaluation or batch: lowers the request's load-shedding class",
        ),
    ] = None,
) -> Admission:
    """Before any work: draining, the attack throttle, the key and tenant rate limits and the
    daily quota (429 with ``Retry-After``), then the request's priority class."""
    engine = state.require_engine()
    if engine.draining:
        raise HTTPException(
            status.HTTP_503_SERVICE_UNAVAILABLE,
            "the service is draining for a restart; retry shortly",
            headers={"Retry-After": "5"},
        )
    record = state.keys.get(principal.key_id)
    decision = engine.limits.check(
        principal.key_id, principal.hospital_tenant_id, record.rate_limit_per_minute if record else None
    )
    if not decision.allowed:
        raise HTTPException(
            status.HTTP_429_TOO_MANY_REQUESTS,
            decision.detail,
            headers={"Retry-After": str(math.ceil(decision.retry_after_s))},
        )
    engine.meter.count_request(principal.hospital_tenant_id)
    ceiling = Priority(record.priority) if record else Priority.INTERACTIVE
    return Admission(principal, Priority.resolve(x_priority, ceiling))


Admitted = Annotated[Admission, Depends(admit_query)]


async def not_killed(state: State) -> None:
    """Kill switch: every guarded endpoint answers 503 while it is on."""
    if state.settings.kill_switch:
        raise HTTPException(
            status.HTTP_503_SERVICE_UNAVAILABLE, "service disabled by the operator kill switch"
        )
