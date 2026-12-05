"""M9: feedback is stored and triaged; a triage note becomes a regression case with checks."""

from __future__ import annotations

import json
from datetime import date
from pathlib import Path

import pytest

from hcgraph.config import get_settings
from hcgraph.improvement.feedback import FeedbackNotFoundError, FeedbackStore
from hcgraph.improvement.regression import (
    add_case,
    check,
    free_text,
    load_cases,
    next_id,
    parse_note,
)
from hcgraph.schemas.lifecycle import RegressionCase


def test_feedback_is_triaged_by_appending_events(tmp_path: Path) -> None:
    store = FeedbackStore(tmp_path / "feedback.jsonl")
    first = store.add(trace_id="t-1", rating=-1, comment="wrong tier", tenant="hosp_alpha", key_id="k1")
    second = store.add(trace_id="t-2", rating=1, comment="", tenant="hosp_beta", key_id="k2")
    assert first.startswith("fb-") and first != second
    assert [f.item.feedback_id for f in store.visible(None)] == [second, first]  # newest first
    assert [f.item.feedback_id for f in store.visible("hosp_alpha")] == [first]
    assert store.get(first).item.status == "new" and store.get(first).item.reason == "wrong tier"

    store.triage(
        first, status="regression", note="expect: tier 2", by="k-curator", regression_case="reg-0001"
    )
    triaged = store.get(first)
    assert triaged.item.status == "regression" and triaged.regression_case == "reg-0001"
    assert triaged.note == "expect: tier 2"
    store.triage(first, status="dismissed", note="duplicate", by="k-curator", regression_case=None)
    assert store.get(first).item.status == "dismissed"  # the latest decision wins
    # Nothing is rewritten: four events in the log.
    assert len((tmp_path / "feedback.jsonl").read_text(encoding="utf-8").splitlines()) == 4
    with pytest.raises(FeedbackNotFoundError):
        store.get("fb-000000000000")


def test_lines_written_before_triage_existed_get_stable_ids(tmp_path: Path) -> None:
    path = tmp_path / "feedback.jsonl"
    legacy = {
        "at": "2026-11-30T10:00:00+00:00",
        "trace_id": "t-9",
        "rating": -1,
        "comment": "",
        "hospital_tenant_id": "hosp_alpha",
        "key_id": "k1",
    }
    path.write_text(json.dumps(legacy) + "\nnot json\n", encoding="utf-8")
    store = FeedbackStore(path)
    [item] = store.all()
    assert item.item.feedback_id.startswith("fb-") and item.item.trace_id == "t-9"
    assert FeedbackStore(path).all()[0].item.feedback_id == item.item.feedback_id


def test_a_triage_note_names_the_checks() -> None:
    note = (
        "Answer said tier 3.\nexpect: 30 days | thirty days\nexpect: tier 2\n"
        "cite: FORM-A, FORM-B\nforbid: not covered"
    )
    assert parse_note(note) == {
        "expect": [["30 days", "thirty days"], ["tier 2"]],
        "cite": ["FORM-A", "FORM-B"],
        "forbid": ["not covered"],
    }
    assert free_text(note) == "Answer said tier 3."
    assert parse_note("just a comment") == {"expect": [], "cite": [], "forbid": []}


def test_cases_get_the_next_id_and_need_a_check(tmp_path: Path) -> None:
    path = tmp_path / "regression.yaml"
    with pytest.raises(ValueError, match="needs a check"):
        add_case(path, tenant="hosp_alpha", question="Which tier?")
    assert not path.exists()
    first = add_case(path, tenant="hosp_alpha", question="Which tier?", expect=[["tier 2"]])
    second = add_case(
        path, tenant="hosp_beta", question="Which tier?", forbid=["tier 9"], as_of=date(2026, 2, 15)
    )
    assert (first.id, second.id) == ("reg-0001", "reg-0002")
    loaded = load_cases(path)
    assert [c.id for c in loaded] == ["reg-0001", "reg-0002"] and loaded[1].as_of == date(2026, 2, 15)
    assert path.read_text(encoding="utf-8").startswith("# Regression cases")
    assert next_id([]) == "reg-0001"
    with pytest.raises(ValueError):
        RegressionCase(id="case-1", tenant="hosp_alpha", question="x")  # IDs are reg-NNNN


def test_check_reports_missing_forbidden_and_citations() -> None:
    case = RegressionCase(
        id="reg-0001",
        tenant="hosp_alpha",
        question="Which tier is glipizide on?",
        expect=[["tier 2", "tier two"]],
        cite=["FHIR-FORM-ALPHA-013"],
        forbid=["tier 3"],
    )
    assert check(case, "It is on Tier 2.", {"FHIR-FORM-ALPHA-013"}) == ([], [], True)
    assert check(case, "It is on Tier 3.", {"FORM-ALPHA-2026Q1"}) == (["tier 2"], ["tier 3"], False)
    assert check(case.model_copy(update={"cite": []}), "tier two", set()) == ([], [], None)


def test_the_committed_regression_cases_are_valid() -> None:
    cases = load_cases(get_settings().regression_file)
    assert cases, "the seed case is missing"
    assert all(c.expect or c.cite or c.forbid for c in cases)
    assert [c.id for c in cases] == [f"reg-{i:04d}" for i in range(1, len(cases) + 1)]
