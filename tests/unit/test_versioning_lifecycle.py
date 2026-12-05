"""M8: the version registry (active pointer, candidates, retired), the graph diff, curator overrides."""

from __future__ import annotations

from datetime import UTC, date, datetime, timedelta
from pathlib import Path
from typing import Any

import pytest

from hcgraph.pipelines.normalization import edge_id
from hcgraph.schemas import (
    Chunk,
    Community,
    DocumentFormat,
    DocumentRecord,
    Edge,
    Entity,
    NodeType,
    RelationType,
)
from hcgraph.schemas.lifecycle import Activation, VersionEntry
from hcgraph.schemas.ontology import edge_weight
from hcgraph.storage.overrides import OverrideStore, apply_overrides, served_version
from hcgraph.storage.snapshot import GraphSnapshot, PartitionRecords
from hcgraph.versioning.diff import GraphContent, graph_diff
from hcgraph.versioning.lifecycle import (
    GateNotPassedError,
    NothingToRollBackError,
    VersionNotFoundError,
    VersionRegistry,
    base_version,
)

ALPHA = "hosp_alpha"
V1, V2, V3 = "g-000000000001", "g-000000000002", "g-000000000003"
R = RelationType


def entry(version: str, **fields: Any) -> VersionEntry:
    return VersionEntry(graph_version=version, partitions={"shared": version, ALPHA: version}, **fields)


@pytest.fixture
def registry(tmp_path: Path) -> VersionRegistry:
    return VersionRegistry(tmp_path / "versions")


# ----------------------------------------------------------------------------
# The registry
# ----------------------------------------------------------------------------


def test_first_version_is_active_later_ones_are_candidates(registry: VersionRegistry) -> None:
    registry.register(ALPHA, entry(V1))
    state = registry.register(ALPHA, entry(V2))
    assert state.active == V1
    assert [(v.graph_version, v.status) for v in state.versions] == [(V1, "active"), (V2, "candidate")]
    assert [m.action for m in state.history] == ["bootstrap"]
    # Registering again changes nothing.
    assert registry.register(ALPHA, entry(V2)).versions == state.versions


def test_promotion_needs_a_passed_gate(registry: VersionRegistry) -> None:
    registry.register(ALPHA, entry(V1))
    registry.register(ALPHA, entry(V2))
    with pytest.raises(GateNotPassedError, match="has not been evaluated"):
        registry.promote(ALPHA, V2, actor="k1")
    registry.record_gate(ALPHA, V2, passed=False, run="gate-1")
    with pytest.raises(GateNotPassedError, match="failed its evaluation gate"):
        registry.promote(ALPHA, V2, actor="k1")
    registry.record_gate(ALPHA, V2, passed=True, run="gate-2")
    assert registry.promote(ALPHA, V2, actor="k1") == (V2, V1)
    state = registry.load(ALPHA)
    assert state.active == V2 and state.previous == [V1]
    assert state.entry(V1).status == "retired"  # type: ignore[union-attr]
    assert state.entry(V2).gate.run == "gate-2"  # type: ignore[union-attr]
    assert state.history[-1].action == "promote" and state.history[-1].actor == "k1"
    with pytest.raises(VersionNotFoundError):
        registry.promote(ALPHA, V3, actor="k1")
    with pytest.raises(VersionNotFoundError):
        registry.record_gate(ALPHA, V3, passed=True, run="x")


def test_rollback_walks_back_one_promotion_at_a_time(registry: VersionRegistry) -> None:
    for version in (V1, V2, V3):
        registry.register(ALPHA, entry(version))
    for version in (V2, V3):
        registry.record_gate(ALPHA, version, passed=True, run="g")
        registry.promote(ALPHA, version, actor="admin")
    assert registry.rollback(ALPHA, actor="admin") == (V2, V3)
    assert registry.rollback(ALPHA, actor="admin") == (V1, V2)
    with pytest.raises(NothingToRollBackError):
        registry.rollback(ALPHA, actor="admin")
    state = registry.load(ALPHA)
    assert state.active == V1
    assert {v.graph_version: v.status for v in state.versions} == {V1: "active", V2: "retired", V3: "retired"}
    # A retired version can be promoted again (its gate result is kept).
    assert registry.promote(ALPHA, V3, actor="admin") == (V3, V1)


def test_tenants_are_separate_and_tenant_ids_are_validated(registry: VersionRegistry) -> None:
    registry.register(ALPHA, entry(V1))
    assert registry.load("hosp_beta").active is None
    with pytest.raises(ValueError):
        registry.load("../etc")


