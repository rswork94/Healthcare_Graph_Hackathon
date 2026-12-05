"""Triples: validation, the rule-based extractor, the answer cache, the LLM extractor, the spend ledger.

Nothing here reaches a model. ``build_chat_model`` refuses mock mode, so the LLM
extractor is built from live-mode settings with a placeholder key (constructing
the client makes no call, and sockets are blocked) and its chain is replaced by
a stub before anything is invoked.
"""

from __future__ import annotations

import asyncio
import json
from pathlib import Path
from typing import Any

import pytest
from langchain_core.messages import AIMessage
from pydantic import SecretStr

from hcgraph.config import Settings, get_settings
from hcgraph.llm import LlmUnavailableError
from hcgraph.llm.spend import WINDOW_S, SpendLedger
from hcgraph.pipelines.blocks import StructuredFact
from hcgraph.pipelines.extraction import (
    EST_OUTPUT_TOKENS_PER_TRIPLE,
    HEAD_ID_KEY,
    SOURCE_KEY,
    TAIL_ID_KEY,
    Attribute,
    ExtractedTriple,
    ExtractionCache,
    ExtractionResult,
    LlmExtractor,
    RawTriple,
    RuleBasedExtractor,
    feedback_for,
    from_triple,
    structured_triples,
    to_triple,
    validate_triples,
)
from hcgraph.prompts import load_prompt
from hcgraph.schemas import Chunk, ChunkKind, NodeType, RelationType
from hcgraph.terminology.gazetteer import Gazetteer, load_gazetteer

N = NodeType
R = RelationType

WARFARIN = "drug:rxnorm:11289"
PREGNANCY = "cond:icd10:Z33.1"
AF = "cond:icd10:I48.91"
OPUS = "claude-opus-5-5"

PASSAGE = (
    "Coumadin is contraindicated in pregnancy.\n"
    "Warfarin interacts   with amiodarone and is metabolized by CYP2C9."
)
CONTRA_QUOTE = "Coumadin is contraindicated in pregnancy."
INTERACTION_QUOTE = "Warfarin interacts with amiodarone"
NOT_VERBATIM = "evidence_span is not a verbatim quote of the passage; copy it character for character"
PERSONAL_IDENTIFIER = "a triple must not contain a personal identifier"


@pytest.fixture
def gazetteer() -> Gazetteer:
    return load_gazetteer(get_settings().gazetteer_file)


def raw(
    head: str,
    relation: RelationType,
    tail: str,
    evidence: str,
    *,
    head_type: NodeType = N.DRUG,
    tail_type: NodeType = N.DRUG,
    **extra: Any,
) -> RawTriple:
    return RawTriple(
        head=head,
        head_type=head_type,
        relation=relation,
        tail=tail,
        tail_type=tail_type,
        evidence_span=evidence,
        **extra,
    )


def make_chunk(chunk_id: str, text: str, *, kind: ChunkKind = ChunkKind.TEXT, tokens: int = 40) -> Chunk:
    return Chunk(
        chunk_id=chunk_id,
        doc_id=chunk_id.split("#")[0],
        hospital_tenant_id="hosp_alpha",
        order=0,
        kind=kind,
        text=text,
        token_count=tokens,
        wordpiece_count=tokens,
        content_hash=f"sha256:{chunk_id}",
    )


def spo(triples: list[RawTriple]) -> list[tuple[str, str, str]]:
    return sorted((t.head, t.relation.value, t.tail) for t in triples)


class FakeClock:
    """The ledger's clock, moved by hand."""

    def __init__(self, now: float) -> None:
        self.now = now

    def __call__(self) -> float:
        return self.now


# ----------------------------------------------------------------------------
# validate_triples
# ----------------------------------------------------------------------------


def test_evidence_is_compared_after_whitespace_normalisation(gazetteer: Gazetteer) -> None:
    # The passage has three spaces and a line break where the quotes have one space or a newline.
    respaced = raw("Warfarin", R.INTERACTS_WITH, "amiodarone", "Warfarin  interacts\nwith   amiodarone")
    across_lines = raw(
        "Coumadin",
        R.CONTRAINDICATED_IN,
        "pregnancy",
        "contraindicated in pregnancy. Warfarin interacts with amiodarone",
        tail_type=N.CONDITION,
    )

    outcome = validate_triples(PASSAGE, [respaced, across_lines], gazetteer)

    assert outcome.ok and outcome.rejected == [] and outcome.repaired == 0
    assert [id(t) for t in outcome.accepted] == [id(respaced), id(across_lines)]


@pytest.mark.parametrize(
    "evidence",
    [
        "Warfarin interacts strongly with amiodarone",  # a paraphrase
        "warfarin interacts with amiodarone",  # the right words in the wrong case
        "Warfarin interacts with amiodarone.",  # one character too many
        "",
        " \n ",
    ],
)
def test_evidence_that_is_not_a_verbatim_quote_is_rejected(gazetteer: Gazetteer, evidence: str) -> None:
    triple = raw("Warfarin", R.INTERACTS_WITH, "amiodarone", evidence)

    outcome = validate_triples(PASSAGE, [triple], gazetteer)

    assert not outcome.ok and outcome.accepted == []
    assert [(r.triple, r.reason) for r in outcome.rejected] == [(triple, NOT_VERBATIM)]


def test_head_and_tail_must_be_named_in_the_passage(gazetteer: Gazetteer) -> None:
    absent_head = raw("apixaban", R.INTERACTS_WITH, "amiodarone", INTERACTION_QUOTE)
    absent_tail = raw("Warfarin", R.INTERACTS_WITH, "clarithromycin", INTERACTION_QUOTE)
    unknown_head = raw("blood thinner", R.INTERACTS_WITH, "amiodarone", INTERACTION_QUOTE)

    outcome = validate_triples(PASSAGE, [absent_head, absent_tail, unknown_head], gazetteer)

    assert outcome.accepted == []
    assert [r.reason for r in outcome.rejected] == [
        "head 'apixaban' is not named in the passage",
        "tail 'clarithromycin' is not named in the passage",
        "head 'blood thinner' is not named in the passage",
    ]


def test_a_synonym_of_an_entity_the_passage_names_is_grounded(gazetteer: Gazetteer) -> None:
    # The passage says "Coumadin"; "warfarin" and "Jantoven" are the same canonical entity.
    generic = raw("warfarin", R.CONTRAINDICATED_IN, "pregnancy", CONTRA_QUOTE, tail_type=N.CONDITION)
    other_brand = raw("Jantoven", R.CONTRAINDICATED_IN, "Z33.1", CONTRA_QUOTE, tail_type=N.CONDITION)

    assert validate_triples(CONTRA_QUOTE, [generic], gazetteer).accepted == [generic]
    assert validate_triples(CONTRA_QUOTE, [other_brand], gazetteer).accepted == [other_brand]


