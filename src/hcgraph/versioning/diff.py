"""The diff between two graph versions: pure data in, pure data out.

Both sides are the tenant's view (the shared library merged with the tenant's own
partition), so the diff shows what a question asked by that tenant can now see.
"""

from __future__ import annotations

from collections.abc import Iterable
from dataclasses import dataclass, field

from hcgraph.schemas import DocumentRecord, Edge, Entity
from hcgraph.schemas.lifecycle import EdgeRef, GraphDiff


@dataclass(frozen=True)
class GraphContent:
    documents: dict[str, DocumentRecord] = field(default_factory=dict)
    entities: dict[str, Entity] = field(default_factory=dict)
    edges: dict[str, Edge] = field(default_factory=dict)

    @classmethod
    def of(
        cls, documents: Iterable[DocumentRecord], entities: Iterable[Entity], edges: Iterable[Edge]
    ) -> GraphContent:
        return cls(
            documents={d.doc_id: d for d in documents},
            entities={e.entity_id: e for e in entities},
            edges={e.edge_id: e for e in edges},
        )


def _ref(edge: Edge, entities: dict[str, Entity]) -> EdgeRef:
    head = entities.get(edge.head_id)
    tail = entities.get(edge.tail_id)
    return EdgeRef(
        edge_id=edge.edge_id,
        head=head.name if head is not None else edge.head_id,
        relation=edge.relation.value,
        tail=tail.name if tail is not None else edge.tail_id,
    )


def _evidence(edge: Edge) -> tuple[object, ...]:
    """What makes two records of the same edge different evidence."""
    return (
        tuple(sorted(edge.doc_ids)),
        tuple(sorted(edge.supporting_chunk_ids)),
        round(edge.confidence, 4),
        tuple(sorted(edge.attributes.items())),
    )


def _document(doc: DocumentRecord) -> tuple[object, ...]:
    return (doc.content_hash, doc.status.value, doc.effective_from, doc.effective_to, doc.version)


def graph_diff(from_version: str, to_version: str, before: GraphContent, after: GraphContent) -> GraphDiff:
    both = {**before.entities, **after.entities}
    added_edges = sorted(set(after.edges) - set(before.edges))
    removed_edges = sorted(set(before.edges) - set(after.edges))
    changed_edges = sorted(
        eid
        for eid in set(before.edges) & set(after.edges)
        if _evidence(before.edges[eid]) != _evidence(after.edges[eid])
    )
    documents = sorted(
        doc_id
        for doc_id in set(before.documents) | set(after.documents)
        if doc_id not in before.documents
        or doc_id not in after.documents
        or _document(before.documents[doc_id]) != _document(after.documents[doc_id])
    )
    return GraphDiff(
        from_version=from_version,
        to_version=to_version,
        entities_added=sorted(set(after.entities) - set(before.entities)),
        entities_removed=sorted(set(before.entities) - set(after.entities)),
        edges_added=[_ref(after.edges[e], both) for e in added_edges],
        edges_removed=[_ref(before.edges[e], both) for e in removed_edges],
        edges_changed=[_ref(after.edges[e], both) for e in changed_edges],
        documents_changed=documents,
    )
