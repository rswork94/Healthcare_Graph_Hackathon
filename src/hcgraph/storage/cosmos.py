"""``GraphStore`` on Azure Cosmos DB (NoSQL API), through the async SDK.

One container, partition key ``/hospital_tenant_id``. Every call passes the
partition key, so no query crosses tenants. Each record is one item::

    {"id": "<kind>|<escaped record id>", "hospital_tenant_id": ..., "kind": ...,
     "record_id": ..., "graph_version": ..., "body": {...}}

plus, by kind:

- chunk, entity, community: ``"embedding_<level>": [...]`` (the vector);
- adjacency: ``"edges": [...]`` instead of ``body``: the full ``Edge`` bodies touching one
  entity, so a hop is a single point read;
- manifest (partition ``system``): top-level ``started_at`` so "latest" can be ordered
  without indexing ``body``.

Why one vector path per level instead of one shared ``/embedding`` path with a
``kind`` filter: on the vNext emulator ``SELECT TOP k ... WHERE c.kind = @kind
ORDER BY VectorDistance(c.embedding, @v)`` takes the nearest ``k`` items of the
whole partition first and applies the filter afterwards, so it returns fewer than
``k`` rows. With a path (and a vector index) per level, the index for a level
only ever holds that level's items and no filter is needed.

Nothing here logs record bodies, query vectors or the account key.
"""

from __future__ import annotations

import asyncio
import logging
from collections.abc import Awaitable, Callable, Sequence
from typing import Any, TypeVar

from azure.cosmos import PartitionKey
from azure.cosmos.aio import ContainerProxy, CosmosClient
from azure.cosmos.exceptions import CosmosResourceNotFoundError
from pydantic import BaseModel

from hcgraph.logsetup import log
from hcgraph.schemas import (
    Chunk,
    Community,
    DocumentRecord,
    Edge,
    EmbeddingLevel,
    Entity,
    IngestManifest,
)
from hcgraph.storage.local import (
    KIND_ADJACENCY,
    KIND_CHUNK,
    KIND_COMMUNITY,
    KIND_DOCUMENT,
    KIND_EDGE,
    KIND_ENTITY,
    KIND_MANIFEST,
    LEVEL_KIND,
    SYSTEM_TENANT,
    adjacency_lists,
    check_records,
    dominant_version,
    query_vector,
    started_at_key,
    validate_graph_version,
    validate_tenant,
    vector_matrix,
)
from hcgraph.storage.protocols import Vector

logger = logging.getLogger(__name__)

# The SDK logs two INFO records (URL and headers, no body, credentials redacted) for every
# request. They go to this logger, which stays at WARNING unless an operator lowers it.
sdk_logger = logging.getLogger("hcgraph.storage.sdk.cosmos")
if sdk_logger.level == logging.NOTSET:
    sdk_logger.setLevel(logging.WARNING)

PARTITION_KEY_PATH = "/hospital_tenant_id"
#: Upper bound on requests in flight for one bulk call.
MAX_CONCURRENCY = 16
#: Items asked for per query page. The emulator pays a scan for every page, so fewer pages is faster.
PAGE_SIZE = 1000

_T = TypeVar("_T")
_R = TypeVar("_R")
_Item = dict[str, Any]

# Cosmos forbids these in ``id``. "~" is the escape character, so the mapping is reversible
# and two different record IDs can never share an item ID.
_ID_ESCAPES = {"~": "~7E", "/": "~2F", "\\": "~5C", "?": "~3F", "#": "~23"}


def item_id(kind: str, record_id: str) -> str:
    """The Cosmos ``id`` of a record. The true record ID is kept in ``record_id``."""
    return f"{kind}|" + "".join(_ID_ESCAPES.get(ch, ch) for ch in record_id)


def embedding_field(level: EmbeddingLevel) -> str:
    return f"embedding_{EmbeddingLevel(level).value}"


