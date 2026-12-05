"""File-backed stores: the ``local`` backend (tests and zero-Docker development).

Layout::

    <blob root>/<container>/<name>                  blob bytes; names may contain "/"
    <blob root>/.meta/<container>/<name>.json       metadata sidecar
    <graph root>/<tenant>/<kind>.json               {record id: {"graph_version", "body"}}
    <graph root>/<tenant>/adjacency.json            {entity id: {"graph_version", "edges"}}
    <graph root>/<tenant>/vectors.<level>.json      {"file": <npy name>, "ids": [...]}
    <graph root>/<tenant>/vectors.<level>.<n>.npy   float32 matrix, rows parallel to "ids"
    <graph root>/system/manifest.json               ingest manifests keyed by run id

Every file is written to a temporary name and moved into place with
``os.replace``, so a reader never sees a half-written file. A vector matrix gets
a new file name on each write and ``vectors.<level>.json`` is switched to it
last, which keeps the matrix and its ID list in step even if a write is cut short.

The stores are single-writer: two processes upserting the same tenant at once
can lose one of the updates (read, merge, replace). Readers pick up another
process's writes through a modification-time check.

The validation helpers at the top are shared with the Azure backends so that
both accept and reject exactly the same input.
"""

from __future__ import annotations

import contextlib
import io
import json
import os
import re
import shutil
import tempfile
from collections import Counter
from collections.abc import Callable, Iterable, Mapping, Sequence
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

import numpy as np
import numpy.typing as npt
from pydantic import BaseModel

from hcgraph.schemas import (
    Chunk,
    Community,
    DocumentRecord,
    Edge,
    EmbeddingLevel,
    Entity,
    IngestManifest,
)
from hcgraph.storage.errors import NotFoundError
from hcgraph.storage.protocols import Vector

# ----------------------------------------------------------------------------
# Shared by every backend
# ----------------------------------------------------------------------------

#: Reserved partition for records that belong to no hospital (the ingest manifests).
SYSTEM_TENANT = "system"

KIND_DOCUMENT = "document"
KIND_CHUNK = "chunk"
KIND_ENTITY = "entity"
KIND_EDGE = "edge"
KIND_COMMUNITY = "community"
KIND_ADJACENCY = "adjacency"
KIND_MANIFEST = "manifest"

#: Kinds whose records carry a ``body``; adjacency records carry ``edges`` instead.
RECORD_KINDS = (KIND_DOCUMENT, KIND_CHUNK, KIND_ENTITY, KIND_EDGE, KIND_COMMUNITY)

LEVEL_KIND: dict[EmbeddingLevel, str] = {
    EmbeddingLevel.CHUNK: KIND_CHUNK,
    EmbeddingLevel.ENTITY: KIND_ENTITY,
    EmbeddingLevel.COMMUNITY: KIND_COMMUNITY,
}

_TENANT_RE = re.compile(r"[a-z0-9][a-z0-9_-]{1,62}")
_CONTAINER_RE = re.compile(r"[a-z0-9]+(?:-[a-z0-9]+)*")
_METADATA_KEY_RE = re.compile(r"[a-z_][a-z0-9_]*")


def validate_tenant(hospital_tenant_id: str) -> str:
    """Accept only well-formed tenant IDs. This is also what stops path traversal in the local store."""
    if not isinstance(hospital_tenant_id, str) or not _TENANT_RE.fullmatch(hospital_tenant_id):
        raise ValueError("hospital_tenant_id must match ^[a-z0-9][a-z0-9_-]{1,62}$")
    if hospital_tenant_id == SYSTEM_TENANT:
        raise ValueError(f"{SYSTEM_TENANT!r} is reserved for the ingest manifests")
    return hospital_tenant_id


def validate_container(container: str) -> str:
    """Azure container naming rules, applied to every backend."""
    ok = isinstance(container, str) and 3 <= len(container) <= 63 and _CONTAINER_RE.fullmatch(container)
    if not ok:
        raise ValueError("container must be 3-63 characters of a-z, 0-9 and single hyphens between them")
    return container


