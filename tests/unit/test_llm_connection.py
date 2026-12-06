"""The answering model and its provider, chosen at run time. No network: building a client calls nothing."""

from __future__ import annotations

import json

import pytest
from pydantic import SecretStr

from hcgraph.config import Settings
from hcgraph.llm import (
    MODEL_CATALOGUE,
    LlmUnavailableError,
    build_chat_model,
    capabilities,
    resolve_connection,
)
from hcgraph.llm.factory import default_provider, wire_model_id
from hcgraph.llm.mock import MOCK_MODEL_ID
from hcgraph.llm.router import ChatRouter, synthetic_traffic

#: Made-up keys in each provider's format: never sent anywhere (sockets are blocked).
FAKE_OPENROUTER_KEY = "sk-or-v1-" + "0123456789abcdef" * 3
FAKE_ANTHROPIC_KEY = "sk-ant-api03-" + "fedcba9876543210" * 3


def test_every_selectable_model_has_a_capability_entry_and_sonnet_is_the_default() -> None:
    assert MODEL_CATALOGUE[0].model_id == "claude-sonnet-5-5"
    assert Settings(_env_file=None).llm_primary_model == "claude-sonnet-5-5"  # type: ignore[call-arg]
    for option in MODEL_CATALOGUE:
        caps = capabilities(option.model_id)
        assert not caps.supports_temperature and caps.supports_effort
        assert option.openrouter_id.startswith("anthropic/claude-")
    assert capabilities("claude-haiku-5-5").usd_per_mtok_input == pytest.approx(0.10)


