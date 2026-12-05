"""Step 3: surface names to canonical IDs, triples to weighted edges."""

from __future__ import annotations

import hashlib
import itertools
import math
from typing import Any

import pytest

from hcgraph.config import get_settings
from hcgraph.pipelines.extraction import HEAD_ID_KEY, SOURCE_KEY, TAIL_ID_KEY
from hcgraph.pipelines.normalization import (
    EntityNormalizer,
    edge_id,
    entity_embedding_text,
    is_provisional,
    provisional_id,
)
from hcgraph.schemas import Chunk, NodeType, RelationType, Triple
from hcgraph.schemas.ontology import RELATION_PRIOR, SYMMETRIC_RELATIONS, edge_weight
from hcgraph.terminology.gazetteer import load_gazetteer

N = NodeType
R = RelationType
ALPHA = "hosp_alpha"

WARFARIN = "drug:rxnorm:11289"
AMIODARONE = "drug:rxnorm:703"
AF = "cond:icd10:I48.91"
PREGNANCY = "cond:icd10:Z33.1"
AKI = "ae:aki"
ZOLEDRONIC = "drug:local:zoledronic-acid"

TREATS_EDGE = "e:0e197f3d22fa3b4854f3"
INTERACTS_EDGE = "e:4e7c46b0f4d36c28dc2f"
CAUSES_EDGE = "e:90bc5eff22c7586a9f9c"


@pytest.fixture
def normalizer() -> EntityNormalizer:
    return EntityNormalizer(load_gazetteer(get_settings().gazetteer_file))


def make_chunk(chunk_id: str, order: int, text: str) -> Chunk:
    return Chunk(
        chunk_id=chunk_id,
        doc_id=chunk_id.split("#")[0],
        hospital_tenant_id=ALPHA,
        order=order,
        text=text,
        token_count=20,
        wordpiece_count=24,
        content_hash=f"sha256:{chunk_id}",
    )


def make_triple(
    head: str,
    relation: RelationType,
    tail: str,
    provenance: str,
    *,
    head_type: NodeType = N.DRUG,
    tail_type: NodeType = N.DRUG,
    confidence: float = 0.8,
    **attributes: str,
) -> Triple:
    return Triple(
        head=head,
        relation=relation,
        tail=tail,
        provenance=provenance,
        head_type=head_type,
        tail_type=tail_type,
        confidence=confidence,
        evidence_span=f"{head} ... {tail}",
        doc_id=provenance.split("#")[0],
        attributes=attributes,
    )


CHUNKS = [
    make_chunk(
        "DOC-A#c0",
        0,
        "Coumadin is used for atrial fibrillation. Zoledronic acid can cause acute kidney injury.",
    ),
    make_chunk("DOC-A#c1", 1, "Warfarin interacts with amiodarone (major severity)."),
    make_chunk("DOC-B#c0", 0, "Warfarin treats I48.91. Amiodarone interacts with warfarin."),
    make_chunk("DOC-B#c1", 1, "Warfarin is taken in the evening."),
]


def corpus_triples() -> list[Triple]:
    return [
        make_triple(
            "Coumadin", R.TREATS, "atrial fibrillation", "DOC-A#c0", tail_type=N.CONDITION, confidence=0.6
        ),
        make_triple("warfarin", R.TREATS, "I48.91", "DOC-B#c0", tail_type=N.CONDITION, confidence=0.8),
        make_triple(
            "Zoledronic acid",
            R.CAUSES,
            "acute kidney injury",
            "DOC-A#c0",
            tail_type=N.ADVERSE_EVENT,
            confidence=0.7,
        ),
        make_triple("Warfarin", R.INTERACTS_WITH, "amiodarone", "DOC-A#c1", confidence=0.9, severity="major"),
        make_triple(
            "Amiodarone", R.INTERACTS_WITH, "warfarin", "DOC-B#c0", confidence=0.9, severity="moderate"
        ),
    ]


# ----------------------------------------------------------------------------
# Edge weight and edge ID
# ----------------------------------------------------------------------------