def validate_blob_name(name: str) -> str:
    """Relative, slash-separated names only: no ``..``, no leading ``/``, no empty or ``.`` segments."""
    bad = (
        not isinstance(name, str)
        or not name
        or len(name) > 1024
        or name.startswith("/")
        or ".." in name
        or "\\" in name
        or any(ord(ch) < 32 for ch in name)
        or any(segment in ("", ".") for segment in name.split("/"))
    )
    if bad:
        raise ValueError("blob name must be a relative path without '..', '\\', empty or '.' segments")
    return name


def validate_metadata(metadata: Mapping[str, str] | None) -> dict[str, str]:
    """Blob metadata travels as HTTP headers: lowercase identifier keys, printable ASCII values."""
    clean: dict[str, str] = {}
    for key, value in (metadata or {}).items():
        if not isinstance(key, str) or not _METADATA_KEY_RE.fullmatch(key):
            raise ValueError("metadata keys must be lowercase identifiers ([a-z_][a-z0-9_]*)")
        ok = isinstance(value, str) and value.isascii() and value.isprintable() and value == value.strip()
        if not ok:
            raise ValueError(f"metadata value for {key!r} must be printable ASCII without outer spaces")
        clean[key] = value
    return clean


def dominant_version(versions: Iterable[str]) -> str | None:
    """The version that stamps the most records; ties go to the one that sorts last."""
    counts = Counter(versions)
    if not counts:
        return None
    return max(counts.items(), key=lambda item: (item[1], item[0]))[0]


def validate_graph_version(graph_version: str) -> str:
    if not isinstance(graph_version, str) or not graph_version:
        raise ValueError("graph_version must be a non-empty string")
    return graph_version


def check_records(hospital_tenant_id: str, ids: Sequence[str], records: Sequence[Any]) -> None:
    """Every record must belong to the tenant it is written under, and IDs must be unique in the batch."""
    for record in records:
        if getattr(record, "hospital_tenant_id", hospital_tenant_id) != hospital_tenant_id:
            raise ValueError("a record's hospital_tenant_id differs from the tenant it is written under")
    if any(not isinstance(record_id, str) or not record_id for record_id in ids):
        raise ValueError("record IDs must be non-empty strings")
    if len(set(ids)) != len(ids):
        raise ValueError("duplicate record IDs in one upsert")


def vector_matrix(
    vectors: Sequence[Vector], expected_rows: int, dim: int | None = None
) -> npt.NDArray[np.float64]:
    """Validate vectors that are parallel to ``expected_rows`` records: one finite row each, one width."""
    if len(vectors) != expected_rows:
        raise ValueError(f"{expected_rows} records but {len(vectors)} vectors: they must be parallel")
    if expected_rows == 0:
        return np.zeros((0, dim or 0), dtype=np.float64)
    try:
        matrix = np.asarray(vectors, dtype=np.float64)
    except (TypeError, ValueError) as exc:
        raise ValueError("vectors must be sequences of numbers of one length") from exc
    if matrix.ndim != 2 or matrix.shape[1] == 0:
        raise ValueError("vectors must be non-empty sequences of numbers of one length")
    if dim is not None and matrix.shape[1] != dim:
        raise ValueError(f"vectors have {matrix.shape[1]} dimensions, expected {dim}")
    if not np.isfinite(matrix).all():
        raise ValueError("vectors must not contain NaN or infinity")
    return matrix


def query_vector(vector: Vector, dim: int | None = None) -> npt.NDArray[np.float64]:
    row: npt.NDArray[np.float64] = vector_matrix([vector], 1, dim)[0]
    return row


def adjacency_lists(edges: Sequence[Edge]) -> dict[str, list[Edge]]:
    """Entity ID -> the edges whose head or tail it is, ordered by edge ID. A self-loop is listed once."""
    lists: dict[str, list[Edge]] = {}
    for edge in sorted(edges, key=lambda e: e.edge_id):
        for entity_id in dict.fromkeys((edge.head_id, edge.tail_id)):
            lists.setdefault(entity_id, []).append(edge)
    return lists


