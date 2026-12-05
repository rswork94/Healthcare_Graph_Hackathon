"""M8 gate: graph versions, promotion behind the evaluation gate, rollback, and answer replay.

The scenario is the case study's "a formulary changes mid-quarter": Alpha moves
glipizide from Tier 1 to Tier 2 in its FHIR formulary. Only that document is changed
and re-ingested (rule-based extractor and hashed vectors: no model, no cost). The new
graph version waits as a candidate, the diff shows the one fact that moved, promotion
is refused until the evaluation gate passes, the answer changes once it is promoted,
and a rollback brings the old answer back.
"""

from __future__ import annotations

import asyncio
import json
from collections.abc import Iterator
from dataclasses import dataclass
from pathlib import Path

import pytest
from test_ingest import AS_OF, make_corpus

from hcgraph.config import FeatureFlags, Settings, load_flags, load_hyperparameters
from hcgraph.graph.engine import QueryEngine
from hcgraph.improvement.gate import graph_gate
from hcgraph.improvement.replay import parse_served, replay_trace
from hcgraph.pipelines.ingest import IngestOptions, IngestReport, run_ingest
from hcgraph.schemas import QueryRequest
from hcgraph.security import Principal, Role
from hcgraph.storage.factory import build_blob_store, build_graph_store
from hcgraph.versioning.lifecycle import GateNotPassedError, VersionRegistry

TENANT = "hosp_alpha"
FORMULARY = "FHIR-FORM-ALPHA-013"
CORPUS = ("GL-ANTICOAG-001", FORMULARY)
QUESTION = "Which formulary tier is glipizide on at Alpha?"
VIEWER = Principal(key_id="k-viewer", hospital_tenant_id=TENANT, role=Role.VIEWER)


def set_tier(corpus: Path, drug: str, tier: str) -> None:
    path = corpus / "hosp_alpha" / f"{FORMULARY}.json"
    bundle = json.loads(path.read_text(encoding="utf-8"))
    for entry in bundle["entry"]:
        resource = entry["resource"]
        if resource.get("id") == f"formulary-item-{drug}":
            for extension in resource["extension"]:
                if extension["url"].endswith("usdf-DrugTierID-extension"):
                    extension["valueCodeableConcept"]["text"] = tier
    path.write_text(json.dumps(bundle, indent=2), encoding="utf-8")


@dataclass
class Scenario:
    root: Path
    settings: Settings

    @property
    def corpus(self) -> Path:
        return self.root / "corpus"

    async def ingest(self) -> IngestReport:
        blob, store = build_blob_store(self.settings), build_graph_store(self.settings)
        try:
            return await run_ingest(
                IngestOptions(source_dir=self.corpus, as_of=AS_OF, extractor="rules"),
                settings=self.settings,
                blob=blob,
                store=store,
            )
        finally:
            await store.close()
            await blob.close()

    def engine(self) -> QueryEngine:
        flags = FeatureFlags(values={**load_flags().values, "graph_promotion": True, "curation": True})
        return QueryEngine(self.settings, load_hyperparameters(), flags, run_background=False)


@pytest.fixture
def scenario(tmp_path: Path) -> Iterator[Scenario]:
    settings = Settings(  # type: ignore[call-arg]
        _env_file=None,
        var_dir=tmp_path / "var",
        data_dir=tmp_path / "data",
        # No bundled snapshot to fall back on: only what this test ingests exists.
        snapshot_dir=tmp_path / "no-snapshot",
    )
    make_corpus(tmp_path / "corpus", CORPUS)
    yield Scenario(root=tmp_path, settings=settings)


async def ask(engine: QueryEngine) -> tuple[str, str, str]:
    engine.snapshots.invalidate(TENANT)
    response = await engine.answer(VIEWER, QueryRequest(query=QUESTION))
    return response.answer.casefold(), response.provenance.graph_version, response.trace_id


def tier_stated(answer: str) -> str:
    one, two = "tier 1" in answer, "tier 2" in answer
    assert one != two, f"expected exactly one tier in the answer: {answer[:400]}"
    return "Tier 1" if one else "Tier 2"


