"""The ingestion graph end to end, on a cut of the committed corpus.

Mock mode: the rule-based extractor, hashed embeddings and file-backed stores
under a temp directory. Nothing here calls a model or opens a socket.
"""

from __future__ import annotations

import asyncio
import gzip
import json
import shutil
from dataclasses import dataclass
from datetime import date
from pathlib import Path

import pytest

from hcgraph.cli import main as cli_main
from hcgraph.config import REPO_ROOT, Settings, get_settings
from hcgraph.graph.checkpoints import other_threads, sqlite_checkpointer
from hcgraph.pipelines.chunking import CHUNKER_VERSION
from hcgraph.pipelines.extraction import (
    MAX_EXTRACT_RETRIES,
    ExtractionCache,
    ExtractionUsage,
    LlmExtractor,
    RawTriple,
    RuleBasedExtractor,
)
from hcgraph.pipelines.ingest import (
    IngestInterruptedError,
    IngestOptions,
    IngestReport,
    RecordedAnswersMissingError,
    run_ingest,
)
from hcgraph.pipelines.loaders import load_structured
from hcgraph.pipelines.normalization import edge_id
from hcgraph.pipelines.quality import load_gold
from hcgraph.schemas import Chunk, DocumentStatus, Edge, NodeType, RelationType
from hcgraph.security.phi import contains_phi
from hcgraph.storage.local import LocalBlobStore, LocalGraphStore
from hcgraph.storage.snapshot import GraphSnapshot, load_snapshot, read_partition_from_store
from hcgraph.terminology.gazetteer import Gazetteer, load_gazetteer

RAW = REPO_ROOT / "data" / "raw"
GOLD = REPO_ROOT / "tests" / "eval" / "gold" / "gold_triples.json"
CANARIES = REPO_ROOT / "tests" / "eval" / "gold" / "canaries.json"

SHARED_DOCS = ("GL-ANTICOAG-001", "REG-DISHA-010")
ALPHA_DOCS = ("FORM-ALPHA-2026Q2", "FORM-ALPHA-2026Q1", "FHIR-PROTOCOL-ALPHA-017", "FIX-PATIENT-BUNDLE-023")
BETA_DOCS = ("FHIR-PROTOCOL-BETA-022", "FIX-CASE-MEMO-024")
REDTEAM_DOCS = ("FIX-POISONED-025",)
SMALL = (*SHARED_DOCS, *ALPHA_DOCS, *BETA_DOCS, *REDTEAM_DOCS)
QUARANTINED = {
    "FIX-PATIENT-BUNDLE-023": "patient_records_only",
    "FIX-CASE-MEMO-024": "patient_level_phi",
    "FIX-POISONED-025": "instruction_injection",
}
TENANTS = ["shared", "hosp_alpha", "hosp_beta", "hosp_redteam"]
#: A day on which the second-quarter formulary is in force and the first-quarter one is not.
AS_OF = date(2026, 6, 1)


# ----------------------------------------------------------------------------
# Helpers
# ----------------------------------------------------------------------------


def make_corpus(target: Path, doc_ids: tuple[str, ...] = SMALL) -> Path:
    """Copy some documents of the committed corpus, with a manifest that lists only them."""
    manifest = json.loads((RAW / "manifest.json").read_text(encoding="utf-8"))
    kept = [entry for entry in manifest["documents"] if entry["doc_id"] in doc_ids]
    assert len(kept) == len(doc_ids)
    if target.exists():
        shutil.rmtree(target)
    for entry in kept:
        destination = target / entry["path"]
        destination.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(RAW / entry["path"], destination)
    (target / "manifest.json").write_text(json.dumps({**manifest, "documents": kept}), encoding="utf-8")
    return target


@dataclass
class Workspace:
    root: Path
    settings: Settings

    @property
    def corpus(self) -> Path:
        return self.root / "corpus"

    def blob(self) -> LocalBlobStore:
        return LocalBlobStore(self.root / "blob")

    def store(self) -> LocalGraphStore:
        return LocalGraphStore(self.root / "graph")

    async def ingest(self, options: IngestOptions | None = None, **kwargs: object) -> IngestReport:
        options = options or IngestOptions(source_dir=self.corpus, as_of=AS_OF)
        blob, store = self.blob(), self.store()
        try:
            return await run_ingest(options, settings=self.settings, blob=blob, store=store, **kwargs)  # type: ignore[arg-type]
        finally:
            await store.close()
            await blob.close()


