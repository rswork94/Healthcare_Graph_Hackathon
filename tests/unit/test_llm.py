from __future__ import annotations

import pytest
from pydantic import SecretStr

from hcgraph.config import Settings
from hcgraph.llm import (
    LlmUnavailableError,
    applied_temperature,
    build_chat_model,
    capabilities,
    estimate_cost_usd,
)


@pytest.mark.parametrize("model", ["claude-opus-5-5", "claude-sonnet-5-5"])
def test_claude_models_do_not_take_a_custom_temperature(model: str) -> None:
    caps = capabilities(model)
    assert not caps.supports_temperature and not caps.supports_forced_tool_choice
    assert caps.structured_output_method == "json_schema"
    assert applied_temperature(model, 0.0) is None
    assert applied_temperature(model, None) is None


def test_unknown_model_is_an_error() -> None:
    with pytest.raises(KeyError, match="no capability entry"):
        capabilities("some-future-model")


def test_cost_estimate_uses_cache_read_price() -> None:
    full = estimate_cost_usd("claude-opus-5-5", input_tokens=10_000, output_tokens=1_000)
    cached = estimate_cost_usd(
        "claude-opus-5-5", input_tokens=10_000, output_tokens=1_000, cache_read_tokens=8_000
    )
    assert full == pytest.approx(0.04 + 0.02)
    assert cached == pytest.approx((2_000 * 4 + 8_000 * 0.2 + 1_000 * 20) / 1e6)
    assert cached < full


def test_factory_refuses_in_mock_mode() -> None:
    with pytest.raises(LlmUnavailableError, match="mock mode"):
        build_chat_model("claude-opus-5-5")


def test_factory_refuses_without_a_key() -> None:
    settings = Settings(_env_file=None, mock_llm=False)  # type: ignore[call-arg]
    with pytest.raises(LlmUnavailableError, match="no model key"):
        build_chat_model("claude-opus-5-5", settings=settings)


def test_factory_passes_explicit_endpoint_and_drops_temperature(monkeypatch: pytest.MonkeyPatch) -> None:
    """No network: constructing the client does not call the API."""
    monkeypatch.setenv("ANTHROPIC_BASE_URL", "http://127.0.0.1:9/hijack")
    settings = Settings(_env_file=None, mock_llm=False, anthropic_api_key=SecretStr("test-key-not-real"))  # type: ignore[call-arg]
    built = build_chat_model("claude-opus-5-5", requested_temperature=0.0, effort="low", settings=settings)
    assert built.requested_temperature == 0.0 and built.applied_temperature is None
    client = built.model
    assert client.anthropic_api_url == "https://api.anthropic.com"  # type: ignore[attr-defined]
    assert client.max_retries == 0  # type: ignore[attr-defined]
    assert client.temperature is None  # type: ignore[attr-defined]
