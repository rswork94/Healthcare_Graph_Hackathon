"""The graph version registry: one active pointer per tenant, candidates, retired versions.

A graph version is an immutable snapshot (the ingest pipeline keeps every version's
bundle in Blob Storage). What a tenant is served is decided by a pointer, not by
whichever ingest ran last:

- a new ingest registers a **candidate**;
- **promote** moves the pointer to a candidate whose evaluation gate passed; the
  version it replaces is **retired** and remembered for rollback;
- **rollback** moves the pointer back to the version it replaced, in one step.

Cache keys already include the graph version, so moving the pointer retires the
cached answers of the old version without a flush. The history of pointer moves
also answers "which graph was in force on 1 March" for "as of" questions.

State is one JSON file per tenant, written atomically. One API process owns it;
the CLI may run alongside, so every read goes to the file.
"""

from __future__ import annotations

import os
import tempfile
import threading
from datetime import UTC, date, datetime
from pathlib import Path

from hcgraph.schemas.common import TenantId
from hcgraph.schemas.lifecycle import (
    Activation,
    GateStatus,
    GraphVersionInfo,
    TenantVersions,
    VersionEntry,
    VersionsResponse,
)


class VersionNotFoundError(KeyError):
    """The tenant has no registered version of that name."""


class GateNotPassedError(RuntimeError):
    """Promotion needs a passed evaluation gate."""


class NothingToRollBackError(RuntimeError):
    """No version was active before the current one."""


def base_version(served: str) -> str:
    """A served version without the curator-override suffix (``g-abc+cur3`` -> ``g-abc``)."""
    return served.split("+", 1)[0]


class VersionRegistry:
    def __init__(self, directory: Path) -> None:
        self.directory = directory
        self._lock = threading.Lock()

    def _path(self, tenant: str) -> Path:
        TenantVersions(hospital_tenant_id=tenant)  # validates the tenant ID: it names a file
        return self.directory / f"{tenant}.json"

    def load(self, tenant: TenantId) -> TenantVersions:
        path = self._path(tenant)
        if not path.exists():
            return TenantVersions(hospital_tenant_id=tenant)
        return TenantVersions.model_validate_json(path.read_text(encoding="utf-8"))

    def _save(self, state: TenantVersions) -> None:
        path = self._path(state.hospital_tenant_id)
        path.parent.mkdir(parents=True, exist_ok=True)
        handle, temp = tempfile.mkstemp(dir=path.parent, prefix=f".{path.name}.", suffix=".tmp")
        with os.fdopen(handle, "w", encoding="utf-8") as out:
            out.write(state.model_dump_json(indent=2))
        os.replace(temp, path)

    # --- registration -------------------------------------------------------------

    def register(self, tenant: TenantId, entry: VersionEntry, *, actor: str = "system") -> TenantVersions:
        """Add a version. The first version a tenant ever has becomes active (bootstrap)."""
        with self._lock:
            state = self.load(tenant)
            if state.entry(entry.graph_version) is not None:
                return state
            if state.active is None:
                entry = entry.model_copy(update={"status": "active"})
                state.active = entry.graph_version
                state.history.append(
                    Activation(graph_version=entry.graph_version, action="bootstrap", actor=actor)
                )
            else:
                entry = entry.model_copy(update={"status": "candidate"})
            state.versions.append(entry)
            self._save(state)
            return state

    def record_gate(self, tenant: TenantId, graph_version: str, *, passed: bool, run: str) -> TenantVersions:
        with self._lock:
            state = self.load(tenant)
            entry = state.entry(graph_version)
            if entry is None:
                raise VersionNotFoundError(graph_version)
            entry.gate = GateStatus(passed=passed, run=run)
            self._save(state)
            return state

    # --- the pointer ------------------------------------------------------------------

    def promote(
        self, tenant: TenantId, graph_version: str, *, actor: str, require_gate: bool = True
    ) -> tuple[str, str | None]:
        """Point the tenant at ``graph_version``. Returns ``(active, previous)``."""
        with self._lock:
            state = self.load(tenant)
            entry = state.entry(graph_version)
            if entry is None:
                raise VersionNotFoundError(graph_version)
            previous = state.active
            if previous == graph_version:
                return graph_version, previous
            if require_gate and entry.gate.passed is not True:
                reason = (
                    "has not been evaluated" if entry.gate.passed is None else "failed its evaluation gate"
                )
                raise GateNotPassedError(f"{graph_version} {reason}")
            if previous is not None:
                old = state.entry(previous)
                if old is not None:
                    old.status = "retired"
                state.previous.append(previous)
            entry.status = "active"
            state.active = graph_version
            state.history.append(Activation(graph_version=graph_version, action="promote", actor=actor))
            self._save(state)
            return graph_version, previous

    def rollback(self, tenant: TenantId, *, actor: str) -> tuple[str, str | None]:
        """Point the tenant back at the version the current one replaced. Returns ``(active, previous)``."""
        with self._lock:
            state = self.load(tenant)
            while state.previous and state.entry(state.previous[-1]) is None:
                state.previous.pop()
            if not state.previous or state.active is None:
                raise NothingToRollBackError(f"{tenant} has no earlier version to roll back to")
            target = state.previous.pop()
            current = state.active
            old = state.entry(current)
            if old is not None:
                old.status = "retired"
            entry = state.entry(target)
            assert entry is not None
            entry.status = "active"
            state.active = target
            state.history.append(Activation(graph_version=target, action="rollback", actor=actor))
            self._save(state)
            return target, current

    def active_on(self, tenant: TenantId, day: date) -> str | None:
        """The version that was active at the end of ``day``, from the pointer history."""
        found: str | None = None
        for move in self.load(tenant).history:
            if move.at.astimezone(UTC).date() <= day:
                found = move.graph_version
        return found

    # --- views ------------------------------------------------------------------------

    def describe(self, tenant: TenantId) -> VersionsResponse:
        state = self.load(tenant)
        ordered = sorted(state.versions, key=lambda v: (v.created_at, v.graph_version), reverse=True)
        return VersionsResponse(
            active=state.active or "",
            versions=[
                GraphVersionInfo(
                    graph_version=v.graph_version,
                    created_at=v.created_at,
                    status=v.status,
                    entities=v.entities,
                    edges=v.edges,
                    documents=v.documents,
                    gate=v.gate,
                )
                for v in ordered
            ],
        )


def now_utc() -> datetime:
    return datetime.now(UTC)
