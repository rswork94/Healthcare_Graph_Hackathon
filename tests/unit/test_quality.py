"""Graph quality: extraction accuracy against a hand-built gold file, and graph counts."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

import pytest

from hcgraph.config import get_settings
from hcgraph.pipelines.normalization import EntityNormalizer
from hcgraph.pipelines.quality import graph_metrics, load_gold, score_extraction, triple_key
from hcgraph.schemas import Chunk, Edge, Entity, NodeType, RelationType, Triple
from hcgraph.terminology.gazetteer import load_gazetteer

N = NodeType
R = RelationType
ALPHA = "hosp_alpha"

WARFARIN = "drug:rxnorm:11289"
AMIODARONE = "drug:rxnorm:703"
APIXABAN = "drug:rxnorm:1364430"
RIVAROXABAN = "drug:rxnorm:1114195"
CLARITHROMYCIN = "drug:rxnorm:21212"
SIMVASTATIN = "drug:rxnorm:36567"
AF = "cond:icd10:I48.91"
PREGNANCY = "cond:icd10:Z33.1"
CYP3A4 = "enzyme:cyp3a4"
INR = "lab:inr"
BLEEDING = "ae:bleeding"

#: Four documents: one of Alpha's, one shared, one of Beta's, and one of Alpha's that was quarantined.
GOLD_FILE = {
    "ground_truth_version": "test-1",
    "documents": {
        "DOC-A": {
            "hospital_tenant_id": ALPHA,
            "status": "effective",
            "triples": [
                [WARFARIN, "TREATS", AF],
                [WARFARIN, "CONTRAINDICATED_IN", PREGNANCY],
                [AMIODARONE, "INTERACTS_WITH", WARFARIN],
                [APIXABAN, "COVERED_UNDER", "tier:3"],
            ],
        },
        "DOC-S": {
            "hospital_tenant_id": "shared",
            "triples": [[CLARITHROMYCIN, "INHIBITS", CYP3A4], [SIMVASTATIN, "METABOLIZED_BY", CYP3A4]],
        },
        "DOC-B": {
            "hospital_tenant_id": "hosp_beta",
            "status": "effective",
            "triples": [[RIVAROXABAN, "COVERED_UNDER", "tier:1"]],
        },
        "DOC-Q": {
            "hospital_tenant_id": ALPHA,
            "status": "quarantined",
            "triples": [[WARFARIN, "MONITORED_BY", INR], [WARFARIN, "CAUSES", BLEEDING]],
        },
    },
}


@pytest.fixture
def gold(tmp_path: Path) -> dict[str, dict[str, Any]]:
    path = tmp_path / "gold_triples.json"
    path.write_text(json.dumps(GOLD_FILE), encoding="utf-8")
    return load_gold(path)


def extracted(doc_id: str, head: str, relation: RelationType, tail: str, chunk: int = 0) -> Triple:
    """A normalized triple: head and tail are canonical IDs. The types play no part in scoring."""
    return Triple(
        head=head,
        relation=relation,
        tail=tail,
        provenance=f"{doc_id}#c{chunk}",
        head_type=N.DRUG,
        tail_type=N.CONDITION,
        doc_id=doc_id,
    )


def extraction() -> list[Triple]:
    return [
        # DOC-A: three of its four gold facts...
        extracted("DOC-A", WARFARIN, R.TREATS, AF),
        extracted(
            "DOC-A", WARFARIN, R.TREATS, AF, chunk=1
        ),  # the same fact from a second chunk: counted once
        extracted("DOC-A", WARFARIN, R.CONTRAINDICATED_IN, PREGNANCY),
        extracted(
            "DOC-A", WARFARIN, R.INTERACTS_WITH, AMIODARONE
        ),  # the gold file lists it the other way round
        # ...a fact that is gold for the shared document, not for this one...
        extracted("DOC-A", CLARITHROMYCIN, R.INHIBITS, CYP3A4),
        # ...a fact that only another hospital's document states...
        extracted("DOC-A", RIVAROXABAN, R.COVERED_UNDER, "tier:1"),
        # ...and its fourth gold fact turned round, which is a different (wrong) fact.
        extracted("DOC-A", "tier:3", R.COVERED_UNDER, APIXABAN),
        extracted("DOC-S", CLARITHROMYCIN, R.INHIBITS, CYP3A4),
        extracted("DOC-B", RIVAROXABAN, R.COVERED_UNDER, "tier:1"),
        # DOC-Q: one hit, one miss, and one fact that is gold for DOC-A.
        extracted("DOC-Q", WARFARIN, R.MONITORED_BY, INR),
        extracted("DOC-Q", WARFARIN, R.TREATS, AF),
        # A document the gold file does not know is not scored at all.
        extracted("DOC-NOT-IN-GOLD", WARFARIN, R.CAUSES, BLEEDING),
    ]


# ----------------------------------------------------------------------------
# Gold file
# ----------------------------------------------------------------------------


def test_triple_key_orders_only_symmetric_relations() -> None:
    assert triple_key(AMIODARONE, "INTERACTS_WITH", WARFARIN) == (WARFARIN, "INTERACTS_WITH", AMIODARONE)
    assert triple_key(WARFARIN, "INTERACTS_WITH", AMIODARONE) == (WARFARIN, "INTERACTS_WITH", AMIODARONE)
    assert triple_key(WARFARIN, "STEP_THERAPY_AFTER", APIXABAN) == (WARFARIN, "STEP_THERAPY_AFTER", APIXABAN)
    assert triple_key(APIXABAN, "STEP_THERAPY_AFTER", WARFARIN) == (APIXABAN, "STEP_THERAPY_AFTER", WARFARIN)


def test_load_gold_reads_documents_with_their_tenant_status_and_triples(
    gold: dict[str, dict[str, Any]],
) -> None:
    assert sorted(gold) == ["DOC-A", "DOC-B", "DOC-Q", "DOC-S"]
    assert gold["DOC-A"] == {
        "hospital_tenant_id": ALPHA,
        "status": "effective",
        "triples": {
            (WARFARIN, "TREATS", AF),
            (WARFARIN, "CONTRAINDICATED_IN", PREGNANCY),
            (WARFARIN, "INTERACTS_WITH", AMIODARONE),
            (APIXABAN, "COVERED_UNDER", "tier:3"),
        },
    }
    assert (gold["DOC-S"]["hospital_tenant_id"], gold["DOC-S"]["status"]) == ("shared", "effective")
    assert gold["DOC-Q"]["status"] == "quarantined"


# ----------------------------------------------------------------------------
# score_extraction
# ----------------------------------------------------------------------------


def test_strict_and_corpus_scores_on_a_hand_built_gold_set(gold: dict[str, dict[str, Any]]) -> None:
    score = score_extraction(extraction(), gold, skip_doc_ids=["DOC-Q"])

    # Strict: 5 true positives (3 in DOC-A, 1 in DOC-S, 1 in DOC-B), 3 false positives, 2 misses.
    assert (score["gold_triples"], score["extracted_triples"]) == (7, 8)
    assert score["strict"] == {
        "precision": pytest.approx(5 / 8),
        "recall": pytest.approx(5 / 7, abs=5e-5),
        "f1": pytest.approx(10 / 15, abs=5e-5),
    }
    assert score["strict"] == {"precision": 0.625, "recall": 0.7143, "f1": 0.6667}
    # Corpus: the shared document's fact found in DOC-A is true, so 6 of the 8 extracted are.
    assert score["corpus"]["precision"] == 0.75
    assert score["corpus"]["precision"] > score["strict"]["precision"]
    # Beta's fact and the reversed fact stay unverified: Alpha cannot read Beta's documents.
    assert score["unverified_triples"] == 2

    assert score["per_document"] == {
        "DOC-A": {
            "gold": 4,
            "extracted": 6,
            "missed": 1,
            "unverified": 2,
            "precision": 0.5,
            "recall": 0.75,
            "f1": 0.6,
        },
        "DOC-B": {
            "gold": 1,
            "extracted": 1,
            "missed": 0,
            "unverified": 0,
            "precision": 1.0,
            "recall": 1.0,
            "f1": 1.0,
        },
        "DOC-S": {
            "gold": 2,
            "extracted": 1,
            "missed": 1,
            "unverified": 0,
            "precision": 1.0,
            "recall": 0.5,
            "f1": 0.6667,
        },
    }
    perfect = {"tp": 1, "precision": 1.0, "recall": 1.0, "f1": 1.0}
    assert score["by_relation"] == {
        "CONTRAINDICATED_IN": perfect,
        "COVERED_UNDER": {"tp": 1, "fp": 2, "fn": 1, "precision": 0.3333, "recall": 0.5, "f1": 0.4},
        # Found in DOC-A as well, where it is true but not that document's gold: not a false positive here.
        "INHIBITS": perfect,
        "INTERACTS_WITH": perfect,
        "METABOLIZED_BY": {"fn": 1, "precision": 0.0, "recall": 0.0, "f1": 0.0},
        "TREATS": perfect,
    }
    assert list(score["by_relation"]) == sorted(score["by_relation"])


def test_skipped_documents_leave_both_numerator_and_denominator(gold: dict[str, dict[str, Any]]) -> None:
    everything = score_extraction(extraction(), gold)
    without_quarantined = score_extraction(extraction(), gold, skip_doc_ids={"DOC-Q"})

    # DOC-Q adds one hit, one miss and one extra fact (true, as DOC-A's gold has it).
    assert (everything["gold_triples"], everything["extracted_triples"]) == (9, 10)
    assert everything["strict"] == {"precision": 0.6, "recall": 0.6667, "f1": 0.6316}
    assert everything["corpus"]["precision"] == 0.8
    assert everything["unverified_triples"] == 2
    assert everything["per_document"]["DOC-Q"] == {
        "gold": 2,
        "extracted": 2,
        "missed": 1,
        "unverified": 0,
        "precision": 0.5,
        "recall": 0.5,
        "f1": 0.5,
    }
    assert (without_quarantined["gold_triples"], without_quarantined["extracted_triples"]) == (7, 8)
    assert "DOC-Q" not in without_quarantined["per_document"]
    assert "MONITORED_BY" in everything["by_relation"]
    assert "MONITORED_BY" not in without_quarantined["by_relation"]
    assert "CAUSES" not in without_quarantined["by_relation"]

    nothing = score_extraction(extraction(), gold, skip_doc_ids=sorted(gold))
    assert (nothing["gold_triples"], nothing["extracted_triples"], nothing["per_document"]) == (0, 0, {})
    assert nothing["strict"] == nothing["corpus"] == {"precision": 0.0, "recall": 0.0, "f1": 0.0}


def test_only_doc_ids_limits_the_score_but_not_what_counts_as_known(gold: dict[str, dict[str, Any]]) -> None:
    score = score_extraction(extraction(), gold, only_doc_ids=["DOC-A"])

    assert list(score["per_document"]) == ["DOC-A"]
    assert (score["gold_triples"], score["extracted_triples"]) == (4, 6)
    assert score["strict"] == {"precision": 0.5, "recall": 0.75, "f1": 0.6}
    # DOC-S was not ingested in this run, yet its gold list still vouches for the fact found in DOC-A.
    assert score["corpus"]["precision"] == 0.6667
    assert score["unverified_triples"] == 2

    both = score_extraction(extraction(), gold, skip_doc_ids=["DOC-A"], only_doc_ids=["DOC-A", "DOC-B"])
    assert list(both["per_document"]) == ["DOC-B"]
    assert both["strict"] == {"precision": 1.0, "recall": 1.0, "f1": 1.0}


def test_symmetric_relation_matches_in_either_order_and_others_do_not(
    gold: dict[str, dict[str, Any]],
) -> None:
    def strict_for(*triples: Triple) -> dict[str, float]:
        result: dict[str, float] = score_extraction(triples, gold, only_doc_ids=["DOC-A"])["strict"]
        return result

    one_way = strict_for(extracted("DOC-A", WARFARIN, R.INTERACTS_WITH, AMIODARONE))
    other_way = strict_for(extracted("DOC-A", AMIODARONE, R.INTERACTS_WITH, WARFARIN))
    assert one_way == other_way == {"precision": 1.0, "recall": 0.25, "f1": 0.4}
    # Stating it both ways is still one fact.
    assert (
        strict_for(
            extracted("DOC-A", WARFARIN, R.INTERACTS_WITH, AMIODARONE),
            extracted("DOC-A", AMIODARONE, R.INTERACTS_WITH, WARFARIN, chunk=1),
        )
        == one_way
    )

    assert strict_for(extracted("DOC-A", WARFARIN, R.TREATS, AF))["precision"] == 1.0
    assert strict_for(extracted("DOC-A", AF, R.TREATS, WARFARIN)) == {
        "precision": 0.0,
        "recall": 0.0,
        "f1": 0.0,
    }


def test_scores_are_zero_not_an_error_when_nothing_was_extracted(gold: dict[str, dict[str, Any]]) -> None:
    score = score_extraction([], gold)

    assert (score["gold_triples"], score["extracted_triples"], score["unverified_triples"]) == (9, 0, 0)
    assert score["strict"] == score["corpus"] == {"precision": 0.0, "recall": 0.0, "f1": 0.0}
    assert {doc_id: entry["missed"] for doc_id, entry in score["per_document"].items()} == {
        "DOC-A": 4,
        "DOC-B": 1,
        "DOC-Q": 2,
        "DOC-S": 2,
    }
    assert score_extraction(extraction(), {})["strict"] == {"precision": 0.0, "recall": 0.0, "f1": 0.0}


# ----------------------------------------------------------------------------
# graph_metrics
# ----------------------------------------------------------------------------


def make_entity(entity_id: str, node_type: NodeType = N.DRUG, **codes: str) -> Entity:
    return Entity(entity_id=entity_id, hospital_tenant_id=ALPHA, type=node_type, name=entity_id, codes=codes)


def make_edge(head_id: str, relation: RelationType, tail_id: str, weight: float, chunks: int) -> Edge:
    return Edge(
        edge_id=f"e:{head_id}>{relation.value}>{tail_id}",
        hospital_tenant_id=ALPHA,
        head_id=head_id,
        relation=relation,
        tail_id=tail_id,
        weight=weight,
        supporting_chunk_ids=[f"DOC-A#c{i}" for i in range(chunks)],
    )


def test_graph_metrics_count_provisional_entities_and_well_supported_edges() -> None:
    entities = [
        make_entity(WARFARIN, rxnorm="11289"),
        make_entity(AMIODARONE, rxnorm="703"),
        make_entity(AF, N.CONDITION, icd10="I48.91"),
        make_entity("drug:local:zoledronic-acid", provisional="true"),
    ]
    edges = [
        make_edge(WARFARIN, R.INTERACTS_WITH, AMIODARONE, 0.988751, chunks=2),
        make_edge(WARFARIN, R.TREATS, AF, 0.4, chunks=1),
        make_edge(AMIODARONE, R.TREATS, AF, 0.9, chunks=3),
    ]

    assert graph_metrics(entities, edges) == {
        "entities": 4,
        "edges": 3,
        "entities_by_type": {"Condition": 1, "Drug": 3},
        "edges_by_relation": {"INTERACTS_WITH": 1, "TREATS": 2},
        "provisional_entities": 1,
        "provisional_share": 0.25,
        "edges_with_several_supporting_chunks": 2,
        "mean_edge_weight": 0.7629,
    }
    assert graph_metrics([], []) == {
        "entities": 0,
        "edges": 0,
        "entities_by_type": {},
        "edges_by_relation": {},
        "provisional_entities": 0,
        "provisional_share": 0.0,
        "edges_with_several_supporting_chunks": 0,
        "mean_edge_weight": 0.0,
    }


def test_graph_metrics_see_the_provisional_mark_the_normalizer_writes() -> None:
    normalizer = EntityNormalizer(load_gazetteer(get_settings().gazetteer_file))
    chunks = [
        Chunk(
            chunk_id=f"DOC-A#c{order}",
            doc_id="DOC-A",
            hospital_tenant_id=ALPHA,
            order=order,
            text=text,
            token_count=10,
            wordpiece_count=12,
            content_hash=f"sha256:{order}",
        )
        for order, text in enumerate(
            ["Coumadin treats atrial fibrillation.", "Warfarin treats AF. Zoledronic acid treats AF."]
        )
    ]
    triples = [
        Triple(
            head=head,
            relation=R.TREATS,
            tail="atrial fibrillation",
            provenance=chunk_id,
            head_type=N.DRUG,
            tail_type=N.CONDITION,
            doc_id="DOC-A",
        )
        for head, chunk_id in [
            ("Coumadin", "DOC-A#c0"),
            ("warfarin", "DOC-A#c1"),
            ("Zoledronic acid", "DOC-A#c1"),
        ]
    ]

    result = normalizer.normalize(ALPHA, triples, chunks)
    metrics = graph_metrics(result.entities, result.edges)

    assert (metrics["entities"], metrics["provisional_entities"], metrics["provisional_share"]) == (
        3,
        1,
        0.3333,
    )
    assert (metrics["edges"], metrics["edges_with_several_supporting_chunks"]) == (2, 1)
    assert metrics["edges_by_relation"] == {"TREATS": 2}