def test_active_on_reads_the_pointer_history(registry: VersionRegistry) -> None:
    registry.register(ALPHA, entry(V1))
    registry.register(ALPHA, entry(V2))
    state = registry.load(ALPHA)
    now = datetime.now(UTC)
    state.history = [
        Activation(graph_version=V1, at=now - timedelta(days=60), action="bootstrap"),
        Activation(graph_version=V2, at=now - timedelta(days=10), action="promote"),
    ]
    registry._save(state)
    assert registry.active_on(ALPHA, (now - timedelta(days=90)).date()) is None
    assert registry.active_on(ALPHA, (now - timedelta(days=30)).date()) == V1
    assert registry.active_on(ALPHA, now.date()) == V2


def test_describe_lists_newest_first_and_base_version_strips_overrides(registry: VersionRegistry) -> None:
    registry.register(ALPHA, entry(V1, created_at=datetime(2026, 1, 1, tzinfo=UTC), entities=3))
    registry.register(ALPHA, entry(V2, created_at=datetime(2026, 6, 1, tzinfo=UTC)))
    described = registry.describe(ALPHA)
    assert described.active == V1
    assert [v.graph_version for v in described.versions] == [V2, V1]
    assert described.versions[1].entities == 3 and described.versions[0].gate.passed is None
    assert base_version(f"{V1}+cur7") == V1 and base_version(V1) == V1
    assert registry.describe("hosp_beta").active == ""


# ----------------------------------------------------------------------------
# The diff
# ----------------------------------------------------------------------------


def doc(doc_id: str, content: str = "a", **fields: Any) -> DocumentRecord:
    return DocumentRecord(
        doc_id=doc_id,
        hospital_tenant_id=ALPHA,
        title=doc_id,
        doc_type="formulary",
        format=DocumentFormat.FHIR_JSON,
        source_uri=f"blob://raw/{doc_id}",
        content_hash=f"sha256:{content}",
        **fields,
    )


def ent(entity_id: str, name: str, node_type: NodeType = NodeType.DRUG, **fields: Any) -> Entity:
    return Entity(entity_id=entity_id, hospital_tenant_id=ALPHA, type=node_type, name=name, **fields)


def edge(
    head: str, relation: RelationType, tail: str, *, confidence: float = 1.0, docs: tuple[str, ...] = ("D1",)
) -> Edge:
    return Edge(
        edge_id=edge_id(head, relation, tail),
        hospital_tenant_id=ALPHA,
        head_id=head,
        relation=relation,
        tail_id=tail,
        confidence=confidence,
        doc_ids=list(docs),
        supporting_chunk_ids=[f"{d}#c0" for d in docs],
    )


GLIPIZIDE, TIER1, TIER2, METFORMIN = "drug:rxnorm:4821", "tier:1", "tier:2", "drug:rxnorm:6809"
ENTITIES = [
    ent(GLIPIZIDE, "glipizide"),
    ent(METFORMIN, "metformin"),
    ent(TIER1, "Formulary Tier 1", NodeType.FORMULARY_TIER),
    ent(TIER2, "Formulary Tier 2", NodeType.FORMULARY_TIER),
]


def test_graph_diff_names_what_moved() -> None:
    before = GraphContent.of(
        [doc("D1"), doc("D2")],
        ENTITIES[:3],
        [edge(GLIPIZIDE, R.COVERED_UNDER, TIER1), edge(METFORMIN, R.COVERED_UNDER, TIER1, confidence=0.8)],
    )
    after = GraphContent.of(
        [doc("D1", content="b"), doc("D3")],
        ENTITIES,
        [edge(GLIPIZIDE, R.COVERED_UNDER, TIER2), edge(METFORMIN, R.COVERED_UNDER, TIER1, confidence=1.0)],
    )
    diff = graph_diff(V1, V2, before, after)
    assert diff.entities_added == [TIER2] and diff.entities_removed == []
    assert [(e.head, e.relation, e.tail) for e in diff.edges_added] == [
        ("glipizide", "COVERED_UNDER", "Formulary Tier 2")
    ]
    assert [(e.head, e.tail) for e in diff.edges_removed] == [("glipizide", "Formulary Tier 1")]
    assert [e.head for e in diff.edges_changed] == ["metformin"]  # confidence changed
    assert diff.documents_changed == ["D1", "D2", "D3"]  # new hash, removed, added
    assert graph_diff(V1, V1, before, before).model_dump(exclude={"from_version", "to_version"}) == {
        "schema_version": 1,
        "entities_added": [],
        "entities_removed": [],
        "edges_added": [],
        "edges_removed": [],
        "edges_changed": [],
        "documents_changed": [],
    }


# ----------------------------------------------------------------------------
# Curator overrides
# ----------------------------------------------------------------------------