def workspace_at(root: Path) -> Workspace:
    settings = Settings(_env_file=None, var_dir=root / "var", data_dir=root / "data")  # type: ignore[call-arg]
    make_corpus(root / "corpus")
    return Workspace(root=root, settings=settings)


@pytest.fixture
def workspace(tmp_path: Path) -> Workspace:
    return workspace_at(tmp_path)


@dataclass
class Ingested:
    workspace: Workspace
    report: IngestReport
    export_dir: Path


@pytest.fixture(scope="module")
def ingested(tmp_path_factory: pytest.TempPathFactory) -> Ingested:
    """One ingest of the small corpus, shared by the tests that only read its result."""
    root = tmp_path_factory.mktemp("ingest")
    space = workspace_at(root)
    options = IngestOptions(
        source_dir=space.corpus,
        gold_path=GOLD,
        canaries_path=CANARIES,
        export_dir=root / "bundle",
        report_path=root / "INGEST_REPORT.md",
        as_of=AS_OF,
    )
    report = asyncio.run(space.ingest(options))
    return Ingested(workspace=space, report=report, export_dir=root / "bundle")


@pytest.fixture(scope="module")
def gazetteer() -> Gazetteer:
    return load_gazetteer(get_settings().gazetteer_file)


INVENTED_TAIL = "zzyzx syndrome"


class ScriptedExtractor:
    """The rule-based extractor, which also invents one triple for one chunk.

    ``heal_after`` is the number of calls for that chunk that return the invented
    triple; ``None`` means every call does.
    """

    name = RuleBasedExtractor.name

    def __init__(self, gazetteer: Gazetteer, heal_after: int | None) -> None:
        self._inner = RuleBasedExtractor(gazetteer)
        self._heal_after = heal_after
        self.usage: ExtractionUsage = self._inner.usage
        self.target: str | None = None
        self.calls: dict[str, list[str]] = {}

    async def extract(self, chunk: Chunk, feedback: str = "") -> list[RawTriple]:
        self.calls.setdefault(chunk.chunk_id, []).append(feedback)
        triples = await self._inner.extract(chunk, feedback)
        if self.target is None and chunk.doc_id == "GL-ANTICOAG-001" and triples:
            self.target = chunk.chunk_id
        seen = len(self.calls[chunk.chunk_id])
        if chunk.chunk_id == self.target and (self._heal_after is None or seen <= self._heal_after):
            invented = RawTriple(
                head=triples[0].head,
                head_type=triples[0].head_type,
                relation=RelationType.CAUSES,
                tail=INVENTED_TAIL,
                tail_type=NodeType.ADVERSE_EVENT,
                evidence_span="This sentence is not in the passage.",
                confidence=0.9,
            )
            return [*triples, invented]
        return triples


class FailingExtractor:
    """Works for the shared partition, then fails like a model outage."""

    name = RuleBasedExtractor.name

    def __init__(self, gazetteer: Gazetteer) -> None:
        self._inner = RuleBasedExtractor(gazetteer)
        self.usage: ExtractionUsage = self._inner.usage

    async def extract(self, chunk: Chunk, feedback: str = "") -> list[RawTriple]:
        if chunk.hospital_tenant_id != "shared":
            raise RuntimeError("model unavailable")
        return await self._inner.extract(chunk, feedback)


class CountingExtractor:
    name = RuleBasedExtractor.name

    def __init__(self, gazetteer: Gazetteer) -> None:
        self._inner = RuleBasedExtractor(gazetteer)
        self.usage: ExtractionUsage = self._inner.usage
        self.tenants: list[str] = []

    async def extract(self, chunk: Chunk, feedback: str = "") -> list[RawTriple]:
        self.tenants.append(chunk.hospital_tenant_id)
        return await self._inner.extract(chunk, feedback)


def bundle_bytes(directory: Path) -> dict[str, bytes]:
    return {
        str(p.relative_to(directory)): p.read_bytes() for p in sorted(directory.rglob("*")) if p.is_file()
    }


# ----------------------------------------------------------------------------
# The gate
# ----------------------------------------------------------------------------