@pytest.mark.parametrize(
    ("confidence", "chunks", "relation", "prior"),
    [
        (0.8, 2, R.TREATS, 0.7),
        (1.0, 1, R.INTERACTS_WITH, 1.0),
        (0.9, 5, R.MEMBER_OF, 0.5),
        (0.6, 3, R.REQUIRES_PRIOR_AUTH, 0.95),
    ],
)
def test_edge_weight_is_confidence_times_log_support_times_prior(
    confidence: float, chunks: int, relation: RelationType, prior: float
) -> None:
    assert RELATION_PRIOR[relation] == prior
    assert edge_weight(confidence, chunks, relation) == pytest.approx(
        confidence * math.log(1 + chunks) * prior, abs=1e-6
    )


def test_edge_weight_grows_with_support_and_counts_at_least_one_chunk() -> None:
    assert edge_weight(0.8, 2, R.TREATS) == 0.615223
    assert edge_weight(1.0, 0, R.INTERACTS_WITH) == edge_weight(1.0, 1, R.INTERACTS_WITH) == 0.693147
    assert edge_weight(1.0, 1, R.TREATS) < edge_weight(1.0, 2, R.TREATS) < edge_weight(1.0, 3, R.TREATS)
    # A safety relation outranks a background one on the same evidence.
    assert edge_weight(0.9, 2, R.CONTRAINDICATED_IN) > edge_weight(0.9, 2, R.MEMBER_OF)


def test_edge_id_is_deterministic_and_depends_on_direction() -> None:
    expected = "e:" + hashlib.sha1(f"{WARFARIN}|TREATS|{AF}".encode(), usedforsecurity=False).hexdigest()[:20]

    assert edge_id(WARFARIN, R.TREATS, AF) == expected == TREATS_EDGE
    assert edge_id(WARFARIN, R.TREATS, AF) == edge_id(WARFARIN, R.TREATS, AF)
    assert edge_id(AF, R.TREATS, WARFARIN) != TREATS_EDGE
    assert edge_id(WARFARIN, R.CONTRAINDICATED_IN, AF) != TREATS_EDGE
    assert edge_id(WARFARIN, R.INTERACTS_WITH, AMIODARONE) == INTERACTS_EDGE


# ----------------------------------------------------------------------------
# Entity resolution
# ----------------------------------------------------------------------------


def test_brand_generic_and_code_resolve_to_the_same_entities(normalizer: EntityNormalizer) -> None:
    result = normalizer.normalize(ALPHA, corpus_triples()[:2], CHUNKS)

    assert [e.entity_id for e in result.entities] == [AF, WARFARIN]
    condition, drug = result.entities
    assert (drug.name, drug.type, drug.codes) == ("warfarin", N.DRUG, {"rxnorm": "11289"})
    assert "Coumadin" in drug.aliases
    assert (condition.name, condition.type, condition.codes) == (
        "atrial fibrillation",
        N.CONDITION,
        {"icd10": "I48.91"},
    )
    assert drug.hospital_tenant_id == condition.hospital_tenant_id == ALPHA
    # Both statements, one written with the brand and one with the code, are the same normalized triple.
    assert [(t.head, t.relation, t.tail, t.provenance) for t in result.triples] == [
        (WARFARIN, R.TREATS, AF, "DOC-A#c0"),
        (WARFARIN, R.TREATS, AF, "DOC-B#c0"),
    ]
    assert result.resolution_methods == {"exact": 4}
    assert result.provisional_entity_ids == [] and result.dropped_triples == 0


def test_unknown_surface_gets_a_stable_provisional_id(normalizer: EntityNormalizer) -> None:
    triple = corpus_triples()[2]

    first = normalizer.normalize(ALPHA, [triple], CHUNKS)
    again = normalizer.normalize(ALPHA, [triple.model_copy(update={"head": "  ZOLEDRONIC   acid "})], CHUNKS)

    assert provisional_id("Zoledronic acid", N.DRUG) == ZOLEDRONIC
    assert provisional_id("ZOLEDRONIC   acid!", N.DRUG) == ZOLEDRONIC
    assert provisional_id("Zoledronic acid", N.ADVERSE_EVENT) == "ae:local:zoledronic-acid"
    assert first.provisional_entity_ids == again.provisional_entity_ids == [ZOLEDRONIC]
    assert is_provisional(ZOLEDRONIC) and not is_provisional(WARFARIN) and not is_provisional(AKI)

    by_id = {e.entity_id: e for e in first.entities}
    assert set(by_id) == {ZOLEDRONIC, AKI}
    provisional = by_id[ZOLEDRONIC]
    assert provisional.codes == {"provisional": "true"}
    assert (provisional.name, provisional.type) == ("Zoledronic acid", N.DRUG)
    assert provisional.description == "Zoledronic acid (Drug): Zoledronic acid ... acute kidney injury"
    assert by_id[AKI].codes == {}  # a gazetteer concept is not provisional
    assert first.resolution_methods == {"provisional": 1, "exact": 1}
    # The fact is kept, on an edge that points at the provisional node.
    [edge] = first.edges
    assert (edge.edge_id, edge.head_id, edge.relation, edge.tail_id) == (
        CAUSES_EDGE,
        ZOLEDRONIC,
        R.CAUSES,
        AKI,
    )