@pytest.mark.parametrize(
    ("head", "tail"),
    [
        ("Mr. John Smith", "warfarin"),
        ("warfarin", "Mr. John Smith"),
        ("warfarin", "MRN 12345678"),
        ("[REDACTED:NAME]", "warfarin"),
        ("warfarin", "[REDACTED:MRN]"),
    ],
)
def test_a_triple_that_names_a_person_is_rejected(gazetteer: Gazetteer, head: str, tail: str) -> None:
    # Verbatim and grounded, so the identifier is the only thing wrong with it.
    passage = f"{head} is recorded together with {tail}."
    triple = raw(head, R.INTERACTS_WITH, tail, passage)

    outcome = validate_triples(passage, [triple], gazetteer)

    assert outcome.accepted == []
    assert [r.reason for r in outcome.rejected] == [PERSONAL_IDENTIFIER]


def test_relation_that_fits_the_types_in_neither_direction_is_rejected(gazetteer: Gazetteer) -> None:
    passage = "Pregnancy changes CYP2C9 activity."
    triple = raw("Pregnancy", R.TREATS, "CYP2C9", passage, head_type=N.CONDITION, tail_type=N.ENZYME)

    outcome = validate_triples(passage, [triple], gazetteer)

    assert outcome.accepted == [] and outcome.repaired == 0
    assert [r.reason for r in outcome.rejected] == [
        "TREATS cannot connect Condition -> Enzyme; allowed heads: Drug, DrugClass; allowed tails: Condition"
    ]


def test_direction_is_swapped_when_only_the_reverse_fits_the_ontology(gazetteer: Gazetteer) -> None:
    backwards = raw(
        "pregnancy",
        R.CONTRAINDICATED_IN,
        "Coumadin",
        CONTRA_QUOTE,
        head_type=N.CONDITION,
        tail_type=N.DRUG,
        head_id=PREGNANCY,
        tail_id=WARFARIN,
    )
    already_right = raw(
        "Warfarin", R.METABOLIZED_BY, "CYP2C9", "is metabolized by CYP2C9", tail_type=N.ENZYME
    )

    outcome = validate_triples(PASSAGE, [backwards, already_right], gazetteer)

    assert outcome.ok and outcome.repaired == 1
    fixed, untouched = outcome.accepted
    assert (fixed.head, fixed.head_type, fixed.tail, fixed.tail_type) == (
        "Coumadin",
        N.DRUG,
        "pregnancy",
        N.CONDITION,
    )
    assert (fixed.head_id, fixed.tail_id) == (WARFARIN, PREGNANCY)
    assert (untouched.head, untouched.tail) == ("Warfarin", "CYP2C9")


def test_gazetteer_type_overrules_the_type_the_extractor_claimed(gazetteer: Gazetteer) -> None:
    # Claimed Condition, which METABOLIZED_BY refuses; the gazetteer knows CYP2C9 is an enzyme.
    rescued = raw("Warfarin", R.METABOLIZED_BY, "CYP2C9", "is metabolized by CYP2C9", tail_type=N.CONDITION)
    outcome = validate_triples(PASSAGE, [rescued], gazetteer)
    assert outcome.ok and outcome.repaired == 0
    assert (outcome.accepted[0].head_type, outcome.accepted[0].tail_type) == (N.DRUG, N.ENZYME)

    # Claimed Drug, which METABOLIZED_BY accepts; the gazetteer knows "statins" is a class.
    passage = "Statins are metabolized by CYP3A4."
    refused = raw("Statins", R.METABOLIZED_BY, "CYP3A4", passage, head_type=N.DRUG, tail_type=N.ENZYME)
    outcome = validate_triples(passage, [refused], gazetteer)
    assert outcome.accepted == []
    assert [r.reason for r in outcome.rejected] == [
        "METABOLIZED_BY cannot connect DrugClass -> Enzyme; allowed heads: Drug; allowed tails: Enzyme"
    ]


def test_the_same_fact_twice_is_kept_once_and_not_rejected(gazetteer: Gazetteer) -> None:
    brand = raw("Coumadin", R.CONTRAINDICATED_IN, "pregnancy", CONTRA_QUOTE, tail_type=N.CONDITION)
    generic = raw("warfarin", R.CONTRAINDICATED_IN, "pregnancy", CONTRA_QUOTE, tail_type=N.CONDITION)
    forward = raw("Warfarin", R.INTERACTS_WITH, "amiodarone", INTERACTION_QUOTE)
    backward = raw("amiodarone", R.INTERACTS_WITH, "Warfarin", INTERACTION_QUOTE)
    repeated = raw("Warfarin", R.INTERACTS_WITH, "amiodarone", INTERACTION_QUOTE)

    outcome = validate_triples(PASSAGE, [brand, generic, forward, backward, repeated], gazetteer)

    assert outcome.ok and outcome.rejected == []
    assert [id(t) for t in outcome.accepted] == [id(brand), id(forward)]


def test_unnamed_and_self_referring_triples_are_rejected(gazetteer: Gazetteer) -> None:
    unnamed = raw("  ", R.INTERACTS_WITH, "amiodarone", INTERACTION_QUOTE)
    same_entity = raw("Coumadin", R.INTERACTS_WITH, "Warfarin", INTERACTION_QUOTE)

    outcome = validate_triples(PASSAGE, [unnamed, same_entity], gazetteer)

    assert outcome.accepted == []
    assert [r.reason for r in outcome.rejected] == [
        "head and tail must both be named",
        "head and tail are the same entity",
    ]


def test_feedback_names_each_rejected_triple_and_its_reason(gazetteer: Gazetteer) -> None:
    absent_head = raw("apixaban", R.TREATS, "pregnancy", CONTRA_QUOTE, tail_type=N.CONDITION)
    paraphrased = raw("Warfarin", R.INTERACTS_WITH, "amiodarone", "Warfarin and amiodarone interact")
    accepted = raw("Warfarin", R.INTERACTS_WITH, "amiodarone", INTERACTION_QUOTE)

    outcome = validate_triples(PASSAGE, [absent_head, paraphrased, accepted], gazetteer)

    assert outcome.accepted == [accepted]
    assert feedback_for(outcome.rejected) == (
        "These triples from your previous answer were rejected:\n"
        "- (apixaban -[TREATS]-> pregnancy): head 'apixaban' is not named in the passage\n"
        "- (Warfarin -[INTERACTS_WITH]-> amiodarone): evidence_span is not a verbatim quote of the "
        "passage; copy it character for character"
    )