def indexing_policy() -> dict[str, Any]:
    vector_paths = [f"/{embedding_field(level)}" for level in EmbeddingLevel]
    return {
        "indexingMode": "consistent",
        "includedPaths": [{"path": "/*"}],
        "excludedPaths": [
            *({"path": f"{path}/*"} for path in vector_paths),
            {"path": "/body/*"},
            {"path": "/edges/*"},
            {"path": '/"_etag"/?'},
        ],
        "vectorIndexes": [{"path": path, "type": "diskANN"} for path in vector_paths],
    }


def vector_embedding_policy(embedding_dim: int) -> dict[str, Any]:
    return {
        "vectorEmbeddings": [
            {
                "path": f"/{embedding_field(level)}",
                "dataType": "float32",
                "distanceFunction": "cosine",
                "dimensions": embedding_dim,
            }
            for level in EmbeddingLevel
        ]
    }


def _envelope(tenant: str, kind: str, record_id: str, graph_version: str, **fields: Any) -> _Item:
    return {
        "id": item_id(kind, record_id),
        "hospital_tenant_id": tenant,
        "kind": kind,
        "record_id": record_id,
        "graph_version": graph_version,
        **fields,
    }


def _tenant_parameter(tenant: str) -> dict[str, Any]:
    return {"name": "@t", "value": tenant}


