"""The M8 and M9 API: versions, runs, KPI history, sweeps, feedback triage, curation, reports, FHIR export.

The tenant always comes from the API key; every route here is checked for the role it
needs and for what another tenant's key can see.
"""

from __future__ import annotations

import json
from collections.abc import Iterator
from pathlib import Path

import pytest
import yaml
from fastapi import FastAPI
from fastapi.testclient import TestClient

from hcgraph.api.app import API_PREFIX, create_app
from hcgraph.api.deps import AppState
from hcgraph.config import get_settings
from hcgraph.improvement.regression import load_cases
from hcgraph.security import Role

QUESTION = "What prior authorization is required when clarithromycin is co-prescribed with apixaban?"
BUNDLED = "g-04577a58ef70"


def run_file(run_at: str, recall: float) -> dict:  # type: ignore[type-arg]
    summary = {"questions": 3, "context_recall": {"value": recall}, "token_reduction": {"value": 0.9}}
    return {
        "run_at": run_at,
        "mode": "mock",
        "splits": ["test"],
        "golden_version": "golden-2",
        "graph_versions": {"hosp_alpha": BUNDLED},
        "configs": {"graph": {"label": "Graph RAG", "summary": summary}},
    }


@pytest.fixture
def results_dir(tmp_path: Path) -> Path:
    results = tmp_path / "results"
    results.mkdir()
    (results / "mock-test.json").write_text(json.dumps(run_file("2026-12-01T00:00:00+00:00", 0.9)))
    (results / "mock-dev.json").write_text(json.dumps(run_file("2026-12-02T00:00:00+00:00", 0.95)))
    return results


@pytest.fixture
def app(tmp_path: Path, results_dir: Path, monkeypatch: pytest.MonkeyPatch) -> FastAPI:
    flags = tmp_path / "flags.yaml"
    flags.write_text(
        yaml.safe_dump({"feedback": True, "curation": True, "graph_promotion": True}), encoding="utf-8"
    )
    monkeypatch.setenv("HCGRAPH_FLAGS_FILE", str(flags))
    monkeypatch.setenv("HCGRAPH_SRE_TICK_S", "3600")
    monkeypatch.setenv("HCGRAPH_REGRESSION_FILE", str(tmp_path / "regression.yaml"))
    monkeypatch.setenv("HCGRAPH_EVAL_RESULTS_DIR", str(results_dir))
    get_settings.cache_clear()
    return create_app(get_settings())


@pytest.fixture
def client(app: FastAPI) -> Iterator[TestClient]:
    with TestClient(app) as test_client:
        yield test_client


def key(app: FastAPI, role: Role, tenant: str = "hosp_alpha") -> dict[str, str]:
    state: AppState = app.state.hc
    plaintext, _ = state.keys.create(hospital_tenant_id=tenant, role=role)
    return {"X-API-Key": plaintext}


def ask(client: TestClient, headers: dict[str, str]) -> dict:  # type: ignore[type-arg]
    response = client.post(f"{API_PREFIX}/query", json={"query": QUESTION}, headers=headers)
    assert response.status_code == 200
    return response.json()  # type: ignore[no-any-return]


def test_feedback_is_triaged_into_a_regression_case(app: FastAPI, client: TestClient) -> None:
    viewer, curator = key(app, Role.VIEWER), key(app, Role.CURATOR)
    trace_id = ask(client, viewer)["trace_id"]
    stored = client.post(
        f"{API_PREFIX}/feedback",
        json={"trace_id": trace_id, "rating": -1, "comment": "missed the CYP3A4 step"},
        headers=viewer,
    ).json()
    feedback_id = stored["feedback_id"]
    other = client.post(
        f"{API_PREFIX}/feedback", json={"trace_id": trace_id, "rating": -1}, headers=viewer
    ).json()["feedback_id"]

    assert client.get(f"{API_PREFIX}/feedback", headers=viewer).status_code == 403
    queue = client.get(f"{API_PREFIX}/feedback", headers=curator).json()
    assert {f["feedback_id"]: f["status"] for f in queue} == {feedback_id: "new", other: "new"}
    # Another tenant's curator neither sees nor triages it.
    beta_curator = key(app, Role.CURATOR, "hosp_beta")
    assert client.get(f"{API_PREFIX}/feedback", headers=beta_curator).json() == []
    triage = f"{API_PREFIX}/feedback/{feedback_id}/triage"
    assert client.post(triage, json={"decision": "dismiss"}, headers=beta_curator).status_code == 404
    assert (
        client.post(
            f"{API_PREFIX}/feedback/fb-000000000000/triage", json={"decision": "dismiss"}, headers=curator
        )
    ).status_code == 404

    # A regression needs at least one check in the note.
    no_check = client.post(triage, json={"decision": "regression", "note": "bad answer"}, headers=curator)
    assert no_check.status_code == 422 and "needs a check" in no_check.json()["detail"]
    result = client.post(
        triage,
        json={
            "decision": "regression",
            "note": "Keep the interaction.\nexpect: clarithromycin\nforbid: not required",
        },
        headers=curator,
    ).json()
    assert result == {
        "schema_version": 1,
        "feedback_id": feedback_id,
        "status": "regression",
        "regression_case": "reg-0001",
    }
    [case] = load_cases(get_settings().regression_file)
    assert case.tenant == "hosp_alpha" and case.question == QUESTION
    assert case.expect == [["clarithromycin"]] and case.forbid == ["not required"]
    assert case.source.startswith(f"feedback {feedback_id}") and case.note == "Keep the interaction."

    dismissed = client.post(
        f"{API_PREFIX}/feedback/{other}/triage",
        json={"decision": "dismiss", "note": "duplicate"},
        headers=curator,
    ).json()
    assert dismissed["status"] == "dismissed" and dismissed["regression_case"] is None
    queue = client.get(f"{API_PREFIX}/feedback", headers=curator).json()
    assert {f["feedback_id"]: f["status"] for f in queue} == {feedback_id: "regression", other: "dismissed"}
    assert client.post(triage, json={"decision": "keep"}, headers=curator).status_code == 422


