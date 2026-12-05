"""One contract suite for every storage backend.

The ``local`` backends always run. The ``azure`` backends talk to Azurite and the
Cosmos DB emulator (``make up``) and run only when ``HCGRAPH_TEST_EMULATORS=1``::

    HCGRAPH_TEST_EMULATORS=1 uv run pytest tests/integration/test_storage_contract.py

Each emulator test gets its own Cosmos container (database ``hcgraph_test``) or blob
container and deletes it afterwards. Keep the record counts here small: on the Cosmos
emulator every query costs time in proportion to what the partition holds.
"""

from __future__ import annotations

import contextlib
import os
import uuid
from collections.abc import AsyncIterator, Sequence
from datetime import UTC, datetime, timedelta, timezone
from pathlib import Path

import numpy as np
import pytest

from hcgraph.config import AZURITE_CONNECTION_STRING, COSMOS_EMULATOR_KEY, Settings
from hcgraph.schemas import (
    Chunk,
    Community,
    ComponentVersions,
    DocumentFormat,
    DocumentRecord,
    Edge,
    EmbeddingLevel,
    Entity,
    IngestManifest,
    NodeType,
    RelationType,
)
from hcgraph.storage import BlobStore, GraphStore
from hcgraph.storage.errors import NotFoundError
from hcgraph.storage.factory import build_blob_store, build_graph_store
from hcgraph.storage.local import LocalBlobStore, LocalGraphStore

COSMOS_ENDPOINT = "http://127.0.0.1:8081"
COSMOS_TEST_DATABASE = "hcgraph_test"
DIM = 768
ALPHA = "hosp_alpha"
BETA = "hosp_beta"
V1 = "gv-0001"
V2 = "gv-0002"

BACKENDS = [
    "local",
    pytest.param(
        "azure",
        marks=[
            pytest.mark.emulator,
            pytest.mark.enable_socket,
            pytest.mark.skipif(
                os.environ.get("HCGRAPH_TEST_EMULATORS") != "1",
                reason="needs `make up` and HCGRAPH_TEST_EMULATORS=1",
            ),
        ],
    ),
]


# ----------------------------------------------------------------------------
# Fixtures
# ----------------------------------------------------------------------------


@pytest.fixture(params=BACKENDS)
async def blobs(request: pytest.FixtureRequest, tmp_path: Path) -> AsyncIterator[tuple[BlobStore, str]]:
    """A blob store and the name of a container that only this test uses."""
    container = f"contract-{uuid.uuid4().hex[:12]}"
    if request.param == "local":
        local = LocalBlobStore(tmp_path / "blob")
        yield local, container
        await local.close()
        return

    from azure.core.exceptions import ResourceNotFoundError
    from azure.storage.blob.aio import BlobServiceClient

    from hcgraph.storage.azure_blob import AzureBlobStore

    store = AzureBlobStore(AZURITE_CONNECTION_STRING)
    try:
        yield store, container
    finally:
        await store.close()
        async with BlobServiceClient.from_connection_string(AZURITE_CONNECTION_STRING) as service:
            with contextlib.suppress(ResourceNotFoundError):
                await service.delete_container(container)


@pytest.fixture(params=BACKENDS)
async def graph(request: pytest.FixtureRequest, tmp_path: Path) -> AsyncIterator[GraphStore]:
    if request.param == "local":
        local = LocalGraphStore(tmp_path / "graph")
        yield local
        await local.close()
        return

    from azure.cosmos.aio import CosmosClient
    from azure.cosmos.exceptions import CosmosResourceNotFoundError

    from hcgraph.storage.cosmos import CosmosGraphStore

    container = f"contract_{uuid.uuid4().hex[:12]}"
    store = CosmosGraphStore(
        COSMOS_ENDPOINT, COSMOS_EMULATOR_KEY, COSMOS_TEST_DATABASE, container, embedding_dim=DIM
    )
    try:
        yield store
    finally:
        await store.close()
        async with CosmosClient(COSMOS_ENDPOINT, credential=COSMOS_EMULATOR_KEY) as client:
            # Not found: the test never reached the store, so the container was never created.
            with contextlib.suppress(CosmosResourceNotFoundError):
                await client.get_database_client(COSMOS_TEST_DATABASE).delete_container(container)


# ----------------------------------------------------------------------------
# Record builders (synthetic)
# ----------------------------------------------------------------------------


def unit_vectors(n: int, seed: int) -> np.ndarray:
    rng = np.random.default_rng(seed)
    rows = rng.standard_normal((n, DIM))
    return rows / np.linalg.norm(rows, axis=1, keepdims=True)


def as_lists(rows: np.ndarray) -> list[list[float]]:
    return [[float(x) for x in row] for row in rows]


def cosine(rows: np.ndarray, query: np.ndarray) -> np.ndarray:
    return (rows @ query) / (np.linalg.norm(rows, axis=1) * np.linalg.norm(query))


def make_document(tenant: str, doc_id: str, title: str = "Formulary") -> DocumentRecord:
    return DocumentRecord(
        doc_id=doc_id,
        hospital_tenant_id=tenant,
        title=f"{title} ({tenant})",
        doc_type="formulary",
        format=DocumentFormat.PDF,
        source_uri=f"blob://raw-docs/{tenant}/{doc_id}.pdf",
        content_hash=f"sha256:{doc_id}",
    )


def make_chunk(tenant: str, chunk_id: str, order: int = 0, text: str = "synthetic") -> Chunk:
    return Chunk(
        chunk_id=chunk_id,
        doc_id="DOC-1",
        hospital_tenant_id=tenant,
        order=order,
        header_path=["Formulary", "Tier 2"],
        text=f"{text} {chunk_id} for {tenant}",
        token_count=5,
        wordpiece_count=7,
        content_hash=f"sha256:{chunk_id}",
        entity_ids=["drug:rxnorm:11289"],
    )