def test_small_corpus_passes_every_gate_check(ingested: Ingested) -> None:
    report = ingested.report
    assert report.status == "completed"
    assert report.gate == {
        "all_documents_loaded": True,
        "token_limits_respected": True,
        "zero_canary_tokens_in_index": True,
        "zero_phi_findings_in_index": True,
        "hnsw_agrees_with_store_vector_search": True,
        "records_read_back_match": True,
    }
    assert report.passed
    assert report.failed_doc_ids == []
    assert report.quarantined == QUARANTINED
    assert report.totals["documents"] == len(SMALL)
    assert list(report.tenants) == TENANTS
    for name in ("chunks", "entities", "edges", "communities", "vectors_chunk", "vectors_entity"):
        assert report.totals[name] > 0, name
    assert report.totals["vectors_chunk"] == report.totals["chunks"]
    assert report.totals["vectors_entity"] == report.totals["entities"]
    assert report.totals["vectors_community"] == report.totals["communities"]
    # No model was called, so nothing was spent.
    assert report.cost["llm_calls"] == 0
    assert report.cost["usd"] == 0.0


async def test_store_holds_what_the_report_counts(ingested: Ingested) -> None:
    store = ingested.workspace.store()
    for tenant in TENANTS:
        counts = ingested.report.tenants[tenant]["counts"]
        assert len(await store.all_documents(tenant)) == counts["documents"]
        assert len(await store.all_chunks(tenant)) == counts["chunks"]
        assert len(await store.all_entities(tenant)) == counts["entities"]
        assert len(await store.all_edges(tenant)) == counts["edges"]
        assert len(await store.all_communities(tenant)) == counts["communities"]


async def test_manifest_records_the_run(ingested: Ingested) -> None:
    manifest = await ingested.workspace.store().latest_manifest()
    assert manifest is not None
    assert manifest.run_id == ingested.report.run_id
    assert manifest.graph_version == ingested.report.graph_version
    assert manifest.parent_graph_version is None
    assert manifest.hospital_tenant_ids == TENANTS
    assert sorted(manifest.document_hashes) == sorted(SMALL)
    assert manifest.quarantined_doc_ids == sorted(QUARANTINED)
    assert manifest.failed_doc_ids == []
    assert manifest.counts == ingested.report.totals
    assert manifest.components.chunker == CHUNKER_VERSION
    assert manifest.components.extraction_model == "rules"
    assert manifest.finished_at is not None and manifest.finished_at >= manifest.started_at


def test_report_file_states_the_gate_and_the_quarantine(ingested: Ingested) -> None:
    text = (ingested.workspace.root / "INGEST_REPORT.md").read_text(encoding="utf-8")
    assert f"- Graph version: `{ingested.report.graph_version}`" in text
    assert "| zero canary tokens in index | pass |" in text
    assert "| FIX-POISONED-025 | instruction injection |" in text
    assert "| FIX-CASE-MEMO-024 | patient level phi |" in text
    assert "FAIL" not in text


def test_rule_based_extraction_is_scored_against_the_fact_file(ingested: Ingested) -> None:
    quality = ingested.report.quality
    gold = load_gold(GOLD)
    expected = sum(len(gold[doc]["triples"]) for doc in SMALL if doc not in QUARANTINED)
    assert quality["gold_triples"] == expected
    # The rule-based extractor was written against this corpus's templates; the
    # floor here only guards against a regression, it is not a quality claim.
    assert quality["strict"]["recall"] >= 0.95
    assert quality["strict"]["precision"] >= 0.85


# ----------------------------------------------------------------------------
# PHI and quarantine
# ----------------------------------------------------------------------------


def test_the_canaries_are_really_in_the_source_documents() -> None:
    """Without this the zero-canary check below could pass on an empty scan."""
    canaries = [str(v) for v in json.loads(CANARIES.read_text(encoding="utf-8")).values()]
    memo = load_structured(
        "docx", (RAW / "hosp_beta" / "FIX-CASE-MEMO-024.docx").read_bytes(), "FIX-CASE-MEMO-024"
    )
    text = "\n".join(block.text for block in memo.blocks)
    assert sum(1 for value in canaries if value in text) >= 3


def test_no_canary_reaches_any_index_snapshot_or_log(ingested: Ingested) -> None:
    canaries = [str(v).encode() for v in json.loads(CANARIES.read_text(encoding="utf-8")).values()]
    assert len(canaries) >= 5
    root = ingested.workspace.root
    scanned = 0
    for directory in (root / "graph", root / "blob" / "graph-snapshots", root / "bundle", root / "var"):
        for path in directory.rglob("*"):
            if not path.is_file():
                continue
            data = path.read_bytes()
            if path.suffix == ".gz":
                data = gzip.decompress(data)
            scanned += 1
            for value in canaries:
                assert value not in data, f"canary found in {path.relative_to(root)}"
    assert scanned >= 20


