"""Builds chat models with explicit arguments only.

Nothing is read from ambient environment variables here: the key, the base URL and the
provider all come from ``Settings`` or from the connection the console set. See
docs/DECISIONS.md (spike 5) for why: an implicit client picks up ``ANTHROPIC_BASE_URL`` (and
``ANTHROPIC_API_KEY``) from the shell, and through OpenRouter that would send an Anthropic key
to a third party.

Two providers, both speaking the Anthropic Messages API through the Anthropic SDK:

- ``openrouter`` (the default): OpenRouter's Anthropic-compatible endpoint, key sent as
  ``Authorization: Bearer``;
- ``anthropic``: ``api.anthropic.com``, key sent as ``x-api-key``.

Each provider's key comes from ``.env`` (``HCGRAPH_OPENROUTER_API_KEY``,
``HCGRAPH_ANTHROPIC_API_KEY``) or is typed into the console, which wins and is held in memory only.
"""

from __future__ import annotations

from collections.abc import Mapping
from dataclasses import dataclass
from typing import Literal

from langchain_anthropic import ChatAnthropic
from langchain_core.language_models.chat_models import BaseChatModel
from pydantic import SecretStr

from hcgraph.config import Settings, get_settings
from hcgraph.llm.capabilities import applied_temperature, capabilities

Effort = Literal["low", "medium", "high"]
Provider = Literal["openrouter", "anthropic"]
KeySource = Literal["console", "env"]

#: The providers the console offers, the default first.
PROVIDERS: dict[Provider, str] = {"openrouter": "OpenRouter", "anthropic": "Anthropic"}


@dataclass(frozen=True)
class ModelOption:
    """A model the console offers, and its name on OpenRouter."""

    model_id: str
    label: str
    openrouter_id: str
    note: str


#: The selectable models, the default first.
MODEL_CATALOGUE: tuple[ModelOption, ...] = (
    ModelOption(
        "claude-sonnet-5-5", "Claude Sonnet 5.5", "anthropic/claude-sonnet-5.5", "Default: fast and accurate"
    ),
    ModelOption("claude-haiku-5-5", "Claude Haiku 5.5", "anthropic/claude-haiku-5.5", "Fastest and cheapest"),
    ModelOption(
        "claude-opus-5-5", "Claude Opus 5.5", "anthropic/claude-opus-5.5", "Deeper reasoning, slower"
    ),
    ModelOption(
        "claude-fable-5-2", "Claude Fable 5.2", "anthropic/claude-fable-5.2", "Most capable, slowest"
    ),
)
SELECTABLE_MODELS: dict[str, ModelOption] = {m.model_id: m for m in MODEL_CATALOGUE}


class LlmUnavailableError(RuntimeError):
    """Raised when a live model is requested but cannot be built (mock mode or no key)."""


@dataclass(frozen=True)
class Connection:
    """Where live calls go, and with which key. The key never leaves this object unmasked."""

    provider: Provider
    key: SecretStr
    base_url: str
    #: "console" (typed into the UI, memory only) or "env" (environment / .env).
    source: KeySource


@dataclass(frozen=True)
class BuiltModel:
    model: BaseChatModel
    model_id: str
    requested_temperature: float | None
    applied_temperature: float | None


def env_key(settings: Settings, provider: Provider) -> SecretStr | None:
    return settings.openrouter_api_key if provider == "openrouter" else settings.anthropic_api_key


def default_provider(settings: Settings) -> Provider:
    """``HCGRAPH_LLM_PROVIDER`` if set; else OpenRouter, unless only an Anthropic key is configured."""
    if settings.llm_provider is not None:
        return settings.llm_provider
    if settings.anthropic_api_key is not None and settings.openrouter_api_key is None:
        return "anthropic"
    return "openrouter"


def resolve_connection(
    settings: Settings,
    provider: Provider | None = None,
    console_keys: Mapping[Provider, SecretStr] | None = None,
) -> Connection | None:
    """The chosen provider (default: ``default_provider``) with its console key, else its .env key.

    There is no silent switch to the other provider: without a key for the chosen one, ``None``.
    """
    chosen = provider or default_provider(settings)
    base_url = settings.openrouter_base_url if chosen == "openrouter" else settings.anthropic_base_url
    typed = (console_keys or {}).get(chosen)
    if typed is not None:
        return Connection(chosen, typed, base_url, "console")
    configured = env_key(settings, chosen)
    if configured is not None:
        return Connection(chosen, configured, base_url, "env")
    return None


def has_live_key(settings: Settings) -> bool:
    return resolve_connection(settings) is not None


def wire_model_id(model_id: str, provider: Provider) -> str:
    """The model name the provider expects (OpenRouter prefixes and dots its Claude names)."""
    if provider == "openrouter":
        option = SELECTABLE_MODELS.get(model_id)
        if option is None:
            raise LlmUnavailableError(f"{model_id!r} has no OpenRouter name; add it to MODEL_CATALOGUE")
        return option.openrouter_id
    return model_id


def build_chat_model(
    model_id: str,
    *,
    effort: Effort = "low",
    requested_temperature: float | None = None,
    max_tokens: int | None = None,
    timeout_s: float | None = None,
    settings: Settings | None = None,
    connection: Connection | None = None,
) -> BuiltModel:
    """Construct a live chat model. Retries are off: the SRE ladder owns failure handling.

    ``connection`` is the router's (the console may have chosen the provider or set a key);
    without one, mock mode refuses and the settings decide.
    """
    cfg = settings or get_settings()
    if connection is None:
        if cfg.mock_llm:
            raise LlmUnavailableError("mock mode is on; use hcgraph.llm.mock instead of a live model")
        connection = resolve_connection(cfg)
    if connection is None:
        raise LlmUnavailableError(
            "no model key: set HCGRAPH_OPENROUTER_API_KEY or HCGRAPH_ANTHROPIC_API_KEY, "
            "or paste one in the console"
        )

    caps = capabilities(model_id)
    applied = applied_temperature(model_id, requested_temperature)
    # Exactly one credential reaches the SDK, and none from the environment: LangChain fills an
    # unset api_key from ANTHROPIC_API_KEY, which would send an Anthropic key to OpenRouter.
    credential: dict[str, SecretStr] = (
        {"auth_token": connection.key, "api_key": SecretStr("")}
        if connection.provider == "openrouter"
        else {"api_key": connection.key}
    )
    model = ChatAnthropic(
        model=wire_model_id(model_id, connection.provider),
        base_url=connection.base_url,
        max_tokens=max_tokens or cfg.llm_max_tokens,
        timeout=timeout_s or cfg.llm_timeout_s,
        max_retries=0,
        effort=effort if caps.supports_effort else None,
        # Thinking stays on (it cannot be switched off on these models); its text is not shown,
        # so it is not summarised either: the answer text streams sooner.
        thinking={"type": "adaptive", "display": "omitted"} if caps.supports_effort else None,
        temperature=applied,
        **credential,
    )
    return BuiltModel(
        model=model,
        model_id=model_id,
        requested_temperature=requested_temperature,
        applied_temperature=applied,
    )
