"""Roles and scopes carried by API keys.

A key belongs to exactly one tenant and one role. Scopes are derived from the
role; endpoints declare the scope they need. The tenant always comes from the
key, never from the request body or a tool argument. Only ``query:all_hospitals``
(admins) widens what a key reads: every hospital's documents, not only its own (ADR 0013).
"""

from __future__ import annotations

from enum import StrEnum


class Role(StrEnum):
    VIEWER = "viewer"
    AUDITOR = "auditor"
    CURATOR = "curator"
    OPERATOR = "operator"
    ADMIN = "admin"


class Scope(StrEnum):
    QUERY = "query"
    GRAPH_READ = "graph:read"
    TELEMETRY_READ = "telemetry:read"
    AUDIT_READ = "audit:read"
    REPLAY = "replay"
    FEEDBACK_WRITE = "feedback:write"
    CURATION_WRITE = "curation:write"
    INGEST = "ingest"
    CONFIG_READ = "config:read"
    CONFIG_WRITE = "config:write"
    SRE_OPERATE = "sre:operate"
    CHAOS = "chaos"
    REDTEAM_RUN = "redteam:run"
    KEYS_MANAGE = "keys:manage"
    TENANTS_MANAGE = "tenants:manage"
    MCP = "mcp"
    #: Move a tenant's active graph version (promote or roll back). Admin only.
    GRAPH_PROMOTE = "graph:promote"
    #: Ask questions of, and explore, every hospital's graph instead of only the key's own. Admin only.
    QUERY_ALL_HOSPITALS = "query:all_hospitals"


_BASE = frozenset({Scope.QUERY, Scope.GRAPH_READ, Scope.FEEDBACK_WRITE, Scope.CONFIG_READ})

ROLE_SCOPES: dict[Role, frozenset[Scope]] = {
    Role.VIEWER: _BASE,
    Role.AUDITOR: _BASE | {Scope.TELEMETRY_READ, Scope.AUDIT_READ, Scope.REPLAY},
    Role.CURATOR: _BASE | {Scope.TELEMETRY_READ, Scope.CURATION_WRITE, Scope.INGEST},
    Role.OPERATOR: _BASE
    | {
        Scope.TELEMETRY_READ,
        Scope.AUDIT_READ,
        Scope.REPLAY,
        Scope.SRE_OPERATE,
        Scope.CHAOS,
        Scope.REDTEAM_RUN,
        Scope.CONFIG_WRITE,
        Scope.INGEST,
        Scope.MCP,
    },
    Role.ADMIN: frozenset(Scope),
}


def scopes_for(role: Role) -> frozenset[Scope]:
    return ROLE_SCOPES[role]


def has_scope(role: Role, scope: Scope) -> bool:
    return scope in ROLE_SCOPES[role]