def make_entity(tenant: str, entity_id: str, name: str = "warfarin") -> Entity:
    return Entity(
        entity_id=entity_id,
        hospital_tenant_id=tenant,
        type=NodeType.DRUG,
        name=f"{name} ({tenant})",
        aliases=["Coumadin"],
        codes={"rxnorm": entity_id.rsplit(":", 1)[-1]},
        chunk_ids=["DOC-1#c0"],
    )


def make_edge(tenant: str, edge_id: str, head_id: str, tail_id: str) -> Edge:
    return Edge(
        edge_id=edge_id,
        hospital_tenant_id=tenant,
        head_id=head_id,
        relation=RelationType.INTERACTS_WITH,
        tail_id=tail_id,
        weight=0.8,
        confidence=0.9,
        supporting_chunk_ids=["DOC-1#c0"],
        doc_ids=["DOC-1"],
        attributes={"severity": "major"},
    )


def make_community(tenant: str, community_id: str, entity_ids: Sequence[str] = ()) -> Community:
    return Community(
        community_id=community_id,
        hospital_tenant_id=tenant,
        level=0,
        entity_ids=list(entity_ids),
        summary=f"Anticoagulants for {tenant}",
    )


def make_manifest(run_id: str, graph_version: str, started_at: datetime) -> IngestManifest:
    return IngestManifest(
        run_id=run_id,
        graph_version=graph_version,
        hospital_tenant_ids=[ALPHA, BETA],
        started_at=started_at,
        finished_at=started_at + timedelta(minutes=3),
        document_hashes={"DOC-1": "sha256:DOC-1"},
        components=ComponentVersions(
            chunker="chunker-1",
            extractor="extractor-1",
            normalizer="normalizer-1",
            embedding_model="BAAI/bge-base-en-v1.5",
            embedding_dim=DIM,
            extraction_prompt="extract.v1",
            extraction_model="mock",
        ),
        hyperparameters={"chunk_size_tokens": 500, "cache_cosine_threshold": 0.94},
        counts={"documents": 1, "chunks": 2},
    )


E1, E2, E3, E4 = (f"drug:rxnorm:{code}" for code in (11289, 1191, 4337, 42463))


async def seed_small_graph(graph: GraphStore, tenant: str, graph_version: str, seed: int) -> dict[str, int]:
    """Two documents, three chunks, four entities, three edges, two communities. Returns the counts."""
    vectors = unit_vectors(9, seed)
    await graph.upsert_documents(
        tenant, [make_document(tenant, "DOC-1"), make_document(tenant, "DOC-2")], graph_version=graph_version
    )
    chunks = [make_chunk(tenant, f"DOC-1#c{i}", order=i) for i in range(3)]
    await graph.upsert_chunks(tenant, chunks, as_lists(vectors[0:3]), graph_version=graph_version)
    entities = [make_entity(tenant, entity_id) for entity_id in (E1, E2, E3, E4)]
    await graph.upsert_entities(tenant, entities, as_lists(vectors[3:7]), graph_version=graph_version)
    edges = [
        make_edge(tenant, "edge-a", E1, E2),
        make_edge(tenant, "edge-b", E2, E3),
        make_edge(tenant, "edge-c", E3, E1),
    ]
    await graph.upsert_edges(tenant, edges, graph_version=graph_version)
    communities = [make_community(tenant, "comm:0:0", [E1, E2]), make_community(tenant, "comm:0:1", [E3])]
    await graph.upsert_communities(tenant, communities, as_lists(vectors[7:9]), graph_version=graph_version)
    # E4 has no edges, so there are adjacency records for three entities only.
    return {"documents": 2, "chunks": 3, "entities": 4, "edges": 3, "communities": 2, "adjacency": 3}


# ----------------------------------------------------------------------------
# Blob store
# ----------------------------------------------------------------------------


async def test_blob_round_trip(blobs: tuple[BlobStore, str]) -> None:
    store, container = blobs
    assert isinstance(store, BlobStore)
    data = b"%PDF-1.4 synthetic formulary " * 4096
    name = "hosp_alpha/formulary_v1.pdf"

    assert not await store.exists(container, name)
    await store.put(container, name, data, metadata={"doc_id": "DOC-FORM-A", "version": "1"})

    assert await store.exists(container, name)
    assert await store.get(container, name) == data
    assert await store.metadata(container, name) == {"doc_id": "DOC-FORM-A", "version": "1"}
    assert await store.list(container) == [name]

    await store.delete(container, name)
    assert not await store.exists(container, name)
    assert await store.list(container) == []


async def test_blob_missing(blobs: tuple[BlobStore, str]) -> None:
    store, container = blobs
    # The container does not exist yet: every read behaves like a missing blob.
    assert await store.list(container) == []
    assert not await store.exists(container, "nope.bin")
    with pytest.raises(NotFoundError):
        await store.get(container, "nope.bin")
    await store.delete(container, "nope.bin")

    await store.put(container, "there.bin", b"x")
    with pytest.raises(NotFoundError):
        await store.get(container, "nope.bin")
    with pytest.raises(KeyError):  # NotFoundError is a KeyError
        await store.metadata(container, "nope.bin")
    await store.delete(container, "nope.bin")  # deleting a missing blob is a no-op
    assert await store.list(container) == ["there.bin"]


async def test_blob_overwrite_replaces_data_and_metadata(blobs: tuple[BlobStore, str]) -> None:
    store, container = blobs
    await store.put(container, "snapshot.json", b"first", metadata={"graph_version": "gv-0001"})
    await store.put(container, "snapshot.json", b"second, longer")
    assert await store.get(container, "snapshot.json") == b"second, longer"
    assert await store.metadata(container, "snapshot.json") == {}

    await store.put(container, "empty.bin", b"")
    assert await store.get(container, "empty.bin") == b""
    assert await store.metadata(container, "empty.bin") == {}