# ----------------------------------------------------------------------------
# RuleBasedExtractor
# ----------------------------------------------------------------------------

#: Sentences in the templates the corpus generator uses, with the facts each one states.
SENTENCES: list[tuple[str, list[tuple[str, str, str]]]] = [
    (
        "Step therapy: apixaban is covered only after a trial of warfarin.",
        [("apixaban", "STEP_THERAPY_AFTER", "warfarin")],
    ),
    (
        "Step therapy: evolocumab is covered only after a trial of atorvastatin.",
        [("evolocumab", "STEP_THERAPY_AFTER", "atorvastatin")],
    ),
    ("Warfarin interacts with amiodarone (major severity).", [("Warfarin", "INTERACTS_WITH", "amiodarone")]),
    (
        "Simvastatin with clarithromycin is a contraindicated combination.",
        [("Simvastatin", "INTERACTS_WITH", "clarithromycin")],
    ),
    (
        "Co-prescribing warfarin and amiodarone is a major interaction.",
        [("warfarin", "INTERACTS_WITH", "amiodarone")],
    ),
    (
        "Dabigatran is contraindicated in prosthetic heart valve: excess thromboembolic events.",
        [("Dabigatran", "CONTRAINDICATED_IN", "prosthetic heart valve")],
    ),
    (
        "Do not use metformin in patients with end-stage renal disease (risk of lactic acidosis).",
        [("metformin", "CONTRAINDICATED_IN", "end-stage renal disease")],
    ),
    (
        # A contraindication sentence never yields TREATS, even next to a "first-line" phrase.
        "Metformin is first-line for type 2 diabetes mellitus "
        "but is contraindicated in end-stage renal disease.",
        [("Metformin", "CONTRAINDICATED_IN", "end-stage renal disease")],
    ),
    (
        "Apixaban is used for atrial fibrillation: 5 mg twice daily.",
        [("Apixaban", "TREATS", "atrial fibrillation")],
    ),
    (
        "For atrial fibrillation, apixaban is an option: 5 mg twice daily.",
        [("apixaban", "TREATS", "atrial fibrillation")],
    ),
    (
        "Amiodarone may cause thyroid dysfunction: check TSH.",
        [("Amiodarone", "CAUSES", "thyroid dysfunction")],
    ),
    (
        "Hyperkalemia is a recognized adverse effect of spironolactone (check potassium within a week).",
        [("spironolactone", "CAUSES", "Hyperkalemia")],
    ),
    ("Warfarin is monitored with the INR.", [("Warfarin", "MONITORED_BY", "INR")]),
    ("Clarithromycin strongly inhibits CYP3A4.", [("Clarithromycin", "INHIBITS", "CYP3A4")]),
    (
        "Strong inhibitors of CYP3A4: clarithromycin, itraconazole and ketoconazole.",
        [
            ("clarithromycin", "INHIBITS", "CYP3A4"),
            ("itraconazole", "INHIBITS", "CYP3A4"),
            ("ketoconazole", "INHIBITS", "CYP3A4"),
        ],
    ),
    (
        "Inducers of CYP3A4: rifampin, carbamazepine and phenytoin.",
        [
            ("rifampin", "INDUCES", "CYP3A4"),
            ("carbamazepine", "INDUCES", "CYP3A4"),
            ("phenytoin", "INDUCES", "CYP3A4"),
        ],
    ),
    (
        "Rifampin induces CYP3A4 and CYP2C9.",
        [("Rifampin", "INDUCES", "CYP3A4"), ("Rifampin", "INDUCES", "CYP2C9")],
    ),
    ("Simvastatin is metabolized by CYP3A4.", [("Simvastatin", "METABOLIZED_BY", "CYP3A4")]),
    (
        "Evolocumab and alirocumab require prior authorization under rule PA-A-104.",
        [
            ("Evolocumab", "REQUIRES_PRIOR_AUTH", "PA-A-104"),
            ("alirocumab", "REQUIRES_PRIOR_AUTH", "PA-A-104"),
        ],
    ),
    (
        "Rule PA-A-104 applies to these diagnoses: heterozygous familial hypercholesterolemia (E78.011).",
        [("PA-A-104", "APPLIES_TO", "heterozygous familial hypercholesterolemia")],
    ),
    (
        "Rule PA-A-104 is governed by 45 CFR 164.502(b): the submission carries only what the criteria name.",
        [("PA-A-104", "GOVERNED_BY", "45 CFR 164.502(b)")],
    ),
    ("Warfarin is taken once daily in the evening.", []),
]


@pytest.mark.parametrize(("sentence", "expected"), SENTENCES, ids=[s[:48] for s, _ in SENTENCES])
def test_rule_based_extractor_reads_corpus_style_sentences(
    gazetteer: Gazetteer, sentence: str, expected: list[tuple[str, str, str]]
) -> None:
    triples = RuleBasedExtractor(gazetteer).extract_text(sentence)

    assert spo(triples) == sorted(expected)
    for triple in triples:
        assert (triple.evidence_span, triple.source, triple.confidence) == (sentence, "rules", 0.6)
    # What it emits is already in the direction the ontology wants: nothing to reject, nothing to repair.
    outcome = validate_triples(sentence, triples, gazetteer)
    assert (len(outcome.accepted), outcome.rejected, outcome.repaired) == (len(expected), [], 0)


def test_class_level_statement_keeps_the_class_as_head(gazetteer: Gazetteer) -> None:
    extractor = RuleBasedExtractor(gazetteer)

    [statins] = extractor.extract_text("Statins can cause myopathy; check creatine kinase if symptoms occur.")
    assert (statins.head, statins.head_type, statins.relation, statins.tail, statins.tail_type) == (
        "Statins",
        N.DRUG_CLASS,
        R.CAUSES,
        "myopathy",
        N.ADVERSE_EVENT,
    )

    [doacs] = extractor.extract_text(
        "Direct oral anticoagulants must be avoided in prosthetic heart valve; warfarin is preferred."
    )
    assert (doacs.head, doacs.head_type, doacs.relation, doacs.tail) == (
        "Direct oral anticoagulants",
        N.DRUG_CLASS,
        R.CONTRAINDICATED_IN,
        "prosthetic heart valve",
    )