def started_at_key(started_at: datetime) -> str:
    """Fixed-width UTC timestamp, so that string order is time order. Naive values are taken as UTC."""
    if started_at.tzinfo is None:
        started_at = started_at.replace(tzinfo=UTC)
    return started_at.astimezone(UTC).strftime("%Y-%m-%dT%H:%M:%S.%fZ")


# ----------------------------------------------------------------------------
# File helpers
# ----------------------------------------------------------------------------


def _atomic_write(path: Path, data: bytes, tmp_dir: Path | None = None) -> None:
    """Write ``data`` next to ``path`` (or in ``tmp_dir`` on the same file system) and move it into place."""
    path.parent.mkdir(parents=True, exist_ok=True)
    scratch = tmp_dir or path.parent
    scratch.mkdir(parents=True, exist_ok=True)
    fd, tmp_name = tempfile.mkstemp(dir=scratch, prefix=".tmp-", suffix=".part")
    try:
        with os.fdopen(fd, "wb") as handle:
            handle.write(data)
            handle.flush()
            os.fsync(handle.fileno())
        os.replace(tmp_name, path)
    except BaseException:
        with contextlib.suppress(FileNotFoundError):
            os.unlink(tmp_name)
        raise


def _dump_json(value: Any) -> bytes:
    return json.dumps(value, ensure_ascii=False, sort_keys=True, separators=(",", ":")).encode("utf-8")


# ----------------------------------------------------------------------------
# Blob store
# ----------------------------------------------------------------------------


class LocalBlobStore:
    """``BlobStore`` on a directory.

    One limit that Azure does not have: a blob named ``a`` and another named
    ``a/b`` cannot both exist, because ``a`` cannot be a file and a directory.
    """

    def __init__(self, root: Path) -> None:
        self._root = Path(root)
        self._meta_root = self._root / ".meta"
        self._tmp_dir = self._root / ".tmp"

    def _paths(self, container: str, name: str) -> tuple[Path, Path]:
        validate_container(container)
        validate_blob_name(name)
        return self._root / container / name, self._meta_root / container / f"{name}.json"

    def _put(self, container: str, name: str, data: bytes, metadata: dict[str, str]) -> None:
        data_path, meta_path = self._paths(container, name)
        _atomic_write(data_path, bytes(data), self._tmp_dir)
        if metadata:
            _atomic_write(meta_path, _dump_json(metadata), self._tmp_dir)
        else:
            meta_path.unlink(missing_ok=True)

    def _get(self, container: str, name: str) -> bytes:
        data_path, _ = self._paths(container, name)
        try:
            return data_path.read_bytes()
        except (FileNotFoundError, IsADirectoryError, NotADirectoryError):
            raise NotFoundError(f"{container}/{name}") from None

    def _exists(self, container: str, name: str) -> bool:
        data_path, _ = self._paths(container, name)
        return data_path.is_file()

    def _list(self, container: str, prefix: str) -> list[str]:
        base = self._root / validate_container(container)
        if not base.is_dir():
            return []
        names = (path.relative_to(base).as_posix() for path in base.rglob("*") if path.is_file())
        return sorted(name for name in names if name.startswith(prefix))

    def _metadata(self, container: str, name: str) -> dict[str, str]:
        data_path, meta_path = self._paths(container, name)
        if not data_path.is_file():
            raise NotFoundError(f"{container}/{name}")
        try:
            loaded = json.loads(meta_path.read_text(encoding="utf-8"))
        except FileNotFoundError:
            return {}
        return {str(key): str(value) for key, value in loaded.items()}

    def _delete(self, container: str, name: str) -> None:
        data_path, meta_path = self._paths(container, name)
        for path, stop in ((data_path, self._root / container), (meta_path, self._meta_root / container)):
            with contextlib.suppress(FileNotFoundError, IsADirectoryError, NotADirectoryError):
                path.unlink()
            # Drop directories the blob leaves empty, so that "a/b" does not block a later "a".
            parent = path.parent
            while parent != stop and stop in parent.parents:
                try:
                    parent.rmdir()
                except OSError:
                    break
                parent = parent.parent

    async def put(
        self, container: str, name: str, data: bytes, metadata: Mapping[str, str] | None = None
    ) -> None:
        self._put(container, name, data, validate_metadata(metadata))

    async def get(self, container: str, name: str) -> bytes:
        return self._get(container, name)

    async def exists(self, container: str, name: str) -> bool:
        return self._exists(container, name)

    async def list(self, container: str, prefix: str = "") -> list[str]:
        return self._list(container, prefix)

    async def metadata(self, container: str, name: str) -> dict[str, str]:
        return self._metadata(container, name)

    async def delete(self, container: str, name: str) -> None:
        self._delete(container, name)

    async def close(self) -> None:
        """Nothing to release; present so both blob backends can be closed the same way."""


