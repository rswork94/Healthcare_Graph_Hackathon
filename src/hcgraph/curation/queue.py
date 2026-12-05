"""The curation queue: what a person should look at in a tenant's graph, and their decisions.

Three kinds of item, found in the tenant's served view (shared library plus its own):

- ``low_confidence``: an edge in force whose extraction confidence is below 0.85;
- ``merge_candidate``: two entities of the same type whose names (or aliases) are nearly
  the same, with the same numbers in them and no conflicting code (two RxNorm codes, two
  regulation sections); the entity with codes, then more relations, is proposed as the
  one to keep;
- ``contradiction``: a drug with more than one formulary tier in force at once; the
  tenant's own edge, then the one from the newest document, is proposed as the winner.

A decision is stored as an override (``hcgraph.storage.overrides``) and applied every
time the graph is loaded, so the item leaves the open queue and stays listed with its
status. Nothing here edits a stored graph version.
"""

from __future__ import annotations

import hashlib
import re
from collections import defaultdict
from datetime import date
from difflib import SequenceMatcher

from hcgraph.schemas.kg import Edge, Entity, RelationType
from hcgraph.schemas.lifecycle import CurationItem, CurationOverride
from hcgraph.storage.overrides import ALLOWED, STATUS_OF
from hcgraph.storage.snapshot import GraphSnapshot

LOW_CONFIDENCE = 0.85
#: Clinical names one syllable apart are often different things (neurotoxicity, nephrotoxicity:
#: 0.89), so only very close names are proposed; a person still decides every merge.
MERGE_SIMILARITY = 0.92
#: Relations a head may have only one tail of at a time (one tier per drug per formulary).
FUNCTIONAL = {RelationType.COVERED_UNDER}

_WORD = re.compile(r"[^0-9a-z]+")
_DIGITS = re.compile(r"\d+")


class UnknownItemError(KeyError):
    pass


class InvalidActionError(ValueError):
    pass


def _digest(*parts: str) -> str:
    return hashlib.sha256("|".join(parts).encode()).hexdigest()[:12]


def _norm(name: str) -> str:
    return _WORD.sub(" ", name.casefold()).strip()


def _label(snapshot: GraphSnapshot, entity_id: str) -> str:
    entity = snapshot.entities.get(entity_id)
    return entity.name if entity is not None else entity_id


def _edge_text(snapshot: GraphSnapshot, edge: Edge) -> str:
    return f"{_label(snapshot, edge.head_id)} {edge.relation.value} {_label(snapshot, edge.tail_id)}"


def _active_edges(snapshot: GraphSnapshot) -> list[Edge]:
    return [e for e in snapshot.edges.values() if e.edge_id not in snapshot.inactive_edge_ids]


def low_confidence(snapshot: GraphSnapshot) -> list[CurationItem]:
    items = []
    for edge in sorted(_active_edges(snapshot), key=lambda e: (e.confidence, e.edge_id)):
        if edge.confidence >= LOW_CONFIDENCE:
            continue
        docs = ", ".join(edge.doc_ids[:3]) or "no document"
        items.append(
            CurationItem(
                item_id=f"low-{_digest(edge.edge_id)}",
                kind="low_confidence",
                summary=f"{_edge_text(snapshot, edge)} (confidence {edge.confidence:.2f}, from {docs})",
                edge_ids=[edge.edge_id],
                entity_ids=[edge.head_id, edge.tail_id],
                confidence=round(edge.confidence, 4),
            )
        )
    return items


def _rank_to_keep(entity: Entity, degree: dict[str, int]) -> tuple[int, int, str]:
    return (-len(entity.codes), -degree.get(entity.entity_id, 0), entity.entity_id)


def _codes(entity: Entity) -> dict[str, str]:
    """The entity's codes by system, including one carried by a coded ID (``reg:disha:37``)."""
    codes = {system.casefold(): str(code) for system, code in entity.codes.items()}
    parts = entity.entity_id.split(":")
    if len(parts) >= 3 and parts[1] != "local":
        codes.setdefault(parts[1].casefold(), ":".join(parts[2:]))
    return codes


def _distinct_codes(first: Entity, second: Entity) -> bool:
    """Two different codes in one code system are two concepts, however alike their names."""
    a, b = _codes(first), _codes(second)
    return any(a[system] != b[system] for system in a.keys() & b.keys())