def test_openrouter_gets_only_its_own_key_whatever_the_shell_exports(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("ANTHROPIC_API_KEY", "sk-ant-ambient-not-a-real-key")
    monkeypatch.setenv("ANTHROPIC_AUTH_TOKEN", "ambient-token-not-real")
    monkeypatch.setenv("ANTHROPIC_BASE_URL", "http://127.0.0.1:9/hijack")
    settings = Settings(_env_file=None, mock_llm=True)  # type: ignore[call-arg]
    connection = resolve_connection(settings, "openrouter", {"openrouter": SecretStr(FAKE_OPENROUTER_KEY)})
    assert connection is not None and connection.provider == "openrouter"
    built = build_chat_model("claude-sonnet-5-5", settings=settings, connection=connection)
    client = built.model._async_client  # type: ignore[attr-defined]
    assert str(client.base_url).rstrip("/") == "https://openrouter.ai/api"
    assert client.api_key is None and client.auth_token == FAKE_OPENROUTER_KEY
    assert built.model.model == "anthropic/claude-sonnet-5.5"  # type: ignore[attr-defined]
    assert built.model.max_retries == 0  # type: ignore[attr-defined]


def test_openrouter_is_the_default_and_a_console_key_wins_over_env() -> None:
    both = Settings(  # type: ignore[call-arg]
        _env_file=None,
        anthropic_api_key=SecretStr(FAKE_ANTHROPIC_KEY),
        openrouter_api_key=SecretStr(FAKE_OPENROUTER_KEY),
    )
    from_env = resolve_connection(both)
    assert from_env is not None and (from_env.provider, from_env.source) == ("openrouter", "env")
    typed = resolve_connection(both, "openrouter", {"openrouter": SecretStr(FAKE_OPENROUTER_KEY)})
    assert typed is not None and typed.source == "console"
    anthropic = resolve_connection(both, "anthropic")
    assert anthropic is not None and (anthropic.provider, anthropic.base_url) == (
        "anthropic",
        "https://api.anthropic.com",
    )
    # An .env with only an Anthropic key keeps working without choosing the provider.
    anthropic_only = Settings(_env_file=None, anthropic_api_key=SecretStr(FAKE_ANTHROPIC_KEY))  # type: ignore[call-arg]
    assert default_provider(anthropic_only) == "anthropic"
    assert default_provider(Settings(_env_file=None)) == "openrouter"  # type: ignore[call-arg]
    # No silent switch: a chosen provider without a key has no connection.
    assert resolve_connection(anthropic_only, "openrouter") is None
    assert resolve_connection(Settings(_env_file=None)) is None  # type: ignore[call-arg]


def test_the_anthropic_route_sends_its_key_as_an_api_key() -> None:
    settings = Settings(_env_file=None, anthropic_api_key=SecretStr(FAKE_ANTHROPIC_KEY))  # type: ignore[call-arg]
    connection = resolve_connection(settings, "anthropic")
    built = build_chat_model("claude-haiku-5-5", settings=settings, connection=connection)
    client = built.model._async_client  # type: ignore[attr-defined]
    assert client.api_key == FAKE_ANTHROPIC_KEY and client.auth_token is None
    assert built.model.model == "claude-haiku-5-5"  # type: ignore[attr-defined]


def test_a_model_without_an_openrouter_name_is_refused() -> None:
    assert wire_model_id("claude-opus-5-5", "anthropic") == "claude-opus-5-5"
    with pytest.raises(LlmUnavailableError, match="no OpenRouter name"):
        wire_model_id("claude-unknown-1", "openrouter")


def test_the_router_stays_on_the_mock_until_the_console_sets_a_key() -> None:
    router = ChatRouter(Settings(_env_file=None, mock_llm=True))  # type: ignore[call-arg]
    assert router.mock and router.describe()["mode"] == "mock" and router.provider == "openrouter"
    router.set_key("openrouter", SecretStr(FAKE_OPENROUTER_KEY))
    assert not router.mock
    assert (router.model_id("primary"), router.model_id("fallback")) == (
        "claude-sonnet-5-5",
        "claude-haiku-5-5",
    )
    described = router.describe()
    assert (described["mode"], described["provider"], described["key_source"]) == (
        "live",
        "openrouter",
        "console",
    )
    assert FAKE_OPENROUTER_KEY not in json.dumps(described)
    with synthetic_traffic():  # demo traffic never reaches the model, key or not
        assert router.mock and router.model_id("primary") == MOCK_MODEL_ID
    router.select_provider("anthropic")  # no Anthropic key yet: back to the mock
    assert router.mock and router.describe()["key_source"] is None
    router.set_key("anthropic", SecretStr(FAKE_ANTHROPIC_KEY))
    assert not router.mock and router.connection.provider == "anthropic"  # type: ignore[union-attr]
    sources = {p["id"]: p["key_source"] for p in router.describe()["providers"]}
    assert sources == {"openrouter": "console", "anthropic": "console"}
    router.set_key("anthropic", None)
    assert router.mock


def test_a_key_in_env_answers_live_without_the_console() -> None:
    live = Settings(_env_file=None, mock_llm=False, openrouter_api_key=SecretStr(FAKE_OPENROUTER_KEY))  # type: ignore[call-arg]
    router = ChatRouter(live)
    assert not router.mock and router.describe()["key_source"] == "env"
    keyless = ChatRouter(Settings(_env_file=None, mock_llm=False))  # type: ignore[call-arg]
    assert keyless.mock  # no key at all: the mock answers rather than every call failing


def test_a_malformed_key_is_refused_without_repeating_it() -> None:
    router = ChatRouter(Settings(_env_file=None, mock_llm=True))  # type: ignore[call-arg]
    with pytest.raises(ValueError, match="OpenRouter key") as refused:
        router.set_key("openrouter", SecretStr(FAKE_ANTHROPIC_KEY))
    assert FAKE_ANTHROPIC_KEY not in str(refused.value) and router.mock
    with pytest.raises(ValueError, match="Anthropic key") as refused:
        router.set_key("anthropic", SecretStr(FAKE_OPENROUTER_KEY))
    assert FAKE_OPENROUTER_KEY not in str(refused.value) and router.mock
    with pytest.raises(ValueError, match="unknown provider"):
        router.select_provider("openai")


def test_the_model_can_be_switched_and_every_choice_states_its_cost() -> None:
    router = ChatRouter(Settings(_env_file=None, mock_llm=True))  # type: ignore[call-arg]
    router.set_key("openrouter", SecretStr(FAKE_OPENROUTER_KEY))
    router.select_model("claude-haiku-5-5")
    assert router.model_id("primary") == "claude-haiku-5-5"
    with pytest.raises(ValueError, match="unknown model"):
        router.select_model("claude-unknown-1")
    costs = {m["id"]: m["usd_per_question"] for m in router.describe()["models"]}
    assert costs["claude-sonnet-5-5"] == pytest.approx(0.014)  # 4,000 in at $2/M + 600 out at $10/M
    assert costs["claude-haiku-5-5"] < costs["claude-sonnet-5-5"] < costs["claude-opus-5-5"]


def test_a_failed_call_is_remembered_by_type_and_status_only() -> None:
    class AuthenticationError(Exception):
        status_code = 401

    router = ChatRouter(Settings(_env_file=None, mock_llm=True))  # type: ignore[call-arg]
    router.note_call(AuthenticationError(f"invalid key {FAKE_OPENROUTER_KEY}"))
    assert router.describe()["last_error"] == "AuthenticationError (HTTP 401)"
    router.note_call(None)
    assert router.last_error is None and router.last_ok_at is not None