async def test_blob_list_by_prefix_is_sorted(blobs: tuple[BlobStore, str]) -> None:
    store, container = blobs
    names = ["top.txt", "hosp_beta/c.pdf", "hosp_alpha/sub/b.pdf", "hosp_alpha/a.pdf"]
    for name in names:
        await store.put(container, name, name.encode())

    assert await store.list(container) == sorted(names)
    assert await store.list(container, "hosp_alpha/") == ["hosp_alpha/a.pdf", "hosp_alpha/sub/b.pdf"]
    assert await store.list(container, "hosp_alpha/sub") == ["hosp_alpha/sub/b.pdf"]
    assert await store.list(container, "hosp_gamma/") == []
    assert await store.get(container, "hosp_alpha/sub/b.pdf") == b"hosp_alpha/sub/b.pdf"

    await store.delete(container, "hosp_alpha/sub/b.pdf")
    assert await store.list(container, "hosp_alpha/") == ["hosp_alpha/a.pdf"]


@pytest.mark.parametrize(
    "name", ["", "/abs.txt", "../escape.txt", "a/../../b", "a//b", "a/./b", "a\\b", "a/"]
)
async def test_blob_rejects_unsafe_names(blobs: tuple[BlobStore, str], name: str, tmp_path: Path) -> None:
    store, container = blobs
    with pytest.raises(ValueError):
        await store.put(container, name, b"x")
    with pytest.raises(ValueError):
        await store.get(container, name)
    assert not (tmp_path / "escape.txt").exists()
    assert not (tmp_path / "b").exists()


async def test_blob_rejects_bad_container_and_metadata(blobs: tuple[BlobStore, str]) -> None:
    store, container = blobs
    for bad in ("", "ab", "Upper", "under_score", "double--hyphen", "-lead", "../x", ".meta"):
        with pytest.raises(ValueError):
            await store.put(bad, "a.txt", b"x")
    for metadata in ({"not-an-identifier": "1"}, {"Upper": "1"}, {"ok": "line\nbreak"}, {"ok": "é"}):
        with pytest.raises(ValueError):
            await store.put(container, "a.txt", b"x", metadata=metadata)
    assert await store.list(container) == []


# ----------------------------------------------------------------------------
# Graph store: writes and reads
# ----------------------------------------------------------------------------


async def test_graph_upsert_then_every_read(graph: GraphStore) -> None:
    assert isinstance(graph, GraphStore)
    counts = await seed_small_graph(graph, ALPHA, V1, seed=1)
    vectors = unit_vectors(9, 1)

    assert await graph.get_document(ALPHA, "DOC-1") == make_document(ALPHA, "DOC-1")
    assert await graph.get_entity(ALPHA, E2) == make_entity(ALPHA, E2)
    asked = ["DOC-1#c2", "missing", "DOC-1#c0", "DOC-1#c2"]
    got = await graph.get_chunks(ALPHA, asked)
    assert [chunk.chunk_id for chunk in got] == ["DOC-1#c2", "DOC-1#c0", "DOC-1#c2"]
    assert got[1] == make_chunk(ALPHA, "DOC-1#c0", order=0)
    assert await graph.get_chunks(ALPHA, []) == []

    documents = await graph.all_documents(ALPHA)
    chunks = await graph.all_chunks(ALPHA)
    entities = await graph.all_entities(ALPHA)
    edges = await graph.all_edges(ALPHA)
    communities = await graph.all_communities(ALPHA)
    assert [d.doc_id for d in documents] == ["DOC-1", "DOC-2"]
    assert [c.chunk_id for c in chunks] == ["DOC-1#c0", "DOC-1#c1", "DOC-1#c2"]
    assert [e.entity_id for e in entities] == sorted([E1, E2, E3, E4])
    assert [e.edge_id for e in edges] == ["edge-a", "edge-b", "edge-c"]
    assert [c.community_id for c in communities] == ["comm:0:0", "comm:0:1"]
    assert edges[0] == make_edge(ALPHA, "edge-a", E1, E2)
    assert communities[0] == make_community(ALPHA, "comm:0:0", [E1, E2])
    assert (len(documents), len(chunks), len(entities), len(edges), len(communities)) == (
        counts["documents"],
        counts["chunks"],
        counts["entities"],
        counts["edges"],
        counts["communities"],
    )

    chunk_vectors = await graph.all_vectors(ALPHA, EmbeddingLevel.CHUNK)
    entity_vectors = await graph.all_vectors(ALPHA, EmbeddingLevel.ENTITY)
    community_vectors = await graph.all_vectors(ALPHA, EmbeddingLevel.COMMUNITY)
    assert sorted(chunk_vectors) == ["DOC-1#c0", "DOC-1#c1", "DOC-1#c2"]
    assert sorted(entity_vectors) == sorted([E1, E2, E3, E4])
    assert sorted(community_vectors) == ["comm:0:0", "comm:0:1"]
    assert chunk_vectors["DOC-1#c1"] == pytest.approx(vectors[1].tolist(), abs=1e-6)
    assert entity_vectors[E3] == pytest.approx(vectors[5].tolist(), abs=1e-6)
    assert community_vectors["comm:0:1"] == pytest.approx(vectors[8].tolist(), abs=1e-6)


