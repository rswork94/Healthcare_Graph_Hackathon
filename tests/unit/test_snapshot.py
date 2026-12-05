"""Step 5: HNSW search, the partition bundle, where a partition is loaded from, and the serving snapshot."""

from __future__ import annotations

import gzip
import json
import math
import time
from datetime import date, timedelta
from pathlib import Path
from typing import Any

import numpy as np
import pytest

from hcgraph.pipelines.normalization import edge_id
from hcgraph.schemas import (
    Chunk,
    Community,
    DocumentFormat,
    DocumentRecord,
    DocumentStatus,
    Edge,
    EmbeddingLevel,
    Entity,
    NodeType,
    RelationType,
)
from hcgraph.schemas.common import SHARED_TENANT
from hcgraph.schemas.ontology import edge_weight
from hcgraph.storage.local import LocalBlobStore, LocalGraphStore
from hcgraph.storage.snapshot import (
    LATEST_NAME,
    RECORDS_NAME,
    VECTORS_NAME,
    GraphSnapshot,
    HnswIndex,
    PartitionRecords,
    effective_documents,
    effective_edges,
    load_partition,
    load_snapshot,
    merge_edges,
    merge_entities,
    read_partition_from_blob,
    read_partition_from_store,
    write_partition_to_blob,
)

N = NodeType
R = RelationType
ALPHA = "hosp_alpha"
BETA = "hosp_beta"
DIM = 16
AS_OF = date(2026, 12, 5)
CONTAINER = "graph-snapshots"

WARFARIN = "drug:rxnorm:11289"
AMIODARONE = "drug:rxnorm:703"
APIXABAN = "drug:rxnorm:1364430"
RIVAROXABAN = "drug:rxnorm:1114195"
CYP2C9 = "enzyme:cyp2c9"
AF = "cond:icd10:I48.91"
BLEEDING = "ae:bleeding"
TIER_3 = "tier:3"
TIER_1 = "tier:1"

INTERACTS = edge_id(WARFARIN, R.INTERACTS_WITH, AMIODARONE)
METABOLIZED = edge_id(WARFARIN, R.METABOLIZED_BY, CYP2C9)
TREATS = edge_id(WARFARIN, R.TREATS, AF)
AMIODARONE_BLEEDS = edge_id(AMIODARONE, R.CAUSES, BLEEDING)
INHIBITS = edge_id(AMIODARONE, R.INHIBITS, CYP2C9)
WARFARIN_BLEEDS = edge_id(WARFARIN, R.CAUSES, BLEEDING)
COVERED = edge_id(APIXABAN, R.COVERED_UNDER, TIER_3)
STEP = edge_id(APIXABAN, R.STEP_THERAPY_AFTER, WARFARIN)
BETA_COVERED = edge_id(RIVAROXABAN, R.COVERED_UNDER, TIER_1)


# ----------------------------------------------------------------------------
# Record builders (synthetic)
# ----------------------------------------------------------------------------


def unit_rows(count: int, seed: int, dim: int = DIM) -> np.ndarray:
    rows = np.random.default_rng(seed).standard_normal((count, dim))
    return (rows / np.linalg.norm(rows, axis=1, keepdims=True)).astype(np.float32)


def make_document(
    tenant: str,
    doc_id: str,
    *,
    status: DocumentStatus = DocumentStatus.EFFECTIVE,
    effective_from: date | None = None,
    effective_to: date | None = None,
) -> DocumentRecord:
    return DocumentRecord(
        doc_id=doc_id,
        hospital_tenant_id=tenant,
        title=f"{doc_id} ({tenant})",
        doc_type="guideline",
        format=DocumentFormat.PDF,
        source_uri=f"blob://raw-docs/{tenant}/{doc_id}.pdf",
        content_hash=f"sha256:{doc_id}",
        status=status,
        effective_from=effective_from,
        effective_to=effective_to,
    )


def make_chunk(tenant: str, doc_id: str, text: str = "synthetic passage") -> Chunk:
    return Chunk(
        chunk_id=f"{doc_id}#c0",
        doc_id=doc_id,
        hospital_tenant_id=tenant,
        order=0,
        header_path=[doc_id, "1. Scope"],
        text=text,
        token_count=6,
        wordpiece_count=8,
        content_hash=f"sha256:{doc_id}#c0",
    )


def make_entity(
    tenant: str, entity_id: str, name: str, node_type: NodeType = N.DRUG, **fields: Any
) -> Entity:
    return Entity(entity_id=entity_id, hospital_tenant_id=tenant, type=node_type, name=name, **fields)


def make_edge(
    tenant: str,
    head_id: str,
    relation: RelationType,
    tail_id: str,
    doc_ids: list[str],
    *,
    confidence: float = 0.8,
    **attributes: str,
) -> Edge:
    chunk_ids = [f"{doc_id}#c0" for doc_id in doc_ids]
    return Edge(
        edge_id=edge_id(head_id, relation, tail_id),
        hospital_tenant_id=tenant,
        head_id=head_id,
        relation=relation,
        tail_id=tail_id,
        weight=edge_weight(confidence, len(chunk_ids), relation),
        confidence=confidence,
        supporting_chunk_ids=chunk_ids,
        doc_ids=doc_ids,
        attributes=attributes,
    )


def with_vectors(partition: PartitionRecords, seed: int) -> PartitionRecords:
    """Vectors for every record, keyed in the order the ingest and the store reader use."""
    ids_by_level = {
        EmbeddingLevel.CHUNK: [c.chunk_id for c in partition.chunks],
        EmbeddingLevel.ENTITY: [e.entity_id for e in partition.entities],
        EmbeddingLevel.COMMUNITY: [c.community_id for c in partition.communities],
    }
    for offset, (level, ids) in enumerate(ids_by_level.items()):
        matrix = unit_rows(len(ids), seed + offset) if ids else np.zeros((0, 0), dtype=np.float32)
        partition.vectors[level] = (ids, matrix)
    return partition


