"""Graph reads behind ``mcp-azure-cosmos-graph``: traversal, paths, entity lookup.

These functions work on one tenant's serving snapshot. The MCP server picks
the snapshot from the caller's tenant; nothing here takes a tenant argument.
They return plain dictionaries so the same result travels over MCP unchanged.
"""

from __future__ import annotations

from collections import deque
from typing import Any

from hcgraph.schemas import Edge
from hcgraph.storage.snapshot import GraphSnapshot

MAX_SEEDS = 12
MAX_HOPS = 3
MAX_EDGES_RETURNED = 1500


def entity_view(snapshot: GraphSnapshot, entity_id: str) -> dict[str, Any] | None:
    entity = snapshot.entities.get(entity_id)
    if entity is None:
        return None
    return {
        "entity_id": entity.entity_id,
        "name": entity.name,
        "type": entity.type.value,
        "aliases": entity.aliases[:8],
        "codes": dict(entity.codes),
        "description": entity.description,
        "degree": int(snapshot.graph.degree(entity_id)) if entity_id in snapshot.graph else 0,
        "community_ids": entity.community_ids[:4],
        "chunk_ids": entity.chunk_ids[:12],
    }


def get_entity(snapshot: GraphSnapshot, entity_id: str) -> dict[str, Any]:
    """The ``get_entity`` tool's result (the MCP server and its direct fallback share it)."""
    view = entity_view(snapshot, entity_id)
    if view is None:
        return {"found": False, "entity_id": entity_id[:120]}
    top = [edge_view(snapshot, e, 1) for e in snapshot.neighbors(entity_id)[:10]]
    return {"found": True, **view, "top_edges": top}


def edge_view(snapshot: GraphSnapshot, edge: Edge, hop: int = 0) -> dict[str, Any]:
    head = snapshot.entities.get(edge.head_id)
    tail = snapshot.entities.get(edge.tail_id)
    return {
        "edge_id": edge.edge_id,
        "head_id": edge.head_id,
        "head_name": head.name if head else edge.head_id,
        "head_type": head.type.value if head else "",
        "relation": edge.relation.value,
        "tail_id": edge.tail_id,
        "tail_name": tail.name if tail else edge.tail_id,
        "tail_type": tail.type.value if tail else "",
        "weight": round(edge.weight, 4),
        "confidence": round(edge.confidence, 3),
        "hop": hop,
        "doc_ids": list(edge.doc_ids),
        "chunk_ids": list(edge.supporting_chunk_ids),
        "attributes": dict(edge.attributes),
    }


def traverse(
    snapshot: GraphSnapshot,
    seed_entity_ids: list[str],
    max_hops: int,
    top_k_edges_per_node: int | None = None,
) -> dict[str, Any]:
    """Breadth-first expansion from the seeds.

    With ``top_k_edges_per_node`` each expanded node contributes only its
    heaviest edges (the pruning hyperparameter); without it the full k-hop
    neighbourhood is returned, which is the baseline the token saving is
    measured against.
    """
    hops = max(1, min(int(max_hops), MAX_HOPS))
    seeds = [s for s in dict.fromkeys(seed_entity_ids) if s in snapshot.entities][:MAX_SEEDS]
    visited: set[str] = set(seeds)
    frontier: list[str] = list(seeds)
    kept: dict[str, dict[str, Any]] = {}
    expanded = 0
    for hop in range(1, hops + 1):
        following: list[str] = []
        for node in frontier:
            edges = snapshot.neighbors(node)
            expanded += len(edges)
            if top_k_edges_per_node is not None:
                edges = edges[: max(1, int(top_k_edges_per_node))]
            for edge in edges:
                if edge.edge_id not in kept:
                    kept[edge.edge_id] = edge_view(snapshot, edge, hop)
                other = edge.tail_id if edge.head_id == node else edge.head_id
                if other not in visited:
                    visited.add(other)
                    following.append(other)
        frontier = following
        if not frontier or len(kept) >= MAX_EDGES_RETURNED:
            break
    edges_out = sorted(kept.values(), key=lambda e: (e["hop"], -e["weight"], e["edge_id"]))[
        :MAX_EDGES_RETURNED
    ]
    node_ids = dict.fromkeys([*seeds, *(e["head_id"] for e in edges_out), *(e["tail_id"] for e in edges_out)])
    return {
        "graph_version": snapshot.graph_version,
        "seed_entity_ids": seeds,
        "hop_radius": hops,
        "edges_expanded": expanded,
        "edges": edges_out,
        "nodes": [
            {"entity_id": n, "name": snapshot.entities[n].name, "type": snapshot.entities[n].type.value}
            for n in node_ids
            if n in snapshot.entities
        ],
        "truncated": len(kept) > MAX_EDGES_RETURNED,
    }


def find_paths(
    snapshot: GraphSnapshot, source_id: str, target_id: str, max_length: int = 4, limit: int = 3
) -> dict[str, Any]:
    """Shortest paths between two entities, ignoring edge direction. Each step is the heaviest edge."""
    if source_id not in snapshot.entities or target_id not in snapshot.entities:
        return {"paths": [], "reason": "unknown entity"}
    max_length = max(1, min(int(max_length), 5))
    limit = max(1, min(int(limit), 5))
    if source_id == target_id:
        return {"paths": [], "reason": "source and target are the same entity"}
    # Breadth-first search keeping every shortest predecessor.
    distance: dict[str, int] = {source_id: 0}
    parents: dict[str, list[tuple[str, Edge]]] = {}
    queue: deque[str] = deque([source_id])
    while queue:
        node = queue.popleft()
        if distance[node] >= max_length or node == target_id:
            continue
        best: dict[str, Edge] = {}
        for edge in snapshot.neighbors(node):
            other = edge.tail_id if edge.head_id == node else edge.head_id
            if other not in best:  # neighbours are heaviest first
                best[other] = edge
        for other, edge in best.items():
            if other not in distance:
                distance[other] = distance[node] + 1
                parents[other] = [(node, edge)]
                queue.append(other)
            elif distance[other] == distance[node] + 1:
                parents[other].append((node, edge))
    if target_id not in distance:
        return {"paths": [], "reason": f"no path within {max_length} hops"}

    paths: list[list[Edge]] = []

    def walk(node: str, suffix: list[Edge]) -> None:
        if len(paths) >= limit:
            return
        if node == source_id:
            paths.append(list(reversed(suffix)))
            return
        for parent, edge in sorted(parents[node], key=lambda item: (-item[1].weight, item[1].edge_id)):
            walk(parent, [*suffix, edge])

    walk(target_id, [])
    return {
        "length": distance[target_id],
        "paths": [[edge_view(snapshot, edge, hop + 1) for hop, edge in enumerate(path)] for path in paths],
    }
