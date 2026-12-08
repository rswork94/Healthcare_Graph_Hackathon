"""Knowledge-graph explorer endpoints (the caller's tenant plus the shared library, never another tenant)."""

from __future__ import annotations

from collections import Counter
from typing import Annotated, Any

from fastapi import APIRouter, Depends, HTTPException, Query, status
from pydantic import Field

from hcgraph.api.deps import State, require
from hcgraph.mcp_servers import graph_service
from hcgraph.mcp_servers.context import tenant_scope
from hcgraph.mcp_servers.hub import GRAPH
from hcgraph.schemas import Record
from hcgraph.security import Principal, Scope
from hcgraph.storage.snapshot import GraphSnapshot

router = APIRouter(prefix="/graph", tags=["graph"])

GraphCaller = Annotated[Principal, Depends(require(Scope.GRAPH_READ))]


class GraphQueryRequest(Record):
    query: str = Field(min_length=5, max_length=2000)


async def _snapshot(state: State, principal: Principal) -> GraphSnapshot:
    # The caller's hospital, or every hospital for an admin (ADR 0013).
    snapshot = await state.require_engine().snapshot(principal.graph_scope)
    if snapshot is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "no knowledge graph for this tenant")
    return snapshot


def _node(snapshot: GraphSnapshot, entity_id: str) -> dict[str, Any]:
    entity = snapshot.entities[entity_id]
    return {
        "id": entity_id,
        "name": entity.name,
        "type": entity.type.value,
        "degree": snapshot.graph.degree(entity_id) if entity_id in snapshot.graph else 0,
        "community": entity.community_ids[0] if entity.community_ids else None,
    }


def _link(snapshot: GraphSnapshot, edge_id: str) -> dict[str, Any]:
    edge = snapshot.edges[edge_id]
    return {
        "id": edge_id,
        "source": edge.head_id,
        "target": edge.tail_id,
        "relation": edge.relation.value,
        "weight": edge.weight,
        "doc_ids": edge.doc_ids[:4],
        "active": edge_id not in snapshot.inactive_edge_ids,
    }


@router.get("/stats")
async def stats(state: State, principal: GraphCaller) -> dict[str, Any]:
    snapshot = await _snapshot(state, principal)
    return {
        "hospital_tenant_id": snapshot.hospital_tenant_id,
        "graph_version": snapshot.graph_version,
        "as_of": snapshot.as_of.isoformat(),
        "documents": len(snapshot.documents),
        "chunks": len(snapshot.chunks),
        "entities": len(snapshot.entities),
        "edges": len(snapshot.edges),
        "active_edges": snapshot.graph.number_of_edges(),
        "communities": len(snapshot.communities),
        "entity_types": dict(Counter(e.type.value for e in snapshot.entities.values()).most_common()),
        "relations": dict(Counter(e.relation.value for e in snapshot.edges.values()).most_common()),
        "document_list": [
            {
                "doc_id": d.doc_id,
                "title": d.title,
                "tenant": d.hospital_tenant_id,
                "status": d.status.value,
                "effective_from": d.effective_from.isoformat() if d.effective_from else None,
                "effective_to": d.effective_to.isoformat() if d.effective_to else None,
            }
            for d in sorted(snapshot.documents.values(), key=lambda d: d.doc_id)
        ],
    }


@router.get("/overview")
async def overview(
    state: State,
    principal: GraphCaller,
    limit: Annotated[int, Query(ge=10, le=1500)] = 400,
    types: str | None = None,
) -> dict[str, Any]:
    """The most connected entities and the edges among them (the 3D explorer's first view)."""
    snapshot = await _snapshot(state, principal)
    wanted = {t.strip() for t in types.split(",")} if types else None
    ranked = sorted(
        (e for e in snapshot.entities if wanted is None or snapshot.entities[e].type.value in wanted),
        key=lambda e: -(snapshot.graph.degree(e) if e in snapshot.graph else 0),
    )[:limit]
    chosen = set(ranked)
    links = [
        _link(snapshot, key)
        for head, tail, key in snapshot.graph.edges(keys=True)
        if head in chosen and tail in chosen
    ]
    return {"nodes": [_node(snapshot, e) for e in ranked], "links": links}


@router.get("/neighborhood")
async def neighborhood(
    state: State,
    principal: GraphCaller,
    entity_id: str,
    hops: Annotated[int, Query(ge=1, le=2)] = 1,
    limit: Annotated[int, Query(ge=5, le=400)] = 150,
) -> dict[str, Any]:
    snapshot = await _snapshot(state, principal)
    if entity_id not in snapshot.entities:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "unknown entity")
    found = graph_service.traverse(snapshot, [entity_id], hops)
    edges = sorted(found.get("edges", []), key=lambda e: (e["hop"], -e["weight"]))[:limit]
    ids = {entity_id} | {e["head_id"] for e in edges} | {e["tail_id"] for e in edges}
    return {
        "center": entity_id,
        "nodes": [_node(snapshot, e) for e in ids if e in snapshot.entities],
        "links": [_link(snapshot, e["edge_id"]) for e in edges if e["edge_id"] in snapshot.edges],
    }