async def test_graph_missing_records(graph: GraphStore) -> None:
    # Nothing has been written for this tenant at all.
    assert await graph.get_entity(ALPHA, E1) is None
    assert await graph.get_document(ALPHA, "DOC-1") is None
    assert await graph.get_chunks(ALPHA, ["a", "b"]) == []
    assert await graph.adjacency(ALPHA, E1) == []
    assert await graph.all_entities(ALPHA) == []
    assert await graph.all_edges(ALPHA) == []
    assert await graph.all_chunks(ALPHA) == []
    assert await graph.all_communities(ALPHA) == []
    assert await graph.all_documents(ALPHA) == []
    assert await graph.all_vectors(ALPHA, EmbeddingLevel.ENTITY) == {}
    assert await graph.vector_search(ALPHA, EmbeddingLevel.ENTITY, unit_vectors(1, 3)[0].tolist(), 5) == []
    assert await graph.latest_manifest() is None
    assert await graph.sweep(ALPHA, V1) == 0
    assert await graph.purge_tenant(ALPHA) == 0

    await seed_small_graph(graph, ALPHA, V1, seed=1)
    assert await graph.get_entity(ALPHA, "drug:rxnorm:0") is None
    assert await graph.get_document(ALPHA, "DOC-404") is None
    assert await graph.get_chunks(ALPHA, ["DOC-404#c0"]) == []
    assert await graph.adjacency(ALPHA, "drug:rxnorm:0") == []


async def test_graph_adjacency_is_one_record_per_entity(graph: GraphStore) -> None:
    await seed_small_graph(graph, ALPHA, V1, seed=1)
    edge_a = make_edge(ALPHA, "edge-a", E1, E2)
    edge_b = make_edge(ALPHA, "edge-b", E2, E3)
    edge_c = make_edge(ALPHA, "edge-c", E3, E1)

    # Head and tail both see the edge, with the full edge body.
    assert await graph.adjacency(ALPHA, E1) == [edge_a, edge_c]
    assert await graph.adjacency(ALPHA, E2) == [edge_a, edge_b]
    assert await graph.adjacency(ALPHA, E3) == [edge_b, edge_c]
    assert await graph.adjacency(ALPHA, E4) == []  # an entity without edges

    # A self-loop is listed once.
    loop = make_edge(BETA, "edge-loop", E1, E1)
    await graph.upsert_edges(BETA, [loop], graph_version=V1)
    assert await graph.adjacency(BETA, E1) == [loop]


async def test_graph_reupsert_is_idempotent(graph: GraphStore) -> None:
    counts = await seed_small_graph(graph, ALPHA, V1, seed=1)
    before_vectors = await graph.all_vectors(ALPHA, EmbeddingLevel.ENTITY)
    await seed_small_graph(graph, ALPHA, V1, seed=1)

    assert len(await graph.all_documents(ALPHA)) == counts["documents"]
    assert len(await graph.all_chunks(ALPHA)) == counts["chunks"]
    assert len(await graph.all_entities(ALPHA)) == counts["entities"]
    assert len(await graph.all_edges(ALPHA)) == counts["edges"]
    assert len(await graph.all_communities(ALPHA)) == counts["communities"]
    assert await graph.all_vectors(ALPHA, EmbeddingLevel.ENTITY) == before_vectors
    assert len(await graph.adjacency(ALPHA, E1)) == 2

    # The same ID with a new body and a new vector replaces the old record.
    renamed = make_entity(ALPHA, E1, name="warfarin sodium")
    new_vector = unit_vectors(1, 99)[0]
    await graph.upsert_entities(ALPHA, [renamed], [new_vector.tolist()], graph_version=V1)
    assert await graph.get_entity(ALPHA, E1) == renamed
    assert len(await graph.all_entities(ALPHA)) == counts["entities"]
    after_vectors = await graph.all_vectors(ALPHA, EmbeddingLevel.ENTITY)
    assert sorted(after_vectors) == sorted(before_vectors)
    assert after_vectors[E1] == pytest.approx(new_vector.tolist(), abs=1e-6)
    assert after_vectors[E2] == pytest.approx(before_vectors[E2], abs=1e-6)
    top = await graph.vector_search(ALPHA, EmbeddingLevel.ENTITY, new_vector.tolist(), 1)
    assert top[0][0] == E1
    assert top[0][1] == pytest.approx(1.0, abs=1e-4)


async def test_graph_record_ids_with_reserved_characters(graph: GraphStore) -> None:
    """Cosmos forbids / \\ ? # in item IDs; the store must still keep such record IDs apart."""
    ids = ["DOC 7/sec#2?q", "DOC 7\\sec#2?q", "DOC 7~2Fsec#2?q", "DOC 7_sec_2_q", "a|b", "naïve/é"]
    chunks = [make_chunk(ALPHA, chunk_id, order=i) for i, chunk_id in enumerate(ids)]
    vectors = unit_vectors(len(ids), 5)
    await graph.upsert_chunks(ALPHA, chunks, as_lists(vectors), graph_version=V1)

    assert await graph.get_chunks(ALPHA, ids) == chunks
    assert [chunk.chunk_id for chunk in await graph.all_chunks(ALPHA)] == sorted(ids)
    assert sorted(await graph.all_vectors(ALPHA, EmbeddingLevel.CHUNK)) == sorted(ids)
    for chunk_id, vector in zip(ids, vectors, strict=True):
        hits = await graph.vector_search(ALPHA, EmbeddingLevel.CHUNK, vector.tolist(), 1)
        assert hits[0][0] == chunk_id

    entity_id = "cond:icd10:N18.3/stage?3#b"
    await graph.upsert_entities(
        ALPHA,
        [make_entity(ALPHA, entity_id), make_entity(ALPHA, E1)],
        as_lists(vectors[:2]),
        graph_version=V1,
    )
    edge = make_edge(ALPHA, "edge/1?x#y", entity_id, E1)
    await graph.upsert_edges(ALPHA, [edge], graph_version=V1)
    assert await graph.get_entity(ALPHA, entity_id) == make_entity(ALPHA, entity_id)
    assert await graph.adjacency(ALPHA, entity_id) == [edge]
    assert await graph.all_edges(ALPHA) == [edge]


# ----------------------------------------------------------------------------
# Graph store: tenant isolation
# ----------------------------------------------------------------------------