def test_formulary_change_mid_quarter(scenario: Scenario) -> None:
    async def run() -> None:
        first = await scenario.ingest()
        engine = scenario.engine()
        await engine.start([TENANT])
        try:
            answer, served, _ = await ask(engine)
            assert tier_stated(answer) == "Tier 1" and served == first.graph_version
            registry = engine.lifecycle.registry
            assert registry.load(TENANT).active == first.graph_version  # bootstrapped from what is served

            # The formulary changes: only its chunks are embedded again.
            set_tier(scenario.corpus, "glipizide", "Tier 2")
            second = await scenario.ingest()
            assert second.graph_version != first.graph_version
            assert second.cost["embeddings_reused"] > second.cost["embeddings_computed"] > 0

            # The new version is a candidate; users are still served the active one.
            state = await engine.lifecycle.sync(TENANT)
            assert state.entry(second.graph_version).status == "candidate"  # type: ignore[union-attr]
            answer, served, _ = await ask(engine)
            assert tier_stated(answer) == "Tier 1" and served == first.graph_version

            # The diff names the one fact that moved and the document that moved it.
            diff = await engine.lifecycle.diff(TENANT, first.graph_version, second.graph_version)
            moved = {(e.head, e.relation, e.tail) for e in diff.edges_added}
            gone = {(e.head, e.relation, e.tail) for e in diff.edges_removed}
            assert ("glipizide", "COVERED_UNDER", "Formulary Tier 2") in moved
            assert ("glipizide", "COVERED_UNDER", "Formulary Tier 1") in gone
            assert len(moved) == len(gone) == 1
            assert diff.documents_changed == [FORMULARY]

            # Promotion waits for the evaluation gate.
            with pytest.raises(GateNotPassedError):
                registry.promote(TENANT, second.graph_version, actor="test")
            verdict = await graph_gate(scenario.settings, TENANT, second.graph_version, limit=4)
            assert verdict["passed"], verdict["decision"]
            assert registry.load(TENANT).entry(second.graph_version).gate.run == verdict["name"]  # type: ignore[union-attr]

            active, previous = registry.promote(TENANT, second.graph_version, actor="test")
            assert (active, previous) == (second.graph_version, first.graph_version)
            answer, served, promoted_trace = await ask(engine)
            assert tier_stated(answer) == "Tier 2" and served == second.graph_version

            # Rollback: one step, the old answer is back; cache entries of either version never mix.
            active, previous = registry.rollback(TENANT, actor="test")
            assert (active, previous) == (first.graph_version, second.graph_version)
            answer, served, _ = await ask(engine)
            assert tier_stated(answer) == "Tier 1" and served == first.graph_version
            assert registry.load(TENANT).entry(second.graph_version).status == "retired"  # type: ignore[union-attr]

            # Replay of the answer given while the new version was active rebuilds it exactly,
            # although the tenant is now served the old version again.
            await engine.observability.flush()
            trace = await engine.telemetry.get_trace(promoted_trace)
            assert trace is not None and parse_served(trace.versions.graph) == (second.graph_version, 0)
            outcome = await replay_trace(scenario.settings, trace, VIEWER)
            assert outcome.same_context is True and outcome.same_prompt is True, outcome.notes
            assert tier_stated(outcome.response.answer.casefold()) == "Tier 2"
        finally:
            await engine.close()

    asyncio.run(run())


def test_registry_survives_a_restart(scenario: Scenario) -> None:
    """The pointer is state on disk: a new engine serves what the last one was told to serve."""

    async def run() -> None:
        first = await scenario.ingest()
        set_tier(scenario.corpus, "glipizide", "Tier 2")
        second = await scenario.ingest()
        registry = VersionRegistry(scenario.settings.var_dir / "versions")
        engine = scenario.engine()
        await engine.start([TENANT])
        try:
            # The store holds the second version, but the registry was bootstrapped with it
            # (nothing was active), so register the first one and point at it explicitly.
            state = await engine.lifecycle.sync(TENANT)
            assert state.active == second.graph_version
            assert state.entry(first.graph_version) is not None
            registry.record_gate(TENANT, first.graph_version, passed=True, run="manual")
            registry.promote(TENANT, first.graph_version, actor="test")
        finally:
            await engine.close()
        restarted = scenario.engine()
        await restarted.start([TENANT])
        try:
            answer, served, _ = await ask(restarted)
            assert tier_stated(answer) == "Tier 1" and served == first.graph_version
        finally:
            await restarted.close()

    asyncio.run(run())