@router.get("/entity/{entity_id:path}")
async def entity(entity_id: str, state: State, principal: GraphCaller) -> dict[str, Any]:
    snapshot = await _snapshot(state, principal)
    view = graph_service.entity_view(snapshot, entity_id)
    if view is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "unknown entity")
    neighbours = [
        graph_service.edge_view(snapshot, snapshot.edges[key])
        for _, _, key in [
            *snapshot.graph.out_edges(entity_id, keys=True),
            *snapshot.graph.in_edges(entity_id, keys=True),
        ]
    ][:80]
    return {**view, "edges": neighbours}


@router.get("/search")
async def search(
    state: State, principal: GraphCaller, q: Annotated[str, Query(min_length=2, max_length=100)]
) -> dict[str, Any]:
    snapshot = await _snapshot(state, principal)
    engine = state.require_engine()
    needle = q.casefold()
    hits: dict[str, float] = {}
    for mention in engine.gazetteer.find_mentions(q):
        if mention.entity_id in snapshot.entities:
            hits[mention.entity_id] = 1.0
    for entity_id, entity in snapshot.entities.items():
        names = [entity.name, *entity.aliases, entity_id]
        if any(needle in n.casefold() for n in names):
            hits.setdefault(entity_id, 0.8 if entity.name.casefold().startswith(needle) else 0.6)
    for entity_id, score in engine.gazetteer.suggest(q, n=5, cutoff=0.75):
        if entity_id in snapshot.entities:
            hits.setdefault(entity_id, score * 0.7)
    ranked = sorted(hits.items(), key=lambda item: (-item[1], snapshot.entities[item[0]].name))[:25]
    return {"results": [{**_node(snapshot, e), "score": round(s, 3)} for e, s in ranked]}


@router.get("/path")
async def path(
    state: State,
    principal: GraphCaller,
    source: str,
    target: str,
    max_length: Annotated[int, Query(ge=1, le=5)] = 4,
) -> dict[str, Any]:
    snapshot = await _snapshot(state, principal)
    return graph_service.find_paths(snapshot, source, target, max_length)


@router.get("/chunk/{chunk_id:path}")
async def chunk(chunk_id: str, state: State, principal: GraphCaller) -> dict[str, Any]:
    """The source passage behind a citation, with its document."""
    snapshot = await _snapshot(state, principal)
    found = snapshot.chunks.get(chunk_id)
    if found is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "unknown chunk")
    document = snapshot.documents.get(found.doc_id)
    return {
        "chunk_id": chunk_id,
        "doc_id": found.doc_id,
        "title": document.title if document else found.doc_id,
        "header_path": found.header_path,
        "text": found.text,
        "kind": found.kind.value,
        "entity_ids": found.entity_ids[:40],
    }


@router.get("/edge/{edge_id:path}")
async def edge(edge_id: str, state: State, principal: GraphCaller) -> dict[str, Any]:
    """An edge with the passages it was extracted from (what a citation's ``Edge_ID`` points at)."""
    snapshot = await _snapshot(state, principal)
    found = snapshot.edges.get(edge_id)
    if found is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "unknown edge")
    view = graph_service.edge_view(snapshot, found)
    passages = [
        {
            "chunk_id": c,
            "doc_id": snapshot.chunks[c].doc_id,
            "text": snapshot.chunks[c].text[:1500],
            "header_path": snapshot.chunks[c].header_path,
        }
        for c in found.supporting_chunk_ids[:4]
        if c in snapshot.chunks
    ]
    return {**view, "passages": passages}


@router.get("/communities")
async def communities(
    state: State, principal: GraphCaller, limit: Annotated[int, Query(ge=1, le=300)] = 50
) -> dict[str, Any]:
    snapshot = await _snapshot(state, principal)
    ranked = sorted(snapshot.communities.values(), key=lambda c: -len(c.entity_ids))[:limit]
    return {
        "communities": [
            {
                "community_id": c.community_id,
                "level": c.level,
                "size": len(c.entity_ids),
                "summary": c.summary[:600],
                "entity_ids": c.entity_ids[:30],
            }
            for c in ranked
        ]
    }


@router.post("/gremlin")
async def gremlin(body: GraphQueryRequest, state: State, principal: GraphCaller) -> dict[str, Any]:
    """Read-only Gremlin subset (Cosmos DB's graph language) through ``mcp-azure-cosmos-graph``."""
    engine = state.require_engine()
    with tenant_scope(principal.graph_scope):
        result, call = await engine.hub.call(GRAPH, "gremlin_query", {"query": body.query})
    return {**result, "mcp": call.model_dump(mode="json")}


@router.post("/cypher")
async def cypher(body: GraphQueryRequest, state: State, principal: GraphCaller) -> dict[str, Any]:
    """Read-only Cypher subset through ``mcp-azure-cosmos-graph`` (the tenant comes from the key)."""
    engine = state.require_engine()
    with tenant_scope(principal.graph_scope):
        result, call = await engine.hub.call(GRAPH, "cypher_query", {"query": body.query})
    return {**result, "mcp": call.model_dump(mode="json")}