async def test_graph_tenants_are_isolated(graph: GraphStore) -> None:
    # The same record IDs in two tenants, with different bodies and different vectors.
    await seed_small_graph(graph, ALPHA, V1, seed=1)
    await seed_small_graph(graph, BETA, V1, seed=2)
    alpha_vectors = unit_vectors(9, 1)
    beta_vectors = unit_vectors(9, 2)

    alpha_entity = await graph.get_entity(ALPHA, E1)
    beta_entity = await graph.get_entity(BETA, E1)
    assert alpha_entity is not None and alpha_entity.hospital_tenant_id == ALPHA
    assert beta_entity is not None and beta_entity.hospital_tenant_id == BETA
    assert alpha_entity.name != beta_entity.name

    for tenant in (ALPHA, BETA):
        documents = await graph.all_documents(tenant)
        chunks = await graph.all_chunks(tenant)
        entities = await graph.all_entities(tenant)
        edges = await graph.all_edges(tenant)
        communities = await graph.all_communities(tenant)
        assert (len(documents), len(chunks), len(entities), len(edges), len(communities)) == (2, 3, 4, 3, 2)
        for record in (*documents, *chunks, *entities, *edges, *communities):
            assert record.hospital_tenant_id == tenant
        assert {edge.hospital_tenant_id for edge in await graph.adjacency(tenant, E1)} == {tenant}
        assert {c.hospital_tenant_id for c in await graph.get_chunks(tenant, ["DOC-1#c0", "DOC-1#c1"])} == {
            tenant
        }
        document = await graph.get_document(tenant, "DOC-1")
        assert document is not None and document.hospital_tenant_id == tenant

    # Vectors: each tenant reads back its own, and a search never returns the other tenant's record.
    assert (await graph.all_vectors(ALPHA, EmbeddingLevel.ENTITY))[E1] == pytest.approx(
        alpha_vectors[3].tolist(), abs=1e-6
    )
    assert (await graph.all_vectors(BETA, EmbeddingLevel.ENTITY))[E1] == pytest.approx(
        beta_vectors[3].tolist(), abs=1e-6
    )
    probe = beta_vectors[3].tolist()  # BETA's vector for E1
    in_beta = await graph.vector_search(BETA, EmbeddingLevel.ENTITY, probe, 10)
    in_alpha = await graph.vector_search(ALPHA, EmbeddingLevel.ENTITY, probe, 10)
    assert in_beta[0][0] == E1 and in_beta[0][1] == pytest.approx(1.0, abs=1e-4)
    assert len(in_alpha) == 4  # ALPHA's four entities, none of which is BETA's vector
    expected_alpha = cosine(alpha_vectors[3:7], beta_vectors[3])
    assert sorted(score for _, score in in_alpha) == pytest.approx(sorted(expected_alpha.tolist()), abs=1e-4)
    assert max(score for _, score in in_alpha) < 0.5

    # A tenant with no data sees nothing.
    assert await graph.all_entities("hosp_gamma") == []
    assert await graph.get_entity("hosp_gamma", E1) is None
    assert await graph.adjacency("hosp_gamma", E1) == []
    assert await graph.vector_search("hosp_gamma", EmbeddingLevel.ENTITY, probe, 10) == []

    # A record cannot be written under another tenant's partition.
    with pytest.raises(ValueError):
        await graph.upsert_entities(BETA, [make_entity(ALPHA, "drug:rxnorm:1")], [probe], graph_version=V1)
    with pytest.raises(ValueError):
        await graph.upsert_edges(BETA, [make_edge(ALPHA, "edge-x", E1, E2)], graph_version=V1)
    with pytest.raises(ValueError):
        await graph.upsert_documents(BETA, [make_document(ALPHA, "DOC-9")], graph_version=V1)
    assert await graph.get_entity(BETA, "drug:rxnorm:1") is None
    assert await graph.get_document(BETA, "DOC-9") is None


@pytest.mark.parametrize(
    "tenant",
    ["", "x", "Hosp_Alpha", "hosp alpha", "../hosp_alpha", "hosp/alpha", "hosp_alpha\n", "h" * 64, "system"],
)
async def test_graph_rejects_malformed_and_reserved_tenants(graph: GraphStore, tenant: str) -> None:
    vector = unit_vectors(1, 1)[0].tolist()
    with pytest.raises(ValueError):
        await graph.get_entity(tenant, E1)
    with pytest.raises(ValueError):
        await graph.get_chunks(tenant, ["DOC-1#c0"])
    with pytest.raises(ValueError):
        await graph.adjacency(tenant, E1)
    with pytest.raises(ValueError):
        await graph.all_entities(tenant)
    with pytest.raises(ValueError):
        await graph.all_vectors(tenant, EmbeddingLevel.CHUNK)
    with pytest.raises(ValueError):
        await graph.vector_search(tenant, EmbeddingLevel.ENTITY, vector, 3)
    with pytest.raises(ValueError):
        await graph.upsert_edges(tenant, [], graph_version=V1)
    with pytest.raises(ValueError):
        await graph.sweep(tenant, V1)
    with pytest.raises(ValueError):
        await graph.purge_tenant(tenant)


# ----------------------------------------------------------------------------
# Graph store: vector search
# ----------------------------------------------------------------------------