def shared_partition() -> PartitionRecords:
    documents = [
        make_document(SHARED_TENANT, "GL-1", effective_from=date(2026, 1, 1)),
        make_document(
            SHARED_TENANT, "GL-OLD", status=DocumentStatus.SUPERSEDED, effective_to=date(2026, 6, 30)
        ),
        make_document(SHARED_TENANT, "GL-DRAFT", status=DocumentStatus.DRAFT),
        make_document(SHARED_TENANT, "GL-FUTURE", effective_from=date(2027, 1, 1)),
    ]
    return with_vectors(
        PartitionRecords(
            hospital_tenant_id=SHARED_TENANT,
            graph_version="gv-0007",
            documents=documents,
            chunks=[make_chunk(SHARED_TENANT, d.doc_id) for d in documents],
            entities=[
                make_entity(
                    SHARED_TENANT,
                    WARFARIN,
                    "warfarin",
                    aliases=["Coumadin"],
                    codes={"rxnorm": "11289"},
                    chunk_ids=["GL-1#c0"],
                ),
                make_entity(SHARED_TENANT, AMIODARONE, "amiodarone"),
                make_entity(SHARED_TENANT, CYP2C9, "CYP2C9", N.ENZYME),
                make_entity(SHARED_TENANT, AF, "atrial fibrillation", N.CONDITION),
                make_entity(SHARED_TENANT, BLEEDING, "major bleeding", N.ADVERSE_EVENT),
            ],
            edges=[
                make_edge(
                    SHARED_TENANT,
                    WARFARIN,
                    R.INTERACTS_WITH,
                    AMIODARONE,
                    ["GL-1"],
                    severity="major",
                    mechanism="CYP2C9 inhibition",
                ),
                make_edge(SHARED_TENANT, WARFARIN, R.METABOLIZED_BY, CYP2C9, ["GL-OLD"]),
                make_edge(SHARED_TENANT, WARFARIN, R.TREATS, AF, ["GL-DRAFT"]),
                make_edge(SHARED_TENANT, AMIODARONE, R.CAUSES, BLEEDING, ["GL-FUTURE"]),
                make_edge(SHARED_TENANT, AMIODARONE, R.INHIBITS, CYP2C9, ["GL-OLD", "GL-1"]),
                # A curated edge that no document supports.
                make_edge(SHARED_TENANT, WARFARIN, R.CAUSES, BLEEDING, []),
            ],
            communities=[
                Community(
                    community_id="comm:L0:shared",
                    hospital_tenant_id=SHARED_TENANT,
                    level=0,
                    entity_ids=[WARFARIN, AMIODARONE, CYP2C9],
                    summary="Shared anticoagulation group",
                )
            ],
        ),
        seed=100,
    )


def alpha_partition(graph_version: str = "gv-0008") -> PartitionRecords:
    return with_vectors(
        PartitionRecords(
            hospital_tenant_id=ALPHA,
            graph_version=graph_version,
            documents=[make_document(ALPHA, "FORM-A")],
            chunks=[make_chunk(ALPHA, "FORM-A", "CrCl ≥ 30 mL/min: apixaban, Tier 3, naïve patients")],
            entities=[
                make_entity(ALPHA, APIXABAN, "apixaban", aliases=["Eliquis"]),
                make_entity(ALPHA, TIER_3, "Tier 3", N.FORMULARY_TIER),
                make_entity(
                    ALPHA,
                    WARFARIN,
                    "warfarin",
                    aliases=["Jantoven", "Coumadin"],
                    codes={"formulary": "A-17"},
                    chunk_ids=["FORM-A#c0", "GL-1#c0"],
                    description="warfarin as listed in the Alpha formulary",
                ),
            ],
            edges=[
                make_edge(
                    ALPHA,
                    WARFARIN,
                    R.INTERACTS_WITH,
                    AMIODARONE,
                    ["FORM-A"],
                    confidence=0.9,
                    severity="contraindicated",
                    local_policy="P-17",
                ),
                make_edge(ALPHA, APIXABAN, R.COVERED_UNDER, TIER_3, ["FORM-A"]),
                make_edge(ALPHA, APIXABAN, R.STEP_THERAPY_AFTER, WARFARIN, ["FORM-A"]),
            ],
            communities=[
                Community(
                    community_id="comm:L0:alpha",
                    hospital_tenant_id=ALPHA,
                    level=0,
                    entity_ids=[WARFARIN, AMIODARONE, APIXABAN],
                    summary="Alpha anticoagulation group",
                )
            ],
        ),
        seed=200,
    )


def beta_partition() -> PartitionRecords:
    return with_vectors(
        PartitionRecords(
            hospital_tenant_id=BETA,
            graph_version="gv-0009",
            documents=[make_document(BETA, "FORM-B")],
            chunks=[make_chunk(BETA, "FORM-B")],
            entities=[
                make_entity(BETA, RIVAROXABAN, "rivaroxaban"),
                make_entity(BETA, TIER_1, "Tier 1", N.FORMULARY_TIER),
            ],
            edges=[make_edge(BETA, RIVAROXABAN, R.COVERED_UNDER, TIER_1, ["FORM-B"])],
        ),
        seed=300,
    )


