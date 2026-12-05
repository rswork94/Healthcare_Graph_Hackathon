"""Request dependencies: application state, authentication, scope checks, kill switch."""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass
from typing import Annotated

from fastapi import Depends, Header, HTTPException, Request, status

from hcgraph.audit import AuditLog
from hcgraph.config import FeatureFlags, Hyperparameters, Settings
from hcgraph.security import ApiKeyStore, Principal, Scope, has_scope


@dataclass
class AppState:
    """Built once in the app factory and attached to ``app.state.hc``."""

    settings: Settings
    hyperparameters: Hyperparameters
    flags: FeatureFlags
    keys: ApiKeyStore
    audit: AuditLog
    ready: bool = False


def get_state(request: Request) -> AppState:
    state: AppState = request.app.state.hc
    return state


State = Annotated[AppState, Depends(get_state)]


def get_principal(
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


def require(scope: Scope) -> Callable[[Principal, AppState], Principal]:
    """Dependency factory: the caller's role must grant ``scope``. Denials are audited."""

    def checker(principal: Caller, state: State) -> Principal:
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


def not_killed(state: State) -> None:
    """Kill switch: every guarded endpoint answers 503 while it is on."""
    if state.settings.kill_switch:
        raise HTTPException(
            status.HTTP_503_SERVICE_UNAVAILABLE, "service disabled by the operator kill switch"
        )