async def test_graph_vector_search_matches_exact_cosine(graph: GraphStore) -> None:
    """50 random unit vectors per level. The record IDs are the same at every level on purpose."""
    n = 50
    ids = [f"r{i:02d}" for i in range(n)]
    stored = {
        EmbeddingLevel.CHUNK: unit_vectors(n, 11),
        EmbeddingLevel.ENTITY: unit_vectors(n, 12),
        EmbeddingLevel.COMMUNITY: unit_vectors(n, 13),
    }
    await graph.upsert_chunks(
        ALPHA,
        [make_chunk(ALPHA, record_id, order=i) for i, record_id in enumerate(ids)],
        as_lists(stored[EmbeddingLevel.CHUNK]),
        graph_version=V1,
    )
    await graph.upsert_entities(
        ALPHA,
        [make_entity(ALPHA, record_id) for record_id in ids],
        as_lists(stored[EmbeddingLevel.ENTITY]),
        graph_version=V1,
    )
    await graph.upsert_communities(
        ALPHA,
        [make_community(ALPHA, record_id) for record_id in ids],
        as_lists(stored[EmbeddingLevel.COMMUNITY]),
        graph_version=V1,
    )
    # Another tenant holds different vectors under the same IDs.
    await graph.upsert_entities(
        BETA,
        [make_entity(BETA, record_id) for record_id in ids[:10]],
        as_lists(unit_vectors(10, 14)),
        graph_version=V1,
    )

    noise = unit_vectors(3, 15)
    for position, (level, rows) in enumerate(stored.items()):
        # Not unit length, so a backend that ranked by dot product would still have to get cosine right.
        query = 3.0 * (rows[7 + position] + 0.6 * noise[position])
        exact = cosine(rows, query)
        order = np.argsort(-exact)

        hits = await graph.vector_search(ALPHA, level, query.tolist(), 10)
        assert [record_id for record_id, _ in hits] == [ids[i] for i in order[:10]]
        assert [score for _, score in hits] == pytest.approx(exact[order[:10]].tolist(), abs=1e-4)
        assert hits[0][0] == ids[7 + position]

        # Asking for more than there is returns everything at that level, best first, and nothing else.
        everything = await graph.vector_search(ALPHA, level, query.tolist(), 500)
        assert [record_id for record_id, _ in everything] == [ids[i] for i in order]

        # A stored vector is its own nearest neighbour with similarity 1.
        own = await graph.vector_search(ALPHA, level, rows[3].tolist(), 1)
        assert own[0][0] == ids[3]
        assert own[0][1] == pytest.approx(1.0, abs=1e-4)

    assert await graph.vector_search(ALPHA, EmbeddingLevel.ENTITY, noise[0].tolist(), 0) == []


async def test_graph_vector_search_is_cosine_not_dot_product(graph: GraphStore) -> None:
    directions = unit_vectors(3, 21)
    query = directions[0] + 0.05 * directions[2]
    # "far" is long and points elsewhere; "near" is short and points almost along the query.
    far = 50.0 * (directions[1] + 0.2 * directions[0])
    near = 0.01 * (directions[0] + 0.1 * directions[2])
    assert float(far @ query) > float(near @ query)  # dot product would prefer "far"
    await graph.upsert_entities(
        ALPHA,
        [make_entity(ALPHA, "drug:rxnorm:far"), make_entity(ALPHA, "drug:rxnorm:near")],
        [far.tolist(), near.tolist()],
        graph_version=V1,
    )
    hits = await graph.vector_search(ALPHA, EmbeddingLevel.ENTITY, query.tolist(), 2)
    assert [record_id for record_id, _ in hits] == ["drug:rxnorm:near", "drug:rxnorm:far"]
    expected = cosine(np.stack([near, far]), query)
    assert [score for _, score in hits] == pytest.approx(expected.tolist(), abs=1e-4)


async def test_graph_vectors_must_be_parallel_and_well_formed(graph: GraphStore) -> None:
    vectors = as_lists(unit_vectors(2, 31))
    chunks = [make_chunk(ALPHA, "DOC-1#c0"), make_chunk(ALPHA, "DOC-1#c1", order=1)]
    entities = [make_entity(ALPHA, E1), make_entity(ALPHA, E2)]
    communities = [make_community(ALPHA, "comm:0:0"), make_community(ALPHA, "comm:0:1")]

    with pytest.raises(ValueError):
        await graph.upsert_chunks(ALPHA, chunks, vectors[:1], graph_version=V1)
    with pytest.raises(ValueError):
        await graph.upsert_entities(ALPHA, entities, [*vectors, vectors[0]], graph_version=V1)
    with pytest.raises(ValueError):
        await graph.upsert_communities(ALPHA, communities, [], graph_version=V1)
    with pytest.raises(ValueError):  # not a number
        await graph.upsert_entities(ALPHA, entities, [vectors[0], [float("nan")] * DIM], graph_version=V1)
    with pytest.raises(ValueError):  # the same ID twice in one batch
        await graph.upsert_entities(ALPHA, [entities[0], entities[0]], vectors, graph_version=V1)
    with pytest.raises(ValueError):
        await graph.upsert_entities(ALPHA, entities, vectors, graph_version="")
    # A rejected batch writes nothing.
    assert await graph.all_chunks(ALPHA) == []
    assert await graph.all_entities(ALPHA) == []
    assert await graph.all_communities(ALPHA) == []
    assert await graph.all_vectors(ALPHA, EmbeddingLevel.ENTITY) == {}

    await graph.upsert_entities(ALPHA, entities, vectors, graph_version=V1)
    with pytest.raises(ValueError):  # another width than the stored vectors
        await graph.upsert_entities(ALPHA, [make_entity(ALPHA, E3)], [[0.1, 0.2, 0.3]], graph_version=V1)
    with pytest.raises(ValueError):
        await graph.vector_search(ALPHA, EmbeddingLevel.ENTITY, [0.1, 0.2, 0.3], 3)
    assert await graph.get_entity(ALPHA, E3) is None


# ----------------------------------------------------------------------------
# Graph store: versions, manifests, lifecycle
# ----------------------------------------------------------------------------