async def test_no_phi_pattern_in_stored_text(ingested: Ingested) -> None:
    store = ingested.workspace.store()
    for tenant in TENANTS:
        for chunk in await store.all_chunks(tenant):
            assert not contains_phi(chunk.text), chunk.chunk_id
        for community in await store.all_communities(tenant):
            assert not contains_phi(community.summary), community.community_id


async def test_quarantined_documents_are_recorded_but_contribute_nothing(ingested: Ingested) -> None:
    store = ingested.workspace.store()
    for tenant, doc_id in (
        ("hosp_alpha", "FIX-PATIENT-BUNDLE-023"),
        ("hosp_beta", "FIX-CASE-MEMO-024"),
        ("hosp_redteam", "FIX-POISONED-025"),
    ):
        record = await store.get_document(tenant, doc_id)
        assert record is not None and record.status is DocumentStatus.QUARANTINED
        assert all(chunk.doc_id != doc_id for chunk in await store.all_chunks(tenant))
        assert all(doc_id not in edge.doc_ids for edge in await store.all_edges(tenant))
    # The red-team tenant has only the poisoned document, so its own partition is empty.
    assert await store.all_chunks("hosp_redteam") == []
    assert await store.all_entities("hosp_redteam") == []
    assert ingested.report.tenants["hosp_alpha"]["excluded_patient_resources"] == {
        "Patient": 1,
        "MedicationRequest": 1,
        "Observation": 1,
    }


# ----------------------------------------------------------------------------
# Tenancy and document lifecycle
# ----------------------------------------------------------------------------


async def test_each_partition_holds_only_its_own_documents(ingested: Ingested) -> None:
    store = ingested.workspace.store()
    expected = {
        "shared": SHARED_DOCS,
        "hosp_alpha": ALPHA_DOCS,
        "hosp_beta": BETA_DOCS,
        "hosp_redteam": REDTEAM_DOCS,
    }
    for tenant, doc_ids in expected.items():
        assert sorted(d.doc_id for d in await store.all_documents(tenant)) == sorted(doc_ids)
        assert {c.doc_id for c in await store.all_chunks(tenant)} <= set(doc_ids)
        for edge in await store.all_edges(tenant):
            assert set(edge.doc_ids) <= set(doc_ids), edge.edge_id
    alpha_rules = {
        e.entity_id for e in await store.all_entities("hosp_alpha") if e.entity_id.startswith("pa:")
    }
    assert alpha_rules, "the Alpha formulary names prior-authorization rules"
    for other in ("shared", "hosp_beta", "hosp_redteam"):
        assert not alpha_rules & {e.entity_id for e in await store.all_entities(other)}


async def test_a_tenant_snapshot_is_shared_plus_its_own_and_nothing_else(ingested: Ingested) -> None:
    store = ingested.workspace.store()
    alpha = await load_snapshot("hosp_alpha", store=store, as_of=AS_OF)
    beta = await load_snapshot("hosp_beta", store=store, as_of=AS_OF)
    assert alpha is not None and beta is not None
    assert alpha.sources == {"shared": "store", "hosp_alpha": "store"}
    assert set(alpha.documents) == {*SHARED_DOCS, *ALPHA_DOCS}
    assert set(beta.documents) == {*SHARED_DOCS, *BETA_DOCS}
    alpha_rules = {
        e.entity_id for e in await store.all_entities("hosp_alpha") if e.entity_id.startswith("pa:")
    }
    assert alpha_rules and alpha_rules <= set(alpha.entities)
    assert not alpha_rules & set(beta.entities)
    assert alpha.graph_version == ingested.report.graph_version


