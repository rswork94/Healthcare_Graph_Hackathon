from __future__ import annotations

import json
from collections.abc import Iterator
from pathlib import Path
from typing import Annotated

import pytest
from fastapi import Depends, FastAPI
from fastapi.testclient import TestClient

from hcgraph.api.app import API_PREFIX, create_app
from hcgraph.api.deps import AppState, require
from hcgraph.config import get_settings
from hcgraph.security import Principal, Role, Scope


@pytest.fixture
def app() -> FastAPI:
    application = create_app(get_settings())

    @application.get(f"{API_PREFIX}/_test/chaos")
    async def chaos_only(_: Annotated[Principal, Depends(require(Scope.CHAOS))]) -> dict[str, bool]:
        return {"ok": True}

    return application


@pytest.fixture
def client(app: FastAPI) -> Iterator[TestClient]:
    with TestClient(app) as test_client:
        yield test_client


def _key(app: FastAPI, role: Role, tenant: str = "hosp_alpha") -> dict[str, str]:
    state: AppState = app.state.hc
    key, _ = state.keys.create(hospital_tenant_id=tenant, role=role)
    return {"X-API-Key": key}


def test_probes_need_no_key(client: TestClient) -> None:
    assert client.get("/healthz").json() == {"status": "ok"}
    ready = client.get("/readyz")
    assert ready.status_code == 200 and ready.json()["ready"] is True


def test_api_requires_a_key(client: TestClient) -> None:
    assert client.get(f"{API_PREFIX}/info").status_code == 401
    assert client.get(f"{API_PREFIX}/info", headers={"X-API-Key": "hcg_" + "x" * 32}).status_code == 401


def test_info_reports_every_version(app: FastAPI, client: TestClient) -> None:
    body = client.get(f"{API_PREFIX}/info", headers=_key(app, Role.VIEWER)).json()
    assert body["api_version"] == "v1" and body["mock_llm"] is True
    assert body["primary_model"] == "claude-sonnet-5-5" and body["fallback_model"] == "claude-haiku-5-5"
    assert set(body["prompts"]) >= {"costar", "extraction", "guard", "rca"}
    for field in ("app_version", "git_sha", "config_snapshot_id", "guard_rules_version", "graph_version"):
        assert body[field]


def test_bearer_header_is_accepted(app: FastAPI, client: TestClient) -> None:
    key = _key(app, Role.VIEWER)["X-API-Key"]
    body = client.get(f"{API_PREFIX}/whoami", headers={"Authorization": f"Bearer {key}"}).json()
    assert body["hospital_tenant_id"] == "hosp_alpha" and body["role"] == "viewer"
    assert "query" in body["scopes"] and "chaos" not in body["scopes"]


def test_config_exposes_the_six_hyperparameters(app: FastAPI, client: TestClient) -> None:
    body = client.get(f"{API_PREFIX}/config", headers=_key(app, Role.VIEWER)).json()
    assert body["values"]["max_hops"] == 2 and body["values"]["rrf_k"] == 60
    assert {spec["name"] for spec in body["registry"]} == set(body["values"])
    assert body["snapshot_id"].startswith("cfg-")


def test_missing_scope_is_403_and_audited(app: FastAPI, client: TestClient) -> None:
    assert client.get(f"{API_PREFIX}/_test/chaos", headers=_key(app, Role.VIEWER)).status_code == 403
    assert client.get(f"{API_PREFIX}/_test/chaos", headers=_key(app, Role.OPERATOR)).status_code == 200
    state: AppState = app.state.hc
    denied = [e for e in state.audit.entries() if e.action == "access.denied"]
    assert len(denied) == 1 and denied[0].target == "chaos" and denied[0].role == "viewer"
    assert state.audit.verify().ok


def test_kill_switch_returns_503(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("HCGRAPH_KILL_SWITCH", "true")
    get_settings.cache_clear()
    application = create_app(get_settings())
    with TestClient(application) as test_client:
        assert test_client.get("/healthz").status_code == 200
        assert test_client.get(f"{API_PREFIX}/info", headers=_key(application, Role.ADMIN)).status_code == 503


def test_security_headers_and_body_limit(app: FastAPI, client: TestClient) -> None:
    response = client.get("/healthz")
    assert response.headers["X-Content-Type-Options"] == "nosniff"
    assert response.headers["X-Frame-Options"] == "DENY"
    too_big = client.post(f"{API_PREFIX}/whoami", content=b"x" * 70_000, headers=_key(app, Role.VIEWER))
    assert too_big.status_code == 413


def test_openapi_matches_the_committed_contract(repo_root: Path) -> None:
    """A change to the public API must be deliberate: run `make openapi` and review the diff."""
    committed = json.loads((repo_root / "openapi.json").read_text(encoding="utf-8"))
    assert create_app(get_settings()).openapi() == committed
