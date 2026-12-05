"""The serving snapshot follows the calendar, and cached answers follow the edges it serves."""

from __future__ import annotations

from datetime import date
from types import SimpleNamespace
from typing import Any

from hcgraph.storage.registry import SnapshotRegistry
from hcgraph.storage.snapshot import GraphSnapshot


class Calendar:
    def __init__(self, day: date) -> None:
        self.day = day

    def __call__(self) -> date:
        return self.day


def registry(calendar: Calendar, *, empty: set[str] | None = None) -> tuple[SnapshotRegistry, list[str]]:
    loads: list[str] = []

    async def loader(tenant: str, as_of: date | None) -> Any:
        loads.append(tenant)
        if tenant in (empty or set()):
            return None
        return SimpleNamespace(as_of=as_of or calendar())

    return SnapshotRegistry(loader, today=calendar), loads


async def test_the_current_snapshot_is_rebuilt_on_the_first_request_of_a_new_day() -> None:
    calendar = Calendar(date(2026, 12, 5))
    snapshots, loads = registry(calendar)
    first = await snapshots.get("hosp_alpha")
    assert await snapshots.get("hosp_alpha") is first
    assert loads == ["hosp_alpha"]

    calendar.day = date(2026, 12, 6)
    rebuilt = await snapshots.get("hosp_alpha")
    assert rebuilt is not first and rebuilt.as_of == date(2026, 12, 6)  # type: ignore[union-attr]
    assert await snapshots.get("hosp_alpha") is rebuilt
    assert loads == ["hosp_alpha", "hosp_alpha"]


async def test_a_tenant_without_data_is_not_retried_and_as_of_snapshots_do_not_expire() -> None:
    calendar = Calendar(date(2026, 12, 5))
    snapshots, loads = registry(calendar, empty={"hosp_gamma"})
    assert await snapshots.get("hosp_gamma") is None
    past = await snapshots.get("hosp_alpha", date(2026, 1, 1))
    calendar.day = date(2026, 12, 6)
    assert await snapshots.get("hosp_gamma") is None
    assert await snapshots.get("hosp_alpha", date(2026, 1, 1)) is past
    assert loads == ["hosp_gamma", "hosp_alpha"]


def test_the_cache_key_digest_changes_only_when_the_served_edges_change() -> None:
    digest = GraphSnapshot.served_set_id.func  # type: ignore[attr-defined]
    before = digest(SimpleNamespace(inactive_edge_ids={"e2", "e1"}))
    assert digest(SimpleNamespace(inactive_edge_ids={"e1", "e2"})) == before
    assert digest(SimpleNamespace(inactive_edge_ids={"e1"})) != before
    assert len(before) == 10
