"""Test setup: mock mode, no dotenv file, no network, state under a temp directory.

The environment is fixed at import time, before any ``hcgraph`` module is
imported, so the developer's real ``.env`` (which holds a live API key) is never
read by a test. Sockets are blocked by pytest-socket (see pyproject.toml).
"""

from __future__ import annotations

import os
from collections.abc import Iterator
from pathlib import Path

import pytest

os.environ["HCGRAPH_ENV_FILE"] = ""
os.environ["HCGRAPH_ENV"] = "test"
os.environ["HCGRAPH_MOCK_LLM"] = "true"
os.environ["HCGRAPH_STORAGE_BACKEND"] = "local"
os.environ["HCGRAPH_LOG_JSON"] = "false"
# Deterministic hashed vectors: no model download, no ONNX runtime in tests.
os.environ["HCGRAPH_EMBEDDING_BACKEND"] = "hash"
for _name in (
    "HCGRAPH_ANTHROPIC_API_KEY",
    "ANTHROPIC_API_KEY",
    "HCGRAPH_OPENROUTER_API_KEY",
    "HCGRAPH_REDIS_URL",
    "HCGRAPH_KILL_SWITCH",
):
    os.environ.pop(_name, None)

from hcgraph.config import REPO_ROOT, Settings, get_settings  # noqa: E402


@pytest.fixture(autouse=True)
def isolated_settings(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Iterator[Settings]:
    """Each test gets its own var and data directories and key registry; real prompts and config are reused.

    The local Blob and graph stores live under the data directory, so a test can
    never write into the repository's ``data/processed``. The gazetteer, the
    extraction cache and the bundled snapshot have their own settings and still
    point at the committed files.
    """
    monkeypatch.setenv("HCGRAPH_VAR_DIR", str(tmp_path / "var"))
    monkeypatch.setenv("HCGRAPH_DATA_DIR", str(tmp_path / "data"))
    monkeypatch.setenv("HCGRAPH_API_KEYS_FILE", str(tmp_path / "api_keys.yaml"))
    # Whether `make web` has been run must not change which routes a test sees.
    monkeypatch.setenv("HCGRAPH_WEB_DIST_DIR", str(tmp_path / "no-web"))
    get_settings.cache_clear()
    yield get_settings()
    get_settings.cache_clear()


@pytest.fixture
def repo_root() -> Path:
    return REPO_ROOT
