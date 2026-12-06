"""Step 5: the in-memory property graph and HNSW indexes that serve queries.

Cosmos is the durable store; a vector query against it takes hundreds of
milliseconds on the emulator (docs/DECISIONS.md, spike 4). So the hot path reads
a snapshot held in memory: a NetworkX property graph (Entity -> typed edge ->
Entity) and one faiss HNSW index per embedding level.

A tenant's snapshot is the union of two partitions: ``shared`` (documents every
hospital may read) and the tenant's own. The union is built here, on the server,
from the tenant in the caller's API key. No caller names a partition.

The same records can be loaded from three places, tried in this order by
``load_partition``: the graph store, the snapshot bundle in Blob Storage, and
the bundle committed under ``data/snapshot`` (so a fresh clone can answer
questions before any ingest has run).
"""

from __future__ import annotations

import functools
import gzip
import hashlib
import io
import json
from collections import defaultdict
from collections.abc import Iterable, Sequence
from dataclasses import dataclass, field, replace
from datetime import date
from pathlib import Path
from typing import Any

import faiss
import networkx as nx
import numpy as np
import numpy.typing as npt

from hcgraph.schemas import (
    Chunk,
    Community,
    DocumentRecord,
    DocumentStatus,
    Edge,
    EmbeddingLevel,
    Entity,
)
from hcgraph.schemas.common import ALL_HOSPITALS, SHARED_TENANT
from hcgraph.schemas.ontology import edge_weight
from hcgraph.storage.protocols import BlobStore, GraphStore

SNAPSHOT_FORMAT = 1
RECORDS_NAME = "records.json.gz"
VECTORS_NAME = "vectors.npz"
LATEST_NAME = "latest.json"

Matrix = npt.NDArray[np.float32]


# ----------------------------------------------------------------------------
# HNSW
# ----------------------------------------------------------------------------


class HnswIndex:
    """Cosine search over unit vectors: faiss ``IndexHNSWFlat`` with inner product."""

    def __init__(self, dim: int, *, ef_search: int = 256, m: int = 32, ef_construction: int = 200) -> None:
        self.dim = dim
        self.ids: list[str] = []
        base = faiss.IndexHNSWFlat(dim, m, faiss.METRIC_INNER_PRODUCT)
        base.hnsw.efConstruction = ef_construction
        base.hnsw.efSearch = ef_search
        self._base = base
        self._index = faiss.IndexIDMap2(base)

    @staticmethod
    def unit(matrix: npt.ArrayLike) -> Matrix:
        array = np.ascontiguousarray(np.atleast_2d(np.asarray(matrix, dtype=np.float32)))
        norms = np.linalg.norm(array, axis=1, keepdims=True)
        norms[norms == 0] = 1.0
        return np.ascontiguousarray(array / norms, dtype=np.float32)

    def add(self, ids: Sequence[str], matrix: npt.ArrayLike) -> None:
        if not ids:
            return
        unit = self.unit(matrix)
        if unit.shape != (len(ids), self.dim):
            raise ValueError(f"expected {len(ids)} vectors of dimension {self.dim}, got {unit.shape}")
        start = len(self.ids)
        self._index.add_with_ids(unit, np.arange(start, start + len(ids), dtype=np.int64))
        self.ids.extend(ids)

    def __len__(self) -> int:
        return len(self.ids)

    def search(self, vector: npt.ArrayLike, k: int) -> list[tuple[str, float]]:
        if not self.ids or k <= 0:
            return []
        scores, labels = self._index.search(self.unit(vector), min(k, len(self.ids)))
        return [
            (self.ids[int(label)], float(score))
            for score, label in zip(scores[0], labels[0], strict=True)
            if label >= 0
        ]


# ----------------------------------------------------------------------------
# One partition's records
# ----------------------------------------------------------------------------