def test_curation_queue_and_a_decision_change_the_served_version(app: FastAPI, client: TestClient) -> None:
    curator, viewer = key(app, Role.CURATOR), key(app, Role.VIEWER)
    assert client.get(f"{API_PREFIX}/curation/queue", headers=viewer).status_code == 403
    items = client.get(f"{API_PREFIX}/curation/queue", headers=curator).json()["items"]
    low = next(i for i in items if i["kind"] == "low_confidence")
    assert low["status"] == "open" and low["confidence"] < 0.85

    decisions = f"{API_PREFIX}/curation/decisions"
    wrong = client.post(decisions, json={"item_id": low["item_id"], "action": "merge"}, headers=curator)
    assert wrong.status_code == 422
    missing = client.post(
        decisions, json={"item_id": "low-000000000000", "action": "reject"}, headers=curator
    )
    assert missing.status_code == 404
    decided = client.post(
        decisions,
        json={"item_id": low["item_id"], "action": "reject", "note": "not in the SOP"},
        headers=curator,
    ).json()
    assert decided["status"] == "rejected" and decided["override_seq"] == 1
    assert decided["graph_version"] == f"{BUNDLED}+cur1"

    after = client.get(f"{API_PREFIX}/curation/queue", headers=curator).json()["items"]
    assert next(i for i in after if i["item_id"] == low["item_id"])["status"] == "rejected"
    # Answers now carry the curated version; beta's view is untouched.
    assert ask(client, viewer)["provenance"]["graph_version"] == f"{BUNDLED}+cur1"
    assert ask(client, key(app, Role.VIEWER, "hosp_beta"))["provenance"]["graph_version"] == BUNDLED


def test_versions_diff_promote_and_rollback(app: FastAPI, client: TestClient) -> None:
    viewer, admin, curator = key(app, Role.VIEWER), key(app, Role.ADMIN), key(app, Role.CURATOR)
    listed = client.get(f"{API_PREFIX}/versions", headers=viewer).json()
    assert listed["active"] == BUNDLED
    assert [(v["graph_version"], v["status"]) for v in listed["versions"]] == [(BUNDLED, "active")]

    # Only one version so far: nothing to compare unless both ends are named.
    assert client.get(f"{API_PREFIX}/versions/diff", headers=viewer).status_code == 422
    same = client.get(
        f"{API_PREFIX}/versions/diff", params={"from_version": BUNDLED, "to_version": BUNDLED}, headers=viewer
    ).json()
    assert same["edges_added"] == [] and same["edges_removed"] == [] and same["documents_changed"] == []
    unknown = client.get(
        f"{API_PREFIX}/versions/diff",
        params={"from_version": BUNDLED, "to_version": "g-ffffffffffff"},
        headers=viewer,
    )
    assert unknown.status_code == 404
    bad = client.get(f"{API_PREFIX}/versions/diff", params={"from_version": "../x"}, headers=viewer)
    assert bad.status_code == 422

    promote = f"{API_PREFIX}/versions/promote"
    assert client.post(promote, json={"graph_version": "g-ffffffffffff"}, headers=curator).status_code == 403
    assert client.post(promote, json={"graph_version": "g-ffffffffffff"}, headers=admin).status_code == 404
    assert client.post(f"{API_PREFIX}/versions/rollback", json={}, headers=admin).status_code == 409


