"""Step 3: map extracted names to unified node IDs and fold triples into weighted edges.

A triple arrives with its head and tail as the document wrote them ("Coumadin",
"I48.91", "PA-A-104"). Each is resolved against the gazetteer (code patterns,
synonym table, fuzzy match) to one canonical ID (``drug:rxnorm:11289``,
``cond:icd10:I48.91``, ``pa:PA-A-104``), so the brand, the generic and the code
all meet in one node.

A name the gazetteer does not know is kept as a provisional entity
(``drug:local:<slug>``) rather than dropped: losing a real fact is worse than
carrying an unreviewed node. Provisional entities are counted in the graph
quality metrics and are what a curator reviews first.

Edge weight is ``confidence x ln(1 + supporting chunks) x relation prior``.
"""

from __future__ import annotations

import hashlib
import re
from collections import Counter
from collections.abc import Iterable, Sequence
from dataclasses import dataclass, field

from hcgraph.pipelines.extraction import HEAD_ID_KEY, SOURCE_KEY, TAIL_ID_KEY
from hcgraph.schemas import Chunk, Edge, Entity, NodeType, RelationType, Triple
from hcgraph.schemas.ontology import (
    ID_PREFIX_TYPES,
    SYMMETRIC_RELATIONS,
    edge_weight,
    node_type_of,
    relation_allows,
)
from hcgraph.terminology.gazetteer import Gazetteer

NORMALIZER_VERSION = "normalizer-1"

PROVISIONAL_MARK = "local"
_PREFIX_OF_TYPE: dict[NodeType, str] = {}
for _prefix, _type in ID_PREFIX_TYPES.items():
    _PREFIX_OF_TYPE.setdefault(_type, _prefix)

#: Attributes whose disagreement between sources is worth surfacing.
_CONFLICT_KEYS = frozenset({"severity", "dose", "threshold", "quantity_limit", "frequency", "tier"})


@dataclass
class NormalizationResult:
    entities: list[Entity] = field(default_factory=list)
    edges: list[Edge] = field(default_factory=list)
    #: The same triples with ``head`` and ``tail`` replaced by canonical IDs.
    triples: list[Triple] = field(default_factory=list)
    #: chunk_id -> entity IDs mentioned in it.
    chunk_entities: dict[str, list[str]] = field(default_factory=dict)
    resolution_methods: Counter[str] = field(default_factory=Counter)
    provisional_entity_ids: list[str] = field(default_factory=list)
    dropped_triples: int = 0
    attribute_conflicts: int = 0


def provisional_id(surface: str, node_type: NodeType) -> str:
    slug = re.sub(r"[^a-z0-9]+", "-", surface.casefold()).strip("-")[:60] or "unnamed"
    return f"{_PREFIX_OF_TYPE[node_type]}{PROVISIONAL_MARK}:{slug}"


def is_provisional(entity_id: str) -> bool:
    return f":{PROVISIONAL_MARK}:" in entity_id


def edge_id(head_id: str, relation: RelationType, tail_id: str) -> str:
    return (
        "e:"
        + hashlib.sha1(f"{head_id}|{relation.value}|{tail_id}".encode(), usedforsecurity=False).hexdigest()[
            :20
        ]
    )


