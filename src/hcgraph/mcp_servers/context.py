"""How an MCP tool learns its tenant: never from an argument.

- In-process (the hot path): a context variable the API sets from the caller's API key.
- Over HTTP: the claims of the bearer token, which is itself an API key with the ``mcp`` scope.

A call with neither is refused. Because the tenant is not a tool parameter, a
model that is talked into "asking for another hospital" has nothing to set.
"""

from __future__ import annotations

import contextvars
from collections.abc import Callable, Iterator
from contextlib import contextmanager
from datetime import date
from typing import Any

from fastmcp.server.auth import AccessToken, TokenVerifier
from fastmcp.server.dependencies import get_access_token

from hcgraph.security import Principal, Scope, has_scope

_TENANT: contextvars.ContextVar[str | None] = contextvars.ContextVar("hcgraph_mcp_tenant", default=None)
#: The "as of" date of the request being answered. Graph tools read the graph as it stood then.
_AS_OF: contextvars.ContextVar[date | None] = contextvars.ContextVar("hcgraph_mcp_as_of", default=None)

MCP_SCOPE = "mcp"


class NoTenantError(PermissionError):
    """The call carries no tenant: no token and no in-process context."""


@contextmanager
def tenant_scope(hospital_tenant_id: str) -> Iterator[None]:
    """Run in-process MCP calls for one tenant."""
    token = _TENANT.set(hospital_tenant_id)
    try:
        yield
    finally:
        _TENANT.reset(token)


@contextmanager
def as_of_scope(as_of: date | None) -> Iterator[None]:
    """Run in-process MCP calls against the graph as it stood on ``as_of`` (``None``: today)."""
    token = _AS_OF.set(as_of)
    try:
        yield
    finally:
        _AS_OF.reset(token)


def current_as_of() -> date | None:
    """The request's "as of" date. Over HTTP there is none: tools read today's graph."""
    return _AS_OF.get()


def set_tenant(hospital_tenant_id: str | None) -> contextvars.Token[str | None]:
    return _TENANT.set(hospital_tenant_id)


def reset_tenant(token: contextvars.Token[str | None]) -> None:
    _TENANT.reset(token)


def current_tenant() -> str:
    access = get_access_token()
    if access is not None:
        tenant = access.claims.get("tenant")
        if not tenant:
            raise NoTenantError("the access token names no tenant")
        return str(tenant)
    tenant = _TENANT.get()
    if tenant is None:
        raise NoTenantError("no tenant in context")
    return tenant


class ApiKeyVerifier(TokenVerifier):
    """Bearer tokens over HTTP are API keys; the key must carry the ``mcp`` scope."""

    def __init__(self, authenticate: Callable[[str | None], Principal | None]) -> None:
        super().__init__(required_scopes=[MCP_SCOPE])
        self._authenticate = authenticate

    async def verify_token(self, token: str) -> AccessToken | None:
        principal = self._authenticate(token)
        if principal is None or not has_scope(principal.role, Scope.MCP):
            return None
        claims: dict[str, Any] = {"tenant": principal.hospital_tenant_id, "role": principal.role.value}
        return AccessToken(token=token, client_id=principal.key_id, scopes=[MCP_SCOPE], claims=claims)