@dataclass
class PartitionRecords:
    """Everything one tenant partition holds for one graph version."""

    hospital_tenant_id: str
    graph_version: str
    documents: list[DocumentRecord] = field(default_factory=list)
    chunks: list[Chunk] = field(default_factory=list)
    entities: list[Entity] = field(default_factory=list)
    edges: list[Edge] = field(default_factory=list)
    communities: list[Community] = field(default_factory=list)
    #: level -> (record IDs, matrix with one row per ID)
    vectors: dict[EmbeddingLevel, tuple[list[str], Matrix]] = field(default_factory=dict)

    @property
    def empty(self) -> bool:
        return not (self.documents or self.chunks or self.entities)

    def counts(self) -> dict[str, int]:
        result = {
            "documents": len(self.documents),
            "chunks": len(self.chunks),
            "entities": len(self.entities),
            "edges": len(self.edges),
            "communities": len(self.communities),
        }
        for level in EmbeddingLevel:
            result[f"vectors_{level.value}"] = len(self.vectors.get(level, ([], None))[0])
        return result

    # --- bundle ---------------------------------------------------------------

    def to_bundle(self) -> tuple[bytes, bytes]:
        """``(records.json.gz, vectors.npz)``."""
        # Records and vector rows are written in ID order, so the same content gives
        # the same bytes whether it came from this run's memory or back from the store.
        payload = {
            "format": SNAPSHOT_FORMAT,
            "hospital_tenant_id": self.hospital_tenant_id,
            "graph_version": self.graph_version,
            "documents": [r.model_dump(mode="json") for r in sorted(self.documents, key=lambda r: r.doc_id)],
            "chunks": [r.model_dump(mode="json") for r in sorted(self.chunks, key=lambda r: r.chunk_id)],
            "entities": [r.model_dump(mode="json") for r in sorted(self.entities, key=lambda r: r.entity_id)],
            "edges": [r.model_dump(mode="json") for r in sorted(self.edges, key=lambda r: r.edge_id)],
            "communities": [
                r.model_dump(mode="json") for r in sorted(self.communities, key=lambda r: r.community_id)
            ],
        }
        raw = json.dumps(payload, sort_keys=True, ensure_ascii=False, separators=(",", ":")).encode()
        records = io.BytesIO()
        # mtime=0 keeps the bundle byte-identical for identical content.
        with gzip.GzipFile(fileobj=records, mode="wb", mtime=0) as handle:
            handle.write(raw)
        arrays: dict[str, Any] = {}
        for level in sorted(self.vectors, key=lambda item: item.value):
            ids, matrix = self.vectors[level]
            order = sorted(range(len(ids)), key=ids.__getitem__)
            arrays[f"{level.value}_ids"] = np.array([ids[i] for i in order], dtype=np.str_)
            arrays[f"{level.value}_vectors"] = np.asarray(matrix, dtype=np.float32)[order]
        vectors = io.BytesIO()
        np.savez_compressed(vectors, **arrays)
        return records.getvalue(), vectors.getvalue()

    @classmethod
    def from_bundle(cls, records: bytes, vectors: bytes) -> PartitionRecords:
        payload = json.loads(gzip.decompress(records).decode())
        if payload.get("format") != SNAPSHOT_FORMAT:
            raise ValueError(f"unsupported snapshot format: {payload.get('format')!r}")
        loaded: dict[EmbeddingLevel, tuple[list[str], Matrix]] = {}
        with np.load(io.BytesIO(vectors), allow_pickle=False) as arrays:
            for level in EmbeddingLevel:
                if f"{level.value}_ids" in arrays:
                    ids = [str(i) for i in arrays[f"{level.value}_ids"].tolist()]
                    loaded[level] = (ids, np.asarray(arrays[f"{level.value}_vectors"], dtype=np.float32))
        return cls(
            hospital_tenant_id=payload["hospital_tenant_id"],
            graph_version=payload["graph_version"],
            documents=[DocumentRecord.model_validate(r) for r in payload["documents"]],
            chunks=[Chunk.model_validate(r) for r in payload["chunks"]],
            entities=[Entity.model_validate(r) for r in payload["entities"]],
            edges=[Edge.model_validate(r) for r in payload["edges"]],
            communities=[Community.model_validate(r) for r in payload["communities"]],
            vectors=loaded,
        )

    def write_dir(self, directory: Path) -> None:
        records, vectors = self.to_bundle()
        target = directory / self.hospital_tenant_id
        target.mkdir(parents=True, exist_ok=True)
        (target / RECORDS_NAME).write_bytes(records)
        (target / VECTORS_NAME).write_bytes(vectors)

    @classmethod
    def read_dir(cls, directory: Path, hospital_tenant_id: str) -> PartitionRecords | None:
        target = directory / hospital_tenant_id
        if not (target / RECORDS_NAME).exists() or not (target / VECTORS_NAME).exists():
            return None
        return cls.from_bundle((target / RECORDS_NAME).read_bytes(), (target / VECTORS_NAME).read_bytes())