def test_header_path_line_states_no_fact(gazetteer: Gazetteer) -> None:
    text = "[Anticoagulation Guideline > Warfarin interacts with amiodarone]\nWarfarin is taken once daily."
    assert RuleBasedExtractor(gazetteer).extract_text(text) == []


FORMULARY_TABLE = (
    "[Drug Formulary > 3. Formulary by therapeutic area > 3.1 Anticoagulants and antiplatelets]\n"
    "Drug | Brand | Class | Tier | Prior authorization rule | Step therapy: try first | Quantity limit\n"
    "warfarin | Coumadin | vitamin K antagonists | Tier 1 | Not required | None | None\n"
    "apixaban | Eliquis | direct oral anticoagulants | Tier 3 | PA-A-101 | warfarin | 60 tablets per 30 days"
)
APIXABAN_ROW = (
    "apixaban | Eliquis | direct oral anticoagulants | Tier 3 | PA-A-101 | warfarin | 60 tablets per 30 days"
)


async def test_rule_based_extractor_reads_a_formulary_table_chunk(gazetteer: Gazetteer) -> None:
    chunk = make_chunk("FORM-A#c3", FORMULARY_TABLE, kind=ChunkKind.TABLE)
    extractor = RuleBasedExtractor(gazetteer)

    triples = await extractor.extract(chunk)

    assert spo(triples) == sorted(
        [
            ("warfarin", "MEMBER_OF", "vitamin K antagonists"),
            ("warfarin", "COVERED_UNDER", "Tier 1"),
            ("apixaban", "MEMBER_OF", "direct oral anticoagulants"),
            ("apixaban", "COVERED_UNDER", "Tier 3"),
            ("apixaban", "REQUIRES_PRIOR_AUTH", "PA-A-101"),
            # The row's drug is the one that needs the step; the "try first" column is what comes before it.
            ("apixaban", "STEP_THERAPY_AFTER", "warfarin"),
        ]
    )
    step = next(t for t in triples if t.relation is R.STEP_THERAPY_AFTER)
    assert step.evidence_span == APIXABAN_ROW
    # Each row triple quotes its own row, so the validator accepts all of them as they are.
    outcome = validate_triples(chunk.text, triples, gazetteer)
    assert (len(outcome.accepted), outcome.rejected, outcome.repaired) == (6, [], 0)
    # Rows are read as a table only when the chunk says it is one.
    assert extractor.extract_text(FORMULARY_TABLE, ChunkKind.TEXT) == []


def test_interaction_matrix_row_does_not_give_the_mechanism_to_the_wrong_drug(gazetteer: Gazetteer) -> None:
    # Two rows exactly as the corpus generator renders the Drug-Drug Contraindication Matrix.
    table = (
        "[Drug-Drug Contraindication Matrix > 3. Major interactions]\n"
        "Drug A | Drug B | Mechanism | Clinical effect | Management\n"
        "warfarin | metronidazole | Metronidazole inhibits CYP2C9 | The INR rises and bleeding risk "
        "increases | Reduce the warfarin dose by 25% to 35% and recheck the INR within 3 to 5 days\n"
        "warfarin | rifampin | Rifampin induces CYP2C9 and CYP3A4 | The anticoagulant effect falls "
        "sharply, with a risk of thromboembolism | Expect a two- to five-fold higher warfarin requirement"
    )

    found = spo(RuleBasedExtractor(gazetteer).extract_text(table, ChunkKind.TABLE))

    assert ("warfarin", "INTERACTS_WITH", "metronidazole") in found
    assert ("warfarin", "INTERACTS_WITH", "rifampin") in found
    # Warfarin is the victim drug in both rows; it inhibits and induces nothing.
    assert [t for t in found if t[0].casefold() == "warfarin" and t[1] in ("INHIBITS", "INDUCES")] == []


# ----------------------------------------------------------------------------
# Structured facts
# ----------------------------------------------------------------------------


def test_structured_facts_become_triples_that_carry_canonical_ids(gazetteer: Gazetteer) -> None:
    fact = StructuredFact(
        head="Warfarin Sodium 5 MG Oral Tablet",
        relation="TREATS",
        tail="Atrial fibrillation",
        head_type="Drug",
        tail_type="Condition",
        head_id=WARFARIN,
        tail_id=AF,
        evidence_span="warfarin 5 mg daily for I48.91",
        attributes={"dose": "5 mg daily"},
    )
    chunk = make_chunk("FHIR-MEDREQ-1#c0", "MedicationRequest: warfarin 5 mg daily for I48.91.")

    [triple] = structured_triples([fact])

    assert triple == RawTriple(
        head="Warfarin Sodium 5 MG Oral Tablet",
        head_type=N.DRUG,
        relation=R.TREATS,
        tail="Atrial fibrillation",
        tail_type=N.CONDITION,
        evidence_span="warfarin 5 mg daily for I48.91",
        confidence=1.0,
        attributes={"dose": "5 mg daily"},
        source="structured",
        head_id=WARFARIN,
        tail_id=AF,
    )
    # The display text is not in the passage; the coded IDs are what ground the fact.
    assert validate_triples(chunk.text, [triple], gazetteer).accepted == [triple]

    stored = to_triple(triple, chunk)
    assert (stored.provenance, stored.doc_id) == ("FHIR-MEDREQ-1#c0", "FHIR-MEDREQ-1")
    assert stored.attributes == {
        "dose": "5 mg daily",
        SOURCE_KEY: "structured",
        HEAD_ID_KEY: WARFARIN,
        TAIL_ID_KEY: AF,
    }
    assert from_triple(stored) == triple


def test_to_triple_clamps_confidence_and_marks_the_source() -> None:
    chunk = make_chunk("DOC-A#c0", CONTRA_QUOTE)
    over = raw("Coumadin", R.CONTRAINDICATED_IN, "pregnancy", CONTRA_QUOTE, tail_type=N.CONDITION)
    over.confidence = 1.7

    stored = to_triple(over, chunk)

    assert stored.confidence == 1.0
    assert stored.attributes == {SOURCE_KEY: "llm"}  # no ID keys when the extractor gave none


# ----------------------------------------------------------------------------
# ExtractionCache
# ----------------------------------------------------------------------------

KEY_PARTS = {
    "model": OPUS,
    "prompt": "v2:67503228de",
    "effort": "low",
    "content_hash": "sha256:aaaa",
    "feedback": "",
}


