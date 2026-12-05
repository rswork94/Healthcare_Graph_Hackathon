"""M9: the curation queue finds low-confidence edges, near-duplicate entities and contradicting tiers."""

from __future__ import annotations

from datetime import date
from pathlib import Path
from typing import Any

import pytest

from hcgraph.curation.queue import (
    MERGE_SIMILARITY,
    InvalidActionError,
    UnknownItemError,
    build_queue,
    contradictions,
    find,
    low_confidence,
    merge_candidates,
    validate,
)
from hcgraph.pipelines.normalization import edge_id
from hcgraph.schemas import (
    DocumentFormat,
    DocumentRecord,
    DocumentStatus,
    Edge,
    Entity,
    NodeType,
    RelationType,
)
from hcgraph.storage.overrides import OverrideStore, apply_overrides
from hcgraph.storage.snapshot import GraphSnapshot, PartitionRecords

ALPHA, SHARED = "hosp_alpha", "shared"
VERSION = "g-0000000000aa"
TODAY = date(2026, 6, 1)
R = RelationType


def doc(doc_id: str, tenant: str = ALPHA, **fields: Any) -> DocumentRecord:
    return DocumentRecord(
        doc_id=doc_id,
        hospital_tenant_id=tenant,
        title=doc_id,
        doc_type="formulary",
        format=DocumentFormat.FHIR_JSON,
        source_uri=f"blob://raw/{doc_id}",
        content_hash=f"sha256:{doc_id}",
        **fields,
    )


def ent(entity_id: str, name: str, node_type: NodeType = NodeType.DRUG, **fields: Any) -> Entity:
    return Entity(entity_id=entity_id, hospital_tenant_id=ALPHA, type=node_type, name=name, **fields)


def edge(
    head: str,
    relation: RelationType,
    tail: str,
    *,
    tenant: str = ALPHA,
    confidence: float = 1.0,
    docs: tuple[str, ...] = ("D-NEW",),
) -> Edge:
    return Edge(
        edge_id=edge_id(head, relation, tail),
        hospital_tenant_id=tenant,
        head_id=head,
        relation=relation,
        tail_id=tail,
        confidence=confidence,
        doc_ids=list(docs),
        supporting_chunk_ids=[],
    )


GLIPIZIDE, ATORVA, ATORVA_DUP = "drug:rxnorm:4821", "drug:rxnorm:83367", "drug:local:atorvastatine"
TIER1, TIER2, TIER3, E11 = "tier:1", "tier:2", "tier:3", "cond:icd10:E11"
ENTITIES = [
    ent(GLIPIZIDE, "glipizide"),
    ent(ATORVA, "atorvastatin", codes={"rxnorm": "83367"}),
    ent(ATORVA_DUP, "Atorvastatine"),
    ent(TIER1, "Formulary Tier 1", NodeType.FORMULARY_TIER),
    ent(TIER2, "Formulary Tier 2", NodeType.FORMULARY_TIER),
    ent(TIER3, "Formulary Tier 3", NodeType.FORMULARY_TIER),
    ent(E11, "type 2 diabetes", NodeType.CONDITION),
    # Look-alikes a curator must never be asked to merge (both seen in the bundled graph):
    # two sections of one regulation, and two different adverse events.
    ent("reg:disha:37", "DISHA breach of digital health data", NodeType.REGULATION),
    ent("reg:disha:38", "DISHA serious breach of digital health data", NodeType.REGULATION),
    ent("ae:neurotoxicity", "neurotoxicity", NodeType.ADVERSE_EVENT),
    ent("ae:nephrotoxicity", "nephrotoxicity", NodeType.ADVERSE_EVENT),
]
DOCUMENTS = [
    doc("D-OLD", effective_from=date(2026, 1, 1)),
    doc("D-NEW", effective_from=date(2026, 4, 1)),
    doc(
        "D-GONE",
        status=DocumentStatus.SUPERSEDED,
        effective_from=date(2025, 1, 1),
        effective_to=date(2025, 12, 31),
    ),
    doc("S-1", tenant=SHARED, effective_from=date(2026, 5, 1)),
]
LOW = edge(GLIPIZIDE, R.TREATS, E11, confidence=0.6)
OLD_TIER = edge(GLIPIZIDE, R.COVERED_UNDER, TIER1, docs=("D-OLD",))
NEW_TIER = edge(GLIPIZIDE, R.COVERED_UNDER, TIER2)
SHARED_TIER = edge(GLIPIZIDE, R.COVERED_UNDER, TIER3, tenant=SHARED, docs=("S-1",))
HISTORIC = edge(ATORVA, R.COVERED_UNDER, TIER1, confidence=0.5, docs=("D-GONE",))
STATIN_TIER = edge(ATORVA, R.COVERED_UNDER, TIER2)
DUP_TIER = edge(ATORVA_DUP, R.COVERED_UNDER, TIER2)


