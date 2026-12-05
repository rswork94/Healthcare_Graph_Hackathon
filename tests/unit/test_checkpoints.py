"""Checkpoint serialization (only contract types are rebuilt) and the in-force rule for documents."""

from __future__ import annotations

import logging
from dataclasses import dataclass
from datetime import date
from pathlib import Path

import pytest
from langgraph.checkpoint.base import empty_checkpoint

from hcgraph.graph.checkpoints import (
    checkpoint_serializer,
    checkpoint_types,
    drop_threads,
    other_threads,
    sqlite_checkpointer,
)
from hcgraph.schemas import DocumentStatus, Entity, NodeType, RelationType
from hcgraph.storage.snapshot import in_force


def test_allowlist_is_the_contract_models_and_enums_of_the_schemas_package() -> None:
    allowed = set(checkpoint_types())
    for expected in (
        ("hcgraph.schemas.kg", "Entity"),
        ("hcgraph.schemas.kg", "Edge"),
        ("hcgraph.schemas.kg", "Chunk"),
        ("hcgraph.schemas.kg", "IngestManifest"),
        ("hcgraph.schemas.kg", "DocumentStatus"),
        ("hcgraph.schemas.kg", "RelationType"),
        ("hcgraph.schemas.answer", "TraceEvent"),
    ):
        assert expected in allowed
    assert all(module.startswith("hcgraph.schemas.") for module, _ in allowed)
    # Names a schema module merely imports are not part of the list.
    assert not {name for _, name in allowed} & {"BaseModel", "StrEnum", "Enum"}


def test_contract_models_round_trip_without_an_unregistered_type_warning(
    caplog: pytest.LogCaptureFixture,
) -> None:
    serde = checkpoint_serializer()
    entity = Entity(
        entity_id="drug:rxnorm:11289",
        hospital_tenant_id="shared",
        name="warfarin",
        type=NodeType.DRUG,
        aliases=["Coumadin"],
    )
    state = {"entities": [entity], "relation": RelationType.INTERACTS_WITH, "as_of": date(2026, 6, 1)}
    with caplog.at_level(logging.WARNING):
        restored = serde.loads_typed(serde.dumps_typed(state))
    assert restored == state
    assert isinstance(restored["entities"][0], Entity)
    assert restored["relation"] is RelationType.INTERACTS_WITH
    assert "unregistered type" not in caplog.text


@dataclass
class NotAContract:
    """A type outside ``hcgraph.schemas``: the serializer must not rebuild it."""

    value: str


def test_a_type_outside_the_contracts_is_not_rebuilt() -> None:
    serde = checkpoint_serializer()
    restored = serde.loads_typed(serde.dumps_typed({"item": NotAContract("x")}))
    assert not isinstance(restored["item"], NotAContract)


async def test_threads_can_be_listed_and_dropped(tmp_path: Path) -> None:
    async with sqlite_checkpointer(tmp_path / "deep" / "checkpoints.sqlite") as saver:
        assert await other_threads(saver, keep=[]) == []
        for thread in ("run-1:shared", "run-1:hosp_alpha", "run-2:shared"):
            config = {"configurable": {"thread_id": thread, "checkpoint_ns": ""}}
            await saver.aput(config, empty_checkpoint(), {}, {})  # type: ignore[arg-type]
        assert await other_threads(saver, keep=[]) == ["run-1:hosp_alpha", "run-1:shared", "run-2:shared"]
        assert await other_threads(saver, keep=["run-2:shared"]) == ["run-1:hosp_alpha", "run-1:shared"]

        await drop_threads(saver, ["run-1:hosp_alpha", "run-1:shared"])
        assert await other_threads(saver, keep=[]) == ["run-2:shared"]
        await drop_threads(saver, [])
        assert await other_threads(saver, keep=[]) == ["run-2:shared"]


START, END = date(2026, 1, 1), date(2026, 3, 31)


@pytest.mark.parametrize(
    ("status", "effective_from", "effective_to", "as_of", "expected"),
    [
        # An effective document: both ends of its range are included, an open end means "until replaced".
        (DocumentStatus.EFFECTIVE, START, None, date(2025, 12, 31), False),
        (DocumentStatus.EFFECTIVE, START, None, START, True),
        (DocumentStatus.EFFECTIVE, START, None, date(2030, 1, 1), True),
        (DocumentStatus.EFFECTIVE, START, END, END, True),
        (DocumentStatus.EFFECTIVE, START, END, date(2026, 4, 1), False),
        (DocumentStatus.EFFECTIVE, None, None, date(2026, 6, 1), True),
        # A superseded document was in force inside its range, which is what "as of" a past date asks.
        (DocumentStatus.SUPERSEDED, START, END, date(2026, 2, 1), True),
        (DocumentStatus.SUPERSEDED, START, END, date(2026, 4, 1), False),
        (DocumentStatus.SUPERSEDED, START, END, date(2025, 12, 31), False),
        # Nobody recorded when it stopped applying: treated as ended.
        (DocumentStatus.SUPERSEDED, START, None, date(2026, 2, 1), False),
        # Approved documents wait for their start date and need one.
        (DocumentStatus.APPROVED, START, None, date(2025, 12, 31), False),
        (DocumentStatus.APPROVED, START, None, START, True),
        (DocumentStatus.APPROVED, None, None, date(2026, 6, 1), False),
        # Drafts and quarantined documents are never in force, whatever their dates say.
        (DocumentStatus.DRAFT, START, None, date(2026, 2, 1), False),
        (DocumentStatus.QUARANTINED, START, None, date(2026, 2, 1), False),
        (DocumentStatus.QUARANTINED, None, None, date(2026, 2, 1), False),
    ],
)
def test_in_force_rule(
    status: DocumentStatus,
    effective_from: date | None,
    effective_to: date | None,
    as_of: date,
    expected: bool,
) -> None:
    assert in_force(status, effective_from, effective_to, as_of) is expected