def assert_same_partition(loaded: PartitionRecords, original: PartitionRecords) -> None:
    """Same records and the same vector for every ID. A bundle lists records and rows in ID order."""
    assert (loaded.hospital_tenant_id, loaded.graph_version) == (
        original.hospital_tenant_id,
        original.graph_version,
    )
    assert loaded.documents == sorted(original.documents, key=lambda r: r.doc_id)
    assert loaded.chunks == sorted(original.chunks, key=lambda r: r.chunk_id)
    assert loaded.entities == sorted(original.entities, key=lambda r: r.entity_id)
    assert loaded.edges == sorted(original.edges, key=lambda r: r.edge_id)
    assert loaded.communities == sorted(original.communities, key=lambda r: r.community_id)
    assert set(loaded.vectors) == set(original.vectors)
    for level, (ids, matrix) in original.vectors.items():
        loaded_ids, loaded_matrix = loaded.vectors[level]
        assert loaded_ids == sorted(ids)
        assert loaded_matrix.dtype == np.float32 and loaded_matrix.shape[0] == len(ids)
        for row, record_id in enumerate(loaded_ids):
            assert np.array_equal(loaded_matrix[row], matrix[ids.index(record_id)])


def vector_of(partition: PartitionRecords, level: EmbeddingLevel, record_id: str) -> np.ndarray:
    ids, matrix = partition.vectors[level]
    row: np.ndarray = matrix[ids.index(record_id)]
    return row


# ----------------------------------------------------------------------------
# HnswIndex
# ----------------------------------------------------------------------------


def test_hnsw_top_10_agrees_with_exact_cosine_search() -> None:
    rows = unit_rows(300, seed=7, dim=48)
    ids = [f"chunk-{i:03d}" for i in range(300)]
    index = HnswIndex(48)
    index.add(ids[:180], rows[:180])
    index.add(ids[180:], rows[180:])  # a second batch continues the same ID list
    assert len(index) == 300 and index.ids == ids

    overlaps: list[float] = []
    for probe in np.random.default_rng(8).standard_normal((20, 48)):
        cosine = rows @ (probe / np.linalg.norm(probe))
        exact = [ids[i] for i in np.argsort(-cosine, kind="stable")[:10]]
        found = index.search(probe, 10)

        assert len(found) == 10
        assert found[0][0] == exact[0]
        assert found[0][1] == pytest.approx(float(cosine.max()), abs=1e-5)
        scores = [score for _, score in found]
        assert scores == sorted(scores, reverse=True)
        overlaps.append(len(set(exact) & {record_id for record_id, _ in found}) / 10)
    assert sum(overlaps) / len(overlaps) >= 0.95

    # Search is by angle: a stored vector finds itself with score 1 whatever its length.
    assert index.search(rows[17] * 40.0, 1) == [("chunk-017", pytest.approx(1.0, abs=1e-5))]


def test_hnsw_empty_index_small_index_and_wrong_shapes() -> None:
    empty = HnswIndex(4)
    empty.add([], np.zeros((0, 4)))
    assert len(empty) == 0
    assert empty.search([1.0, 0.0, 0.0, 0.0], 5) == []

    index = HnswIndex(4)
    index.add(["x", "y", "z"], np.eye(3, 4))
    probe = [1.0, 0.2, 0.0, 0.0]
    found = index.search(probe, 50)  # k larger than the index: everything, best first
    assert [record_id for record_id, _ in found] == ["x", "y", "z"]
    assert [score for _, score in found] == pytest.approx([1 / math.sqrt(1.04), 0.2 / math.sqrt(1.04), 0.0])
    assert index.search(probe, 2) == found[:2]
    assert index.search(probe, 0) == [] and index.search(probe, -3) == []

    with pytest.raises(ValueError, match=r"expected 1 vectors of dimension 4, got \(1, 3\)"):
        index.add(["w"], np.ones((1, 3)))
    with pytest.raises(ValueError, match=r"expected 2 vectors of dimension 4, got \(1, 4\)"):
        index.add(["v", "w"], np.ones((1, 4)))
    assert len(index) == 3 and index.ids == ["x", "y", "z"]  # a refused batch leaves the index as it was


# ----------------------------------------------------------------------------
# PartitionRecords: bundle, directory, blob
# ----------------------------------------------------------------------------


def test_bundle_round_trips_records_and_vectors_exactly() -> None:
    original = shared_partition()

    records, vectors = original.to_bundle()
    loaded = PartitionRecords.from_bundle(records, vectors)

    assert_same_partition(loaded, original)
    assert (
        loaded.counts()
        == original.counts()
        == {
            "documents": 4,
            "chunks": 4,
            "entities": 5,
            "edges": 6,
            "communities": 1,
            "vectors_entity": 5,
            "vectors_community": 1,
            "vectors_chunk": 4,
        }
    )
    assert not loaded.empty and PartitionRecords(hospital_tenant_id=ALPHA, graph_version="gv-0001").empty
    # Dates, enums and non-ASCII text survive the JSON form.
    reloaded = PartitionRecords.from_bundle(*alpha_partition().to_bundle())
    assert reloaded.chunks[0].text == "CrCl ≥ 30 mL/min: apixaban, Tier 3, naïve patients"
    old = next(d for d in loaded.documents if d.doc_id == "GL-OLD")
    assert (old.status, old.effective_from, old.effective_to) == (
        DocumentStatus.SUPERSEDED,
        None,
        date(2026, 6, 30),
    )
    assert [d.doc_id for d in loaded.documents] == ["GL-1", "GL-DRAFT", "GL-FUTURE", "GL-OLD"]


def test_bundle_without_vectors_for_a_level_round_trips() -> None:
    original = beta_partition()  # no communities, so an empty community level
    assert original.vectors[EmbeddingLevel.COMMUNITY][0] == []

    loaded = PartitionRecords.from_bundle(*original.to_bundle())

    assert_same_partition(loaded, original)
    assert loaded.counts()["vectors_community"] == 0

    bare = PartitionRecords(hospital_tenant_id=BETA, graph_version="gv-0009", documents=original.documents)
    assert PartitionRecords.from_bundle(*bare.to_bundle()).vectors == {}