@pytest.mark.parametrize(
    ("part", "changed"),
    [
        ("model", "claude-sonnet-5-5"),
        ("prompt", "v3:0123456789"),
        ("effort", "high"),
        ("content_hash", "sha256:bbbb"),
        ("feedback", "- (a -[TREATS]-> b): head 'a' is not named in the passage"),
    ],
)
def test_cache_key_changes_with_every_part_of_the_request(part: str, changed: str) -> None:
    base = ExtractionCache.key(**KEY_PARTS)

    assert base == ExtractionCache.key(**KEY_PARTS)
    assert len(base) == 64 and int(base, 16) >= 0
    assert ExtractionCache.key(**{**KEY_PARTS, part: changed}) != base


def test_cache_key_does_not_run_adjacent_parts_together() -> None:
    one = ExtractionCache.key(model="claude", prompt="v2", effort="low", content_hash="h", feedback="")
    other = ExtractionCache.key(model="claudev2", prompt="", effort="low", content_hash="h", feedback="")
    assert one != other


def test_cache_round_trips_through_a_new_instance_on_the_same_file(tmp_path: Path) -> None:
    path = tmp_path / "cache" / "extraction.jsonl"
    key = ExtractionCache.key(**KEY_PARTS)
    triples = [
        raw(
            "Coumadin",
            R.CONTRAINDICATED_IN,
            "pregnancy",
            CONTRA_QUOTE,
            tail_type=N.CONDITION,
            confidence=0.85,
            attributes={"severity": "absolute", "note": "≥ first trimester"},
        ),
        raw("Warfarin", R.INTERACTS_WITH, "amiodarone", INTERACTION_QUOTE),
    ]
    first = ExtractionCache(path)
    assert len(first) == 0 and first.get(key) is None

    first.put(key, triples, chunk_id="DOC-A#c0")
    empty_key = ExtractionCache.key(**{**KEY_PARTS, "content_hash": "sha256:empty"})
    first.put(empty_key, [], chunk_id="DOC-A#c1")

    reopened = ExtractionCache(path)
    assert len(reopened) == 2
    assert reopened.get(key) == triples == first.get(key)
    # "The model found nothing" is an answer too, and is not the same as "never asked".
    assert reopened.get(empty_key) == []
    assert reopened.get(ExtractionCache.key(**{**KEY_PARTS, "feedback": "again"})) is None
    rows = [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines()]
    assert [(row["digest"], row["chunk_id"], len(row["triples"])) for row in rows] == [
        (key, "DOC-A#c0", 2),
        (empty_key, "DOC-A#c1", 0),
    ]
    # The file is committed: no field is called "key", which is what a secret scanner looks for.
    assert all(set(row) == {"digest", "chunk_id", "triples"} for row in rows)


def test_cache_still_reads_lines_written_under_the_first_field_name(tmp_path: Path) -> None:
    path = tmp_path / "extraction.jsonl"
    key = ExtractionCache.key(**KEY_PARTS)
    path.write_text(json.dumps({"key": key, "chunk_id": "DOC-A#c0", "triples": []}) + "\n", encoding="utf-8")

    assert ExtractionCache(path).get(key) == []


def test_cache_skips_damaged_lines_and_the_last_write_for_a_key_wins(tmp_path: Path) -> None:
    path = tmp_path / "extraction.jsonl"
    key = ExtractionCache.key(**KEY_PARTS)
    old = raw("Warfarin", R.INTERACTS_WITH, "amiodarone", INTERACTION_QUOTE)
    new = raw("Coumadin", R.CONTRAINDICATED_IN, "pregnancy", CONTRA_QUOTE, tail_type=N.CONDITION)
    cache = ExtractionCache(path)
    cache.put(key, [old], chunk_id="DOC-A#c0")
    cache.put(key, [new], chunk_id="DOC-A#c0")
    with path.open("a", encoding="utf-8") as handle:
        handle.write('["not", "an", "object"]\n')
        handle.write('{"digest": "no-triples-field"}\n')
        handle.write('{"digest": "torn", "chunk_id": "DOC-A#c9", "trip')  # a crash in the middle of a write

    reopened = ExtractionCache(path)

    assert len(reopened) == 1
    assert reopened.get(key) == [new]
    assert reopened.get("torn") is None and reopened.get("no-triples-field") is None


# ----------------------------------------------------------------------------
# LlmExtractor (no network: the chain is a stub)
# ----------------------------------------------------------------------------


class ApiError(Exception):
    def __init__(self, status_code: int) -> None:
        super().__init__(f"HTTP {status_code}")
        self.status_code = status_code


class ReadTimeout(Exception):
    """No status code: recognised as transient by its class name."""


class StubChain:
    """Stands in for ``prompt | model``: returns or raises the queued outcomes, in order."""

    def __init__(self, *outcomes: Any) -> None:
        self._outcomes = list(outcomes)
        self.requests: list[dict[str, Any]] = []

    async def ainvoke(self, request: dict[str, Any]) -> Any:
        self.requests.append(request)
        outcome = self._outcomes.pop(0)
        if isinstance(outcome, Exception):
            raise outcome
        return outcome


def answer(parsed: ExtractionResult | None, *, cache_read: int = 600) -> dict[str, Any]:
    """What the chain returns with ``include_raw=True``: 1,000 input tokens, 100 output tokens."""
    message = AIMessage(
        content="",
        usage_metadata={
            "input_tokens": 1000,
            "output_tokens": 100,
            "total_tokens": 1100,
            "input_token_details": {"cache_read": cache_read, "cache_creation": 0},
        },
    )
    return {"raw": message, "parsed": parsed, "parsing_error": None if parsed else "no JSON"}


#: 400 plain input tokens, 600 read from the prompt cache, 100 output tokens at Opus prices.
ANSWER_COST = (400 * 4.0 + 600 * 0.20 + 100 * 20.0) / 1_000_000

MODEL_ANSWER = ExtractionResult(
    triples=[
        ExtractedTriple(
            head="Coumadin",
            head_type=N.DRUG,
            relation=R.CONTRAINDICATED_IN,
            tail="pregnancy",
            tail_type=N.CONDITION,
            evidence_span=CONTRA_QUOTE,
            confidence=1.4,
            attributes=[Attribute(key="severity", value="absolute"), Attribute(key="", value="dropped")],
        )
    ]
)
MODEL_TRIPLE = raw(
    "Coumadin",
    R.CONTRAINDICATED_IN,
    "pregnancy",
    CONTRA_QUOTE,
    tail_type=N.CONDITION,
    confidence=1.0,
    attributes={"severity": "absolute"},
)
INHIBITS_SENTENCE = "Clarithromycin strongly inhibits CYP3A4."