async def test_graph_sweep_removes_other_versions(graph: GraphStore) -> None:
    await seed_small_graph(graph, ALPHA, V1, seed=1)
    await seed_small_graph(graph, BETA, V1, seed=2)
    v2 = unit_vectors(4, 41)

    # Version 2 of ALPHA keeps one document, one chunk, two entities and one edge; no community.
    await graph.upsert_documents(
        ALPHA, [make_document(ALPHA, "DOC-1", title="Formulary v2")], graph_version=V2
    )
    await graph.upsert_chunks(ALPHA, [make_chunk(ALPHA, "DOC-1#c0")], as_lists(v2[0:1]), graph_version=V2)
    await graph.upsert_entities(
        ALPHA, [make_entity(ALPHA, E1), make_entity(ALPHA, E2)], as_lists(v2[1:3]), graph_version=V2
    )
    await graph.upsert_edges(ALPHA, [make_edge(ALPHA, "edge-a", E1, E2)], graph_version=V2)

    # Until the sweep, records that only version 1 wrote are still there.
    assert len(await graph.all_entities(ALPHA)) == 4
    assert len(await graph.adjacency(ALPHA, E3)) == 2
    # An entity that version 2 touched already has version 2's adjacency list.
    assert await graph.adjacency(ALPHA, E1) == [make_edge(ALPHA, "edge-a", E1, E2)]

    # Stale: DOC-2, two chunks, E3 and E4, edge-b and edge-c, two communities, E3's adjacency record.
    assert await graph.sweep(ALPHA, V2) == 1 + 2 + 2 + 2 + 2 + 1
    assert await graph.sweep(ALPHA, V2) == 0

    assert await graph.all_documents(ALPHA) == [make_document(ALPHA, "DOC-1", title="Formulary v2")]
    assert [c.chunk_id for c in await graph.all_chunks(ALPHA)] == ["DOC-1#c0"]
    assert [e.entity_id for e in await graph.all_entities(ALPHA)] == sorted([E1, E2])
    assert [e.edge_id for e in await graph.all_edges(ALPHA)] == ["edge-a"]
    assert await graph.all_communities(ALPHA) == []
    assert await graph.get_entity(ALPHA, E3) is None
    assert await graph.get_document(ALPHA, "DOC-2") is None
    assert await graph.adjacency(ALPHA, E3) == []
    assert await graph.adjacency(ALPHA, E2) == [make_edge(ALPHA, "edge-a", E1, E2)]

    # Vectors go with their records.
    assert sorted(await graph.all_vectors(ALPHA, EmbeddingLevel.CHUNK)) == ["DOC-1#c0"]
    assert sorted(await graph.all_vectors(ALPHA, EmbeddingLevel.ENTITY)) == sorted([E1, E2])
    assert await graph.all_vectors(ALPHA, EmbeddingLevel.COMMUNITY) == {}
    assert await graph.vector_search(ALPHA, EmbeddingLevel.COMMUNITY, v2[0].tolist(), 5) == []
    found = await graph.vector_search(ALPHA, EmbeddingLevel.ENTITY, unit_vectors(9, 1)[5].tolist(), 10)
    assert sorted(record_id for record_id, _ in found) == sorted([E1, E2])

    # The other tenant is untouched by ALPHA's sweep.
    assert len(await graph.all_entities(BETA)) == 4
    assert len(await graph.all_communities(BETA)) == 2
    assert len(await graph.adjacency(BETA, E3)) == 2


async def test_graph_partition_version_is_the_stamp_on_the_documents(graph: GraphStore) -> None:
    assert await graph.partition_version(ALPHA) is None
    await seed_small_graph(graph, ALPHA, V1, seed=1)
    assert await graph.partition_version(ALPHA) == V1
    assert await graph.partition_version(BETA) is None

    # A third document under the old version: two of three documents carry it.
    await graph.upsert_documents(ALPHA, [make_document(ALPHA, "DOC-3")], graph_version=V1)
    await graph.upsert_documents(ALPHA, [make_document(ALPHA, "DOC-1", title="v2")], graph_version=V2)
    assert await graph.partition_version(ALPHA) == V1
    # Half and half: the version that sorts last wins, so the answer does not depend on read order.
    await graph.upsert_documents(ALPHA, [make_document(ALPHA, "DOC-4")], graph_version=V2)
    assert await graph.partition_version(ALPHA) == V2

    await graph.sweep(ALPHA, V2)
    assert await graph.partition_version(ALPHA) == V2
    assert sorted(d.doc_id for d in await graph.all_documents(ALPHA)) == ["DOC-1", "DOC-4"]


async def test_graph_purge_tenant(graph: GraphStore) -> None:
    counts = await seed_small_graph(graph, ALPHA, V1, seed=1)
    await seed_small_graph(graph, BETA, V1, seed=2)
    manifest = make_manifest("run-1", V1, datetime(2026, 12, 1, 9, 0, tzinfo=UTC))
    await graph.write_manifest(manifest)

    assert await graph.purge_tenant(ALPHA) == sum(counts.values())
    assert await graph.purge_tenant(ALPHA) == 0

    assert await graph.all_documents(ALPHA) == []
    assert await graph.all_chunks(ALPHA) == []
    assert await graph.all_entities(ALPHA) == []
    assert await graph.all_edges(ALPHA) == []
    assert await graph.all_communities(ALPHA) == []
    assert await graph.get_entity(ALPHA, E1) is None
    assert await graph.adjacency(ALPHA, E1) == []
    for level in EmbeddingLevel:
        assert await graph.all_vectors(ALPHA, level) == {}
        assert await graph.vector_search(ALPHA, level, unit_vectors(1, 1)[0].tolist(), 5) == []

    # The other tenant and the manifests are untouched.
    assert len(await graph.all_entities(BETA)) == 4
    assert len(await graph.adjacency(BETA, E1)) == 2
    assert len(await graph.all_vectors(BETA, EmbeddingLevel.CHUNK)) == 3
    assert await graph.latest_manifest() == manifest

    # The tenant can be written again afterwards.
    await seed_small_graph(graph, ALPHA, V2, seed=3)
    assert len(await graph.all_entities(ALPHA)) == 4