def test_coded_ids_from_structured_facts_win_over_the_surface(normalizer: EntityNormalizer) -> None:
    listed = make_triple(
        "blood thinner",
        R.TREATS,
        "irregular heartbeat",
        "DOC-A#c0",
        tail_type=N.CONDITION,
        **{HEAD_ID_KEY: WARFARIN, TAIL_ID_KEY: AF, SOURCE_KEY: "structured"},
    )
    said_in_prose = make_triple(
        "Coumadin", R.TREATS, "atrial fibrillation", "DOC-A#c0", tail_type=N.CONDITION, **{SOURCE_KEY: "llm"}
    )
    unlisted = make_triple(
        "Investigational agent",
        R.TREATS,
        "rare syndrome",
        "DOC-A#c1",
        tail_type=N.CONDITION,
        **{HEAD_ID_KEY: "drug:rxnorm:999999", TAIL_ID_KEY: "cond:icd10:Q99.9", SOURCE_KEY: "structured"},
    )

    result = normalizer.normalize(ALPHA, [listed, said_in_prose, unlisted], CHUNKS)

    assert [(e.head_id, e.tail_id) for e in result.edges] == [
        (WARFARIN, AF),
        ("drug:rxnorm:999999", "cond:icd10:Q99.9"),
    ]
    both_sources, coded_only = result.edges
    assert both_sources.attributes == {"source": "llm+structured"}
    assert coded_only.attributes == {"source": "structured"}
    # A code the gazetteer does not list is still a canonical ID, not a provisional one.
    unlisted_drug = next(e for e in result.entities if e.entity_id == "drug:rxnorm:999999")
    assert unlisted_drug.codes == {} and result.provisional_entity_ids == []
    assert result.resolution_methods == {"code": 2, "exact": 2, "code_unlisted": 2}
    # The carrier keys are consumed; they are not stored on triples or edges.
    assert all(not key.startswith("_") or key == SOURCE_KEY for t in result.triples for key in t.attributes)
    assert all(HEAD_ID_KEY not in t.attributes and TAIL_ID_KEY not in t.attributes for t in result.triples)


# ----------------------------------------------------------------------------
# Edges
# ----------------------------------------------------------------------------


def test_same_fact_from_two_chunks_is_one_edge_weighted_by_both(normalizer: EntityNormalizer) -> None:
    result = normalizer.normalize(ALPHA, corpus_triples()[:2], CHUNKS)

    [edge] = result.edges
    assert (edge.edge_id, edge.head_id, edge.relation, edge.tail_id) == (TREATS_EDGE, WARFARIN, R.TREATS, AF)
    assert edge.hospital_tenant_id == ALPHA
    assert edge.supporting_chunk_ids == ["DOC-A#c0", "DOC-B#c0"]
    assert edge.doc_ids == ["DOC-A", "DOC-B"]
    assert edge.confidence == 0.8  # the more confident of the two statements
    assert edge.weight == edge_weight(0.8, 2, R.TREATS)
    assert edge.weight == pytest.approx(0.8 * math.log(1 + 2) * 0.7, abs=1e-6)

    # One chunk saying it twice (brand and generic) is still one supporting chunk.
    twice = [
        make_triple("Coumadin", R.TREATS, "atrial fibrillation", "DOC-A#c0", tail_type=N.CONDITION),
        make_triple("warfarin", R.TREATS, "AF", "DOC-A#c0", tail_type=N.CONDITION),
    ]
    [single] = normalizer.normalize(ALPHA, twice, CHUNKS).edges
    assert single.supporting_chunk_ids == ["DOC-A#c0"]
    assert single.weight == pytest.approx(0.8 * math.log(2) * 0.7, abs=1e-6)