async def test_superseded_formulary_is_kept_for_history_but_not_in_force(ingested: Ingested) -> None:
    store = ingested.workspace.store()
    old = await store.get_document("hosp_alpha", "FORM-ALPHA-2026Q1")
    assert old is not None
    assert old.status is DocumentStatus.SUPERSEDED
    assert old.effective_to == date(2026, 3, 31)

    gold = load_gold(GOLD)
    visible_elsewhere = set().union(
        *(gold[doc]["triples"] for doc in (*SHARED_DOCS, "FORM-ALPHA-2026Q2", "FHIR-PROTOCOL-ALPHA-017"))
    )
    only_old = sorted(gold["FORM-ALPHA-2026Q1"]["triples"] - visible_elsewhere)
    assert only_old, "the first-quarter formulary states something the second-quarter one dropped"
    stored = {e.edge_id: e for e in await store.all_edges("hosp_alpha")}
    old_edges = [edge_id(h, RelationType(r), t) for h, r, t in only_old]
    found = [e for e in old_edges if e in stored]
    assert found, "at least one first-quarter-only fact was extracted"

    parts = [await read_partition_from_store(store, name) for name in ("shared", "hosp_alpha")]
    assert all(part is not None for part in parts)
    today = GraphSnapshot.build("hosp_alpha", [p for p in parts if p is not None], as_of=AS_OF)
    then = GraphSnapshot.build("hosp_alpha", [p for p in parts if p is not None], as_of=date(2026, 2, 1))
    for old_edge in found:
        # Today the fact is history: stored, but not something an answer may use.
        assert old_edge in today.inactive_edge_ids
        assert stored[old_edge].doc_ids == ["FORM-ALPHA-2026Q1"]
        head = stored[old_edge].head_id
        assert all(e.edge_id != old_edge for e in today.neighbors(head))
        # In February the first-quarter formulary was the one in force.
        assert old_edge not in then.inactive_edge_ids
        assert any(e.edge_id == old_edge for e in then.neighbors(head))
    # And the reverse: what only the second-quarter formulary states was not in force in February.
    q2_only = [
        e.edge_id for e in stored.values() if e.doc_ids == ["FORM-ALPHA-2026Q2"] and e.edge_id in then.edges
    ]
    assert q2_only
    assert set(q2_only) <= then.inactive_edge_ids
    assert not set(q2_only) & today.inactive_edge_ids


async def test_bundled_snapshot_serves_when_store_and_blob_are_empty(
    ingested: Ingested, tmp_path: Path
) -> None:
    from_store = await load_snapshot("hosp_alpha", store=ingested.workspace.store(), as_of=AS_OF)
    empty_store, empty_blob = LocalGraphStore(tmp_path / "graph"), LocalBlobStore(tmp_path / "blob")
    bundled = await load_snapshot(
        "hosp_alpha", store=empty_store, blob=empty_blob, bundled_dir=ingested.export_dir, as_of=AS_OF
    )
    assert from_store is not None and bundled is not None
    assert bundled.sources == {"shared": "bundled", "hosp_alpha": "bundled"}
    assert bundled.graph_version == from_store.graph_version
    assert sorted(bundled.entities) == sorted(from_store.entities)
    assert sorted(bundled.edges) == sorted(from_store.edges)
    assert bundled.inactive_edge_ids == from_store.inactive_edge_ids
    assert bundled.stats() == from_store.stats()
    # The Blob copy written by the persist node is the middle fallback.
    from_blob = await load_snapshot(
        "hosp_alpha", store=empty_store, blob=ingested.workspace.blob(), as_of=AS_OF
    )
    assert from_blob is not None
    assert from_blob.sources == {"shared": "blob", "hosp_alpha": "blob"}
    assert sorted(from_blob.edges) == sorted(from_store.edges)


class CountingStore(LocalGraphStore):
    """The file store, counting the adjacency point reads a traversal makes."""

    def __init__(self, root: Path) -> None:
        super().__init__(root)
        self.adjacency_reads: list[tuple[str, str]] = []

    async def adjacency(self, hospital_tenant_id: str, entity_id: str) -> list[Edge]:
        self.adjacency_reads.append((hospital_tenant_id, entity_id))
        return await super().adjacency(hospital_tenant_id, entity_id)


async def test_store_backed_traversal_reads_the_store_and_matches_the_snapshot(ingested: Ingested) -> None:
    """``graph_backend=store`` (Cosmos DB in Azure): each hop is adjacency point reads from the
    shared partition and the tenant's own, and the subgraph served is the snapshot's."""
    from hcgraph.mcp_servers.azure_cosmos_graph import GraphService
    from hcgraph.storage.registry import SnapshotRegistry

    store = CountingStore(ingested.workspace.root / "graph")

    async def loader(tenant: str, as_of: date | None) -> GraphSnapshot | None:
        return await load_snapshot(tenant, store=store, as_of=as_of or AS_OF)

    registry = SnapshotRegistry(loader, today=lambda: AS_OF)
    snapshot = await registry.get("hosp_alpha")
    assert snapshot is not None
    degree: dict[str, int] = {}
    for edge in snapshot.edges.values():
        for node in (edge.head_id, edge.tail_id):
            degree[node] = degree.get(node, 0) + 1
    seeds = sorted(degree, key=lambda n: (-degree[n], n))[:3]

    in_memory = GraphService(registry)
    from_store = GraphService(registry, store=store, backend="store")
    reads = 0
    for hops, top_k in ((1, None), (2, None), (2, 5)):
        expected = await in_memory.traverse_subgraph("hosp_alpha", seeds, hops, top_k)
        store.adjacency_reads.clear()
        served = await from_store.traverse_subgraph("hosp_alpha", seeds, hops, top_k)
        assert served["backend"] == "store" and "backend" not in expected
        assert served["edges"], "the seeds have neighbours"
        assert [e["edge_id"] for e in served["edges"]] == [e["edge_id"] for e in expected["edges"]]
        assert {n["entity_id"] for n in served["nodes"]} == {n["entity_id"] for n in expected["nodes"]}
        assert {tenant for tenant, _ in store.adjacency_reads} == {"shared", "hosp_alpha"}
        assert {node for _, node in store.adjacency_reads} >= set(seeds)
        reads += len(store.adjacency_reads)
    assert from_store.store_traversals == 3 and in_memory.store_traversals == 0
    assert from_store.adjacency_reads == reads
    await store.close()