def _matrix(vectors: dict[str, list[float]], ids: Iterable[str]) -> tuple[list[str], Matrix]:
    present = [i for i in ids if i in vectors]
    if not present:
        return [], np.zeros((0, 0), dtype=np.float32)
    return present, np.asarray([vectors[i] for i in present], dtype=np.float32)


async def read_partition_from_store(store: GraphStore, hospital_tenant_id: str) -> PartitionRecords | None:
    documents = await store.all_documents(hospital_tenant_id)
    if not documents:
        return None
    records = PartitionRecords(
        hospital_tenant_id=hospital_tenant_id,
        graph_version=await store.partition_version(hospital_tenant_id) or "",
        documents=documents,
        chunks=await store.all_chunks(hospital_tenant_id),
        entities=await store.all_entities(hospital_tenant_id),
        edges=await store.all_edges(hospital_tenant_id),
        communities=await store.all_communities(hospital_tenant_id),
    )
    ids_by_level = {
        EmbeddingLevel.CHUNK: [c.chunk_id for c in records.chunks],
        EmbeddingLevel.ENTITY: [e.entity_id for e in records.entities],
        EmbeddingLevel.COMMUNITY: [c.community_id for c in records.communities],
    }
    for level, ids in ids_by_level.items():
        records.vectors[level] = _matrix(await store.all_vectors(hospital_tenant_id, level), ids)
    return records


async def write_partition_to_blob(blob: BlobStore, container: str, records: PartitionRecords) -> str:
    """Store the bundle under ``<tenant>/<graph_version>/`` and point ``latest.json`` at it."""
    prefix = f"{records.hospital_tenant_id}/{records.graph_version}"
    data, vectors = records.to_bundle()
    metadata = {"graph_version": records.graph_version, "format": str(SNAPSHOT_FORMAT)}
    await blob.put(container, f"{prefix}/{RECORDS_NAME}", data, metadata)
    await blob.put(container, f"{prefix}/{VECTORS_NAME}", vectors, metadata)
    pointer = json.dumps({"graph_version": records.graph_version, "prefix": prefix}).encode()
    await blob.put(container, f"{records.hospital_tenant_id}/{LATEST_NAME}", pointer, metadata)
    return prefix


async def read_partition_from_blob(
    blob: BlobStore, container: str, hospital_tenant_id: str
) -> PartitionRecords | None:
    pointer_name = f"{hospital_tenant_id}/{LATEST_NAME}"
    if not await blob.exists(container, pointer_name):
        return None
    prefix = json.loads((await blob.get(container, pointer_name)).decode())["prefix"]
    return PartitionRecords.from_bundle(
        await blob.get(container, f"{prefix}/{RECORDS_NAME}"),
        await blob.get(container, f"{prefix}/{VECTORS_NAME}"),
    )


async def load_partition(
    hospital_tenant_id: str,
    *,
    store: GraphStore | None = None,
    blob: BlobStore | None = None,
    blob_container: str = "graph-snapshots",
    bundled_dir: Path | None = None,
) -> tuple[PartitionRecords | None, str]:
    """The partition's records and where they came from (``store``, ``blob``, ``bundled`` or ``none``)."""
    if store is not None:
        records = await read_partition_from_store(store, hospital_tenant_id)
        if records is not None:
            return records, "store"
    if blob is not None:
        records = await read_partition_from_blob(blob, blob_container, hospital_tenant_id)
        if records is not None:
            return records, "blob"
    if bundled_dir is not None:
        records = PartitionRecords.read_dir(bundled_dir, hospital_tenant_id)
        if records is not None:
            return records, "bundled"
    return None, "none"


# ----------------------------------------------------------------------------
# Merging partitions and building the serving snapshot
# ----------------------------------------------------------------------------


def merge_edges(hospital_tenant_id: str, groups: Iterable[Sequence[Edge]]) -> list[Edge]:
    """Union of edges by ID. Evidence from both partitions supports the same edge."""
    merged: dict[str, Edge] = {}
    for edges in groups:
        for edge in edges:
            existing = merged.get(edge.edge_id)
            if existing is None:
                merged[edge.edge_id] = edge.model_copy(update={"hospital_tenant_id": hospital_tenant_id})
                continue
            chunk_ids = list(dict.fromkeys([*existing.supporting_chunk_ids, *edge.supporting_chunk_ids]))
            confidence = max(existing.confidence, edge.confidence)
            merged[edge.edge_id] = existing.model_copy(
                update={
                    "supporting_chunk_ids": chunk_ids,
                    "doc_ids": sorted({*existing.doc_ids, *edge.doc_ids}),
                    "confidence": confidence,
                    "weight": edge_weight(confidence, len(chunk_ids), existing.relation),
                    # The tenant's own attributes win over the shared ones.
                    "attributes": {**existing.attributes, **edge.attributes},
                }
            )
    return sorted(merged.values(), key=lambda e: e.edge_id)