@pytest.fixture
def live_settings() -> Settings:
    """Live mode with a placeholder key. Nothing is sent: every test replaces the chain first."""
    return Settings(  # type: ignore[call-arg]
        _env_file=None, mock_llm=False, anthropic_api_key=SecretStr("test-key-not-real")
    )


@pytest.fixture
def sleeps(monkeypatch: pytest.MonkeyPatch) -> list[float]:
    """Replace ``asyncio.sleep`` so retries do not wait; the requested pauses are recorded."""
    recorded: list[float] = []

    async def fake_sleep(seconds: float) -> None:
        recorded.append(seconds)

    monkeypatch.setattr(asyncio, "sleep", fake_sleep)
    return recorded


def test_llm_extractor_cannot_be_built_in_mock_mode(gazetteer: Gazetteer) -> None:
    with pytest.raises(LlmUnavailableError, match="mock mode"):
        LlmExtractor(gazetteer=gazetteer)


def test_requested_temperature_is_recorded_and_none_is_applied(
    gazetteer: Gazetteer, live_settings: Settings
) -> None:
    extractor = LlmExtractor(settings=live_settings, gazetteer=gazetteer, requested_temperature=0.1)
    prompt = load_prompt("extraction")

    assert extractor.requested_temperature == 0.1
    assert extractor.applied_temperature is None
    assert extractor.model_id == OPUS
    assert extractor.name == f"llm:{OPUS}:extraction.v{prompt.version}"
    assert extractor.prompt_identity == prompt.identity


async def test_replay_only_extractor_needs_no_key_and_answers_from_the_record(
    gazetteer: Gazetteer, live_settings: Settings, tmp_path: Path
) -> None:
    path = tmp_path / "extraction.jsonl"
    live = LlmExtractor(settings=live_settings, gazetteer=gazetteer, cache=ExtractionCache(path))
    recorded, unrecorded = make_chunk("DOC-A#c0", CONTRA_QUOTE), make_chunk("DOC-A#c1", INHIBITS_SENTENCE)
    ExtractionCache(path).put(live.cache_key(recorded, ""), [MODEL_TRIPLE], chunk_id=recorded.chunk_id)

    # Default settings: mock mode and no API key, where the live extractor cannot even be built.
    replay = LlmExtractor(gazetteer=gazetteer, cache=ExtractionCache(path), replay_only=True)

    # Same name and same keys as the live extractor: the graph version and the answers are the same.
    assert replay.name == live.name
    assert replay.cache_key(recorded, "") == live.cache_key(recorded, "")
    assert await replay.extract(recorded) == [MODEL_TRIPLE]
    assert replay.estimate_cost([recorded, unrecorded]) == {"calls": 0.0, "low_usd": 0.0, "high_usd": 0.0}
    # A question with no recorded answer gets the rule-based answer, as a failed call would.
    fallback = RuleBasedExtractor(gazetteer).extract_text(unrecorded.text, unrecorded.kind)
    assert await replay.extract(unrecorded, "- rejected") == fallback != []
    usage = replay.usage
    assert (usage.cache_hits, usage.not_recorded, usage.calls, usage.failures, usage.cost_usd) == (
        1,
        1,
        0,
        0,
        0.0,
    )
    # Nothing was written: a replay never adds to the record.
    assert len(ExtractionCache(path)) == 1


async def test_cached_answer_is_replayed_without_a_model_call(
    gazetteer: Gazetteer, live_settings: Settings, tmp_path: Path
) -> None:
    cache = ExtractionCache(tmp_path / "extraction.jsonl")
    extractor = LlmExtractor(settings=live_settings, gazetteer=gazetteer, cache=cache)
    chain = StubChain()
    extractor._chain = chain  # type: ignore[assignment]
    chunk = make_chunk("DOC-A#c0", CONTRA_QUOTE)
    cache.put(extractor.cache_key(chunk, ""), [MODEL_TRIPLE], chunk_id=chunk.chunk_id)

    assert extractor.is_cached(chunk)
    assert await extractor.extract(chunk) == [MODEL_TRIPLE]
    assert await extractor.extract(chunk) == [MODEL_TRIPLE]

    assert chain.requests == []
    usage = extractor.usage
    assert (usage.cache_hits, usage.calls, usage.failures, usage.cost_usd) == (2, 0, 0, 0.0)
    # The validator's feedback is part of the key: a retry is a new question.
    assert not extractor.is_cached(chunk, "- (a -[TREATS]-> b): rejected")
    # So is the chunk's content.
    assert not extractor.is_cached(make_chunk("DOC-A#c1", CONTRA_QUOTE))


def test_estimate_cost_counts_only_chunks_that_are_not_cached(
    gazetteer: Gazetteer, live_settings: Settings, tmp_path: Path
) -> None:
    cache = ExtractionCache(tmp_path / "extraction.jsonl")
    extractor = LlmExtractor(settings=live_settings, gazetteer=gazetteer, cache=cache)
    chunks = [make_chunk(f"DOC-A#c{i}", f"Passage {i} about warfarin.", tokens=500) for i in range(40)]

    everything = extractor.estimate_cost(chunks)
    assert everything["calls"] == 40.0
    assert 0 < everything["low_usd"] <= everything["high_usd"]

    for chunk in chunks[:30]:
        cache.put(extractor.cache_key(chunk, ""), [], chunk_id=chunk.chunk_id)
    remaining = extractor.estimate_cost(chunks)
    assert remaining["calls"] == 10.0
    assert 0 < remaining["low_usd"] <= remaining["high_usd"]
    assert remaining["low_usd"] < everything["low_usd"] and remaining["high_usd"] < everything["high_usd"]

    # A stated number of triples replaces the per-passage guess. A thousand triples from one chunk is
    # almost all output: 1,000 x the per-triple allowance at the Opus output price of USD 20 per Mtok.
    few = extractor.estimate_cost(chunks[30:31], expected_triples=10)
    many = extractor.estimate_cost(chunks[30:31], expected_triples=1000)
    assert few["calls"] == many["calls"] == 1.0
    assert few["low_usd"] < many["low_usd"] <= many["high_usd"]
    assert many["low_usd"] == pytest.approx(1000 * EST_OUTPUT_TOKENS_PER_TRIPLE * 20.0 / 1_000_000, abs=0.05)

    for chunk in chunks[30:]:
        cache.put(extractor.cache_key(chunk, ""), [], chunk_id=chunk.chunk_id)
    assert extractor.estimate_cost(chunks) == {"calls": 0.0, "low_usd": 0.0, "high_usd": 0.0}