def test_symmetric_relation_is_one_edge_whichever_way_it_was_stated(normalizer: EntityNormalizer) -> None:
    assert frozenset({R.INTERACTS_WITH}) == SYMMETRIC_RELATIONS
    forward, backward = corpus_triples()[3:]

    together = normalizer.normalize(ALPHA, [forward, backward], CHUNKS)
    only_backward = normalizer.normalize(ALPHA, [backward], CHUNKS)

    [edge] = together.edges
    assert (edge.edge_id, edge.head_id, edge.tail_id) == (INTERACTS_EDGE, WARFARIN, AMIODARONE)
    assert edge.supporting_chunk_ids == ["DOC-A#c1", "DOC-B#c0"]
    assert edge.weight == pytest.approx(0.9 * math.log(3) * 1.0, abs=1e-6)
    assert [(t.head, t.tail) for t in together.triples] == [(WARFARIN, AMIODARONE)] * 2
    assert [e.edge_id for e in only_backward.edges] == [INTERACTS_EDGE]


def test_asymmetric_relation_keeps_its_direction(normalizer: EntityNormalizer) -> None:
    step = make_triple("apixaban", R.STEP_THERAPY_AFTER, "warfarin", "DOC-A#c1")
    reverse = make_triple("warfarin", R.STEP_THERAPY_AFTER, "apixaban", "DOC-B#c0")

    result = normalizer.normalize(ALPHA, [step, reverse], CHUNKS)

    apixaban = "drug:rxnorm:1364430"
    assert sorted((e.head_id, e.tail_id) for e in result.edges) == sorted(
        [(apixaban, WARFARIN), (WARFARIN, apixaban)]
    )
    assert len({e.edge_id for e in result.edges}) == 2


def test_conflicting_attribute_values_for_one_edge_are_counted(normalizer: EntityNormalizer) -> None:
    forward, backward = corpus_triples()[3:]

    conflict = normalizer.normalize(ALPHA, [forward, backward], CHUNKS)
    assert conflict.attribute_conflicts == 1
    # The value from the earlier chunk is the one kept.
    assert conflict.edges[0].attributes == {"severity": "major"}

    def restated(first: dict[str, str], second: dict[str, str]) -> Any:
        one = make_triple("Warfarin", R.INTERACTS_WITH, "amiodarone", "DOC-A#c1", **first)
        other = make_triple("Amiodarone", R.INTERACTS_WITH, "warfarin", "DOC-B#c0", **second)
        return normalizer.normalize(ALPHA, [one, other], CHUNKS)

    same_but_for_case = restated({"severity": "major"}, {"severity": "MAJOR"})
    assert same_but_for_case.attribute_conflicts == 0
    # A free-text qualifier may be worded differently without being a conflict; a new key is added.
    free_text = restated(
        {"severity": "major", "management": "reduce the warfarin dose"},
        {"severity": "major", "management": "check the INR weekly", "onset": "weeks"},
    )
    assert free_text.attribute_conflicts == 0
    assert free_text.edges[0].attributes == {
        "severity": "major",
        "management": "reduce the warfarin dose",
        "onset": "weeks",
    }
    # Two watched keys that disagree are two conflicts.
    assert (
        restated(
            {"severity": "major", "dose": "5 mg"}, {"severity": "minor", "dose": "10 mg"}
        ).attribute_conflicts
        == 2
    )
    assert normalizer.normalize(ALPHA, corpus_triples()[:3], CHUNKS).attribute_conflicts == 0


def test_triples_the_ontology_cannot_hold_are_dropped(normalizer: EntityNormalizer) -> None:
    neither_way = make_triple(
        "pregnancy", R.TREATS, "CYP2C9", "DOC-A#c0", head_type=N.CONDITION, tail_type=N.ENZYME
    )
    self_loop = make_triple("Coumadin", R.INTERACTS_WITH, "warfarin", "DOC-A#c0")

    result = normalizer.normalize(ALPHA, [neither_way, self_loop], CHUNKS)

    assert result.dropped_triples == 2
    assert result.entities == [] and result.edges == [] and result.triples == []


def test_backwards_triple_is_turned_to_fit_the_ontology(normalizer: EntityNormalizer) -> None:
    backwards = make_triple(
        "pregnancy", R.CONTRAINDICATED_IN, "Coumadin", "DOC-A#c0", head_type=N.CONDITION, tail_type=N.DRUG
    )

    result = normalizer.normalize(ALPHA, [backwards], CHUNKS)

    assert result.dropped_triples == 0
    assert [(e.head_id, e.relation, e.tail_id) for e in result.edges] == [
        (WARFARIN, R.CONTRAINDICATED_IN, PREGNANCY)
    ]
    assert [(t.head, t.head_type, t.tail, t.tail_type) for t in result.triples] == [
        (WARFARIN, N.DRUG, PREGNANCY, N.CONDITION)
    ]


