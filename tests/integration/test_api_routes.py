"""The M2 API surface: query, stream, graph explorer, telemetry, SRE, chaos, config, audit, MCP over HTTP."""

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
from hcgraph.security import Role

QUESTION = "What prior authorization is required when clarithromycin is co-prescribed with apixaban?"


@pytest.fixture
def app(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> FastAPI:
    flags = tmp_path / "flags.yaml"
    flags.write_text(
        yaml.safe_dump({"chaos": True, "feedback": True, "prometheus_metrics": True}), encoding="utf-8"
    )
    monkeypatch.setenv("HCGRAPH_FLAGS_FILE", str(flags))
    monkeypatch.setenv("HCGRAPH_SRE_TICK_S", "3600")
    monkeypatch.setenv("HCGRAPH_DEMO_MODE", "true")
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


def test_query_answers_with_citations_and_records_a_trace(app: FastAPI, client: TestClient) -> None:
    viewer, operator = key(app, Role.VIEWER), key(app, Role.OPERATOR)
    body = client.post(f"{API_PREFIX}/query", json={"query": QUESTION}, headers=viewer).json()
    assert body["answer_mode"] == "llm_primary" and body["citations"]
    assert body["metrics"]["token_reduction_pct"] >= 40
    # Viewers cannot read telemetry; operators can, including the stored response for the replay view.
    assert client.get(f"{API_PREFIX}/traces", headers=viewer).status_code == 403
    listed = client.get(f"{API_PREFIX}/traces", headers=operator).json()
    assert any(t["trace_id"] == body["trace_id"] for t in listed["traces"])
    detail = client.get(f"{API_PREFIX}/traces/{body['trace_id']}", headers=operator).json()
    assert (
        detail["trace"]["answer_mode"] == "llm_primary"
        and detail["edges"]
        and "Graph facts" in detail["context_text"]
    )
    # Another tenant's auditor cannot open it.
    other = key(app, Role.AUDITOR, "hosp_beta")
    assert client.get(f"{API_PREFIX}/traces/{body['trace_id']}", headers=other).status_code == 404
    # M8: the replay is answered afresh from the trace's pinned versions (never from the cache)
    # and rebuilds the identical context and prompt.
    replayed = client.post(f"{API_PREFIX}/replay/{body['trace_id']}", headers=operator).json()
    assert replayed["replay"]["answer_mode"] == "llm_primary" and replayed["same_citations"] is True
    assert replayed["same_context"] is True and replayed["same_prompt"] is True, replayed["notes"]
    assert replayed["pinned"]["graph_version"] == body["provenance"]["graph_version"]


def test_bad_overrides_are_rejected(app: FastAPI, client: TestClient) -> None:
    viewer = key(app, Role.VIEWER)
    response = client.post(
        f"{API_PREFIX}/query", json={"query": QUESTION, "overrides": {"max_hops": 9}}, headers=viewer
    )
    assert response.status_code == 422


def test_stream_and_compare(app: FastAPI, client: TestClient) -> None:
    viewer = key(app, Role.VIEWER)
    with client.stream(
        "POST", f"{API_PREFIX}/query/stream", json={"query": QUESTION}, headers=viewer
    ) as stream:
        text = "".join(stream.iter_text())
    events = [json.loads(line[6:]) for line in text.splitlines() if line.startswith("data: ")]
    assert events[0]["node"] == "sre_gate" and events[-1]["type"] == "response"
    compared = client.post(f"{API_PREFIX}/query/compare", json={"query": QUESTION}, headers=viewer).json()
    assert (
        compared["flat"]["metrics"]["baseline_context_tokens"]
        == compared["flat"]["metrics"]["sent_context_tokens"]
    )
    assert compared["graph"]["citations"]


def test_graph_explorer(app: FastAPI, client: TestClient) -> None:
    viewer = key(app, Role.VIEWER)
    stats = client.get(f"{API_PREFIX}/graph/stats", headers=viewer).json()
    assert stats["entities"] > 100 and stats["graph_version"].startswith("g-")
    assert all(d["tenant"] in {"hosp_alpha", "shared"} for d in stats["document_list"])
    overview = client.get(f"{API_PREFIX}/graph/overview?limit=50", headers=viewer).json()
    assert len(overview["nodes"]) == 50 and overview["links"]
    found = client.get(f"{API_PREFIX}/graph/search?q=apixaban", headers=viewer).json()["results"]
    entity_id = found[0]["id"]
    entity = client.get(f"{API_PREFIX}/graph/entity/{entity_id}", headers=viewer).json()
    assert entity["edges"]
    edge_id = entity["edges"][0]["edge_id"]
    edge = client.get(f"{API_PREFIX}/graph/edge/{edge_id}", headers=viewer).json()
    assert edge["passages"]
    chunk = client.get(f"{API_PREFIX}/graph/chunk/{edge['passages'][0]['chunk_id']}", headers=viewer).json()
    assert chunk["text"]
    hood = client.get(f"{API_PREFIX}/graph/neighborhood?entity_id={entity_id}", headers=viewer).json()
    assert hood["center"] == entity_id and hood["links"]
    cypher = client.post(
        f"{API_PREFIX}/graph/cypher",
        json={"query": f"MATCH (a {{id: '{entity_id}'}})-[r]->(b) RETURN b.name LIMIT 5"},
        headers=viewer,
    ).json()
    assert cypher["mcp"]["server"] == "mcp-azure-cosmos-graph"
    gremlin = client.post(
        f"{API_PREFIX}/graph/gremlin",
        json={"query": f"g.V('{entity_id}').outE().inV().values('name').limit(5)"},
        headers=viewer,
    ).json()
    assert gremlin["mcp"]["server"] == "mcp-azure-cosmos-graph" and gremlin["results"]
    dag = client.get(f"{API_PREFIX}/dag", headers=viewer).json()
    assert "citation_verify" in dag["query"]["nodes"] and "write_report" in dag["ops"]["nodes"]
    assert "graph TD" in dag["query"]["mermaid"] or "flowchart" in dag["query"]["mermaid"]


def test_chaos_sre_and_incidents(app: FastAPI, client: TestClient) -> None:
    operator, viewer = key(app, Role.OPERATOR), key(app, Role.VIEWER)
    assert client.post(f"{API_PREFIX}/chaos", json={"kind": "llm_429"}, headers=viewer).status_code == 403
    injected = client.post(
        f"{API_PREFIX}/chaos", json={"kind": "llm_429", "duration_s": 60}, headers=operator
    )
    assert injected.status_code == 200
    for n in range(6):
        client.post(f"{API_PREFIX}/query", json={"query": f"{QUESTION} {n}"}, headers=viewer)
    tick = client.post(f"{API_PREFIX}/sre/tick", headers=operator).json()
    assert tick["sre"]["state"]["state"] in {"elevated", "open"} and tick["incident_id"]
    incident = client.get(f"{API_PREFIX}/incidents/{tick['incident_id']}", headers=operator).json()
    assert "## Root cause" in incident["report_markdown"]
    assert client.get(f"{API_PREFIX}/incidents", headers=operator).json()["incidents"]
    cleared = client.delete(f"{API_PREFIX}/chaos", headers=operator).json()
    assert cleared["faults"] == []
    kpis = client.get(f"{API_PREFIX}/kpis", headers=operator).json()
    assert kpis["targets"]["p95_ms"]["target"] == 2500 and kpis["live"]["requests"] >= 6
    # The committed evaluation run is served, in the shape the console reads (configs.graph.summary).
    assert kpis["evaluation"]["configs"]["graph"]["summary"]["context_recall"]["value"] >= 0.9
    assert "hcgraph_breaker_level" in client.get("/metrics").text
    audit = client.get(f"{API_PREFIX}/audit", headers=operator).json()
    assert any(e["action"] == "chaos.inject" for e in audit["entries"]) and audit["verification"]["ok"]


def test_config_and_flags_are_validated_and_audited(app: FastAPI, client: TestClient) -> None:
    admin, operator = key(app, Role.ADMIN), key(app, Role.OPERATOR)
    changed = client.put(
        f"{API_PREFIX}/config", json={"values": {"prune_top_k_edges": 10}}, headers=operator
    ).json()
    assert changed["changed"]["prune_top_k_edges"] == {"from": 15, "to": 10}
    assert (
        client.put(
            f"{API_PREFIX}/config", json={"values": {"chunk_size_tokens": 300}}, headers=operator
        ).status_code
        == 422
    )
    assert (
        client.put(f"{API_PREFIX}/config", json={"values": {"max_hops": 7}}, headers=operator).status_code
        == 422
    )
    assert client.get(f"{API_PREFIX}/config/history", headers=operator).json()["history"]
    assert (
        client.put(f"{API_PREFIX}/flags", json={"values": {"nope": True}}, headers=admin).status_code == 422
    )
    client.put(f"{API_PREFIX}/flags", json={"values": {"chaos": False}}, headers=admin)
    assert client.get(f"{API_PREFIX}/chaos", headers=admin).status_code == 404


def test_demo_keys_work_from_this_machine(client: TestClient) -> None:
    keys = client.get(f"{API_PREFIX}/demo/keys").json()["keys"]
    assert set(keys) == {
        "alpha_viewer",
        "alpha_operator",
        "alpha_admin",
        "alpha_curator",
        "alpha_auditor",
        "beta_viewer",
    }
    who = client.get(f"{API_PREFIX}/whoami", headers={"X-API-Key": keys["beta_viewer"]}).json()
    assert who["hospital_tenant_id"] == "hosp_beta"
    curator = client.get(f"{API_PREFIX}/whoami", headers={"X-API-Key": keys["alpha_curator"]}).json()
    auditor = client.get(f"{API_PREFIX}/whoami", headers={"X-API-Key": keys["alpha_auditor"]}).json()
    assert curator["role"] == "curator" and "curation:write" in curator["scopes"]
    assert auditor["role"] == "auditor" and "audit:read" in auditor["scopes"]


def _rpc(
    client: TestClient,
    path: str,
    headers: dict[str, str],
    method: str,
    params: dict[str, object],
    id_: int | None,
) -> tuple[int, dict[str, str], str]:
    payload: dict[str, object] = {"jsonrpc": "2.0", "method": method, "params": params}
    if id_ is not None:
        payload["id"] = id_
    response = client.post(
        path, json=payload, headers={**headers, "Accept": "application/json, text/event-stream"}
    )
    return response.status_code, dict(response.headers), response.text


def test_mcp_servers_over_http_need_an_mcp_key(app: FastAPI, client: TestClient) -> None:
    path = "/mcp/graph/"
    init = {
        "protocolVersion": "2025-06-18",
        "capabilities": {},
        "clientInfo": {"name": "test", "version": "1"},
    }
    status, _, _ = _rpc(client, path, {}, "initialize", init, 1)
    assert status == 401
    viewer = {"Authorization": "Bearer " + key(app, Role.VIEWER)["X-API-Key"]}
    status, _, _ = _rpc(client, path, viewer, "initialize", init, 1)
    assert status in {401, 403}
    operator = {"Authorization": "Bearer " + key(app, Role.OPERATOR)["X-API-Key"]}
    status, headers, _ = _rpc(client, path, operator, "initialize", init, 1)
    assert status == 200
    session = {**operator, "mcp-session-id": headers.get("mcp-session-id", "")}
    _rpc(client, path, session, "notifications/initialized", {}, None)
    status, _, text = _rpc(client, path, session, "tools/list", {}, 2)
    assert status == 200 and "traverse_subgraph" in text and "hospital_tenant_id" not in text
    status, _, text = _rpc(
        client,
        path,
        session,
        "tools/call",
        {"name": "get_entity", "arguments": {"entity_id": "drug:apixaban"}},
        3,
    )
    assert status == 200 and "apixaban" in text.casefold()