class CosmosGraphStore:
    """Adjacency lists and vectors in Cosmos DB. The client and the container are created on first use."""

    def __init__(self, endpoint: str, key: str, database: str, container: str, embedding_dim: int) -> None:
        if embedding_dim < 1:
            raise ValueError("embedding_dim must be positive")
        self._endpoint = endpoint
        self._key = key
        self._database_name = database
        self._container_name = container
        self._embedding_dim = embedding_dim
        self._client: CosmosClient | None = None
        self._container: ContainerProxy | None = None
        self._open_lock = asyncio.Lock()

    # --- connection ----------------------------------------------------------

    async def _open(self) -> ContainerProxy:
        if self._container is not None:
            return self._container
        async with self._open_lock:
            if self._container is None:
                client = CosmosClient(self._endpoint, credential=self._key, logger=sdk_logger)
                try:
                    database = await client.create_database_if_not_exists(self._database_name)
                    container = await database.create_container_if_not_exists(
                        id=self._container_name,
                        partition_key=PartitionKey(path=PARTITION_KEY_PATH),
                        indexing_policy=indexing_policy(),
                        vector_embedding_policy=vector_embedding_policy(self._embedding_dim),
                    )
                except BaseException:
                    await client.close()
                    raise
                self._client, self._container = client, container
                log(
                    logger,
                    logging.INFO,
                    "cosmos graph store ready",
                    database=self._database_name,
                    container=self._container_name,
                    embedding_dim=self._embedding_dim,
                )
            return self._container

    async def _bounded(self, call: Callable[[_T], Awaitable[_R]], items: Sequence[_T]) -> list[_R]:
        """Run ``call`` for every item with at most ``MAX_CONCURRENCY`` in flight; results keep the order.

        The first failure cancels what has not finished and is raised as itself, not as a group.
        """
        if not items:
            return []
        gate = asyncio.Semaphore(MAX_CONCURRENCY)

        async def guarded(item: _T) -> _R:
            async with gate:
                return await call(item)

        try:
            async with asyncio.TaskGroup() as group:
                tasks = [group.create_task(guarded(item)) for item in items]
        except ExceptionGroup as failures:
            raise failures.exceptions[0] from None
        return [task.result() for task in tasks]

    async def _upsert_items(self, items: Sequence[_Item]) -> None:
        if not items:
            return
        container = await self._open()

        async def upsert(item: _Item) -> None:
            # no_response: the service need not send the item (and its vector) back.
            await container.upsert_item(item, no_response=True)

        await self._bounded(upsert, items)
        log(
            logger,
            logging.DEBUG,
            "cosmos upsert",
            hospital_tenant_id=items[0]["hospital_tenant_id"],
            kind=items[0]["kind"],
            graph_version=items[0]["graph_version"],
            count=len(items),
        )

    async def _read(self, tenant: str, kind: str, record_id: str) -> _Item | None:
        container = await self._open()
        try:
            item: _Item = await container.read_item(item=item_id(kind, record_id), partition_key=tenant)
        except CosmosResourceNotFoundError:
            return None
        return item

    async def _query(self, tenant: str, sql: str, parameters: list[dict[str, Any]]) -> list[_Item]:
        """A single-partition query. ``tenant`` is always the partition key; there is no other kind."""
        container = await self._open()
        pages = container.query_items(
            query=sql, parameters=parameters, partition_key=tenant, max_item_count=PAGE_SIZE
        )
        return [item async for item in pages]

    async def _delete_items(self, tenant: str, item_ids: Sequence[str]) -> int:
        container = await self._open()

        async def delete(cosmos_id: str) -> int:
            try:
                await container.delete_item(item=cosmos_id, partition_key=tenant)
            except CosmosResourceNotFoundError:
                return 0
            return 1

        return sum(await self._bounded(delete, item_ids))

    # --- writes --------------------------------------------------------------

    async def _upsert_records(
        self,
        hospital_tenant_id: str,
        kind: str,
        ids: Sequence[str],
        records: Sequence[BaseModel],
        graph_version: str,
        vectors: Sequence[Vector] | None = None,
        level: EmbeddingLevel | None = None,
    ) -> None:
        tenant = validate_tenant(hospital_tenant_id)
        validate_graph_version(graph_version)
        rows: list[list[float]] | None = None
        if vectors is not None:
            rows = vector_matrix(vectors, len(records), self._embedding_dim).tolist()
        check_records(tenant, ids, records)
        items = []
        for position, (record_id, record) in enumerate(zip(ids, records, strict=True)):
            item = _envelope(tenant, kind, record_id, graph_version, body=record.model_dump(mode="json"))
            if rows is not None and level is not None:
                item[embedding_field(level)] = rows[position]
            items.append(item)
        await self._upsert_items(items)

    async def upsert_documents(
        self, hospital_tenant_id: str, documents: Sequence[DocumentRecord], *, graph_version: str
    ) -> None:
        ids = [document.doc_id for document in documents]
        await self._upsert_records(hospital_tenant_id, KIND_DOCUMENT, ids, documents, graph_version)

    async def upsert_chunks(
        self,
        hospital_tenant_id: str,
        chunks: Sequence[Chunk],
        vectors: Sequence[Vector],
        *,
        graph_version: str,
    ) -> None:
        ids = [chunk.chunk_id for chunk in chunks]
        await self._upsert_records(
            hospital_tenant_id, KIND_CHUNK, ids, chunks, graph_version, vectors, EmbeddingLevel.CHUNK
        )

    async def upsert_entities(
        self,
        hospital_tenant_id: str,
        entities: Sequence[Entity],
        vectors: Sequence[Vector],
        *,
        graph_version: str,
    ) -> None:
        ids = [entity.entity_id for entity in entities]
        await self._upsert_records(
            hospital_tenant_id, KIND_ENTITY, ids, entities, graph_version, vectors, EmbeddingLevel.ENTITY
        )

    async def upsert_edges(
        self, hospital_tenant_id: str, edges: Sequence[Edge], *, graph_version: str
    ) -> None:
        tenant = validate_tenant(hospital_tenant_id)
        validate_graph_version(graph_version)
        ids = [edge.edge_id for edge in edges]
        check_records(tenant, ids, edges)
        items = [
            _envelope(tenant, KIND_EDGE, edge.edge_id, graph_version, body=edge.model_dump(mode="json"))
            for edge in edges
        ]
        await self._upsert_items(items)
        lists = [
            _envelope(
                tenant,
                KIND_ADJACENCY,
                entity_id,
                graph_version,
                edges=[edge.model_dump(mode="json") for edge in touching],
            )
            for entity_id, touching in adjacency_lists(edges).items()
        ]
        await self._upsert_items(lists)

    async def upsert_communities(
        self,
        hospital_tenant_id: str,
        communities: Sequence[Community],
        vectors: Sequence[Vector],
        *,
        graph_version: str,
    ) -> None:
        ids = [community.community_id for community in communities]
        await self._upsert_records(
            hospital_tenant_id,
            KIND_COMMUNITY,
            ids,
            communities,
            graph_version,
            vectors,
            EmbeddingLevel.COMMUNITY,
        )

    async def sweep(self, hospital_tenant_id: str, keep_graph_version: str) -> int:
        """Delete the tenant's records written by any other graph version. Returns the number removed."""
        tenant = validate_tenant(hospital_tenant_id)
        validate_graph_version(keep_graph_version)
        stale = await self._query(
            tenant,
            "SELECT c.id FROM c WHERE c.hospital_tenant_id = @t AND c.graph_version != @v",
            [_tenant_parameter(tenant), {"name": "@v", "value": keep_graph_version}],
        )
        removed = await self._delete_items(tenant, [row["id"] for row in stale])
        log(logger, logging.INFO, "cosmos sweep", hospital_tenant_id=tenant, removed=removed)
        return removed

    async def write_manifest(self, manifest: IngestManifest) -> None:
        item = _envelope(
            SYSTEM_TENANT,
            KIND_MANIFEST,
            manifest.run_id,
            manifest.graph_version,
            started_at=started_at_key(manifest.started_at),
            body=manifest.model_dump(mode="json"),
        )
        await self._upsert_items([item])

    # --- point reads ---------------------------------------------------------

    async def get_entity(self, hospital_tenant_id: str, entity_id: str) -> Entity | None:
        item = await self._read(validate_tenant(hospital_tenant_id), KIND_ENTITY, entity_id)
        return None if item is None else Entity.model_validate(item["body"])

    async def get_chunks(self, hospital_tenant_id: str, chunk_ids: Sequence[str]) -> list[Chunk]:
        tenant = validate_tenant(hospital_tenant_id)

        async def read(chunk_id: str) -> _Item | None:
            return await self._read(tenant, KIND_CHUNK, chunk_id)

        items = await self._bounded(read, list(chunk_ids))
        return [Chunk.model_validate(item["body"]) for item in items if item is not None]

    async def get_document(self, hospital_tenant_id: str, doc_id: str) -> DocumentRecord | None:
        item = await self._read(validate_tenant(hospital_tenant_id), KIND_DOCUMENT, doc_id)
        return None if item is None else DocumentRecord.model_validate(item["body"])

    async def adjacency(self, hospital_tenant_id: str, entity_id: str) -> list[Edge]:
        """All edges whose head or tail is ``entity_id``: one point read."""
        item = await self._read(validate_tenant(hospital_tenant_id), KIND_ADJACENCY, entity_id)
        return [] if item is None else [Edge.model_validate(edge) for edge in item["edges"]]

    # --- search --------------------------------------------------------------

    async def vector_search(
        self, hospital_tenant_id: str, level: EmbeddingLevel, vector: Vector, k: int
    ) -> list[tuple[str, float]]:
        """``(record id, cosine similarity)`` for the ``k`` nearest records at ``level``, best first."""
        tenant = validate_tenant(hospital_tenant_id)
        field = embedding_field(level)  # from the enum, never from the caller's text
        query = query_vector(vector, self._embedding_dim).tolist()
        if k <= 0:
            return []
        rows = await self._query(
            tenant,
            f"SELECT TOP @k c.record_id, VectorDistance(c.{field}, @v) AS score FROM c "  # noqa: S608
            f"WHERE c.hospital_tenant_id = @t ORDER BY VectorDistance(c.{field}, @v)",
            [{"name": "@k", "value": int(k)}, {"name": "@v", "value": query}, _tenant_parameter(tenant)],
        )
        hits = [
            (str(row["record_id"]), float(row["score"]))
            for row in rows
            if isinstance(row.get("score"), int | float) and not isinstance(row.get("score"), bool)
        ]
        hits.sort(key=lambda hit: -hit[1])
        return hits[:k]

    # --- bulk reads ----------------------------------------------------------

    async def _bodies(self, hospital_tenant_id: str, kind: str) -> list[Any]:
        tenant = validate_tenant(hospital_tenant_id)
        rows = await self._query(
            tenant,
            "SELECT c.record_id, c.body FROM c WHERE c.hospital_tenant_id = @t AND c.kind = @kind",
            [_tenant_parameter(tenant), {"name": "@kind", "value": kind}],
        )
        return [row["body"] for row in sorted(rows, key=lambda row: str(row["record_id"]))]

    async def all_entities(self, hospital_tenant_id: str) -> list[Entity]:
        return [Entity.model_validate(body) for body in await self._bodies(hospital_tenant_id, KIND_ENTITY)]

    async def all_edges(self, hospital_tenant_id: str) -> list[Edge]:
        return [Edge.model_validate(body) for body in await self._bodies(hospital_tenant_id, KIND_EDGE)]

    async def all_chunks(self, hospital_tenant_id: str) -> list[Chunk]:
        return [Chunk.model_validate(body) for body in await self._bodies(hospital_tenant_id, KIND_CHUNK)]

    async def all_communities(self, hospital_tenant_id: str) -> list[Community]:
        bodies = await self._bodies(hospital_tenant_id, KIND_COMMUNITY)
        return [Community.model_validate(body) for body in bodies]

    async def all_documents(self, hospital_tenant_id: str) -> list[DocumentRecord]:
        bodies = await self._bodies(hospital_tenant_id, KIND_DOCUMENT)
        return [DocumentRecord.model_validate(body) for body in bodies]

    async def partition_version(self, hospital_tenant_id: str) -> str | None:
        tenant = validate_tenant(hospital_tenant_id)
        rows = await self._query(
            tenant,
            "SELECT c.graph_version FROM c WHERE c.hospital_tenant_id = @t AND c.kind = @kind",
            [_tenant_parameter(tenant), {"name": "@kind", "value": KIND_DOCUMENT}],
        )
        return dominant_version(row["graph_version"] for row in rows)

    async def all_vectors(self, hospital_tenant_id: str, level: EmbeddingLevel) -> dict[str, list[float]]:
        tenant = validate_tenant(hospital_tenant_id)
        field = embedding_field(level)
        rows = await self._query(
            tenant,
            f"SELECT c.record_id, c.{field} AS embedding FROM c "  # noqa: S608
            "WHERE c.hospital_tenant_id = @t AND c.kind = @kind",
            [_tenant_parameter(tenant), {"name": "@kind", "value": LEVEL_KIND[EmbeddingLevel(level)]}],
        )
        return {
            str(row["record_id"]): [float(x) for x in row["embedding"]]
            for row in rows
            if isinstance(row.get("embedding"), list)
        }

    async def latest_manifest(self) -> IngestManifest | None:
        rows = await self._query(
            SYSTEM_TENANT,
            "SELECT TOP 1 c.body FROM c WHERE c.hospital_tenant_id = @t AND c.kind = @kind "
            "ORDER BY c.started_at DESC",
            [_tenant_parameter(SYSTEM_TENANT), {"name": "@kind", "value": KIND_MANIFEST}],
        )
        return IngestManifest.model_validate(rows[0]["body"]) if rows else None

    # --- lifecycle -----------------------------------------------------------

    async def purge_tenant(self, hospital_tenant_id: str) -> int:
        """Delete everything in the tenant's partition. Returns the number of records removed."""
        tenant = validate_tenant(hospital_tenant_id)
        rows = await self._query(
            tenant, "SELECT c.id FROM c WHERE c.hospital_tenant_id = @t", [_tenant_parameter(tenant)]
        )
        removed = await self._delete_items(tenant, [row["id"] for row in rows])
        log(logger, logging.INFO, "cosmos purge", hospital_tenant_id=tenant, removed=removed)
        return removed

    async def last_request_charge(self) -> float:
        """``x-ms-request-charge`` of the most recent response (the emulator reports a constant)."""
        if self._container is None:
            return 0.0
        headers = self._container.client_connection.last_response_headers
        try:
            return float(headers.get("x-ms-request-charge", 0.0))
        except (AttributeError, TypeError, ValueError):
            return 0.0

    async def close(self) -> None:
        """Release connections. Safe to call more than once; the next call reconnects."""
        client, self._client, self._container = self._client, None, None
        if client is not None:
            await client.close()