def test_turning_a_triple_round_keeps_each_entity_its_own_name(normalizer: EntityNormalizer) -> None:
    backwards = make_triple(
        "pregnancy",
        R.CONTRAINDICATED_IN,
        "zoledronic acid",
        "DOC-A#c0",
        head_type=N.CONDITION,
        tail_type=N.DRUG,
    )

    result = normalizer.normalize(ALPHA, [backwards], CHUNKS)

    assert [(e.head_id, e.tail_id) for e in result.edges] == [(ZOLEDRONIC, PREGNANCY)]
    drug = next(e for e in result.entities if e.entity_id == ZOLEDRONIC)
    assert drug.name == "zoledronic acid"
    assert drug.description.startswith("zoledronic acid (Drug)")


# ----------------------------------------------------------------------------
# Pointers, order, embedding text
# ----------------------------------------------------------------------------


def test_chunk_and_entity_pointers_run_both_ways(normalizer: EntityNormalizer) -> None:
    result = normalizer.normalize(ALPHA, corpus_triples(), CHUNKS)

    assert result.chunk_entities == {
        "DOC-A#c0": [WARFARIN, AF, AKI, ZOLEDRONIC],
        "DOC-A#c1": [WARFARIN, AMIODARONE],
        "DOC-B#c0": [WARFARIN, AF, AMIODARONE],
        # No triple came from this chunk, but it names an entity that is in the graph.
        "DOC-B#c1": [WARFARIN],
    }
    assert {e.entity_id: e.chunk_ids for e in result.entities} == {
        AKI: ["DOC-A#c0"],
        AF: ["DOC-A#c0", "DOC-B#c0"],
        ZOLEDRONIC: ["DOC-A#c0"],
        WARFARIN: ["DOC-A#c0", "DOC-A#c1", "DOC-B#c0", "DOC-B#c1"],
        AMIODARONE: ["DOC-A#c1", "DOC-B#c0"],
    }
    # The two directions agree with each other.
    for chunk_id, entity_ids in result.chunk_entities.items():
        for entity in result.entities:
            assert (chunk_id in entity.chunk_ids) == (entity.entity_id in entity_ids)


def test_input_order_does_not_change_the_output(normalizer: EntityNormalizer) -> None:
    reference = normalizer.normalize(ALPHA, corpus_triples(), CHUNKS)

    assert [e.entity_id for e in reference.entities] == [AKI, AF, ZOLEDRONIC, WARFARIN, AMIODARONE]
    assert [e.edge_id for e in reference.edges] == [CAUSES_EDGE, INTERACTS_EDGE, TREATS_EDGE]
    assert [e.weight for e in reference.edges] == [0.412423, 0.988751, 0.615223]

    orders = list(itertools.permutations(range(5)))[::7]
    assert len(orders) == 18
    for position, order in enumerate(orders):
        triples = corpus_triples()
        chunks = CHUNKS[position % 4 :] + CHUNKS[: position % 4]
        if position % 2:
            chunks.reverse()
        shuffled = normalizer.normalize(ALPHA, [triples[i] for i in order], chunks)

        assert shuffled.entities == reference.entities
        assert shuffled.edges == reference.edges
        assert shuffled.triples == reference.triples
        assert list(shuffled.chunk_entities.items()) == list(reference.chunk_entities.items())
        assert shuffled.attribute_conflicts == reference.attribute_conflicts == 1
        assert shuffled.provisional_entity_ids == [ZOLEDRONIC]


def test_entity_embedding_text_is_the_description(normalizer: EntityNormalizer) -> None:
    result = normalizer.normalize(ALPHA, corpus_triples()[:2], CHUNKS)
    drug = next(e for e in result.entities if e.entity_id == WARFARIN)

    assert entity_embedding_text(drug) == drug.description
    assert drug.description == (
        "warfarin (Drug); also called Coumadin, Jantoven; class: vitamin K antagonists; rxnorm 11289"
    )
    assert entity_embedding_text(drug.model_copy(update={"description": ""})) == "warfarin (Drug)"
