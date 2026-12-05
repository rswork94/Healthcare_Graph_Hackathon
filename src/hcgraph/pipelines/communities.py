"""Step 4, first half: Louvain communities at two resolutions, with one summary each.

Level 0 is the coarse partition of the tenant's graph. Each level-0 community
large enough to be worth splitting is partitioned again at a higher resolution,
which gives level 1 and a parent pointer. Summaries are written from the
community's heaviest edges by a fixed template: no model call, the same graph
always gives the same summary, and every statement in a summary is an edge that
can be cited.
"""

from __future__ import annotations

import hashlib
from collections import Counter
from collections.abc import Iterable, Sequence

import networkx as nx

from hcgraph.schemas import Community, Edge, Entity, RelationType

COMMUNITY_VERSION = "communities-2"
RESOLUTIONS = (1.0, 1.5)
#: A level-0 community smaller than this is not split further.
MIN_SPLIT_SIZE = 8
#: A group smaller than this gets no community record: it is at most one edge,
#: which the entity and chunk levels already cover.
MIN_COMMUNITY_SIZE = 3
LOUVAIN_SEED = 13

RELATION_PHRASE: dict[RelationType, str] = {
    RelationType.INTERACTS_WITH: "interacts with",
    RelationType.INHIBITS: "inhibits",
    RelationType.INDUCES: "induces",
    RelationType.METABOLIZED_BY: "is metabolized by",
    RelationType.CAUSES: "can cause",
    RelationType.CONTRAINDICATED_IN: "is contraindicated in",
    RelationType.REQUIRES_DOSE_ADJUSTMENT: "requires dose adjustment under",
    RelationType.MONITORED_BY: "is monitored by",
    RelationType.TREATS: "treats",
    RelationType.REQUIRES_PRIOR_AUTH: "requires prior authorization under",
    RelationType.STEP_THERAPY_AFTER: "is covered only after a trial of",
    RelationType.COVERED_UNDER: "is covered under",
    RelationType.CODED_AS: "is coded as",
    RelationType.BILLED_WITH: "is billed with",
    RelationType.GOVERNED_BY: "is governed by",
    RelationType.MEMBER_OF: "belongs to",
    RelationType.APPLIES_TO: "applies to",
}


def community_id(level: int, members: Iterable[str]) -> str:
    digest = hashlib.sha1("|".join(sorted(members)).encode(), usedforsecurity=False).hexdigest()[:12]
    return f"comm:L{level}:{digest}"


def _undirected(entities: Sequence[Entity], edges: Sequence[Edge]) -> nx.Graph:
    graph = nx.Graph()
    graph.add_nodes_from(sorted(e.entity_id for e in entities))
    for edge in sorted(edges, key=lambda e: e.edge_id):
        if edge.head_id == edge.tail_id or edge.head_id not in graph or edge.tail_id not in graph:
            continue
        previous = graph.get_edge_data(edge.head_id, edge.tail_id, default={"weight": 0.0})["weight"]
        graph.add_edge(edge.head_id, edge.tail_id, weight=previous + max(edge.weight, 1e-6))
    return graph


def _partition(graph: nx.Graph, resolution: float) -> list[list[str]]:
    """Louvain groups, largest first. The same graph gives the same groups in every process.

    networkx iterates over sets of nodes internally. A set of strings is ordered
    by string hashes, which Python randomizes per process, so the nodes are
    relabelled to integers (whose set order is fixed) before the algorithm runs.
    """
    if graph.number_of_nodes() == 0:
        return []
    names = sorted(graph.nodes)
    if graph.number_of_edges() == 0:
        return [[name] for name in names]
    number = {name: i for i, name in enumerate(names)}
    numbered = nx.Graph()
    numbered.add_nodes_from(range(len(names)))
    numbered.add_weighted_edges_from(
        sorted(
            (min(number[u], number[v]), max(number[u], number[v]), w)
            for u, v, w in graph.edges(data="weight")
        )
    )
    found = nx.community.louvain_communities(
        numbered, weight="weight", resolution=resolution, seed=LOUVAIN_SEED
    )
    groups = [sorted(names[i] for i in group) for group in found]
    groups.sort(key=lambda g: (-len(g), g[0]))
    return groups


def summarize(
    members: Sequence[str], entities: dict[str, Entity], edges: Sequence[Edge], max_facts: int = 8
) -> str:
    """A template summary built from the community's heaviest edges."""
    inside = set(members)
    internal = [e for e in edges if e.head_id in inside and e.tail_id in inside]
    types = Counter(entities[m].type.value for m in members if m in entities)
    degree: dict[str, float] = {}
    for edge in internal:
        degree[edge.head_id] = degree.get(edge.head_id, 0.0) + edge.weight
        degree[edge.tail_id] = degree.get(edge.tail_id, 0.0) + edge.weight
    central = [
        entities[m].name
        for m, _ in sorted(degree.items(), key=lambda kv: (-kv[1], kv[0]))[:5]
        if m in entities
    ]
    if not central:
        central = [entities[m].name for m in sorted(members)[:5] if m in entities]
    kinds = ", ".join(
        f"{count} {name}" for name, count in sorted(types.items(), key=lambda kv: (-kv[1], kv[0]))[:4]
    )
    parts = [f"Group of {len(members)} entities ({kinds}) centred on {', '.join(central)}."]
    facts = []
    for edge in sorted(internal, key=lambda e: (-e.weight, e.edge_id))[:max_facts]:
        if edge.head_id in entities and edge.tail_id in entities:
            head, tail = entities[edge.head_id].name, entities[edge.tail_id].name
            facts.append(f"{head} {RELATION_PHRASE[edge.relation]} {tail}")
    if facts:
        parts.append("Key facts: " + "; ".join(facts) + ".")
    return " ".join(parts)


def build_communities(
    hospital_tenant_id: str, entities: Sequence[Entity], edges: Sequence[Edge]
) -> list[Community]:
    """Two-level community hierarchy over the graph the tenant can see."""
    by_id = {e.entity_id: e for e in entities}
    graph = _undirected(entities, edges)
    communities: list[Community] = []
    for members in _partition(graph, RESOLUTIONS[0]):
        if len(members) < MIN_COMMUNITY_SIZE:
            continue
        parent = community_id(0, members)
        communities.append(
            Community(
                community_id=parent,
                hospital_tenant_id=hospital_tenant_id,
                level=0,
                entity_ids=members,
                summary=summarize(members, by_id, edges),
            )
        )
        if len(members) < MIN_SPLIT_SIZE:
            continue
        children = _partition(graph.subgraph(members), RESOLUTIONS[1])
        if len(children) < 2:
            continue
        for child in children:
            if len(child) < MIN_COMMUNITY_SIZE:
                continue
            communities.append(
                Community(
                    community_id=community_id(1, child),
                    hospital_tenant_id=hospital_tenant_id,
                    level=1,
                    parent_id=parent,
                    entity_ids=child,
                    summary=summarize(child, by_id, edges, max_facts=6),
                )
            )
    return communities


def membership(communities: Sequence[Community]) -> dict[str, list[str]]:
    """entity ID -> the communities it belongs to, coarse level first."""
    result: dict[str, list[str]] = {}
    for community in sorted(communities, key=lambda c: (c.level, c.community_id)):
        for entity_id in community.entity_ids:
            result.setdefault(entity_id, []).append(community.community_id)
    return result