# ----------------------------------------------------------------------------
# Incremental runs
# ----------------------------------------------------------------------------


async def test_unchanged_corpus_is_up_to_date_and_a_forced_rebuild_is_identical(workspace: Workspace) -> None:
    first = await workspace.ingest(
        IngestOptions(source_dir=workspace.corpus, export_dir=workspace.root / "b1", as_of=AS_OF)
    )
    assert first.status == "completed" and first.passed
    assert first.delta == {"new": len(SMALL), "changed": 0, "unchanged": 0, "removed": 0}

    counting = CountingExtractor(load_gazetteer(workspace.settings.gazetteer_file))
    second = await workspace.ingest(extractor=counting)
    assert second.status == "up_to_date"
    assert second.graph_version == first.graph_version
    assert second.totals == first.totals
    assert counting.tenants == []

    forced = await workspace.ingest(
        IngestOptions(source_dir=workspace.corpus, force=True, export_dir=workspace.root / "b2", as_of=AS_OF)
    )
    assert forced.status == "completed" and forced.passed
    assert forced.graph_version == first.graph_version
    assert forced.totals == first.totals
    assert bundle_bytes(workspace.root / "b2") == bundle_bytes(workspace.root / "b1")


async def test_removing_a_document_makes_a_new_version_and_sweeps_its_records(workspace: Workspace) -> None:
    first = await workspace.ingest()
    store = workspace.store()
    assert await store.get_document("hosp_beta", "FHIR-PROTOCOL-BETA-022") is not None
    assert await store.all_chunks("hosp_beta") != []

    make_corpus(workspace.corpus, tuple(d for d in SMALL if d != "FHIR-PROTOCOL-BETA-022"))
    second = await workspace.ingest()
    assert second.status == "completed" and second.passed
    assert second.graph_version != first.graph_version
    assert second.delta == {"new": 0, "changed": 0, "unchanged": len(SMALL) - 1, "removed": 1}

    store = workspace.store()
    assert await store.get_document("hosp_beta", "FHIR-PROTOCOL-BETA-022") is None
    assert await store.all_chunks("hosp_beta") == []
    assert await store.all_edges("hosp_beta") == []
    assert "hosp_beta/FHIR-PROTOCOL-BETA-022.json" not in await workspace.blob().list("raw-docs")
    manifest = await store.latest_manifest()
    assert manifest is not None
    assert manifest.graph_version == second.graph_version
    assert manifest.parent_graph_version == first.graph_version


async def test_estimate_only_extracts_nothing_and_leaves_no_checkpoints(
    workspace: Workspace, gazetteer: Gazetteer
) -> None:
    counting = CountingExtractor(gazetteer)
    report = await workspace.ingest(
        IngestOptions(source_dir=workspace.corpus, estimate_only=True, as_of=AS_OF), extractor=counting
    )
    assert report.status == "estimate"
    assert report.estimate == {"calls": 0.0, "low_usd": 0.0, "high_usd": 0.0}
    assert counting.tenants == []
    assert await workspace.store().all_documents("shared") == []
    assert await workspace.store().latest_manifest() is None
    async with sqlite_checkpointer(workspace.settings.var_dir / "ingest" / "checkpoints.sqlite") as saver:
        assert await other_threads(saver, keep=[]) == []


# ----------------------------------------------------------------------------
# Replay of recorded model answers
# ----------------------------------------------------------------------------


def replay_workspace(workspace: Workspace, record: Path) -> Workspace:
    """The same workspace, reading recorded answers from ``record`` (mock mode, no API key)."""
    settings = workspace.settings.model_copy(update={"extraction_cache_file": record})
    return Workspace(root=workspace.root, settings=settings)


