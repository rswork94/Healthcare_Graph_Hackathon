"""Serving snapshots by tenant, loaded once and shared by the API, the MCP servers and the agents."""

from __future__ import annotations

import asyncio
from collections.abc import Awaitable, Callable
from datetime import date

from hcgraph.schemas import ALL_HOSPITALS
from hcgraph.storage.snapshot import GraphSnapshot

SnapshotLoader = Callable[[str, date | None], Awaitable[GraphSnapshot | None]]


class SnapshotRegistry:
    """``tenant -> GraphSnapshot``. A tenant with no data resolves to ``None`` (and is not retried per call).

    "As of" snapshots are built on demand and a few are kept, so a question
    about a past date does not rebuild the graph on every request.

    The current snapshot holds the documents in force on the day it was built. On the
    first request of a new day it is rebuilt, so a document that comes into force (or
    expires) at midnight is served without a restart.
    """

    def __init__(
        self, loader: SnapshotLoader, *, keep_as_of: int = 8, today: Callable[[], date] = date.today
    ) -> None:
        self._loader = loader
        self._today = today
        self._current: dict[str, GraphSnapshot | None] = {}
        self._as_of: dict[tuple[str, date], GraphSnapshot | None] = {}
        self._keep_as_of = keep_as_of
        self._locks: dict[str, asyncio.Lock] = {}

    async def get(self, hospital_tenant_id: str, as_of: date | None = None) -> GraphSnapshot | None:
        if as_of is None:
            if hospital_tenant_id in self._current and not self._stale(self._current[hospital_tenant_id]):
                return self._current[hospital_tenant_id]
        elif (hospital_tenant_id, as_of) in self._as_of:
            return self._as_of[(hospital_tenant_id, as_of)]
        lock = self._locks.setdefault(hospital_tenant_id, asyncio.Lock())
        async with lock:
            if as_of is None:
                if hospital_tenant_id not in self._current or self._stale(self._current[hospital_tenant_id]):
                    self._current[hospital_tenant_id] = await self._loader(hospital_tenant_id, None)
                return self._current[hospital_tenant_id]
            key = (hospital_tenant_id, as_of)
            if key not in self._as_of:
                while len(self._as_of) >= self._keep_as_of:
                    self._as_of.pop(next(iter(self._as_of)))
                self._as_of[key] = await self._loader(hospital_tenant_id, as_of)
            return self._as_of[key]

    def _stale(self, snapshot: GraphSnapshot | None) -> bool:
        """A current snapshot built on an earlier day (a tenant with no data is never stale)."""
        return snapshot is not None and snapshot.as_of != self._today()

    def put(self, hospital_tenant_id: str, snapshot: GraphSnapshot | None) -> None:
        self._current[hospital_tenant_id] = snapshot
        self._forget_view(hospital_tenant_id)

    def loaded(self) -> dict[str, GraphSnapshot]:
        return {tenant: snap for tenant, snap in self._current.items() if snap is not None}

    def invalidate(self, hospital_tenant_id: str | None = None) -> None:
        """Forget a tenant's snapshots (all tenants when omitted); the next read reloads them."""
        if hospital_tenant_id is None:
            self._current.clear()
            self._as_of.clear()
            return
        self._current.pop(hospital_tenant_id, None)
        for key in [k for k in self._as_of if k[0] == hospital_tenant_id]:
            self._as_of.pop(key, None)
        self._forget_view(hospital_tenant_id)

    def _forget_view(self, hospital_tenant_id: str) -> None:
        """The all-hospitals view is built from every hospital's graph: a change to one rebuilds it."""
        if hospital_tenant_id != ALL_HOSPITALS:
            self.invalidate(ALL_HOSPITALS)