def test_bundle_of_another_format_is_refused() -> None:
    _, vectors = beta_partition().to_bundle()
    payload = {"format": 99, "hospital_tenant_id": BETA, "graph_version": "gv-0009"}

    with pytest.raises(ValueError, match="unsupported snapshot format: 99"):
        PartitionRecords.from_bundle(gzip.compress(json.dumps(payload).encode()), vectors)


def test_bundle_bytes_are_identical_for_identical_content(monkeypatch: pytest.MonkeyPatch) -> None:
    partition = alpha_partition()
    first = partition.to_bundle()
    assert partition.to_bundle() == first

    # Built again from scratch, years later by the wall clock: the bundle is committed, so no timestamp
    # may leak into the gzip header or the zip entries.
    with monkeypatch.context() as patch:
        patch.setattr(time, "time", lambda: 2_000_000_000.0)
        later = alpha_partition().to_bundle()

    assert later == first
    assert alpha_partition(graph_version="gv-0010").to_bundle()[0] != first[0]


def test_bundle_bytes_survive_a_load_and_save_round_trip() -> None:
    # The ingest and the store reader key the vectors chunk, entity, community; from_bundle keys them
    # entity, community, chunk. The bytes must not depend on that.
    for partition in (alpha_partition(), shared_partition(), beta_partition()):
        records, vectors = partition.to_bundle()

        again_records, again_vectors = PartitionRecords.from_bundle(records, vectors).to_bundle()

        assert again_records == records
        assert again_vectors == vectors


def test_bundle_bytes_do_not_depend_on_the_order_records_are_held_in() -> None:
    reference = shared_partition().to_bundle()
    scrambled = shared_partition()
    for records in (
        scrambled.documents,
        scrambled.chunks,
        scrambled.entities,
        scrambled.edges,
        scrambled.communities,
    ):
        records.reverse()
    for level in (EmbeddingLevel.COMMUNITY, EmbeddingLevel.ENTITY, EmbeddingLevel.CHUNK):
        ids, matrix = scrambled.vectors.pop(level)
        scrambled.vectors[level] = (ids[::-1], matrix[::-1])

    assert scrambled.to_bundle() == reference


def test_write_dir_and_read_dir_round_trip(tmp_path: Path) -> None:
    directory = tmp_path / "snapshot"
    original = alpha_partition()

    original.write_dir(directory)
    shared_partition().write_dir(directory)

    files = sorted(p.relative_to(directory).as_posix() for p in directory.rglob("*") if p.is_file())
    assert files == [
        f"hosp_alpha/{RECORDS_NAME}",
        f"hosp_alpha/{VECTORS_NAME}",
        f"shared/{RECORDS_NAME}",
        f"shared/{VECTORS_NAME}",
    ]
    assert (RECORDS_NAME, VECTORS_NAME) == ("records.json.gz", "vectors.npz")
    on_disk = (
        (directory / ALPHA / RECORDS_NAME).read_bytes(),
        (directory / ALPHA / VECTORS_NAME).read_bytes(),
    )
    assert on_disk == original.to_bundle()

    loaded = PartitionRecords.read_dir(directory, ALPHA)
    assert loaded is not None
    assert_same_partition(loaded, original)
    assert PartitionRecords.read_dir(directory, BETA) is None
    # Half a bundle is not a bundle.
    (directory / ALPHA / VECTORS_NAME).unlink()
    assert PartitionRecords.read_dir(directory, ALPHA) is None


async def test_blob_round_trip_and_latest_pointer(tmp_path: Path) -> None:
    blob = LocalBlobStore(tmp_path / "blob")
    assert await read_partition_from_blob(blob, CONTAINER, ALPHA) is None

    first = alpha_partition("gv-0008")
    prefix = await write_partition_to_blob(blob, CONTAINER, first)

    assert prefix == "hosp_alpha/gv-0008"
    assert await blob.list(CONTAINER) == [
        "hosp_alpha/gv-0008/records.json.gz",
        "hosp_alpha/gv-0008/vectors.npz",
        "hosp_alpha/latest.json",
    ]
    assert LATEST_NAME == "latest.json"
    assert json.loads(await blob.get(CONTAINER, "hosp_alpha/latest.json")) == {
        "graph_version": "gv-0008",
        "prefix": "hosp_alpha/gv-0008",
    }
    stamp = {"graph_version": "gv-0008", "format": "1"}
    assert await blob.metadata(CONTAINER, "hosp_alpha/gv-0008/records.json.gz") == stamp
    assert await blob.metadata(CONTAINER, "hosp_alpha/latest.json") == stamp
    stored = (
        await blob.get(CONTAINER, "hosp_alpha/gv-0008/records.json.gz"),
        await blob.get(CONTAINER, "hosp_alpha/gv-0008/vectors.npz"),
    )
    assert stored == first.to_bundle()
    loaded = await read_partition_from_blob(blob, CONTAINER, ALPHA)
    assert loaded is not None
    assert_same_partition(loaded, first)

    # A newer version moves the pointer; the older bundle stays where it was.
    second = alpha_partition("gv-0011")
    second.entities.append(make_entity(ALPHA, RIVAROXABAN, "rivaroxaban"))
    assert await write_partition_to_blob(blob, CONTAINER, second) == "hosp_alpha/gv-0011"

    assert json.loads(await blob.get(CONTAINER, "hosp_alpha/latest.json"))["prefix"] == "hosp_alpha/gv-0011"
    latest = await read_partition_from_blob(blob, CONTAINER, ALPHA)
    assert latest is not None
    assert (latest.graph_version, len(latest.entities)) == ("gv-0011", 4)
    assert await blob.list(CONTAINER, "hosp_alpha/gv-0008/") == [
        "hosp_alpha/gv-0008/records.json.gz",
        "hosp_alpha/gv-0008/vectors.npz",
    ]
    # Another tenant has no pointer, and another container has nothing.
    assert await read_partition_from_blob(blob, CONTAINER, BETA) is None
    assert await read_partition_from_blob(blob, "other-container", ALPHA) is None