def snapshot(edges: list[Edge] | None = None, overrides: list[Any] | None = None) -> GraphSnapshot:
    edges = (
        edges
        if edges is not None
        else [LOW, OLD_TIER, NEW_TIER, SHARED_TIER, HISTORIC, STATIN_TIER, DUP_TIER]
    )
    shared = PartitionRecords(
        hospital_tenant_id=SHARED,
        graph_version=VERSION,
        documents=[d for d in DOCUMENTS if d.hospital_tenant_id == SHARED],
        chunks=[],
        entities=[],
        edges=[e for e in edges if e.hospital_tenant_id == SHARED],
        communities=[],
    )
    own = PartitionRecords(
        hospital_tenant_id=ALPHA,
        graph_version=VERSION,
        documents=[d for d in DOCUMENTS if d.hospital_tenant_id == ALPHA],
        chunks=[],
        entities=ENTITIES,
        edges=[e for e in edges if e.hospital_tenant_id == ALPHA],
        communities=[],
    )
    parts = apply_overrides([shared, own], overrides or [])
    return GraphSnapshot.build(ALPHA, parts, as_of=TODAY)


def test_low_confidence_lists_edges_in_force_only() -> None:
    items = low_confidence(snapshot())
    assert [i.edge_ids for i in items] == [[LOW.edge_id]]  # the 0.5 edge's document is superseded
    item = items[0]
    assert item.kind == "low_confidence" and item.item_id.startswith("low-") and item.confidence == 0.6
    assert "glipizide TREATS type 2 diabetes" in item.summary and "D-NEW" in item.summary
    assert low_confidence(snapshot())[0].item_id == item.item_id  # stable across loads


def test_merge_candidates_need_close_names_the_same_numbers_and_no_conflicting_code() -> None:
    items = merge_candidates(snapshot())
    # "Formulary Tier 1" and "Formulary Tier 2" are close but name different tiers; DISHA
    # sections 37 and 38 carry different codes; neurotoxicity and nephrotoxicity (0.89) are
    # below the similarity bar.
    assert [i.entity_ids for i in items] == [[ATORVA, ATORVA_DUP]]  # the entity with codes is kept
    assert items[0].kind == "merge_candidate" and items[0].confidence is not None
    assert items[0].confidence >= MERGE_SIMILARITY


def test_contradictions_rank_the_tenants_newest_edge_first() -> None:
    items = contradictions(snapshot())
    assert len(items) == 1
    item = items[0]
    assert item.entity_ids == [GLIPIZIDE]
    # Alpha's own edges beat the shared library's; among them the newest document wins.
    assert item.edge_ids == [NEW_TIER.edge_id, OLD_TIER.edge_id, SHARED_TIER.edge_id]
    assert "Formulary Tier 2 (D-NEW)" in item.summary
    # One tier per drug is not a contradiction.
    assert contradictions(snapshot([NEW_TIER, STATIN_TIER])) == []


def test_queue_orders_open_items_and_lists_decisions(tmp_path: Path) -> None:
    queue = build_queue(snapshot(), {})
    assert [i.kind for i in queue] == ["contradiction", "low_confidence", "merge_candidate"]
    assert build_queue(None, {}) == []

    store = OverrideStore(tmp_path / "overrides.jsonl")
    contradiction = queue[0]
    validate(contradiction, "resolve")
    with pytest.raises(InvalidActionError, match="accepts reject, resolve"):
        validate(contradiction, "merge")
    store.append(
        item_id=contradiction.item_id,
        kind=contradiction.kind,
        action="resolve",
        hospital_tenant_id=ALPHA,
        edge_ids=contradiction.edge_ids,
        summary=contradiction.summary,
        decided_by="k-curator",
    )
    decided = store.decided(ALPHA)
    view = snapshot(overrides=store.effective(ALPHA))
    # The losing tiers are gone from the view, so the contradiction no longer shows up as open.
    assert contradictions(view) == []
    after = build_queue(view, decided)
    assert [(i.kind, i.status) for i in after] == [
        ("low_confidence", "open"),
        ("merge_candidate", "open"),
        ("contradiction", "resolved"),
    ]
    assert find(after, contradiction.item_id).status == "resolved"
    assert [i.status for i in build_queue(view, decided, include_decided=False)] == ["open", "open"]
    with pytest.raises(UnknownItemError):
        find(after, "low-000000000000")
