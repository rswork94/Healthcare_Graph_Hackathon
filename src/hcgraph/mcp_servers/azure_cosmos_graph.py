"""``mcp-azure-cosmos-graph``: subgraph traversal, read-only Gremlin and Cypher, entity lookup, path finding.

The server answers from the tenant's serving snapshot (the in-memory copy of
what the graph store holds), or, with ``backend="store"``, by point-reading
adjacency lists from the graph store itself (Cosmos DB in Azure, files
locally). Either way the partition is chosen here from the caller's tenant:
no tool takes a tenant.

``gremlin_query`` speaks the language of Cosmos DB's graph API (a read-only
subset, ``hcgraph.mcp_servers.gremlin``) and ``cypher_query`` a Cypher subset;
both are parsed and evaluated in this process, so no query text reaches a
database.
"""

from __future__ import annotations

import asyncio
from typing import Any, Literal

from fastmcp import FastMCP

from hcgraph.mcp_servers import cypher, graph_service, gremlin
from hcgraph.mcp_servers.context import current_as_of, current_tenant
from hcgraph.reliability.dependency import Dependency
from hcgraph.schemas import Edge
from hcgraph.schemas.common import ALL_HOSPITALS, SHARED_TENANT
from hcgraph.storage.faults import FaultInjector, FaultKind, InjectedFaultError
from hcgraph.storage.protocols import GraphStore
from hcgraph.storage.registry import SnapshotRegistry
from hcgraph.storage.snapshot import GraphSnapshot

SERVER_NAME = "mcp-azure-cosmos-graph"

Backend = Literal["snapshot", "store"]


class GraphService:
    """What the tools call. Kept apart from FastMCP so the fixed path can fall back to it directly."""

    def __init__(
        self,
        snapshots: SnapshotRegistry,
        *,
        store: GraphStore | None = None,
        backend: Backend = "snapshot",
        faults: FaultInjector | None = None,
        dependency: Dependency | None = None,
    ) -> None:
        self.snapshots = snapshots
        self.store = store
        self.backend: Backend = backend
        self.faults = faults
        #: The ``graph_store`` dependency (M11): its breaker decides whether the store is touched.
        self.dependency = dependency
        self.throttles = 0
        self.bypassed = 0
        self.request_charge = 0.0
        #: Traversals answered from the graph store, and the adjacency point reads they made.
        self.store_traversals = 0
        self.adjacency_reads = 0

    async def _guard(self) -> None:
        if self.faults is None:
            return
        if self.faults.hit(FaultKind.GRAPH_STORE_DOWN) is not None:
            raise InjectedFaultError(FaultKind.GRAPH_STORE_DOWN, "graph store unreachable (injected)")
        fault = self.faults.hit(FaultKind.COSMOS_THROTTLE)
        if fault is not None:
            self.throttles += 1
            if fault.latency_ms:
                await asyncio.sleep(fault.latency_ms / 1000)
            raise InjectedFaultError(FaultKind.COSMOS_THROTTLE, "429 TooManyRequests: request rate is large")

    async def _use_store(self) -> bool:
        """Whether this call may touch the graph store. With its breaker open the answer is
        served from the in-memory snapshot instead (the documented fallback), without waiting."""
        if self.dependency is not None and not self.dependency.allow():
            self.bypassed += 1
            self.dependency.fell_back()
            return False
        try:
            await self._guard()
        except InjectedFaultError as exc:
            if self.dependency is not None:
                self.dependency.failure(exc)
            raise
        return True

    def _store_ok(self) -> None:
        if self.dependency is not None:
            self.dependency.success()

    async def _snapshot(self, tenant: str) -> GraphSnapshot:
        snapshot = await self.snapshots.get(tenant, current_as_of())
        if snapshot is None:
            raise LookupError("no knowledge graph has been ingested for this tenant")
        return snapshot

    async def traverse_subgraph(
        self, tenant: str, seed_entity_ids: list[str], max_hops: int, top_k_edges_per_node: int | None
    ) -> dict[str, Any]:
        use_store = await self._use_store()
        snapshot = await self._snapshot(tenant)
        # The admin's all-hospitals view has no partition of its own: it is traversed in memory.
        if use_store and self.backend == "store" and self.store is not None and tenant != ALL_HOSPITALS:
            timeout = self.dependency.timeout_s if self.dependency is not None else None
            try:
                result = await asyncio.wait_for(
                    self._traverse_store(tenant, snapshot, seed_entity_ids, max_hops, top_k_edges_per_node),
                    timeout=timeout,
                )
            except Exception as exc:
                if self.dependency is not None:
                    self.dependency.failure(exc, timeout=isinstance(exc, TimeoutError))
                raise
            self._store_ok()
            return result
        if use_store:
            self._store_ok()
        return graph_service.traverse(snapshot, seed_entity_ids, max_hops, top_k_edges_per_node)

    async def _traverse_store(
        self,
        tenant: str,
        snapshot: GraphSnapshot,
        seed_entity_ids: list[str],
        max_hops: int,
        top_k: int | None,
    ) -> dict[str, Any]:
        """The same expansion through adjacency point reads (shared partition plus the tenant's own)."""
        assert self.store is not None
        partitions = [SHARED_TENANT] if tenant == SHARED_TENANT else [SHARED_TENANT, tenant]
        seeds = [s for s in dict.fromkeys(seed_entity_ids) if s in snapshot.entities][
            : graph_service.MAX_SEEDS
        ]
        visited, frontier = set(seeds), list(seeds)
        kept: dict[str, dict[str, Any]] = {}
        expanded = 0
        charge = 0.0
        hops = max(1, min(int(max_hops), graph_service.MAX_HOPS))
        for hop in range(1, hops + 1):
            following: list[str] = []
            for node in frontier:
                lists = await asyncio.gather(*(self.store.adjacency(p, node) for p in partitions))
                self.adjacency_reads += len(partitions)
                charge += await self.store.last_request_charge()
                merged: dict[str, Edge] = {}
                for edges in lists:
                    for edge in edges:
                        # The merged, date-filtered edge of the snapshot is the one that is served.
                        if edge.edge_id in snapshot.edges and edge.edge_id not in snapshot.inactive_edge_ids:
                            merged[edge.edge_id] = snapshot.edges[edge.edge_id]
                ordered = sorted(merged.values(), key=lambda e: (-e.weight, e.edge_id))
                expanded += len(ordered)
                for edge in ordered[: top_k if top_k is not None else len(ordered)]:
                    kept.setdefault(edge.edge_id, graph_service.edge_view(snapshot, edge, hop))
                    other = edge.tail_id if edge.head_id == node else edge.head_id
                    if other not in visited:
                        visited.add(other)
                        following.append(other)
            frontier = following
            if not frontier:
                break
        self.request_charge += charge
        self.store_traversals += 1
        edges_out = sorted(kept.values(), key=lambda e: (e["hop"], -e["weight"], e["edge_id"]))
        node_ids = dict.fromkeys(
            [*seeds, *(e["head_id"] for e in edges_out), *(e["tail_id"] for e in edges_out)]
        )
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
            "truncated": False,
            "backend": "store",
            "request_charge": round(charge, 2),
        }

    async def cypher_query(self, tenant: str, query: str) -> dict[str, Any]:
        if await self._use_store():
            self._store_ok()
        return cypher.run(await self._snapshot(tenant), query)

    async def gremlin_query(self, tenant: str, query: str) -> dict[str, Any]:
        if await self._use_store():
            self._store_ok()
        return gremlin.run(await self._snapshot(tenant), query)

    async def get_entity(self, tenant: str, entity_id: str) -> dict[str, Any]:
        if await self._use_store():
            self._store_ok()
        return graph_service.get_entity(await self._snapshot(tenant), entity_id)

    async def find_paths(
        self, tenant: str, source_id: str, target_id: str, max_length: int
    ) -> dict[str, Any]:
        if await self._use_store():
            self._store_ok()
        return graph_service.find_paths(await self._snapshot(tenant), source_id, target_id, max_length)