# ----------------------------------------------------------------------------
# load_partition: store, then blob, then the bundled directory
# ----------------------------------------------------------------------------


async def seed_store(store: LocalGraphStore, partition: PartitionRecords) -> None:
    tenant, version = partition.hospital_tenant_id, partition.graph_version

    def rows(level: EmbeddingLevel) -> list[list[float]]:
        return [[float(x) for x in row] for row in partition.vectors[level][1]]

    await store.upsert_documents(tenant, partition.documents, graph_version=version)
    await store.upsert_chunks(tenant, partition.chunks, rows(EmbeddingLevel.CHUNK), graph_version=version)
    await store.upsert_entities(
        tenant, partition.entities, rows(EmbeddingLevel.ENTITY), graph_version=version
    )
    await store.upsert_edges(tenant, partition.edges, graph_version=version)
    await store.upsert_communities(
        tenant, partition.communities, rows(EmbeddingLevel.COMMUNITY), graph_version=version
    )


def relabelled(partition: PartitionRecords, doc_id: str, graph_version: str) -> PartitionRecords:
    """The same partition with one recognisable document, so a test can tell the sources apart."""
    partition.graph_version = graph_version
    partition.documents = [make_document(partition.hospital_tenant_id, doc_id)]
    return partition


async def test_read_partition_from_store_returns_records_with_their_vectors(tmp_path: Path) -> None:
    store = LocalGraphStore(tmp_path / "graph")
    original = alpha_partition("gv-0008")
    assert await read_partition_from_store(store, ALPHA) is None

    await seed_store(store, original)
    loaded = await read_partition_from_store(store, ALPHA)

    assert loaded is not None
    assert (loaded.hospital_tenant_id, loaded.graph_version) == (ALPHA, "gv-0008")
    assert loaded.counts() == original.counts()
    assert sorted(e.edge_id for e in loaded.edges) == sorted([INTERACTS, COVERED, STEP])
    assert {e.entity_id: e for e in loaded.entities} == {e.entity_id: e for e in original.entities}
    assert list(loaded.vectors) == [EmbeddingLevel.CHUNK, EmbeddingLevel.ENTITY, EmbeddingLevel.COMMUNITY]
    for level, (ids, matrix) in loaded.vectors.items():
        assert sorted(ids) == sorted(original.vectors[level][0])
        for row, record_id in enumerate(ids):
            assert np.array_equal(matrix[row], vector_of(original, level, record_id))
    assert await read_partition_from_store(store, BETA) is None


async def test_load_partition_falls_back_from_store_to_blob_to_bundled(tmp_path: Path) -> None:
    store = LocalGraphStore(tmp_path / "graph")
    blob = LocalBlobStore(tmp_path / "blob")
    bundled = tmp_path / "bundled"
    await seed_store(store, relabelled(alpha_partition(), "DOC-IN-STORE", "gv-0003"))
    await write_partition_to_blob(blob, CONTAINER, relabelled(alpha_partition(), "DOC-IN-BLOB", "gv-0002"))
    relabelled(alpha_partition(), "DOC-IN-BUNDLE", "gv-0001").write_dir(bundled)
    empty_store = LocalGraphStore(tmp_path / "empty-graph")
    empty_blob = LocalBlobStore(tmp_path / "empty-blob")

    async def source_of(**sources: Any) -> tuple[str, str | None, str | None]:
        records, source = await load_partition(ALPHA, **sources)
        if records is None:
            return source, None, None
        return source, records.documents[0].doc_id, records.graph_version

    assert await source_of(store=store, blob=blob, bundled_dir=bundled) == (
        "store",
        "DOC-IN-STORE",
        "gv-0003",
    )
    assert await source_of(store=empty_store, blob=blob, bundled_dir=bundled) == (
        "blob",
        "DOC-IN-BLOB",
        "gv-0002",
    )
    assert await source_of(store=empty_store, blob=empty_blob, bundled_dir=bundled) == (
        "bundled",
        "DOC-IN-BUNDLE",
        "gv-0001",
    )
    assert await source_of(blob=blob, bundled_dir=bundled) == ("blob", "DOC-IN-BLOB", "gv-0002")
    assert await source_of(bundled_dir=bundled) == ("bundled", "DOC-IN-BUNDLE", "gv-0001")
    assert await source_of(blob=blob, blob_container="some-other-container", bundled_dir=bundled) == (
        "bundled",
        "DOC-IN-BUNDLE",
        "gv-0001",
    )

    # No source has the tenant: the module reports that as ``(None, "none")``; it does not raise.
    assert await source_of(store=empty_store, blob=empty_blob, bundled_dir=tmp_path / "missing") == (
        "none",
        None,
        None,
    )
    assert await source_of() == ("none", None, None)
    assert await load_partition(BETA, store=store, blob=blob, bundled_dir=bundled) == (None, "none")


# ----------------------------------------------------------------------------
# Merging
# ----------------------------------------------------------------------------