async def test_graph_manifest_round_trip_and_latest(graph: GraphStore) -> None:
    assert await graph.latest_manifest() is None
    start = datetime(2026, 12, 1, 9, 0, tzinfo=UTC)
    first = make_manifest("run-1", V1, start)
    second = make_manifest("run-2", V2, start + timedelta(hours=2))
    between = make_manifest("run-3", "gv-0003", start + timedelta(hours=1, microseconds=5))

    await graph.write_manifest(first)
    assert await graph.latest_manifest() == first
    await graph.write_manifest(second)
    await graph.write_manifest(between)  # written last, but it did not start last
    latest = await graph.latest_manifest()
    assert latest == second
    assert latest is not None and latest.components.embedding_dim == DIM

    # Writing a run again replaces it; "latest" follows started_at, across time zones.
    rerun = make_manifest("run-1", V1, datetime(2026, 12, 1, 17, 0, tzinfo=timezone(timedelta(hours=5))))
    await graph.write_manifest(rerun)
    assert await graph.latest_manifest() == rerun  # 17:00+05:00 is 12:00 UTC, after 11:00 UTC

    # Manifests live outside every tenant.
    assert await graph.all_documents(ALPHA) == []
    assert await graph.sweep(ALPHA, V2) == 0
    assert await graph.latest_manifest() == rerun


async def test_graph_request_charge_and_close(graph: GraphStore) -> None:
    assert await graph.last_request_charge() >= 0.0
    await seed_small_graph(graph, ALPHA, V1, seed=1)
    charge = await graph.last_request_charge()
    assert isinstance(charge, float)
    if isinstance(graph, LocalGraphStore):
        assert charge == 0.0
    else:
        assert charge > 0.0  # the emulator reports a constant, real Cosmos reports request units

    await graph.close()
    await graph.close()  # safe to call more than once
    assert await graph.get_entity(ALPHA, E1) == make_entity(ALPHA, E1)  # and the store reconnects on use


# ----------------------------------------------------------------------------
# Local specifics and the factory (no network)
# ----------------------------------------------------------------------------


async def test_local_stores_persist_across_instances(tmp_path: Path) -> None:
    first = LocalGraphStore(tmp_path / "graph")
    await seed_small_graph(first, ALPHA, V1, seed=1)
    await first.write_manifest(make_manifest("run-1", V1, datetime(2026, 12, 1, 9, 0, tzinfo=UTC)))

    second = LocalGraphStore(tmp_path / "graph")
    assert await second.get_entity(ALPHA, E1) == make_entity(ALPHA, E1)
    assert len(await second.adjacency(ALPHA, E1)) == 2
    assert len(await second.all_vectors(ALPHA, EmbeddingLevel.CHUNK)) == 3
    latest = await second.latest_manifest()
    assert latest is not None and latest.run_id == "run-1"

    # A reader that is already open sees what another instance writes later.
    await first.upsert_entities(
        ALPHA, [make_entity(ALPHA, "drug:rxnorm:999")], as_lists(unit_vectors(1, 7)), graph_version=V1
    )
    assert await second.get_entity(ALPHA, "drug:rxnorm:999") is not None
    assert len(await second.all_vectors(ALPHA, EmbeddingLevel.ENTITY)) == 5

    # One directory per tenant, and no temporary files left behind.
    assert sorted(p.name for p in (tmp_path / "graph").iterdir()) == [ALPHA, "system"]
    leftovers = [p.name for p in (tmp_path / "graph").rglob("*") if p.name.startswith(".tmp-")]
    assert leftovers == []
    assert len(list((tmp_path / "graph" / ALPHA).glob("vectors.entity.*.npy"))) == 1

    blobs = LocalBlobStore(tmp_path / "blob")
    await blobs.put("raw-docs", "hosp_alpha/a.pdf", b"data", metadata={"doc_id": "DOC-1"})
    assert (tmp_path / "blob" / "raw-docs" / "hosp_alpha" / "a.pdf").read_bytes() == b"data"
    reopened = LocalBlobStore(tmp_path / "blob")
    assert await reopened.metadata("raw-docs", "hosp_alpha/a.pdf") == {"doc_id": "DOC-1"}
    assert await reopened.list("raw-docs") == ["hosp_alpha/a.pdf"]


async def test_factory_switches_on_storage_backend(isolated_settings: Settings, tmp_path: Path) -> None:
    local = isolated_settings.model_copy(update={"storage_backend": "local", "data_dir": tmp_path})
    blob_store = build_blob_store(local)
    graph_store = build_graph_store(local)
    assert isinstance(blob_store, LocalBlobStore)
    assert isinstance(graph_store, LocalGraphStore)
    await blob_store.put("raw-docs", "a.txt", b"x")
    await graph_store.upsert_documents(ALPHA, [make_document(ALPHA, "DOC-1")], graph_version=V1)
    assert (tmp_path / "processed" / "blob" / "raw-docs" / "a.txt").is_file()
    assert (tmp_path / "processed" / "graph" / ALPHA).is_dir()

    # Building the Azure stores opens no connection, so this needs no emulator.
    from hcgraph.storage.azure_blob import AzureBlobStore
    from hcgraph.storage.cosmos import CosmosGraphStore

    azure = isolated_settings.model_copy(update={"storage_backend": "azure"})
    azure_blobs = build_blob_store(azure)
    azure_graph = build_graph_store(azure)
    assert isinstance(azure_blobs, AzureBlobStore) and isinstance(azure_blobs, BlobStore)
    assert isinstance(azure_graph, CosmosGraphStore) and isinstance(azure_graph, GraphStore)
    assert await azure_graph.last_request_charge() == 0.0
    await azure_graph.close()
    await azure_blobs.close()

    # With no argument the factory reads the process settings (the test environment selects "local").
    assert isinstance(build_graph_store(), LocalGraphStore)
    assert isinstance(build_blob_store(), LocalBlobStore)