def build_server(service: GraphService, auth: Any = None) -> FastMCP:
    server = FastMCP(SERVER_NAME, auth=auth)

    @server.tool
    async def traverse_subgraph(
        seed_entity_ids: list[str], max_hops: int = 2, top_k_edges_per_node: int | None = None
    ) -> dict[str, Any]:
        """Expand the knowledge graph outwards from seed entity IDs for up to max_hops (1 to 3).

        Returns typed edges with their source document IDs and supporting chunk IDs.
        top_k_edges_per_node keeps only the heaviest edges of each expanded node.
        """
        return await service.traverse_subgraph(
            current_tenant(), seed_entity_ids, max_hops, top_k_edges_per_node
        )

    @server.tool
    async def cypher_query(query: str) -> dict[str, Any]:
        """Run a restricted, read-only Cypher query: one MATCH pattern, optional WHERE, RETURN, LIMIT.

        Example: MATCH (a:Drug {name: 'apixaban'})-[r:INTERACTS_WITH]->(b:Drug) RETURN a, r, b LIMIT 10
        """
        try:
            return await service.cypher_query(current_tenant(), query)
        except cypher.CypherError as exc:
            return {"error": "query_rejected", "detail": str(exc), "rows": [], "row_count": 0}

    @server.tool
    async def gremlin_query(query: str) -> dict[str, Any]:
        """Run a read-only Gremlin traversal (the Cosmos DB graph language) over the knowledge graph.

        Starts at g.V() or g.V('<id>'); steps: has, hasLabel, hasId, out, in, both, outE, inE, bothE,
        inV, outV, otherV, dedup, limit, then values, valueMap, id, label, path or count.
        Example: g.V().has('Drug', 'name', 'clarithromycin').out('INHIBITS').values('name')
        """
        try:
            return await service.gremlin_query(current_tenant(), query)
        except gremlin.GremlinError as exc:
            return {"error": "query_rejected", "detail": str(exc), "results": [], "result_count": 0}

    @server.tool
    async def get_entity(entity_id: str) -> dict[str, Any]:
        """Return one entity (name, type, codes, aliases) and its heaviest edges, by canonical entity ID."""
        return await service.get_entity(current_tenant(), entity_id)

    @server.tool
    async def find_paths(source_id: str, target_id: str, max_length: int = 4) -> dict[str, Any]:
        """Return the shortest evidence paths that connect two entities, as ordered edges."""
        return await service.find_paths(current_tenant(), source_id, target_id, max_length)

    return server