def merge_entities(hospital_tenant_id: str, groups: Iterable[Sequence[Entity]]) -> list[Entity]:
    merged: dict[str, Entity] = {}
    for entities in groups:
        for entity in entities:
            existing = merged.get(entity.entity_id)
            if existing is None:
                merged[entity.entity_id] = entity.model_copy(
                    update={"hospital_tenant_id": hospital_tenant_id, "community_ids": []}
                )
                continue
            merged[entity.entity_id] = existing.model_copy(
                update={
                    "aliases": list(dict.fromkeys([*existing.aliases, *entity.aliases])),
                    "codes": {**existing.codes, **entity.codes},
                    "chunk_ids": list(dict.fromkeys([*existing.chunk_ids, *entity.chunk_ids])),
                    "description": existing.description or entity.description,
                }
            )
    return sorted(merged.values(), key=lambda e: e.entity_id)


def combine_hospitals(
    shared: PartitionRecords | None, hospitals: Sequence[PartitionRecords]
) -> list[PartitionRecords]:
    """The partitions of the all-hospitals snapshot an admin reads (ADR 0013): the shared library,
    then each hospital's own.

    Hospitals share entity IDs (a drug, a formulary tier), so the same edge, such as "ticagrelor
    COVERED_UNDER tier 2", can sit in two hospitals' partitions with different attributes (a
    quantity limit, criteria). Merged by ID, as a hospital's snapshot merges its own edges with the
    shared library's, one hospital's rule would be served as both hospitals' rule. So an edge that
    more than one hospital holds is kept once per hospital, as ``<edge_id>@<tenant>``, with that
    hospital's documents and attributes; the shared library's copy is folded into each of them.
    """
    owners: dict[str, set[str]] = defaultdict(set)
    for part in hospitals:
        for edge in part.edges:
            owners[edge.edge_id].add(part.hospital_tenant_id)
    split = {edge_id for edge_id, tenants in owners.items() if len(tenants) > 1}
    if not split:
        return [p for p in (shared, *hospitals) if p is not None]
    shared_edges = {e.edge_id: e for e in shared.edges} if shared is not None else {}
    combined: list[PartitionRecords] = []
    if shared is not None:
        combined.append(replace(shared, edges=[e for e in shared.edges if e.edge_id not in split]))
    for part in hospitals:
        tenant = part.hospital_tenant_id
        edges: list[Edge] = []
        for edge in part.edges:
            if edge.edge_id in split:
                common = [shared_edges[edge.edge_id]] if edge.edge_id in shared_edges else []
                own = merge_edges(tenant, [common, [edge]])[0]
                edge = own.model_copy(update={"edge_id": f"{edge.edge_id}@{tenant}"})
            edges.append(edge)
        combined.append(replace(part, edges=edges))
    return combined


def in_force(
    status: DocumentStatus, effective_from: date | None, effective_to: date | None, as_of: date
) -> bool:
    """Whether a document with this status and date range is in force on ``as_of``.

    Draft and quarantined documents never are. For the others the dates decide,
    both ends included, so a question asked as of a past date sees the document
    that was in force then even though it has been superseded since:
    - effective: in force inside its date range (an open end means "until replaced");
    - superseded: in force inside its date range, and it needs an end date. Without
      one nobody recorded when it stopped applying, so it is treated as ended;
    - approved: signed off but waiting for its start date, so it needs one.
    """
    if status in (DocumentStatus.DRAFT, DocumentStatus.QUARANTINED):
        return False
    if status is DocumentStatus.SUPERSEDED and effective_to is None:
        return False
    if status is DocumentStatus.APPROVED and effective_from is None:
        return False
    if effective_from is not None and effective_from > as_of:
        return False
    return effective_to is None or effective_to >= as_of


def effective_documents(documents: Iterable[DocumentRecord], as_of: date) -> set[str]:
    """IDs of the documents in force on ``as_of`` (see ``in_force``)."""
    return {d.doc_id for d in documents if in_force(d.status, d.effective_from, d.effective_to, as_of)}


def effective_edges(edges: Iterable[Edge], effective_doc_ids: set[str]) -> list[Edge]:
    """Edges that at least one document in force supports."""
    return [e for e in edges if not e.doc_ids or any(d in effective_doc_ids for d in e.doc_ids)]


