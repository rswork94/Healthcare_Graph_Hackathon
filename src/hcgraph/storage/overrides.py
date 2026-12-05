"""Curator decisions, stored as versioned overrides and applied when a tenant's graph is loaded.

A decision never edits a stored graph version: versions stay immutable, so a
rollback or a replay sees exactly what was served then. Instead each decision is
appended to a log with a sequence number, and the overrides of a tenant are
applied to its partitions every time its snapshot is built. The served graph
version becomes ``<graph version>+cur<seq>`` (the last effective decision), so cache
keys and traces change with every decision and a replay can apply the same ones.

What each decision does to the tenant's view:

- ``low_confidence`` + ``approve``: the edge's confidence becomes 1.0 (its weight follows);
- ``low_confidence`` + ``reject``: the edge is removed;
- ``merge_candidate`` + ``merge``: the second entity is folded into the first
  (edges, passages and communities re-pointed, its name kept as an alias);
- ``contradiction`` + ``resolve``: the first edge is kept, the others are removed.

A ``reject`` of a merge candidate or a contradiction only closes the item.
"""

from __future__ import annotations

import dataclasses
import threading
from pathlib import Path
from typing import Any

from hcgraph.schemas.lifecycle import CurationOverride
from hcgraph.schemas.ontology import edge_weight
from hcgraph.storage.snapshot import PartitionRecords

EFFECTIVE = {
    ("low_confidence", "approve"),
    ("low_confidence", "reject"),
    ("merge_candidate", "merge"),
    ("contradiction", "resolve"),
}

#: The actions each kind of item accepts.
ALLOWED = {
    "low_confidence": {"approve", "reject"},
    "merge_candidate": {"merge", "reject"},
    "contradiction": {"resolve", "reject"},
}

STATUS_OF = {"approve": "approved", "reject": "rejected", "merge": "merged", "resolve": "resolved"}


class OverrideStore:
    """Append-only JSONL of curator decisions."""

    def __init__(self, path: Path) -> None:
        self.path = path
        self._lock = threading.Lock()

    def all(self) -> list[CurationOverride]:
        if not self.path.exists():
            return []
        return [
            CurationOverride.model_validate_json(line)
            for line in self.path.read_text(encoding="utf-8").splitlines()
            if line.strip()
        ]

    def for_tenant(self, tenant: str, upto: int | None = None) -> list[CurationOverride]:
        return [o for o in self.all() if o.hospital_tenant_id == tenant and (upto is None or o.seq <= upto)]

    def effective(self, tenant: str, upto: int | None = None) -> list[CurationOverride]:
        """The decisions that change the tenant's view, oldest first (later decisions on an item win)."""
        latest: dict[str, CurationOverride] = {}
        for override in self.for_tenant(tenant, upto):
            latest[override.item_id] = override
        return sorted((o for o in latest.values() if (o.kind, o.action) in EFFECTIVE), key=lambda o: o.seq)

    def decided(self, tenant: str) -> dict[str, CurationOverride]:
        latest: dict[str, CurationOverride] = {}
        for override in self.for_tenant(tenant):
            latest[override.item_id] = override
        return latest

    def append(self, **fields: Any) -> CurationOverride:
        with self._lock:
            existing = self.all()
            override = CurationOverride(seq=(existing[-1].seq + 1) if existing else 1, **fields)
            self.path.parent.mkdir(parents=True, exist_ok=True)
            with self.path.open("a", encoding="utf-8") as handle:
                handle.write(override.model_dump_json() + "\n")
            return override


def served_version(graph_version: str, overrides: list[CurationOverride]) -> str:
    return f"{graph_version}+cur{overrides[-1].seq}" if overrides else graph_version


def apply_overrides(
    parts: list[PartitionRecords], overrides: list[CurationOverride]
) -> list[PartitionRecords]:
    """Copies of ``parts`` with the decisions applied, in order. The inputs are not changed."""
    out = [
        dataclasses.replace(
            p,
            documents=list(p.documents),
            chunks=list(p.chunks),
            entities=list(p.entities),
            edges=list(p.edges),
            communities=list(p.communities),
        )
        for p in parts
    ]
    known_entities = {e.entity_id for p in out for e in p.entities}
    for override in overrides:
        action = (override.kind, override.action)
        if action == ("low_confidence", "reject"):
            dropped = set(override.edge_ids)
            for part in out:
                part.edges = [e for e in part.edges if e.edge_id not in dropped]
        elif action == ("contradiction", "resolve"):
            dropped = set(override.edge_ids[1:])
            for part in out:
                part.edges = [e for e in part.edges if e.edge_id not in dropped]
        elif action == ("low_confidence", "approve"):
            approved = set(override.edge_ids)
            for part in out:
                part.edges = [
                    e.model_copy(
                        update={
                            "confidence": 1.0,
                            "weight": edge_weight(1.0, len(e.supporting_chunk_ids), e.relation),
                        }
                    )
                    if e.edge_id in approved
                    else e
                    for e in part.edges
                ]
        elif action == ("merge_candidate", "merge") and len(override.entity_ids) >= 2:
            keep, drop = override.entity_ids[0], override.entity_ids[1]
            if keep not in known_entities or keep == drop:
                continue
            _merge(out, keep, drop)
            known_entities.discard(drop)
    return out


def _merge(parts: list[PartitionRecords], keep: str, drop: str) -> None:
    dropped = next((e for p in parts for e in p.entities if e.entity_id == drop), None)
    aliases = [dropped.name, *dropped.aliases] if dropped is not None else []

    def swap(entity_id: str) -> str:
        return keep if entity_id == drop else entity_id

    for part in parts:
        part.entities = [
            e.model_copy(update={"aliases": list(dict.fromkeys([*e.aliases, *aliases]))})
            if e.entity_id == keep
            else e
            for e in part.entities
            if e.entity_id != drop
        ]
        edges = []
        for edge in part.edges:
            if drop in (edge.head_id, edge.tail_id):
                edge = edge.model_copy(update={"head_id": swap(edge.head_id), "tail_id": swap(edge.tail_id)})
            if edge.head_id != edge.tail_id:
                edges.append(edge)
        part.edges = edges
        part.chunks = [
            c.model_copy(update={"entity_ids": list(dict.fromkeys(swap(i) for i in c.entity_ids))})
            if drop in c.entity_ids
            else c
            for c in part.chunks
        ]
        part.communities = [
            c.model_copy(update={"entity_ids": list(dict.fromkeys(swap(i) for i in c.entity_ids))})
            if drop in c.entity_ids
            else c
            for c in part.communities
        ]