def test_edge_stated_in_both_partitions_is_merged_once() -> None:
    shared, alpha = shared_partition(), alpha_partition()

    merged = merge_edges(ALPHA, [shared.edges, alpha.edges])

    assert len(merged) == 8 and [e.edge_id for e in merged] == sorted(e.edge_id for e in merged)
    assert sum(1 for e in merged if e.edge_id == INTERACTS) == 1
    assert all(e.hospital_tenant_id == ALPHA for e in merged)
    both = next(e for e in merged if e.edge_id == INTERACTS)
    assert both.supporting_chunk_ids == ["GL-1#c0", "FORM-A#c0"]
    assert both.doc_ids == ["FORM-A", "GL-1"]
    assert both.confidence == 0.9
    assert both.weight == edge_weight(0.9, 2, R.INTERACTS_WITH) == pytest.approx(0.9 * math.log(3), abs=1e-6)
    # The tenant's own value wins; what only one side says is kept.
    assert both.attributes == {
        "severity": "contraindicated",
        "mechanism": "CYP2C9 inhibition",
        "local_policy": "P-17",
    }
    # An edge only one partition has passes through unchanged apart from the tenant.
    step = next(e for e in merged if e.edge_id == STEP)
    assert step == alpha.edges[2]
    # The partitions themselves are not touched: the shared one is reused for every tenant.
    assert shared.edges[0].supporting_chunk_ids == ["GL-1#c0"]
    assert shared.edges[0].attributes == {"severity": "major", "mechanism": "CYP2C9 inhibition"}
    assert shared.edges[0].hospital_tenant_id == SHARED_TENANT


def test_merge_entities_unions_what_both_partitions_know() -> None:
    shared_warfarin = make_entity(
        SHARED_TENANT,
        WARFARIN,
        "warfarin",
        aliases=["Coumadin"],
        codes={"rxnorm": "11289"},
        chunk_ids=["GL-1#c0"],
        community_ids=["comm:stale"],
    )
    alpha_warfarin = alpha_partition().entities[2]
    amiodarone = make_entity(SHARED_TENANT, AMIODARONE, "amiodarone", description="amiodarone (Drug)")

    merged = merge_entities(ALPHA, [[shared_warfarin, amiodarone], [alpha_warfarin]])

    assert [e.entity_id for e in merged] == [WARFARIN, AMIODARONE]
    warfarin = merged[0]
    assert warfarin.hospital_tenant_id == ALPHA
    assert warfarin.aliases == ["Coumadin", "Jantoven"]
    assert warfarin.codes == {"rxnorm": "11289", "formulary": "A-17"}
    assert warfarin.chunk_ids == ["GL-1#c0", "FORM-A#c0"]
    assert warfarin.description == "warfarin as listed in the Alpha formulary"  # the first that is not empty
    assert warfarin.community_ids == []  # filled from this tenant's communities, never carried over
    assert merged[1].description == "amiodarone (Drug)" and merged[1].hospital_tenant_id == ALPHA
    assert shared_warfarin.community_ids == ["comm:stale"]
    assert shared_warfarin.hospital_tenant_id == SHARED_TENANT and shared_warfarin.aliases == ["Coumadin"]


# ----------------------------------------------------------------------------
# Documents and edges in force
# ----------------------------------------------------------------------------

START = date(2026, 4, 1)
END = date(2026, 9, 30)
DAY = timedelta(days=1)
S = DocumentStatus


@pytest.mark.parametrize(
    ("status", "effective_from", "effective_to", "as_of", "expected"),
    [
        # effective: both ends of the range are included; an open end means "until replaced"
        (S.EFFECTIVE, START, None, START - DAY, False),
        (S.EFFECTIVE, START, None, START, True),
        (S.EFFECTIVE, START, None, date(2031, 1, 1), True),
        (S.EFFECTIVE, None, END, END, True),
        (S.EFFECTIVE, None, END, END + DAY, False),
        (S.EFFECTIVE, START, END, date(2026, 7, 1), True),
        (S.EFFECTIVE, None, None, date(2026, 7, 1), True),
        # superseded: in force only inside a range that has an end
        (S.SUPERSEDED, START, END, date(2026, 7, 1), True),
        (S.SUPERSEDED, START, END, END, True),
        (S.SUPERSEDED, START, END, END + DAY, False),
        (S.SUPERSEDED, START, END, START - DAY, False),
        (S.SUPERSEDED, START, None, date(2026, 7, 1), False),
        (S.SUPERSEDED, None, None, date(2026, 7, 1), False),
        # approved: waiting for its start date, so it needs one
        (S.APPROVED, START, None, START - DAY, False),
        (S.APPROVED, START, None, START, True),
        (S.APPROVED, None, None, date(2026, 7, 1), False),
        # draft and quarantined: never
        (S.DRAFT, START, END, date(2026, 7, 1), False),
        (S.DRAFT, None, None, date(2026, 7, 1), False),
        (S.QUARANTINED, START, END, date(2026, 7, 1), False),
    ],
)
def test_effective_documents_on_boundary_dates(
    status: DocumentStatus,
    effective_from: date | None,
    effective_to: date | None,
    as_of: date,
    expected: bool,
) -> None:
    subject = make_document(
        ALPHA, "DOC-X", status=status, effective_from=effective_from, effective_to=effective_to
    )
    always = make_document(ALPHA, "DOC-ALWAYS")

    assert effective_documents([subject, always], as_of) == (
        {"DOC-X", "DOC-ALWAYS"} if expected else {"DOC-ALWAYS"}
    )


def test_effective_edges_need_one_supporting_document_in_force() -> None:
    edges = shared_partition().edges

    kept = effective_edges(edges, {"GL-1"})

    assert [e.edge_id for e in kept] == [INTERACTS, INHIBITS, WARFARIN_BLEEDS]
    # With no document in force only the edge that cites none is left.
    assert [e.edge_id for e in effective_edges(edges, set())] == [WARFARIN_BLEEDS]


# ----------------------------------------------------------------------------
# GraphSnapshot
# ----------------------------------------------------------------------------


