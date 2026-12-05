"""Storage contracts. Three implementations satisfy them:

- ``local``  files under data/processed (tests, zero Docker)
- ``azure``  Azure Blob + Azure Cosmos DB SDKs (emulators locally, real Azure by config)
- in-memory  the hot-path snapshot loaded from either of the above

Every graph call takes ``hospital_tenant_id`` explicitly. There is no call that
reads across tenants, so isolation does not depend on callers remembering a filter.
One contract test suite (tests/integration/test_storage_contract.py, added in M1)
runs against every backend.
"""

from __future__ import annotations

from collections.abc import Mapping, Sequence
from datetime import datetime
from typing import Protocol, runtime_checkable

from hcgraph.schemas import (
    Chunk,
    Community,
    DocumentRecord,
    Edge,
    EmbeddingLevel,
    Entity,
    Incident,
    IngestManifest,
    QueryTrace,
)

Vector = Sequence[float]


@runtime_checkable
class BlobStore(Protocol):
    """Raw documents and graph snapshots (Step 6, Azure Blob Storage)."""

    async def put(
        self, container: str, name: str, data: bytes, metadata: Mapping[str, str] | None = None
    ) -> None: ...

    async def get(self, container: str, name: str) -> bytes: ...

    async def exists(self, container: str, name: str) -> bool: ...

    async def list(self, container: str, prefix: str = "") -> list[str]: ...

    async def metadata(self, container: str, name: str) -> dict[str, str]: ...

    async def delete(self, container: str, name: str) -> None: ...

    async def close(self) -> None:
        """Release connections. Safe to call more than once."""
        ...


@runtime_checkable
class GraphStore(Protocol):
    """Adjacency lists and vectors (Step 6, Azure Cosmos DB, partitioned by hospital_tenant_id)."""

    # --- writes (ingest; all idempotent upserts keyed by ID) -----------------
    # Every record is stamped with the graph version that wrote it, so a later
    # ``sweep`` can remove what a new version no longer contains.
    async def upsert_documents(
        self, hospital_tenant_id: str, documents: Sequence[DocumentRecord], *, graph_version: str
    ) -> None: ...

    async def upsert_chunks(
        self,
        hospital_tenant_id: str,
        chunks: Sequence[Chunk],
        vectors: Sequence[Vector],
        *,
        graph_version: str,
    ) -> None: ...

    async def upsert_entities(
        self,
        hospital_tenant_id: str,
        entities: Sequence[Entity],
        vectors: Sequence[Vector],
        *,
        graph_version: str,
    ) -> None: ...

    async def upsert_edges(
        self, hospital_tenant_id: str, edges: Sequence[Edge], *, graph_version: str
    ) -> None: ...

    async def upsert_communities(
        self,
        hospital_tenant_id: str,
        communities: Sequence[Community],
        vectors: Sequence[Vector],
        *,
        graph_version: str,
    ) -> None: ...

    async def sweep(self, hospital_tenant_id: str, keep_graph_version: str) -> int:
        """Delete the tenant's records written by any other graph version. Returns the number removed."""
        ...

    async def write_manifest(self, manifest: IngestManifest) -> None: ...

    # --- point reads ---------------------------------------------------------
    async def get_entity(self, hospital_tenant_id: str, entity_id: str) -> Entity | None: ...

    async def get_chunks(self, hospital_tenant_id: str, chunk_ids: Sequence[str]) -> list[Chunk]: ...

    async def get_document(self, hospital_tenant_id: str, doc_id: str) -> DocumentRecord | None: ...

    async def adjacency(self, hospital_tenant_id: str, entity_id: str) -> list[Edge]:
        """All edges whose head or tail is ``entity_id``."""
        ...

    # --- search --------------------------------------------------------------
    async def vector_search(
        self, hospital_tenant_id: str, level: EmbeddingLevel, vector: Vector, k: int
    ) -> list[tuple[str, float]]:
        """``(record id, cosine similarity)`` for the ``k`` nearest records at ``level``."""
        ...

    # --- bulk reads (to build the in-memory snapshot) ------------------------
    async def all_entities(self, hospital_tenant_id: str) -> list[Entity]: ...

    async def all_edges(self, hospital_tenant_id: str) -> list[Edge]: ...

    async def all_chunks(self, hospital_tenant_id: str) -> list[Chunk]: ...

    async def all_communities(self, hospital_tenant_id: str) -> list[Community]: ...

    async def all_documents(self, hospital_tenant_id: str) -> list[DocumentRecord]: ...

    async def all_vectors(self, hospital_tenant_id: str, level: EmbeddingLevel) -> dict[str, list[float]]: ...

    async def latest_manifest(self) -> IngestManifest | None: ...

    async def partition_version(self, hospital_tenant_id: str) -> str | None:
        """The graph version stamped on the tenant's documents; ``None`` for an empty partition.

        Between an upsert and its sweep two versions are present: the one that
        stamps the most documents is returned.
        """
        ...

    # --- lifecycle -----------------------------------------------------------
    async def purge_tenant(self, hospital_tenant_id: str) -> int:
        """Delete everything in the tenant's partition. Returns the number of records removed."""
        ...

    async def last_request_charge(self) -> float:
        """Request units of the most recent call (0.0 where the backend reports none)."""
        ...

    async def close(self) -> None:
        """Release connections. Safe to call more than once."""
        ...


@runtime_checkable
class TelemetryStore(Protocol):
    """Traces and incidents (queried by mcp-telemetry-store and the dashboards)."""

    async def write_traces(self, traces: Sequence[QueryTrace]) -> None: ...

    async def get_trace(self, trace_id: str) -> QueryTrace | None: ...

    async def query_traces(
        self,
        *,
        hospital_tenant_id: str | None = None,
        since: datetime | None = None,
        until: datetime | None = None,
        answer_mode: str | None = None,
        errors_only: bool = False,
        limit: int = 200,
    ) -> list[QueryTrace]: ...

    async def write_incident(self, incident: Incident) -> None: ...

    async def get_incident(self, incident_id: str) -> Incident | None: ...

    async def list_incidents(self, *, status: str | None = None, limit: int = 50) -> list[Incident]: ...


@runtime_checkable
class CacheBackend(Protocol):
    """Key-value plus vector lookup (Redis; an in-process fallback implements the same contract)."""

    async def get(self, key: str) -> bytes | None: ...

    async def set(self, key: str, value: bytes, ttl_s: int | None = None) -> None: ...

    async def delete(self, key: str) -> None: ...

    async def incr(self, key: str, amount: int = 1, ttl_s: int | None = None) -> int: ...

    async def vector_put(
        self, index: str, key: str, vector: Vector, fields: Mapping[str, str], ttl_s: int | None = None
    ) -> None: ...

    async def vector_search(
        self, index: str, vector: Vector, filters: Mapping[str, str], k: int = 1
    ) -> list[tuple[str, float, dict[str, str]]]:
        """``(key, cosine similarity, fields)``; ``filters`` are exact-match and always include the tenant."""
        ...

    async def ping(self) -> bool: ...