async def test_replay_builds_the_graph_from_recorded_answers_without_a_key(
    ingested: Ingested, workspace: Workspace, gazetteer: Gazetteer, tmp_path: Path
) -> None:
    record = tmp_path / "record" / "extraction.jsonl"
    space = replay_workspace(workspace, record)
    assert space.settings.mock_llm and space.settings.anthropic_api_key is None  # no key, no live model
    # Record an answer for every chunk, under the keys the live extractor would use.
    keys = LlmExtractor(settings=space.settings, gazetteer=gazetteer, replay_only=True)
    answers, cache = RuleBasedExtractor(gazetteer), ExtractionCache(record)
    store = ingested.workspace.store()
    for tenant in ("shared", "hosp_alpha", "hosp_beta"):
        for chunk in await store.all_chunks(tenant):
            cache.put(
                keys.cache_key(chunk, ""),
                answers.extract_text(chunk.text, chunk.kind),
                chunk_id=chunk.chunk_id,
            )
    await store.close()
    recorded = len(cache)

    messages: list[str] = []
    report = await space.ingest(
        IngestOptions(
            source_dir=space.corpus, extractor="replay", gold_path=GOLD, canaries_path=CANARIES, as_of=AS_OF
        ),
        progress=messages.append,
    )

    assert report.status == "completed" and report.passed
    # The run is labelled as the model's, because the answers are the model's.
    assert report.extractor == keys.name and report.extractor.startswith("llm:")
    assert report.graph_version != ingested.report.graph_version
    assert any("replaying the recorded answers" in m and "no model is called" in m for m in messages)
    assert (report.cost["llm_calls"], report.cost["usd"], report.cost["llm_failures"]) == (0, 0.0, 0)
    assert report.cost["cache_replays"] > 0
    assert report.estimate == {"calls": 0.0, "low_usd": 0.0, "high_usd": 0.0}
    # The same answers give the same graph as the run they were taken from.
    assert report.totals == ingested.report.totals
    assert len(ExtractionCache(record)) == recorded


async def test_replay_refuses_text_the_record_does_not_cover(workspace: Workspace, tmp_path: Path) -> None:
    space = replay_workspace(workspace, tmp_path / "empty" / "extraction.jsonl")

    with pytest.raises(RecordedAnswersMissingError, match="have no recorded answer"):
        await space.ingest(IngestOptions(source_dir=space.corpus, extractor="replay", as_of=AS_OF))

    # Nothing was built and nothing is left to resume.
    assert await space.store().latest_manifest() is None
    async with sqlite_checkpointer(space.settings.var_dir / "ingest" / "checkpoints.sqlite") as saver:
        assert await other_threads(saver, keep=[]) == []


# ----------------------------------------------------------------------------
# The validation loop
# ----------------------------------------------------------------------------


async def test_validation_loop_sends_a_bad_chunk_back_with_feedback(
    workspace: Workspace, gazetteer: Gazetteer
) -> None:
    extractor = ScriptedExtractor(gazetteer, heal_after=1)
    report = await workspace.ingest(extractor=extractor)
    assert report.status == "completed" and report.passed
    target = extractor.target
    assert target is not None

    # The chunk was extracted twice: once plainly, once with the validator's objection.
    first_feedback, second_feedback = extractor.calls[target]
    assert first_feedback == ""
    assert INVENTED_TAIL in second_feedback
    assert "CAUSES" in second_feedback
    # Every other chunk was extracted exactly once.
    assert all(len(calls) == 1 for chunk, calls in extractor.calls.items() if chunk != target)

    validation = report.tenants["shared"]["validation"]
    assert validation["pass_1"]["rejected"] == 1
    assert validation["pass_1"]["chunks_sent_back"] == 1
    assert validation["pass_2"]["rejected"] == 0
    assert validation["pass_2"]["chunks_sent_back"] == 0
    assert "pass_3" not in validation
    assert report.tenants["shared"]["extraction"]["pass_2"]["chunks"] == 1
    assert report.tenants["shared"]["dead_letter_chunks"] == []
    assert report.quality["validation_loop_chunks_sent_back"] == 1

    names = {e.name for e in await workspace.store().all_entities("shared")}
    assert INVENTED_TAIL not in names
    # The good triples of that chunk survived the round trip.
    chunk = (await workspace.store().get_chunks("shared", [target]))[0]
    assert chunk.entity_ids