def test_snapshot_holds_shared_plus_the_tenants_own_records() -> None:
    shared, alpha = shared_partition(), alpha_partition()

    snapshot = GraphSnapshot.build(ALPHA, [shared, alpha], as_of=AS_OF)

    assert (snapshot.hospital_tenant_id, snapshot.graph_version, snapshot.as_of) == (ALPHA, "gv-0008", AS_OF)
    assert set(snapshot.entities) == {WARFARIN, AMIODARONE, CYP2C9, AF, BLEEDING, APIXABAN, TIER_3}
    assert set(snapshot.edges) == {
        INTERACTS,
        METABOLIZED,
        TREATS,
        AMIODARONE_BLEEDS,
        INHIBITS,
        WARFARIN_BLEEDS,
        COVERED,
        STEP,
    }
    assert set(snapshot.documents) == {"GL-1", "GL-OLD", "GL-DRAFT", "GL-FUTURE", "FORM-A"}
    assert set(snapshot.chunks) == {"GL-1#c0", "GL-OLD#c0", "GL-DRAFT#c0", "GL-FUTURE#c0", "FORM-A#c0"}
    assert {e.hospital_tenant_id for e in snapshot.entities.values()} == {ALPHA}
    assert {e.hospital_tenant_id for e in snapshot.edges.values()} == {ALPHA}
    # The edge both partitions state is there once, with both partitions' evidence.
    assert snapshot.edges[INTERACTS].supporting_chunk_ids == ["GL-1#c0", "FORM-A#c0"]
    assert snapshot.edges[INTERACTS].attributes["severity"] == "contraindicated"
    assert snapshot.entities[WARFARIN].aliases == ["Coumadin", "Jantoven"]
    assert snapshot.stats() == {
        "documents": 5,
        "chunks": 5,
        "entities": 7,
        "edges": 8,
        "active_edges": 5,
        "communities": 1,
        "components": 2,  # atrial fibrillation hangs on an inactive edge only
        "largest_component_share": 0.8571,
        "mean_degree": 1.43,
        "hnsw_entity": 7,
        "hnsw_community": 1,
        "hnsw_chunk": 2,
    }


def test_edges_supported_only_by_documents_not_in_force_are_inactive() -> None:
    snapshot = GraphSnapshot.build(ALPHA, [shared_partition(), alpha_partition()], as_of=AS_OF)

    # GL-OLD is superseded and past its end, GL-DRAFT is a draft, GL-FUTURE starts in 2027.
    assert snapshot.inactive_edge_ids == {METABOLIZED, TREATS, AMIODARONE_BLEEDS}
    assert [e.edge_id for e in snapshot.neighbors(WARFARIN)] == [INTERACTS, STEP, WARFARIN_BLEEDS]
    assert [e.weight for e in snapshot.neighbors(WARFARIN)] == [0.988751, 0.499066, 0.471340]
    # One of this edge's two documents is still in force, so it stays.
    assert [e.edge_id for e in snapshot.neighbors(CYP2C9)] == [INHIBITS]
    assert [e.edge_id for e in snapshot.neighbors(AMIODARONE)] == [INTERACTS, INHIBITS]
    assert snapshot.neighbors(AF) == []
    assert snapshot.neighbors("drug:rxnorm:0") == []
    # Inactive edges are kept as records, for history.
    assert snapshot.edges[METABOLIZED].doc_ids == ["GL-OLD"]


def test_as_of_date_decides_which_edges_are_active() -> None:
    parts = [shared_partition(), alpha_partition()]

    last_day_of_old = GraphSnapshot.build(ALPHA, parts, as_of=date(2026, 6, 30))
    assert last_day_of_old.inactive_edge_ids == {TREATS, AMIODARONE_BLEEDS}
    assert METABOLIZED in {e.edge_id for e in last_day_of_old.neighbors(WARFARIN)}

    day_after = GraphSnapshot.build(ALPHA, parts, as_of=date(2026, 7, 1))
    assert day_after.inactive_edge_ids == {METABOLIZED, TREATS, AMIODARONE_BLEEDS}

    first_day_of_future = GraphSnapshot.build(ALPHA, parts, as_of=date(2027, 1, 1))
    assert first_day_of_future.inactive_edge_ids == {METABOLIZED, TREATS}
    assert {e.edge_id for e in first_day_of_future.neighbors(BLEEDING)} == {
        AMIODARONE_BLEEDS,
        WARFARIN_BLEEDS,
    }

    before_anything = GraphSnapshot.build(ALPHA, parts, as_of=date(2025, 12, 31))
    # GL-1 has not started; GL-OLD (no start date, ends mid-2026) and FORM-A (no dates) are in force.
    assert before_anything.inactive_edge_ids == {TREATS, AMIODARONE_BLEEDS}
    assert before_anything.stats()["hnsw_chunk"] == 2
    assert {i for i, _ in before_anything.search(EmbeddingLevel.CHUNK, np.ones(DIM), 10)} == {
        "GL-OLD#c0",
        "FORM-A#c0",
    }