def merge_candidates(snapshot: GraphSnapshot) -> list[CurationItem]:
    degree: dict[str, int] = defaultdict(int)
    for edge in _active_edges(snapshot):
        degree[edge.head_id] += 1
        degree[edge.tail_id] += 1
    by_type: dict[str, list[Entity]] = defaultdict(list)
    for entity in snapshot.entities.values():
        by_type[entity.type.value].append(entity)
    items = []
    for entities in by_type.values():
        names = {e.entity_id: {_norm(n) for n in [e.name, *e.aliases] if _norm(n)} for e in entities}
        ordered = sorted(entities, key=lambda e: e.entity_id)
        for i, first in enumerate(ordered):
            for second in ordered[i + 1 :]:
                if _distinct_codes(first, second):
                    continue
                best = 0.0
                for a in names[first.entity_id]:
                    for b in names[second.entity_id]:
                        if _DIGITS.findall(a) != _DIGITS.findall(b):
                            continue
                        matcher = SequenceMatcher(None, a, b)
                        if (
                            matcher.real_quick_ratio() < MERGE_SIMILARITY
                            or matcher.quick_ratio() < MERGE_SIMILARITY
                        ):
                            continue
                        best = max(best, matcher.ratio())
                if best < MERGE_SIMILARITY:
                    continue
                keep, drop = sorted((first, second), key=lambda e: _rank_to_keep(e, degree))
                items.append(
                    CurationItem(
                        item_id=f"mrg-{_digest(keep.entity_id, drop.entity_id)}",
                        kind="merge_candidate",
                        summary=(
                            f"{keep.type.value} '{drop.name}' ({drop.entity_id}) looks like "
                            f"'{keep.name}' ({keep.entity_id}): name similarity {best:.2f}"
                        ),
                        entity_ids=[keep.entity_id, drop.entity_id],
                        confidence=round(best, 4),
                    )
                )
    return sorted(items, key=lambda i: (-(i.confidence or 0.0), i.item_id))


def _newest(snapshot: GraphSnapshot, edge: Edge) -> date:
    days = [
        d.effective_from
        for doc_id in edge.doc_ids
        if (d := snapshot.documents.get(doc_id)) is not None and d.effective_from is not None
    ]
    return max(days, default=date.min)


def _own(snapshot: GraphSnapshot, edge: Edge) -> bool:
    """Whether one of the tenant's own documents supports the edge.

    The merged view stamps every edge with the tenant's ID, so the documents decide.
    """
    tenant = snapshot.hospital_tenant_id
    return any(
        (d := snapshot.documents.get(doc_id)) is not None and d.hospital_tenant_id == tenant
        for doc_id in edge.doc_ids
    )


def contradictions(snapshot: GraphSnapshot) -> list[CurationItem]:
    groups: dict[tuple[str, str], list[Edge]] = defaultdict(list)
    for edge in _active_edges(snapshot):
        if edge.relation in FUNCTIONAL:
            groups[(edge.head_id, edge.relation.value)].append(edge)
    items = []
    for (head, relation), edges in sorted(groups.items()):
        if len({e.tail_id for e in edges}) < 2:
            continue
        ranked = sorted(
            edges,
            key=lambda e: (not _own(snapshot, e), -_newest(snapshot, e).toordinal(), -e.confidence),
        )
        tails = ", ".join(
            f"{_label(snapshot, e.tail_id)} ({', '.join(e.doc_ids[:2]) or 'no document'})" for e in ranked
        )
        items.append(
            CurationItem(
                item_id=f"con-{_digest(head, relation)}",
                kind="contradiction",
                summary=f"{_label(snapshot, head)} {relation} more than one value in force: {tails}",
                edge_ids=[e.edge_id for e in ranked],
                entity_ids=[head],
                confidence=round(min(e.confidence for e in ranked), 4),
            )
        )
    return items


def decided_item(override: CurationOverride) -> CurationItem:
    return CurationItem(
        item_id=override.item_id,
        kind=override.kind,
        summary=override.summary,
        edge_ids=list(override.edge_ids),
        entity_ids=list(override.entity_ids),
        status=STATUS_OF[override.action],
    )


def build_queue(
    snapshot: GraphSnapshot | None, decided: dict[str, CurationOverride], *, include_decided: bool = True
) -> list[CurationItem]:
    """Open items first (contradictions, then low confidence, then merges), then decided ones."""
    found: list[CurationItem] = []
    if snapshot is not None:
        found = [*contradictions(snapshot), *low_confidence(snapshot), *merge_candidates(snapshot)]
    open_items = [i for i in found if i.item_id not in decided]
    if not include_decided:
        return open_items
    closed = sorted(decided.values(), key=lambda o: -o.seq)
    return [*open_items, *(decided_item(o) for o in closed)]


def validate(item: CurationItem, action: str) -> None:
    if action not in ALLOWED[item.kind]:
        allowed = ", ".join(sorted(ALLOWED[item.kind]))
        raise InvalidActionError(f"a {item.kind} item accepts {allowed}, not {action}")


def find(items: list[CurationItem], item_id: str) -> CurationItem:
    found = next((i for i in items if i.item_id == item_id), None)
    if found is None:
        raise UnknownItemError(item_id)
    return found