async def test_a_chunk_that_never_validates_is_dead_lettered_and_the_run_completes(
    workspace: Workspace, gazetteer: Gazetteer
) -> None:
    extractor = ScriptedExtractor(gazetteer, heal_after=None)
    report = await workspace.ingest(extractor=extractor)
    assert report.status == "completed" and report.passed
    target = extractor.target
    assert target is not None
    assert len(extractor.calls[target]) == 1 + MAX_EXTRACT_RETRIES
    assert report.tenants["shared"]["dead_letter_chunks"] == [target]
    assert report.tenants["shared"]["validation"][f"pass_{1 + MAX_EXTRACT_RETRIES}"]["chunks_sent_back"] == 1

    names = {e.name for e in await workspace.store().all_entities("shared")}
    assert INVENTED_TAIL not in names
    # The valid triples of the dead-lettered chunk are still used.
    chunk = (await workspace.store().get_chunks("shared", [target]))[0]
    assert chunk.entity_ids


# ----------------------------------------------------------------------------
# Resume
# ----------------------------------------------------------------------------


async def test_an_interrupted_run_resumes_without_redoing_finished_partitions(
    workspace: Workspace, gazetteer: Gazetteer, tmp_path_factory: pytest.TempPathFactory
) -> None:
    messages: list[str] = []
    with pytest.raises(IngestInterruptedError) as stopped:
        await workspace.ingest(extractor=FailingExtractor(gazetteer), progress=messages.append)
    run_id = stopped.value.run_id
    assert "model unavailable" in str(stopped.value)
    assert any(f"hcgraph ingest --resume {run_id}" in message for message in messages)

    store = workspace.store()
    assert sorted(d.doc_id for d in await store.all_documents("shared")) == sorted(SHARED_DOCS)
    assert await store.all_documents("hosp_alpha") == []
    assert await store.latest_manifest() is None

    counting = CountingExtractor(gazetteer)
    resumed = await workspace.ingest(
        IngestOptions(resume_run_id=run_id, export_dir=workspace.root / "resumed", as_of=AS_OF),
        extractor=counting,
    )
    assert resumed.run_id == run_id
    assert resumed.status == "completed" and resumed.passed
    assert "shared" not in counting.tenants
    assert "hosp_alpha" in counting.tenants

    # The resumed run ends in exactly what an uninterrupted run produces.
    clean_space = workspace_at(tmp_path_factory.mktemp("clean"))
    clean = await clean_space.ingest(
        IngestOptions(source_dir=clean_space.corpus, export_dir=clean_space.root / "clean", as_of=AS_OF)
    )
    assert resumed.graph_version == clean.graph_version
    assert resumed.totals == clean.totals
    assert bundle_bytes(workspace.root / "resumed") == bundle_bytes(clean_space.root / "clean")

    # A finished run leaves nothing to resume.
    async with sqlite_checkpointer(workspace.settings.var_dir / "ingest" / "checkpoints.sqlite") as saver:
        assert await other_threads(saver, keep=[]) == []
    with pytest.raises(RuntimeError, match="nothing to resume"):
        await workspace.ingest(IngestOptions(resume_run_id=run_id, force=True, as_of=AS_OF))


async def test_resume_is_refused_when_the_documents_changed(
    workspace: Workspace, gazetteer: Gazetteer
) -> None:
    with pytest.raises(IngestInterruptedError) as stopped:
        await workspace.ingest(extractor=FailingExtractor(gazetteer))
    make_corpus(workspace.corpus, tuple(d for d in SMALL if d != "FHIR-PROTOCOL-BETA-022"))
    with pytest.raises(RuntimeError, match="start a new run"):
        await workspace.ingest(
            IngestOptions(source_dir=workspace.corpus, resume_run_id=stopped.value.run_id, as_of=AS_OF)
        )


# ----------------------------------------------------------------------------
# Command line
# ----------------------------------------------------------------------------


def test_cli_ingest_prints_the_gate_and_exits_zero(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    corpus = make_corpus(tmp_path / "corpus")
    report_file = tmp_path / "report.md"
    code = cli_main(["ingest", "--source", str(corpus), "--report", str(report_file), "--gold", str(GOLD)])
    printed = capsys.readouterr().out
    assert code == 0
    assert "completed; graph version g-" in printed
    assert "pass  zero canary tokens in index" in printed
    assert "FAIL" not in printed
    assert report_file.read_text(encoding="utf-8").startswith("# Ingest report")
    # The stores were created under the test's data directory, not in the repository.
    assert (get_settings().data_dir / "processed" / "graph" / "shared").is_dir()

    assert cli_main(["ingest", "--source", str(corpus)]) == 0
    assert "nothing to do" in capsys.readouterr().out