def test_search_returns_only_what_the_tenant_can_see() -> None:
    shared, alpha = shared_partition(), alpha_partition()
    snapshot = GraphSnapshot.build(ALPHA, [shared, alpha], as_of=AS_OF)

    own = snapshot.search(EmbeddingLevel.ENTITY, vector_of(alpha, EmbeddingLevel.ENTITY, APIXABAN), 1)
    assert own == [(APIXABAN, pytest.approx(1.0, abs=1e-5))]
    from_shared = snapshot.search(EmbeddingLevel.ENTITY, vector_of(shared, EmbeddingLevel.ENTITY, CYP2C9), 1)
    assert from_shared == [(CYP2C9, pytest.approx(1.0, abs=1e-5))]

    everything = snapshot.search(EmbeddingLevel.ENTITY, np.ones(DIM), 50)
    assert len(everything) == 7  # warfarin is in both partitions and indexed once
    assert {record_id for record_id, _ in everything} == set(snapshot.entities)
    # Chunks of documents that are not in force are not searchable.
    assert {i for i, _ in snapshot.search(EmbeddingLevel.CHUNK, np.ones(DIM), 50)} == {"GL-1#c0", "FORM-A#c0"}
    old_chunk = vector_of(shared, EmbeddingLevel.CHUNK, "GL-OLD#c0")
    assert "GL-OLD#c0" not in {i for i, _ in snapshot.search(EmbeddingLevel.CHUNK, old_chunk, 50)}
    # The tenant's own communities are the ones served.
    assert [i for i, _ in snapshot.search(EmbeddingLevel.COMMUNITY, np.ones(DIM), 50)] == ["comm:L0:alpha"]

    no_vectors = PartitionRecords(hospital_tenant_id=ALPHA, graph_version="gv-0001", entities=alpha.entities)
    assert (
        GraphSnapshot.build(ALPHA, [no_vectors], as_of=AS_OF).search(EmbeddingLevel.ENTITY, np.ones(DIM), 5)
        == []
    )


def test_community_pointers_come_from_the_tenants_own_partition_and_do_not_leak() -> None:
    shared, alpha, beta = shared_partition(), alpha_partition(), beta_partition()

    for_alpha = GraphSnapshot.build(ALPHA, [shared, alpha], as_of=AS_OF)
    for_beta = GraphSnapshot.build(BETA, [shared, beta], as_of=AS_OF)

    assert set(for_alpha.communities) == {"comm:L0:alpha"}
    assert for_alpha.entities[WARFARIN].community_ids == ["comm:L0:alpha"]
    assert for_alpha.entities[APIXABAN].community_ids == ["comm:L0:alpha"]
    assert for_alpha.entities[CYP2C9].community_ids == []
    # Beta has no communities of its own, so it is served the shared ones, not Alpha's.
    assert set(for_beta.communities) == {"comm:L0:shared"}
    assert for_beta.entities[WARFARIN].community_ids == ["comm:L0:shared"]
    assert for_beta.entities[RIVAROXABAN].community_ids == []
    assert (for_beta.graph_version, for_alpha.graph_version) == ("gv-0009", "gv-0008")
    # The shared partition is one object reused for every tenant: building a snapshot must not write to it.
    assert all(e.community_ids == [] for e in shared.entities)
    assert all(e.hospital_tenant_id == SHARED_TENANT for e in shared.entities)


async def test_load_snapshot_never_reads_another_tenants_partition(tmp_path: Path) -> None:
    bundled = tmp_path / "snapshot"
    shared, alpha, beta = shared_partition(), alpha_partition(), beta_partition()
    for partition in (shared, alpha, beta):
        partition.write_dir(bundled)
    beta_only = {RIVAROXABAN, TIER_1, BETA_COVERED, "FORM-B", "FORM-B#c0"}
    alpha_only = {APIXABAN, TIER_3, COVERED, STEP, "FORM-A", "FORM-A#c0", "comm:L0:alpha"}

    def visible(snapshot: GraphSnapshot) -> set[str]:
        return {
            *snapshot.entities,
            *snapshot.edges,
            *snapshot.documents,
            *snapshot.chunks,
            *snapshot.communities,
        }

    def searchable(snapshot: GraphSnapshot) -> set[str]:
        probes = [
            row for part in (shared, alpha, beta) for _, matrix in part.vectors.values() for row in matrix
        ]
        return {
            record_id
            for level in EmbeddingLevel
            for probe in probes
            for record_id, _ in snapshot.search(level, probe, 50)
        }

    for_alpha = await load_snapshot(ALPHA, bundled_dir=bundled, as_of=AS_OF)
    assert for_alpha is not None
    assert for_alpha.sources == {"shared": "bundled", "hosp_alpha": "bundled"}
    assert alpha_only <= visible(for_alpha) and visible(for_alpha).isdisjoint(beta_only)
    assert searchable(for_alpha).isdisjoint(beta_only) and searchable(for_alpha) <= visible(for_alpha)
    assert {APIXABAN, WARFARIN, "FORM-A#c0", "GL-1#c0", "comm:L0:alpha"} <= searchable(for_alpha)

    for_beta = await load_snapshot(BETA, bundled_dir=bundled, as_of=AS_OF)
    assert for_beta is not None
    assert for_beta.sources == {"shared": "bundled", "hosp_beta": "bundled"}
    assert beta_only <= visible(for_beta) and visible(for_beta).isdisjoint(alpha_only)
    assert searchable(for_beta).isdisjoint(alpha_only) and RIVAROXABAN in searchable(for_beta)
    assert for_beta.edges[INTERACTS].attributes["severity"] == "major"  # Alpha's local override is not seen

    for_shared = await load_snapshot(SHARED_TENANT, bundled_dir=bundled, as_of=AS_OF)
    assert for_shared is not None
    assert for_shared.sources == {"shared": "bundled"}
    assert visible(for_shared).isdisjoint(alpha_only | beta_only)

    # A tenant with no partition of its own is served the shared partition alone.
    for_gamma = await load_snapshot("hosp_gamma", bundled_dir=bundled, as_of=AS_OF)
    assert for_gamma is not None
    assert for_gamma.sources == {"shared": "bundled", "hosp_gamma": "none"}
    assert visible(for_gamma) == visible(for_shared)
    assert await load_snapshot(ALPHA, bundled_dir=tmp_path / "nothing-here", as_of=AS_OF) is None