@dataclass
class GraphSnapshot:
    """What one tenant can see, ready to serve."""

    hospital_tenant_id: str
    graph_version: str
    as_of: date
    documents: dict[str, DocumentRecord]
    chunks: dict[str, Chunk]
    entities: dict[str, Entity]
    edges: dict[str, Edge]
    communities: dict[str, Community]
    graph: nx.MultiDiGraph
    indexes: dict[EmbeddingLevel, HnswIndex]
    #: Edges kept for history only (their documents are superseded or not yet in force).
    inactive_edge_ids: set[str] = field(default_factory=set)
    sources: dict[str, str] = field(default_factory=dict)
    #: tenant -> hospital name, for a snapshot of more than one hospital (the admin's view, ADR 0013).
    hospitals: dict[str, str] = field(default_factory=dict)
    #: level -> (IDs, unit vectors), the same rows as the HNSW index: exact similarity for every candidate.
    vectors: dict[EmbeddingLevel, tuple[list[str], Matrix]] = field(default_factory=dict)
    _rows: dict[EmbeddingLevel, dict[str, int]] = field(default_factory=dict, repr=False)

    @classmethod
    def build(
        cls,
        hospital_tenant_id: str,
        partitions: Sequence[PartitionRecords],
        *,
        as_of: date | None = None,
        ef_search: int = 256,
    ) -> GraphSnapshot:
        """Merge the partitions (shared first, then the tenant's own) into one serving snapshot."""
        today = as_of or date.today()
        parts = [p for p in partitions if p is not None]
        own = next((p for p in parts if p.hospital_tenant_id == hospital_tenant_id), None)
        documents = {d.doc_id: d for p in parts for d in p.documents}
        in_force = effective_documents(documents.values(), today)
        chunks = {c.chunk_id: c for p in parts for c in p.chunks}
        entities = {e.entity_id: e for e in merge_entities(hospital_tenant_id, [p.entities for p in parts])}
        edges = {e.edge_id: e for e in merge_edges(hospital_tenant_id, [p.edges for p in parts])}
        active = {e.edge_id for e in effective_edges(edges.values(), in_force)}
        # Communities are computed over the merged graph and stored in the tenant's own partition;
        # the all-hospitals view takes every hospital's.
        if hospital_tenant_id == ALL_HOSPITALS:
            community_sources = [p for p in parts if p.hospital_tenant_id != SHARED_TENANT and p.communities]
        else:
            fallback = next((p for p in parts if p.communities), None)
            source = own if own is not None and own.communities else fallback
            community_sources = [source] if source is not None else []
        communities = {c.community_id: c for p in community_sources for c in p.communities}
        for community in communities.values():
            for entity_id in community.entity_ids:
                if entity_id in entities:
                    entities[entity_id].community_ids.append(community.community_id)

        graph = nx.MultiDiGraph()
        for entity in entities.values():
            graph.add_node(entity.entity_id, type=entity.type.value, name=entity.name)
        for edge in edges.values():
            if edge.edge_id in active and edge.head_id in entities and edge.tail_id in entities:
                graph.add_edge(
                    edge.head_id,
                    edge.tail_id,
                    key=edge.edge_id,
                    relation=edge.relation.value,
                    weight=edge.weight,
                )

        indexes: dict[EmbeddingLevel, HnswIndex] = {}
        kept_vectors: dict[EmbeddingLevel, tuple[list[str], Matrix]] = {}
        keep = {
            EmbeddingLevel.CHUNK: {c.chunk_id for c in chunks.values() if c.doc_id in in_force},
            EmbeddingLevel.ENTITY: set(entities),
            EmbeddingLevel.COMMUNITY: set(communities),
        }
        for level in EmbeddingLevel:
            seen: set[str] = set()
            index: HnswIndex | None = None
            level_ids: list[str] = []
            level_rows: list[Matrix] = []
            for part in parts:
                ids, matrix = part.vectors.get(level, ([], np.zeros((0, 0), dtype=np.float32)))
                rows = [
                    i for i, record_id in enumerate(ids) if record_id in keep[level] and record_id not in seen
                ]
                if not rows:
                    continue
                if index is None:
                    index = HnswIndex(int(matrix.shape[1]), ef_search=ef_search)
                index.add([ids[i] for i in rows], matrix[rows])
                seen.update(ids[i] for i in rows)
                level_ids.extend(ids[i] for i in rows)
                level_rows.append(HnswIndex.unit(matrix[rows]))
            if index is not None:
                indexes[level] = index
                kept_vectors[level] = (level_ids, np.vstack(level_rows))
        version = own.graph_version if own is not None else (parts[0].graph_version if parts else "")
        return cls(
            hospital_tenant_id=hospital_tenant_id,
            graph_version=version,
            as_of=today,
            documents=documents,
            chunks=chunks,
            entities=entities,
            edges=edges,
            communities=communities,
            graph=graph,
            indexes=indexes,
            inactive_edge_ids=set(edges) - active,
            vectors=kept_vectors,
            _rows={level: {rid: i for i, rid in enumerate(ids)} for level, (ids, _) in kept_vectors.items()},
        )

    @functools.cached_property
    def served_set_id(self) -> str:
        """A short digest of the edges withheld on ``as_of``.

        Two snapshots of one graph version that serve the same edges share it, so their
        cached answers are interchangeable; when a document comes into force or expires the
        digest changes, and answers cached before do not carry over.
        """
        withheld = "\n".join(sorted(self.inactive_edge_ids)).encode()
        return hashlib.sha256(withheld).hexdigest()[:10]

    # --- reads ----------------------------------------------------------------

    def search(self, level: EmbeddingLevel, vector: npt.ArrayLike, k: int) -> list[tuple[str, float]]:
        index = self.indexes.get(level)
        return index.search(vector, k) if index is not None else []

    def similarities(self, level: EmbeddingLevel, vector: npt.ArrayLike) -> dict[str, float]:
        """Exact cosine similarity of ``vector`` to every record at ``level``."""
        ids, matrix = self.vectors.get(level, ([], np.zeros((0, 0), dtype=np.float32)))
        if not ids:
            return {}
        probe = HnswIndex.unit(vector)[0]
        if probe.shape[0] != matrix.shape[1]:
            return {}
        scores = matrix @ probe
        return dict(zip(ids, (float(x) for x in scores), strict=True))

    def vector_of(self, level: EmbeddingLevel, record_id: str) -> Matrix | None:
        row = self._rows.get(level, {}).get(record_id)
        return None if row is None else self.vectors[level][1][row]

    def neighbors(self, entity_id: str) -> list[Edge]:
        """Active edges whose head or tail is ``entity_id``, heaviest first."""
        if entity_id not in self.graph:
            return []
        keys = {key for _, _, key in self.graph.out_edges(entity_id, keys=True)}
        keys |= {key for _, _, key in self.graph.in_edges(entity_id, keys=True)}
        return sorted((self.edges[k] for k in keys), key=lambda e: (-e.weight, e.edge_id))

    def stats(self) -> dict[str, int | float]:
        degrees = [d for _, d in self.graph.degree()]
        components = list(nx.weakly_connected_components(self.graph)) if self.graph.number_of_nodes() else []
        largest = max((len(c) for c in components), default=0)
        return {
            "documents": len(self.documents),
            "chunks": len(self.chunks),
            "entities": len(self.entities),
            "edges": len(self.edges),
            "active_edges": len(self.edges) - len(self.inactive_edge_ids),
            "communities": len(self.communities),
            "components": len(components),
            "largest_component_share": round(largest / len(self.entities), 4) if self.entities else 0.0,
            "mean_degree": round(sum(degrees) / len(degrees), 2) if degrees else 0.0,
            **{f"hnsw_{level.value}": len(index) for level, index in self.indexes.items()},
        }


async def load_snapshot(
    hospital_tenant_id: str,
    *,
    store: GraphStore | None = None,
    blob: BlobStore | None = None,
    blob_container: str = "graph-snapshots",
    bundled_dir: Path | None = None,
    as_of: date | None = None,
    ef_search: int = 256,
) -> GraphSnapshot | None:
    """The serving snapshot for a tenant: the shared partition plus its own."""
    names = [SHARED_TENANT] if hospital_tenant_id == SHARED_TENANT else [SHARED_TENANT, hospital_tenant_id]
    parts: list[PartitionRecords] = []
    sources: dict[str, str] = {}
    for name in names:
        records, source = await load_partition(
            name, store=store, blob=blob, blob_container=blob_container, bundled_dir=bundled_dir
        )
        sources[name] = source
        if records is not None:
            parts.append(records)
    if not parts:
        return None
    snapshot = GraphSnapshot.build(hospital_tenant_id, parts, as_of=as_of, ef_search=ef_search)
    snapshot.sources = sources
    return snapshot