class EntityNormalizer:
    def __init__(self, gazetteer: Gazetteer) -> None:
        self._gazetteer = gazetteer

    def _resolve(
        self, surface: str, claimed: NodeType, coded_id: str | None, methods: Counter[str]
    ) -> tuple[str, NodeType]:
        if coded_id:
            concept = self._gazetteer.get(coded_id)
            if concept is not None:
                methods["code"] += 1
                return concept.entity_id, concept.type
        resolution = self._gazetteer.resolve(surface, claimed)
        if resolution.entity_id is not None and resolution.type is not None:
            methods[resolution.method] += 1
            return resolution.entity_id, resolution.type
        if coded_id and node_type_of(coded_id) is not None:
            # A coded concept the gazetteer does not list: its code is still a canonical ID.
            methods["code_unlisted"] += 1
            return coded_id, node_type_of(coded_id) or claimed
        methods["provisional"] += 1
        return provisional_id(surface, claimed), claimed

    def normalize(
        self, hospital_tenant_id: str, triples: Iterable[Triple], chunks: Sequence[Chunk]
    ) -> NormalizationResult:
        result = NormalizationResult()
        chunk_order = {c.chunk_id: (c.doc_id, c.order) for c in chunks}
        surfaces: dict[str, Counter[str]] = {}
        types: dict[str, NodeType] = {}
        evidence: dict[str, str] = {}
        grouped: dict[tuple[str, RelationType, str], list[Triple]] = {}

        for triple in sorted(
            triples, key=lambda t: (chunk_order.get(t.provenance, ("", 0)), t.relation.value, t.head, t.tail)
        ):
            attributes = dict(triple.attributes)
            head_id, head_type = self._resolve(
                triple.head, triple.head_type, attributes.pop(HEAD_ID_KEY, None), result.resolution_methods
            )
            tail_id, tail_type = self._resolve(
                triple.tail, triple.tail_type, attributes.pop(TAIL_ID_KEY, None), result.resolution_methods
            )
            if head_id == tail_id or not relation_allows(triple.relation, head_type, tail_type):
                if head_id != tail_id and relation_allows(triple.relation, tail_type, head_type):
                    # Stated backwards: turn the IDs, the types and the surface names round together.
                    head_id, tail_id, head_type, tail_type = tail_id, head_id, tail_type, head_type
                    triple = triple.model_copy(update={"head": triple.tail, "tail": triple.head})
                else:
                    result.dropped_triples += 1
                    continue
            if triple.relation in SYMMETRIC_RELATIONS and tail_id < head_id:
                head_id, tail_id, head_type, tail_type = tail_id, head_id, tail_type, head_type
                triple = triple.model_copy(update={"head": triple.tail, "tail": triple.head})
            for entity_id, node_type, surface in (
                (head_id, head_type, triple.head),
                (tail_id, tail_type, triple.tail),
            ):
                types[entity_id] = node_type
                surfaces.setdefault(entity_id, Counter())[surface.strip()] += 1
                evidence.setdefault(entity_id, triple.evidence_span)
            normalized = triple.model_copy(
                update={
                    "head": head_id,
                    "tail": tail_id,
                    "head_type": head_type,
                    "tail_type": tail_type,
                    "attributes": attributes,
                }
            )
            result.triples.append(normalized)
            grouped.setdefault((head_id, triple.relation, tail_id), []).append(normalized)

        # --- edges ------------------------------------------------------------
        for (head_id, relation, tail_id), members in sorted(
            grouped.items(), key=lambda kv: (kv[0][0], kv[0][1].value, kv[0][2])
        ):
            chunk_ids = sorted({t.provenance for t in members}, key=lambda c: chunk_order.get(c, ("", 0)))
            doc_ids = sorted({t.doc_id for t in members if t.doc_id})
            confidence = max(t.confidence for t in members)
            merged: dict[str, str] = {}
            sources: set[str] = set()
            for member in members:
                for key, value in member.attributes.items():
                    if key == SOURCE_KEY:
                        sources.add(value)
                        continue
                    if key.startswith("_") or not value:
                        continue
                    if key in merged and merged[key].casefold() != value.casefold() and key in _CONFLICT_KEYS:
                        result.attribute_conflicts += 1
                    merged.setdefault(key, value)
            if sources:
                merged["source"] = "+".join(sorted(sources))
            result.edges.append(
                Edge(
                    edge_id=edge_id(head_id, relation, tail_id),
                    hospital_tenant_id=hospital_tenant_id,
                    head_id=head_id,
                    relation=relation,
                    tail_id=tail_id,
                    weight=edge_weight(confidence, len(chunk_ids), relation),
                    confidence=confidence,
                    supporting_chunk_ids=chunk_ids,
                    doc_ids=doc_ids,
                    attributes=merged,
                )
            )

        # --- chunk <-> entity pointers -----------------------------------------
        in_graph = set(types)
        entity_chunks: dict[str, list[str]] = {entity_id: [] for entity_id in in_graph}
        triple_entities: dict[str, set[str]] = {}
        for triple in result.triples:
            triple_entities.setdefault(triple.provenance, set()).update((triple.head, triple.tail))
        for chunk in sorted(chunks, key=lambda c: (c.doc_id, c.order)):
            mentioned = [
                m.entity_id for m in self._gazetteer.find_mentions(chunk.text) if m.entity_id in in_graph
            ]
            ordered = list(dict.fromkeys([*mentioned, *sorted(triple_entities.get(chunk.chunk_id, ()))]))
            result.chunk_entities[chunk.chunk_id] = ordered
            for entity_id in ordered:
                entity_chunks[entity_id].append(chunk.chunk_id)

        # --- entities -----------------------------------------------------------
        for entity_id in sorted(in_graph):
            concept = self._gazetteer.get(entity_id)
            seen = [s for s, _ in surfaces[entity_id].most_common() if s]
            if concept is not None:
                name = concept.name
                aliases = list(concept.aliases)
                codes = dict(concept.codes)
                description = self._gazetteer.describe(entity_id)
            else:
                name = (
                    self._gazetteer.name_of(entity_id)
                    if not is_provisional(entity_id)
                    else (seen[0] if seen else entity_id)
                )
                aliases = [s for s in seen if s.casefold() != name.casefold()][:6]
                codes = {"provisional": "true"} if is_provisional(entity_id) else {}
                quote = evidence.get(entity_id, "")
                description = f"{name} ({types[entity_id].value})" + (f": {quote[:240]}" if quote else "")
                if is_provisional(entity_id):
                    result.provisional_entity_ids.append(entity_id)
            result.entities.append(
                Entity(
                    entity_id=entity_id,
                    hospital_tenant_id=hospital_tenant_id,
                    type=types[entity_id],
                    name=name,
                    aliases=aliases,
                    description=description,
                    codes=codes,
                    chunk_ids=entity_chunks[entity_id],
                )
            )
        return result


def entity_embedding_text(entity: Entity) -> str:
    """What is embedded for an entity (level 1 of the three embedding levels)."""
    return entity.description or f"{entity.name} ({entity.type.value})"