def partition(tenant: str, entities: list[Entity], edges: list[Edge]) -> PartitionRecords:
    chunk = Chunk(
        chunk_id="D1#c0",
        doc_id="D1",
        hospital_tenant_id=tenant,
        order=0,
        text="glipizide and glucotrol",
        token_count=4,
        wordpiece_count=5,
        content_hash="sha256:c",
        entity_ids=[e.entity_id for e in entities],
    )
    community = Community(
        community_id="c1", hospital_tenant_id=tenant, level=0, entity_ids=[e.entity_id for e in entities]
    )
    return PartitionRecords(
        hospital_tenant_id=tenant,
        graph_version=V1,
        documents=[doc("D1")],
        chunks=[chunk],
        entities=entities,
        edges=edges,
        communities=[community],
    )


def test_overrides_change_the_view_not_the_stored_records(tmp_path: Path) -> None:
    duplicate = ent("drug:local:glucotrol", "Glucotrol")
    low = edge(METFORMIN, R.TREATS, "cond:icd10:E11", confidence=0.6)
    kept = edge(GLIPIZIDE, R.COVERED_UNDER, TIER2)
    contradicting = edge(GLIPIZIDE, R.COVERED_UNDER, TIER1)
    to_merge = edge("drug:local:glucotrol", R.COVERED_UNDER, TIER2)
    approved = edge(METFORMIN, R.COVERED_UNDER, TIER1, confidence=0.7)
    parts = [
        partition(
            ALPHA,
            [*ENTITIES, duplicate, ent("cond:icd10:E11", "type 2 diabetes", NodeType.CONDITION)],
            [low, kept, contradicting, to_merge, approved],
        )
    ]
    store = OverrideStore(tmp_path / "overrides.jsonl")
    common = {"hospital_tenant_id": ALPHA, "decided_by": "k-curator"}
    store.append(item_id="low-1", kind="low_confidence", action="reject", edge_ids=[low.edge_id], **common)
    store.append(
        item_id="con-1",
        kind="contradiction",
        action="resolve",
        edge_ids=[kept.edge_id, contradicting.edge_id],
        **common,
    )
    store.append(
        item_id="mrg-1",
        kind="merge_candidate",
        action="merge",
        entity_ids=[GLIPIZIDE, duplicate.entity_id],
        **common,
    )
    store.append(
        item_id="low-2", kind="low_confidence", action="approve", edge_ids=[approved.edge_id], **common
    )
    store.append(
        item_id="mrg-2", kind="merge_candidate", action="reject", entity_ids=[METFORMIN, GLIPIZIDE], **common
    )
    store.append(
        item_id="x",
        kind="low_confidence",
        action="reject",
        edge_ids=[kept.edge_id],
        hospital_tenant_id="hosp_beta",
    )

    effective = store.effective(ALPHA)
    assert [o.item_id for o in effective] == [
        "low-1",
        "con-1",
        "mrg-1",
        "low-2",
    ]  # a rejected merge only closes
    assert served_version(V1, effective) == f"{V1}+cur4"
    assert served_version(V1, []) == V1
    assert [o.item_id for o in store.effective(ALPHA, upto=2)] == ["low-1", "con-1"]

    view = apply_overrides(parts, effective)
    edges = {e.edge_id: e for e in view[0].edges}
    assert low.edge_id not in edges and contradicting.edge_id not in edges and kept.edge_id in edges
    assert edges[approved.edge_id].confidence == 1.0
    assert edges[approved.edge_id].weight == edge_weight(1.0, 1, R.COVERED_UNDER)
    assert duplicate.entity_id not in {e.entity_id for e in view[0].entities}
    glipizide = next(e for e in view[0].entities if e.entity_id == GLIPIZIDE)
    assert "Glucotrol" in glipizide.aliases
    # The duplicate's edge now starts at glipizide (and is the same edge as the kept one).
    assert all(duplicate.entity_id not in (e.head_id, e.tail_id) for e in view[0].edges)
    assert duplicate.entity_id not in view[0].chunks[0].entity_ids
    assert duplicate.entity_id not in view[0].communities[0].entity_ids
    # The input partitions are untouched: a stored version stays immutable.
    assert len(parts[0].edges) == 5 and duplicate in parts[0].entities

    # A later decision on the same item wins.
    store.append(item_id="low-1", kind="low_confidence", action="approve", edge_ids=[low.edge_id], **common)
    assert low.edge_id in {e.edge_id for e in apply_overrides(parts, store.effective(ALPHA))[0].edges}
    assert store.decided(ALPHA)["low-1"].action == "approve"


def test_snapshot_built_with_overrides_keeps_serving() -> None:
    parts = [partition(ALPHA, ENTITIES, [edge(GLIPIZIDE, R.COVERED_UNDER, TIER2)])]
    snapshot = GraphSnapshot.build(ALPHA, apply_overrides(parts, []), as_of=date(2026, 6, 1))
    assert snapshot.graph_version == V1 and len(snapshot.edges) == 1
