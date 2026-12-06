"""The first page's model bar and the streamed answer, through the API (mock model, no network)."""

from __future__ import annotations

import json
from collections.abc import Iterator
from itertools import pairwise
from pathlib import Path
from typing import Any

import pytest
import yaml
from fastapi import FastAPI
from fastapi.testclient import TestClient

from hcgraph.api.app import API_PREFIX, create_app
from hcgraph.api.deps import AppState
from hcgraph.config import get_settings
from hcgraph.security import Role

FAKE_OPENROUTER_KEY = "sk-or-v1-" + "fedcba9876543210" * 3
QUESTION = {
    "query": "When fluconazole is added to warfarin, which enzyme or transporter explains the interaction, "
    "how should it be managed, and which test monitors warfarin?"
}


def make_app(tmp_path: Path, monkeypatch: pytest.MonkeyPatch, **flags: bool) -> FastAPI:
    if flags:
        path = tmp_path / "flags.yaml"
        path.write_text(yaml.safe_dump(flags), encoding="utf-8")
        monkeypatch.setenv("HCGRAPH_FLAGS_FILE", str(path))
        get_settings.cache_clear()
    return create_app(get_settings())


@pytest.fixture
def app(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> FastAPI:
    return make_app(tmp_path, monkeypatch)


@pytest.fixture
def client(app: FastAPI) -> Iterator[TestClient]:
    with TestClient(app) as test_client:
        yield test_client


def headers(app: FastAPI, role: Role) -> dict[str, str]:
    state: AppState = app.state.hc
    key, _ = state.keys.create(hospital_tenant_id="hosp_alpha", role=role)
    return {"X-API-Key": key}


def stream(client: TestClient, auth: dict[str, str]) -> list[dict[str, Any]]:
    events: list[dict[str, Any]] = []
    with client.stream("POST", f"{API_PREFIX}/query/stream", json=QUESTION, headers=auth) as response:
        assert response.status_code == 200
        for line in response.iter_lines():
            if line.startswith("data: "):
                events.append(json.loads(line[len("data: ") :]))
    return events


def test_any_role_reads_the_model_but_only_an_admin_changes_it(app: FastAPI, client: TestClient) -> None:
    viewer = headers(app, Role.VIEWER)
    status = client.get(f"{API_PREFIX}/llm", headers=viewer).json()
    assert (status["mode"], status["model"], status["fallback_model"]) == (
        "mock",
        "claude-sonnet-5-5",
        "claude-haiku-5-5",
    )
    assert status["models"][0]["id"] == "claude-sonnet-5-5"
    assert (
        client.put(f"{API_PREFIX}/llm", json={"model": "claude-opus-5-5"}, headers=viewer).status_code == 403
    )
    assert (
        client.put(f"{API_PREFIX}/llm", json={"api_key": FAKE_OPENROUTER_KEY}, headers=viewer).status_code
        == 403
    )


def test_an_admin_sets_the_model_and_key_and_the_key_never_comes_back(
    app: FastAPI, client: TestClient
) -> None:
    admin = headers(app, Role.ADMIN)
    switched = client.put(f"{API_PREFIX}/llm", json={"model": "claude-haiku-5-5"}, headers=admin)
    assert switched.status_code == 200 and switched.json()["model"] == "claude-haiku-5-5"

    connected = client.put(
        f"{API_PREFIX}/llm", json={"provider": "openrouter", "api_key": FAKE_OPENROUTER_KEY}, headers=admin
    )
    assert connected.status_code == 200
    body = connected.json()
    assert (body["mode"], body["provider"], body["key_source"]) == ("live", "openrouter", "console")
    assert FAKE_OPENROUTER_KEY not in connected.text
    assert FAKE_OPENROUTER_KEY not in client.get(f"{API_PREFIX}/llm", headers=admin).text

    info = client.get(f"{API_PREFIX}/info", headers=admin).json()
    assert info["primary_model"] == "claude-haiku-5-5" and info["mock_llm"] is False
    sre = app.state.hc.require_engine().sre.state
    assert sre.model == "claude-haiku-5-5"

    audit = client.get(f"{API_PREFIX}/audit", headers=admin)
    entries = [e for e in audit.json()["entries"] if e["action"] == "llm.update"]
    assert [e["detail"]["key"] for e in entries][-2:] == ["unchanged", "set"]
    assert FAKE_OPENROUTER_KEY not in audit.text

    anthropic = client.put(f"{API_PREFIX}/llm", json={"provider": "anthropic"}, headers=admin).json()
    assert (anthropic["mode"], anthropic["provider"], anthropic["key_source"]) == ("mock", "anthropic", None)
    back = client.put(
        f"{API_PREFIX}/llm", json={"provider": "openrouter", "clear_api_key": True}, headers=admin
    ).json()
    assert (back["mode"], back["key_source"]) == ("mock", None)


def test_a_malformed_key_or_unknown_model_is_refused_without_echo(app: FastAPI, client: TestClient) -> None:
    admin = headers(app, Role.ADMIN)
    wrong = "sk-ant-api03-" + "z" * 40
    refused = client.put(
        f"{API_PREFIX}/llm", json={"provider": "openrouter", "api_key": wrong}, headers=admin
    )
    assert refused.status_code == 422 and wrong not in refused.text
    unknown = client.put(f"{API_PREFIX}/llm", json={"model": "claude-unknown-1"}, headers=admin)
    assert unknown.status_code == 422
    assert client.put(f"{API_PREFIX}/llm", json={"provider": "openai"}, headers=admin).status_code == 422
    both = client.put(
        f"{API_PREFIX}/llm",
        json={"api_key": FAKE_OPENROUTER_KEY, "clear_api_key": True},
        headers=admin,
    )
    assert both.status_code == 422 and FAKE_OPENROUTER_KEY not in both.text
    assert client.get(f"{API_PREFIX}/llm", headers=admin).json()["mode"] == "mock"


def test_the_answer_streams_as_drafts_before_the_verified_response(app: FastAPI, client: TestClient) -> None:
    events = stream(client, headers(app, Role.VIEWER))
    kinds = [e["type"] for e in events]
    assert "draft" in kinds and kinds[-1] == "response"
    assert kinds.index("draft") < kinds.index("response")
    drafts = [e for e in events if e["type"] == "draft"]
    assert all(e["attempt"] >= 1 and e["text"] for e in drafts)
    # Each draft is the whole text so far: it only grows within an attempt.
    assert all(len(a["text"]) <= len(b["text"]) for a, b in pairwise(drafts))
    response = events[-1]["response"]
    assert response["answer_mode"] == "llm_primary" and response["citations"]
    # The draft arrived while the reason node ran: before citation_verify reported.
    nodes = [e.get("node") for e in events]
    assert kinds.index("draft") < nodes.index("citation_verify")


def test_without_the_flag_only_node_progress_streams(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    app = make_app(tmp_path, monkeypatch, answer_streaming=False)
    with TestClient(app) as client:
        kinds = {e["type"] for e in stream(client, headers(app, Role.VIEWER))}
    assert kinds == {"node", "response"}