# ----------------------------------------------------------------------------
# Graph store
# ----------------------------------------------------------------------------

_Table = dict[str, dict[str, Any]]
_Matrix = npt.NDArray[np.float32]


class LocalGraphStore:
    """``GraphStore`` on a directory: one sub-directory per tenant, exact cosine search with numpy."""

    def __init__(self, root: Path) -> None:
        self._root = Path(root)
        #: path -> ((mtime_ns, size), parsed content). Entries are replaced, never mutated.
        self._cache: dict[Path, tuple[tuple[int, int], Any]] = {}

    # --- files ---------------------------------------------------------------

    def _dir(self, tenant: str) -> Path:
        return self._root / tenant

    def _load(self, path: Path, parse: Callable[[bytes], Any]) -> Any | None:
        """Parsed content of ``path``, or ``None`` when it does not exist. Cached until the file changes."""
        try:
            stat = path.stat()
        except FileNotFoundError:
            self._cache.pop(path, None)
            return None
        stamp = (stat.st_mtime_ns, stat.st_size)
        cached = self._cache.get(path)
        if cached is not None and cached[0] == stamp:
            return cached[1]
        value = parse(path.read_bytes())
        self._cache[path] = (stamp, value)
        return value

    def _store(self, path: Path, data: bytes, value: Any) -> None:
        _atomic_write(path, data)
        stat = path.stat()
        self._cache[path] = ((stat.st_mtime_ns, stat.st_size), value)

    def _table(self, tenant: str, kind: str) -> _Table:
        """Read-only view of one kind's records. Copy before changing it."""
        loaded = self._load(self._dir(tenant) / f"{kind}.json", json.loads)
        return loaded if isinstance(loaded, dict) else {}

    def _write_table(self, tenant: str, kind: str, table: _Table) -> None:
        self._store(self._dir(tenant) / f"{kind}.json", _dump_json(table), table)

    def _vectors(self, tenant: str, level: EmbeddingLevel) -> tuple[list[str], _Matrix]:
        directory = self._dir(tenant)
        # Two attempts: another process may switch to a new matrix file between our two reads.
        for _attempt in range(2):
            pointer = self._load(directory / f"vectors.{level.value}.json", json.loads)
            if not isinstance(pointer, dict) or not pointer.get("ids"):
                return [], np.zeros((0, 0), dtype=np.float32)
            ids = [str(record_id) for record_id in pointer["ids"]]
            file_name = Path(str(pointer["file"])).name
            matrix = self._load(directory / file_name, lambda raw: np.load(io.BytesIO(raw)))
            if matrix is not None and matrix.ndim == 2 and matrix.shape[0] == len(ids):
                return ids, matrix
        raise RuntimeError(f"vector files for level {level.value!r} are damaged; re-run the ingest")

    def _write_vectors(self, tenant: str, level: EmbeddingLevel, ids: list[str], matrix: _Matrix) -> None:
        directory = self._dir(tenant)
        pointer_path = directory / f"vectors.{level.value}.json"
        previous = self._load(pointer_path, json.loads)
        generation = int(previous.get("generation", 0)) + 1 if isinstance(previous, dict) else 1
        file_name = f"vectors.{level.value}.{generation}.npy"
        rows = np.ascontiguousarray(matrix, dtype=np.float32)
        buffer = io.BytesIO()
        np.save(buffer, rows)
        self._store(directory / file_name, buffer.getvalue(), rows)
        pointer = {"file": file_name, "generation": generation, "ids": ids}
        self._store(pointer_path, _dump_json(pointer), pointer)
        for stale in directory.glob(f"vectors.{level.value}.*.npy"):
            if stale.name != file_name:
                stale.unlink(missing_ok=True)
                self._cache.pop(stale, None)

    # --- writes --------------------------------------------------------------

    def _put_records(
        self, tenant: str, kind: str, ids: Sequence[str], records: Sequence[BaseModel], graph_version: str
    ) -> None:
        if not records:
            return
        table = dict(self._table(tenant, kind))
        for record_id, record in zip(ids, records, strict=True):
            table[record_id] = {"graph_version": graph_version, "body": record.model_dump(mode="json")}
        self._write_table(tenant, kind, table)

    def _merge_vectors(
        self, tenant: str, level: EmbeddingLevel, ids: Sequence[str], rows: npt.NDArray[np.float64]
    ) -> tuple[list[str], _Matrix]:
        """The level's stored vectors with ``rows`` laid over them. Writes nothing."""
        known_ids, known = self._vectors(tenant, level)
        if known_ids and known.shape[1] != rows.shape[1]:
            raise ValueError(
                f"vectors have {rows.shape[1]} dimensions, the stored ones have {known.shape[1]}"
            )
        position = {record_id: row for row, record_id in enumerate(known_ids)}
        merged_ids = list(known_ids)
        merged = [known[row] for row in range(len(known_ids))]
        for record_id, vector in zip(ids, rows.astype(np.float32), strict=True):
            if record_id in position:
                merged[position[record_id]] = vector
            else:
                position[record_id] = len(merged_ids)
                merged_ids.append(record_id)
                merged.append(vector)
        return merged_ids, np.vstack(merged)

    def _upsert_embedded(
        self,
        hospital_tenant_id: str,
        level: EmbeddingLevel,
        ids: Sequence[str],
        records: Sequence[BaseModel],
        vectors: Sequence[Vector],
        graph_version: str,
    ) -> None:
        tenant = validate_tenant(hospital_tenant_id)
        validate_graph_version(graph_version)
        rows = vector_matrix(vectors, len(records))
        check_records(tenant, ids, records)
        if not records:
            return
        # Everything that can be rejected is checked before the first file is written.
        merged_ids, merged = self._merge_vectors(tenant, level, ids, rows)
        self._put_records(tenant, LEVEL_KIND[level], ids, records, graph_version)
        self._write_vectors(tenant, level, merged_ids, merged)

    async def upsert_documents(
        self, hospital_tenant_id: str, documents: Sequence[DocumentRecord], *, graph_version: str
    ) -> None:
        tenant = validate_tenant(hospital_tenant_id)
        validate_graph_version(graph_version)
        ids = [document.doc_id for document in documents]
        check_records(tenant, ids, documents)
        self._put_records(tenant, KIND_DOCUMENT, ids, documents, graph_version)

    async def upsert_chunks(
        self,
        hospital_tenant_id: str,
        chunks: Sequence[Chunk],
        vectors: Sequence[Vector],
        *,
        graph_version: str,
    ) -> None:
        ids = [chunk.chunk_id for chunk in chunks]
        self._upsert_embedded(hospital_tenant_id, EmbeddingLevel.CHUNK, ids, chunks, vectors, graph_version)

    async def upsert_entities(
        self,
        hospital_tenant_id: str,
        entities: Sequence[Entity],
        vectors: Sequence[Vector],
        *,
        graph_version: str,
    ) -> None:
        ids = [entity.entity_id for entity in entities]
        self._upsert_embedded(
            hospital_tenant_id, EmbeddingLevel.ENTITY, ids, entities, vectors, graph_version
        )

    async def upsert_edges(
        self, hospital_tenant_id: str, edges: Sequence[Edge], *, graph_version: str
    ) -> None:
        tenant = validate_tenant(hospital_tenant_id)
        validate_graph_version(graph_version)
        ids = [edge.edge_id for edge in edges]
        check_records(tenant, ids, edges)
        if not edges:
            return
        self._put_records(tenant, KIND_EDGE, ids, edges, graph_version)
        table = dict(self._table(tenant, KIND_ADJACENCY))
        for entity_id, touching in adjacency_lists(edges).items():
            table[entity_id] = {
                "graph_version": graph_version,
                "edges": [edge.model_dump(mode="json") for edge in touching],
            }
        self._write_table(tenant, KIND_ADJACENCY, table)

    async def upsert_communities(
        self,
        hospital_tenant_id: str,
        communities: Sequence[Community],
        vectors: Sequence[Vector],
        *,
        graph_version: str,
    ) -> None:
        ids = [community.community_id for community in communities]
        self._upsert_embedded(
            hospital_tenant_id, EmbeddingLevel.COMMUNITY, ids, communities, vectors, graph_version
        )

    def _sweep(self, tenant: str, keep_graph_version: str) -> int:
        removed = 0
        for kind in (*RECORD_KINDS, KIND_ADJACENCY):
            table = self._table(tenant, kind)
            kept = {
                key: entry for key, entry in table.items() if entry["graph_version"] == keep_graph_version
            }
            if len(kept) != len(table):
                removed += len(table) - len(kept)
                self._write_table(tenant, kind, kept)
        for level, kind in LEVEL_KIND.items():
            ids, matrix = self._vectors(tenant, level)
            alive = self._table(tenant, kind)
            keep_rows = [row for row, record_id in enumerate(ids) if record_id in alive]
            if len(keep_rows) != len(ids):
                self._write_vectors(tenant, level, [ids[row] for row in keep_rows], matrix[keep_rows])
        return removed

    async def sweep(self, hospital_tenant_id: str, keep_graph_version: str) -> int:
        tenant = validate_tenant(hospital_tenant_id)
        return self._sweep(tenant, validate_graph_version(keep_graph_version))

    def _manifests(self) -> _Table:
        loaded = self._load(self._dir(SYSTEM_TENANT) / f"{KIND_MANIFEST}.json", json.loads)
        return loaded if isinstance(loaded, dict) else {}

    async def write_manifest(self, manifest: IngestManifest) -> None:
        table = dict(self._manifests())
        table[manifest.run_id] = {
            "graph_version": manifest.graph_version,
            "body": manifest.model_dump(mode="json"),
        }
        self._store(self._dir(SYSTEM_TENANT) / f"{KIND_MANIFEST}.json", _dump_json(table), table)

    # --- point reads ---------------------------------------------------------

    def _body(self, hospital_tenant_id: str, kind: str, record_id: str) -> Any | None:
        entry = self._table(validate_tenant(hospital_tenant_id), kind).get(record_id)
        return None if entry is None else entry["body"]

    async def get_entity(self, hospital_tenant_id: str, entity_id: str) -> Entity | None:
        body = self._body(hospital_tenant_id, KIND_ENTITY, entity_id)
        return None if body is None else Entity.model_validate(body)

    async def get_chunks(self, hospital_tenant_id: str, chunk_ids: Sequence[str]) -> list[Chunk]:
        table = self._table(validate_tenant(hospital_tenant_id), KIND_CHUNK)
        return [Chunk.model_validate(table[chunk_id]["body"]) for chunk_id in chunk_ids if chunk_id in table]

    async def get_document(self, hospital_tenant_id: str, doc_id: str) -> DocumentRecord | None:
        body = self._body(hospital_tenant_id, KIND_DOCUMENT, doc_id)
        return None if body is None else DocumentRecord.model_validate(body)

    async def adjacency(self, hospital_tenant_id: str, entity_id: str) -> list[Edge]:
        """All edges whose head or tail is ``entity_id``."""
        entry = self._table(validate_tenant(hospital_tenant_id), KIND_ADJACENCY).get(entity_id)
        return [] if entry is None else [Edge.model_validate(edge) for edge in entry["edges"]]

    # --- search --------------------------------------------------------------

    async def vector_search(
        self, hospital_tenant_id: str, level: EmbeddingLevel, vector: Vector, k: int
    ) -> list[tuple[str, float]]:
        """``(record id, cosine similarity)`` for the ``k`` nearest records at ``level``, best first."""
        tenant = validate_tenant(hospital_tenant_id)
        ids, matrix = self._vectors(tenant, EmbeddingLevel(level))
        if k <= 0 or not ids:
            return []
        query = query_vector(vector, int(matrix.shape[1]))
        rows = matrix.astype(np.float64)
        scale = np.linalg.norm(rows, axis=1) * float(np.linalg.norm(query))
        scores = np.divide(rows @ query, scale, out=np.zeros(len(ids), dtype=np.float64), where=scale > 0)
        best = np.argsort(-scores, kind="stable")[:k]
        return [(ids[row], max(-1.0, min(1.0, float(scores[row])))) for row in best]

    # --- bulk reads ----------------------------------------------------------

    def _bodies(self, hospital_tenant_id: str, kind: str) -> list[Any]:
        table = self._table(validate_tenant(hospital_tenant_id), kind)
        return [table[record_id]["body"] for record_id in sorted(table)]

    async def all_entities(self, hospital_tenant_id: str) -> list[Entity]:
        return [Entity.model_validate(body) for body in self._bodies(hospital_tenant_id, KIND_ENTITY)]

    async def all_edges(self, hospital_tenant_id: str) -> list[Edge]:
        return [Edge.model_validate(body) for body in self._bodies(hospital_tenant_id, KIND_EDGE)]

    async def all_chunks(self, hospital_tenant_id: str) -> list[Chunk]:
        return [Chunk.model_validate(body) for body in self._bodies(hospital_tenant_id, KIND_CHUNK)]

    async def all_communities(self, hospital_tenant_id: str) -> list[Community]:
        return [Community.model_validate(body) for body in self._bodies(hospital_tenant_id, KIND_COMMUNITY)]

    async def all_documents(self, hospital_tenant_id: str) -> list[DocumentRecord]:
        return [
            DocumentRecord.model_validate(body) for body in self._bodies(hospital_tenant_id, KIND_DOCUMENT)
        ]

    async def partition_version(self, hospital_tenant_id: str) -> str | None:
        table = self._table(validate_tenant(hospital_tenant_id), KIND_DOCUMENT)
        return dominant_version(entry["graph_version"] for entry in table.values())

    async def all_vectors(self, hospital_tenant_id: str, level: EmbeddingLevel) -> dict[str, list[float]]:
        ids, matrix = self._vectors(validate_tenant(hospital_tenant_id), EmbeddingLevel(level))
        return {record_id: [float(x) for x in matrix[row]] for row, record_id in enumerate(ids)}

    async def latest_manifest(self) -> IngestManifest | None:
        manifests = [IngestManifest.model_validate(entry["body"]) for entry in self._manifests().values()]
        if not manifests:
            return None
        return max(manifests, key=lambda manifest: started_at_key(manifest.started_at))

    # --- lifecycle -----------------------------------------------------------

    def _purge(self, tenant: str) -> int:
        removed = sum(len(self._table(tenant, kind)) for kind in (*RECORD_KINDS, KIND_ADJACENCY))
        directory = self._dir(tenant)
        shutil.rmtree(directory, ignore_errors=True)
        for path in [path for path in self._cache if directory in path.parents]:
            del self._cache[path]
        return removed

    async def purge_tenant(self, hospital_tenant_id: str) -> int:
        """Delete everything in the tenant's directory. Returns the number of records removed."""
        return self._purge(validate_tenant(hospital_tenant_id))

    async def last_request_charge(self) -> float:
        """Files cost no request units."""
        return 0.0

    async def close(self) -> None:
        """Drop the read cache. The store stays usable."""
        self._cache.clear()


__all__ = [
    "KIND_ADJACENCY",
    "KIND_CHUNK",
    "KIND_COMMUNITY",
    "KIND_DOCUMENT",
    "KIND_EDGE",
    "KIND_ENTITY",
    "KIND_MANIFEST",
    "LEVEL_KIND",
    "RECORD_KINDS",
    "SYSTEM_TENANT",
    "LocalBlobStore",
    "LocalGraphStore",
    "adjacency_lists",
    "check_records",
    "query_vector",
    "started_at_key",
    "validate_blob_name",
    "validate_container",
    "validate_graph_version",
    "validate_metadata",
    "validate_tenant",
    "vector_matrix",
]