def test_runs_kpi_history_and_sweeps(app: FastAPI, client: TestClient, results_dir: Path) -> None:
    viewer, operator = key(app, Role.VIEWER), key(app, Role.OPERATOR)
    assert client.get(f"{API_PREFIX}/eval/runs", headers=viewer).status_code == 403
    runs = client.get(f"{API_PREFIX}/eval/runs", headers=operator).json()
    assert [r["name"] for r in runs] == ["mock-dev", "mock-test"]
    one = client.get(f"{API_PREFIX}/eval/runs/mock-test", headers=operator).json()
    assert one["configs"]["graph"]["summary"]["context_recall"]["value"] == 0.9
    for name in ("..%2Fresults%2Fmock-test", "nope", "mock-test.json"):
        assert client.get(f"{API_PREFIX}/eval/runs/{name}", headers=operator).status_code == 404

    history = client.get(f"{API_PREFIX}/kpis/history", headers=operator).json()
    assert [(p["name"], p["context_recall"]) for p in history] == [("mock-test", 0.9), ("mock-dev", 0.95)]

    assert client.get(f"{API_PREFIX}/sweeps/latest", headers=operator).status_code == 404
    point = {"max_hops": 2, "prune_top_k_edges": 10, "rrf_k": 60, "cache_cosine_threshold": 0.94}
    sweep = {
        "run_at": "2026-12-03T00:00:00+00:00",
        "points": [point],
        "recommended": {**point, "reason": "r"},
    }
    (results_dir / "sweep.json").write_text(json.dumps(sweep), encoding="utf-8")
    latest = client.get(f"{API_PREFIX}/sweeps/latest", headers=operator).json()
    assert latest["recommended"]["max_hops"] == 2 and len(latest["points"]) == 1
    # The sweep file is not an evaluation run.
    assert "sweep" not in [r["name"] for r in client.get(f"{API_PREFIX}/eval/runs", headers=operator).json()]


def test_gap_and_drift_reports(app: FastAPI, client: TestClient) -> None:
    viewer, curator = key(app, Role.VIEWER), key(app, Role.CURATOR)
    ask(client, viewer)
    assert ask(client, viewer)["answer_mode"] == "cache_exact"
    flat = {"query": QUESTION, "retrieval_mode": "flat_baseline"}
    assert client.post(f"{API_PREFIX}/query", json=flat, headers=viewer).status_code == 200
    assert client.get(f"{API_PREFIX}/reports/gaps", headers=viewer).status_code == 403
    # A cache hit and the flat-RAG baseline have no graph seeds in their plan, but the question was grounded.
    gaps = client.get(f"{API_PREFIX}/reports/gaps", headers=curator).json()
    assert gaps["sections"][0]["items"] == []
    for name in ("gaps", "drift"):
        report = client.get(f"{API_PREFIX}/reports/{name}", headers=curator).json()
        assert report["generated_at"] and report["sections"]
        assert all(set(s) == {"schema_version", "title", "items"} for s in report["sections"])
    assert client.get(f"{API_PREFIX}/reports/gaps", params={"days": 0}, headers=curator).status_code == 422


def test_audit_export_is_a_fhir_bundle(app: FastAPI, client: TestClient) -> None:
    curator, auditor, viewer = key(app, Role.CURATOR), key(app, Role.AUDITOR), key(app, Role.VIEWER)
    low = next(
        i
        for i in client.get(f"{API_PREFIX}/curation/queue", headers=curator).json()["items"]
        if i["kind"] == "low_confidence"
    )
    client.post(
        f"{API_PREFIX}/curation/decisions",
        json={"item_id": low["item_id"], "action": "approve"},
        headers=curator,
    )
    assert client.get(f"{API_PREFIX}/audit/export", headers=viewer).status_code == 403
    assert (
        client.get(f"{API_PREFIX}/audit/export", params={"format": "xml"}, headers=auditor).status_code == 422
    )
    response = client.get(f"{API_PREFIX}/audit/export", params={"format": "fhir"}, headers=auditor)
    assert response.status_code == 200 and response.headers["content-type"].startswith(
        "application/fhir+json"
    )
    bundle = response.json()
    assert bundle["resourceType"] == "Bundle" and bundle["type"] == "collection"
    resources = [e["resource"] for e in bundle["entry"]]
    decided = next(
        r
        for r in resources
        if r["resourceType"] == "AuditEvent" and r["subtype"][0]["code"] == "curation.decided"
    )
    assert decided["action"] == "U" and decided["outcome"] == "0"
    provenance = [r for r in resources if r["resourceType"] == "Provenance"]
    assert any(p["target"][0]["identifier"]["value"] == low["item_id"] for p in provenance)
    # An alpha auditor sees alpha's entries and system ones, never beta's.
    tenants = {
        e["valueString"]
        for r in resources
        if r["resourceType"] == "AuditEvent"
        for e in r["extension"]
        if e["url"] == "urn:hcgraph:tenant"
    }
    assert tenants <= {"hosp_alpha"}
    # The export itself is audited.
    audit = client.get(f"{API_PREFIX}/audit", headers=auditor).json()
    assert any(e["action"] == "audit.exported" for e in audit.get("entries", audit))
