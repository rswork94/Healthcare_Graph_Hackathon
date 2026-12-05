"""Builds chat models with explicit arguments only.

Nothing is read from ambient environment variables here: the API key and the
base URL both come from ``Settings``. See docs/DECISIONS.md (spike 5) for why:
an implicit client picks up ``ANTHROPIC_BASE_URL`` from the shell.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Literal

from langchain_anthropic import ChatAnthropic
from langchain_core.language_models.chat_models import BaseChatModel

from hcgraph.config import Settings, get_settings
from hcgraph.llm.capabilities import applied_temperature, capabilities

Effort = Literal["low", "medium", "high"]


class LlmUnavailableError(RuntimeError):
    """Raised when a live model is requested but cannot be built (mock mode or no key)."""


@dataclass(frozen=True)
class BuiltModel:
    model: BaseChatModel
    model_id: str
    requested_temperature: float | None
    applied_temperature: float | None


def build_chat_model(
    model_id: str,
    *,
    effort: Effort = "low",
    requested_temperature: float | None = None,
    max_tokens: int | None = None,
    timeout_s: float | None = None,
    settings: Settings | None = None,
) -> BuiltModel:
    """Construct a live chat model. Retries are off: the SRE ladder owns failure handling."""
    cfg = settings or get_settings()
    if cfg.mock_llm:
        raise LlmUnavailableError("mock mode is on; use hcgraph.llm.mock instead of a live model")
    if cfg.anthropic_api_key is None:
        raise LlmUnavailableError("HCGRAPH_ANTHROPIC_API_KEY is not set")

    caps = capabilities(model_id)
    applied = applied_temperature(model_id, requested_temperature)
    model = ChatAnthropic(
        model=model_id,
        api_key=cfg.anthropic_api_key,
        base_url=cfg.anthropic_base_url,
        max_tokens=max_tokens or cfg.llm_max_tokens,
        timeout=timeout_s or cfg.llm_timeout_s,
        max_retries=0,
        effort=effort if caps.supports_effort else None,
        temperature=applied,
    )
    return BuiltModel(
        model=model,
        model_id=model_id,
        requested_temperature=requested_temperature,
        applied_temperature=applied,
    )
