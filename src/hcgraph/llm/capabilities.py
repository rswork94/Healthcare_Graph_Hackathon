"""What each selectable Claude model accepts, and what it costs.

Opus 5.5 and Sonnet 5.5 were measured in the M0 spike (docs/DECISIONS.md, spike 5); Haiku 5.5
and Fable 5.2 follow Anthropic's published model table (2026-11). Prices are Anthropic's list
prices, which OpenRouter charges unchanged for these models.

The case study fixes temperature 0.0 for synthesis and 0.1 for extraction. These models reject
a custom temperature, so the request is recorded as *requested* and what was actually sent as
*applied* (``None`` = provider default).
"""

from __future__ import annotations

from dataclasses import dataclass

CAPABILITY_TABLE_VERSION = "cap-2"


@dataclass(frozen=True)
class ModelCapabilities:
    model: str
    provider: str
    supports_temperature: bool
    #: Depth control. Thinking cannot be switched off on these models.
    supports_effort: bool
    #: ``with_structured_output(method=...)`` to use.
    structured_output_method: str
    #: Forcing a specific tool is rejected; tool choice must stay automatic.
    supports_forced_tool_choice: bool
    min_cacheable_prompt_tokens: int
    usd_per_mtok_input: float
    usd_per_mtok_output: float
    usd_per_mtok_cache_read: float


_TABLE: dict[str, ModelCapabilities] = {
    "claude-opus-5-5": ModelCapabilities(
        model="claude-opus-5-5",
        provider="anthropic",
        supports_temperature=False,
        supports_effort=True,
        structured_output_method="json_schema",
        supports_forced_tool_choice=False,
        min_cacheable_prompt_tokens=512,
        usd_per_mtok_input=4.0,
        usd_per_mtok_output=20.0,
        usd_per_mtok_cache_read=0.20,
    ),
    "claude-sonnet-5-5": ModelCapabilities(
        model="claude-sonnet-5-5",
        provider="anthropic",
        supports_temperature=False,
        supports_effort=True,
        structured_output_method="json_schema",
        supports_forced_tool_choice=False,
        min_cacheable_prompt_tokens=512,
        usd_per_mtok_input=2.0,
        usd_per_mtok_output=10.0,
        usd_per_mtok_cache_read=0.10,
    ),
    "claude-haiku-5-5": ModelCapabilities(
        model="claude-haiku-5-5",
        provider="anthropic",
        supports_temperature=False,
        supports_effort=True,
        structured_output_method="json_schema",
        supports_forced_tool_choice=True,
        min_cacheable_prompt_tokens=2048,
        usd_per_mtok_input=0.10,
        usd_per_mtok_output=0.50,
        usd_per_mtok_cache_read=0.01,
    ),
    "claude-fable-5-2": ModelCapabilities(
        model="claude-fable-5-2",
        provider="anthropic",
        supports_temperature=False,
        supports_effort=True,
        structured_output_method="json_schema",
        supports_forced_tool_choice=False,
        min_cacheable_prompt_tokens=512,
        usd_per_mtok_input=8.0,
        usd_per_mtok_output=40.0,
        usd_per_mtok_cache_read=0.20,
    ),
}


def capabilities(model: str) -> ModelCapabilities:
    try:
        return _TABLE[model]
    except KeyError:
        raise KeyError(
            f"no capability entry for model {model!r}; add one to hcgraph.llm.capabilities"
        ) from None


def applied_temperature(model: str, requested: float | None) -> float | None:
    """The temperature that will actually be sent (``None`` = not sent, provider default)."""
    if requested is None:
        return None
    return requested if capabilities(model).supports_temperature else None


def estimate_cost_usd(
    model: str,
    *,
    input_tokens: int,
    output_tokens: int,
    cache_read_tokens: int = 0,
    cache_write_tokens: int = 0,
) -> float:
    """Cost of one call. ``input_tokens`` is the provider total including cached tokens."""
    caps = capabilities(model)
    plain = max(0, input_tokens - cache_read_tokens - cache_write_tokens)
    return (
        plain * caps.usd_per_mtok_input
        + cache_write_tokens * caps.usd_per_mtok_input * 1.25
        + cache_read_tokens * caps.usd_per_mtok_cache_read
        + output_tokens * caps.usd_per_mtok_output
    ) / 1_000_000
