from __future__ import annotations

import json

import pytest
from hypothesis import given
from hypothesis import strategies as st
from pydantic import ValidationError

from hcgraph.schemas import (
    CACHEABLE_MODES,
    SCHEMA_VERSION,
    AnswerMode,
    Citation,
    NodeType,
    ProvenanceRecord,
    QueryRequest,
    QueryResponse,
    QueryTrace,
    RelationType,
    Triple,
    VersionTuple,
)


def test_citation_renders_in_the_mandated_format() -> None:
    assert Citation(doc_id="DOC-DDI-MATRIX", ref_id="e-1003").render() == "[Source: DOC-DDI-MATRIX | e-1003]"


def test_triple_has_the_case_study_keys() -> None:
    triple = Triple(
        head="clarithromycin",
        relation=RelationType.INHIBITS,
        tail="CYP3A4",
        provenance="chunk-42",
        head_type=NodeType.DRUG,
        tail_type=NodeType.ENZYME,
    )
    dumped = json.loads(triple.model_dump_json())
    assert {"head", "relation", "tail", "provenance"} <= set(dumped)
    assert dumped["provenance"] == "chunk-42"
    assert dumped["schema_version"] == SCHEMA_VERSION


def test_unknown_fields_are_rejected() -> None:
    with pytest.raises(ValidationError):
        Citation.model_validate({"doc_id": "D", "ref_id": "e", "surprise": 1})


def test_only_verified_llm_answers_are_cacheable() -> None:
    assert {AnswerMode.LLM_PRIMARY, AnswerMode.LLM_FALLBACK} == CACHEABLE_MODES
    for mode in (AnswerMode.EXTRACTIVE, AnswerMode.REFUSED, AnswerMode.ABSTAINED, AnswerMode.CLARIFICATION):
        assert mode not in CACHEABLE_MODES


def test_query_request_bounds() -> None:
    with pytest.raises(ValidationError):
        QueryRequest(query="")
    with pytest.raises(ValidationError):
        QueryRequest(query="x" * 4001)


def _provenance() -> ProvenanceRecord:
    return ProvenanceRecord(
        trace_id="t1",
        app_version="0.1.0",
        git_sha="abc",
        model="claude-opus-5-5",
        graph_version="graph-none",
        config_snapshot_id="cfg-1",
        guard_rules_version="guard-rules-0",
    )


def test_query_response_carries_mode_citations_trace_and_provenance() -> None:
    response = QueryResponse(
        trace_id="t1", answer="a", answer_mode=AnswerMode.EXTRACTIVE, provenance=_provenance()
    )
    dumped = response.model_dump(mode="json")
    for key in ("answer_mode", "citations", "trace", "provenance", "degraded", "metrics", "disclaimer"):
        assert key in dumped
    assert QueryResponse.model_validate(dumped) == response


def test_trace_rejects_an_invalid_tenant_id() -> None:
    with pytest.raises(ValidationError):
        QueryTrace(
            trace_id="t",
            hospital_tenant_id="Bad Tenant!",
            query_scrubbed="q",
            query_hash="h",
            versions=VersionTuple(app="0.1.0", git_sha="abc"),
            answer_mode=AnswerMode.REFUSED,
        )


@given(doc=st.text(min_size=1, max_size=30), ref=st.text(min_size=1, max_size=30), quote=st.text(max_size=80))
def test_citation_round_trips(doc: str, ref: str, quote: str) -> None:
    citation = Citation(doc_id=doc, ref_id=ref, quote=quote)
    assert Citation.model_validate_json(citation.model_dump_json()) == citation