async def test_model_failure_falls_back_to_the_rule_based_extractor(
    gazetteer: Gazetteer, live_settings: Settings, tmp_path: Path, sleeps: list[float]
) -> None:
    cache = ExtractionCache(tmp_path / "extraction.jsonl")
    extractor = LlmExtractor(settings=live_settings, gazetteer=gazetteer, cache=cache)
    chain = StubChain(ApiError(400))
    extractor._chain = chain  # type: ignore[assignment]
    chunk = make_chunk("DOC-A#c0", INHIBITS_SENTENCE)

    triples = await extractor.extract(chunk)

    assert [(t.head, t.relation, t.tail, t.source) for t in triples] == [
        ("Clarithromycin", R.INHIBITS, "CYP3A4", "rules")
    ]
    assert triples == RuleBasedExtractor(gazetteer).extract_text(INHIBITS_SENTENCE)
    assert len(chain.requests) == 1 and sleeps == []  # a 400 is not retried
    usage = extractor.usage
    assert (usage.failures, usage.calls, usage.cache_hits, usage.cost_usd) == (1, 0, 0, 0.0)
    # A fallback answer is not recorded as the model's answer.
    assert len(cache) == 0 and not extractor.is_cached(chunk)


async def test_transient_failure_is_retried_and_the_answer_is_recorded(
    gazetteer: Gazetteer, live_settings: Settings, tmp_path: Path, sleeps: list[float]
) -> None:
    cache_path = tmp_path / "extraction.jsonl"
    ledger_path = tmp_path / "spend.jsonl"
    cache = ExtractionCache(cache_path)
    ledger = SpendLedger(ledger_path, cap_usd_per_hour=5.0)
    extractor = LlmExtractor(settings=live_settings, gazetteer=gazetteer, cache=cache, ledger=ledger)
    chain = StubChain(ApiError(529), answer(MODEL_ANSWER))
    extractor._chain = chain  # type: ignore[assignment]
    chunk = make_chunk("DOC-A#c0", CONTRA_QUOTE)

    triples = await extractor.extract(chunk)

    # Confidence is clamped to 1.0 and the attribute with an empty key is dropped.
    assert triples == [MODEL_TRIPLE]
    assert sleeps == [2.0]
    assert chain.requests == [{"chunk_id": "DOC-A#c0", "passage": CONTRA_QUOTE, "feedback": ""}] * 2
    usage = extractor.usage
    assert (usage.calls, usage.failures, usage.cache_hits) == (1, 0, 0)
    assert (usage.input_tokens, usage.output_tokens, usage.cache_read_tokens) == (1000, 100, 600)
    assert usage.cost_usd == pytest.approx(ANSWER_COST) == pytest.approx(0.00372)
    # The measured cost went to the spend ledger...
    assert ledger.session_usd == pytest.approx(ANSWER_COST)
    [row] = [json.loads(line) for line in ledger_path.read_text(encoding="utf-8").splitlines()]
    assert (row["usd"], row["model"], row["purpose"]) == (0.00372, OPUS, "ingest.extract")
    # ...and the answer to the cache, where a later run finds it.
    assert ExtractionCache(cache_path).get(extractor.cache_key(chunk, "")) == [MODEL_TRIPLE]
    assert await extractor.extract(chunk) == [MODEL_TRIPLE]
    assert len(chain.requests) == 2 and extractor.usage.cache_hits == 1


async def test_validator_feedback_is_sent_with_the_retry(
    gazetteer: Gazetteer, live_settings: Settings, sleeps: list[float]
) -> None:
    extractor = LlmExtractor(settings=live_settings, gazetteer=gazetteer)
    chain = StubChain(answer(MODEL_ANSWER))
    extractor._chain = chain  # type: ignore[assignment]
    feedback = "These triples from your previous answer were rejected:\n- (a -[TREATS]-> b): not named"

    await extractor.extract(make_chunk("DOC-A#c0", CONTRA_QUOTE), feedback=feedback)

    assert chain.requests == [
        {
            "chunk_id": "DOC-A#c0",
            "passage": CONTRA_QUOTE,
            "feedback": f"\n\nValidator feedback on this passage:\n{feedback}",
        }
    ]


async def test_transient_failures_stop_after_four_attempts(
    gazetteer: Gazetteer, live_settings: Settings, sleeps: list[float]
) -> None:
    extractor = LlmExtractor(settings=live_settings, gazetteer=gazetteer)
    chain = StubChain(ApiError(529), ReadTimeout("read timed out"), ApiError(429), ApiError(503))
    extractor._chain = chain  # type: ignore[assignment]

    triples = await extractor.extract(make_chunk("DOC-A#c0", INHIBITS_SENTENCE))

    assert len(chain.requests) == 4
    assert sleeps == [2.0, 4.0, 8.0]
    assert [(t.head, t.relation, t.tail, t.source) for t in triples] == [
        ("Clarithromycin", R.INHIBITS, "CYP3A4", "rules")
    ]
    assert (extractor.usage.failures, extractor.usage.calls) == (1, 0)


async def test_answer_that_does_not_parse_is_paid_for_once_and_not_cached(
    gazetteer: Gazetteer, live_settings: Settings, tmp_path: Path, sleeps: list[float]
) -> None:
    cache = ExtractionCache(tmp_path / "extraction.jsonl")
    extractor = LlmExtractor(settings=live_settings, gazetteer=gazetteer, cache=cache)
    chain = StubChain(answer(None, cache_read=0))
    extractor._chain = chain  # type: ignore[assignment]

    triples = await extractor.extract(make_chunk("DOC-A#c0", INHIBITS_SENTENCE))

    assert [t.source for t in triples] == ["rules"]
    assert len(chain.requests) == 1 and sleeps == []
    usage = extractor.usage
    assert (usage.calls, usage.failures) == (1, 1)
    assert usage.cost_usd == pytest.approx((1000 * 4.0 + 100 * 20.0) / 1_000_000)
    assert len(cache) == 0


async def test_extractor_waits_for_room_in_the_hourly_budget_before_calling(
    gazetteer: Gazetteer, live_settings: Settings, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    clock = FakeClock(1_000.0)
    ledger = SpendLedger(tmp_path / "spend.jsonl", cap_usd_per_hour=5.0, clock=clock)
    ledger.record(5.0, model=OPUS, purpose="ingest.extract")
    clock.now += WINDOW_S - 30
    events: list[str] = []

    async def fake_sleep(seconds: float) -> None:
        clock.now += seconds

    class RecordingChain(StubChain):
        async def ainvoke(self, request: dict[str, Any]) -> Any:
            events.append(f"call with {ledger.last_hour_usd():.2f} spent in the last hour")
            return await super().ainvoke(request)

    monkeypatch.setattr(asyncio, "sleep", fake_sleep)
    extractor = LlmExtractor(
        settings=live_settings,
        gazetteer=gazetteer,
        ledger=ledger,
        on_wait=lambda seconds: events.append(f"wait {seconds:.0f}s"),
    )
    extractor._chain = RecordingChain(answer(MODEL_ANSWER))  # type: ignore[assignment]

    assert await extractor.extract(make_chunk("DOC-A#c0", CONTRA_QUOTE)) == [MODEL_TRIPLE]

    assert events == ["wait 30s", "wait 1s", "call with 0.00 spent in the last hour"]
    assert ledger.cap_usd_per_hour == 5.0


# ----------------------------------------------------------------------------
# SpendLedger
# ----------------------------------------------------------------------------


def test_ledger_counts_only_spend_from_the_last_hour(tmp_path: Path) -> None:
    clock = FakeClock(10_000.0)
    ledger = SpendLedger(tmp_path / "spend.jsonl", cap_usd_per_hour=5.0, clock=clock)
    assert ledger.last_hour_usd() == 0.0

    ledger.record(1.25, model=OPUS, purpose="ingest.extract")
    clock.now = 11_800.0
    ledger.record(0.75, model=OPUS, purpose="ingest.extract")
    assert ledger.last_hour_usd() == pytest.approx(2.0)

    clock.now = 10_000.0 + WINDOW_S  # the first entry is exactly one hour old: still inside the window
    assert ledger.last_hour_usd() == pytest.approx(2.0)
    clock.now += 1.0
    assert ledger.last_hour_usd() == pytest.approx(0.75)
    clock.now = 11_800.0 + WINDOW_S + 1.0
    assert ledger.last_hour_usd() == 0.0

    # What this process spent does not age out, and the cap is what it was given.
    assert ledger.session_usd == pytest.approx(2.0)
    assert ledger.cap_usd_per_hour == 5.0


def test_seconds_until_room_is_zero_with_room_and_exact_without(tmp_path: Path) -> None:
    clock = FakeClock(1_000.0)
    ledger = SpendLedger(tmp_path / "spend.jsonl", cap_usd_per_hour=5.0, clock=clock)
    ledger.record(3.0, model=OPUS, purpose="ingest.extract")  # ages out at 4,600
    clock.now = 1_600.0
    ledger.record(1.5, model=OPUS, purpose="ingest.extract")  # ages out at 5,200
    clock.now = 2_200.0

    assert ledger.seconds_until_room(0.4) == 0.0
    assert ledger.seconds_until_room(0.5) == 0.0  # exactly at the cap still fits
    # 4.5 + 1.0 is over the cap; the 3.0 entry has to leave the window first.
    assert ledger.seconds_until_room(1.0) == 2_400.0
    # 4.5 + 4.0: both entries have to leave.
    assert ledger.seconds_until_room(4.0) == 3_000.0

    clock.now = 2_200.0 + 2_399.0
    assert ledger.seconds_until_room(1.0) == 1.0
    clock.now = 2_200.0 + 2_401.0
    assert ledger.seconds_until_room(1.0) == 0.0
    assert ledger.seconds_until_room(4.0) == 599.0


def test_a_second_ledger_on_the_same_file_sees_the_first_ones_spend(tmp_path: Path) -> None:
    path = tmp_path / "var" / "spend.jsonl"
    clock = FakeClock(50_000.0)
    first = SpendLedger(path, cap_usd_per_hour=5.0, clock=clock)
    first.record(3.0, model=OPUS, purpose="ingest.extract")
    clock.now = 50_600.0
    first.record(1.5, model="claude-sonnet-5-5", purpose="query.synthesis")

    second = SpendLedger(path, cap_usd_per_hour=5.0, clock=clock)

    assert second.last_hour_usd() == pytest.approx(4.5)
    assert second.session_usd == 0.0 and first.session_usd == pytest.approx(4.5)
    assert second.seconds_until_room(1.0) == first.seconds_until_room(1.0) == 3_000.0
    assert [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines()] == [
        {"ts": 50_000.0, "usd": 3.0, "model": OPUS, "purpose": "ingest.extract"},
        {"ts": 50_600.0, "usd": 1.5, "model": "claude-sonnet-5-5", "purpose": "query.synthesis"},
    ]

    # A line torn by a crash does not hide the spend recorded before it.
    with path.open("a", encoding="utf-8") as handle:
        handle.write('{"ts": 50700.0, "usd"')
    assert SpendLedger(path, cap_usd_per_hour=5.0, clock=clock).last_hour_usd() == pytest.approx(4.5)


async def test_wait_for_room_reports_each_wait_and_never_raises_the_cap(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    clock = FakeClock(1_000.0)
    ledger = SpendLedger(tmp_path / "spend.jsonl", cap_usd_per_hour=5.0, clock=clock)
    ledger.record(3.0, model=OPUS, purpose="ingest.extract")
    clock.now = 1_600.0
    ledger.record(1.5, model=OPUS, purpose="ingest.extract")
    clock.now = 2_200.0
    waits: list[float] = []
    naps: list[float] = []

    async def fake_sleep(seconds: float) -> None:
        naps.append(seconds)
        clock.now += seconds

    monkeypatch.setattr(asyncio, "sleep", fake_sleep)

    await ledger.wait_for_room(0.4, waits.append)
    assert waits == [] and naps == []  # room already: no wait, no callback

    await ledger.wait_for_room(1.0, waits.append)

    assert waits[0] == 2_400.0 and waits[-1] == 1.0
    assert waits == [*range(2_400, 0, -60), 1.0]
    assert max(naps) == 60.0 and sum(naps) == 2_401.0  # it sleeps in steps of at most a minute
    assert clock.now == 4_601.0
    # It waited for old spend to age out; it did not make room by moving the cap.
    assert ledger.cap_usd_per_hour == 5.0
    assert ledger.last_hour_usd() + 1.0 <= ledger.cap_usd_per_hour
    assert ledger.last_hour_usd() == pytest.approx(1.5)
