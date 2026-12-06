"""Which chat model answers, through which provider, or the mock.

The primary model (Claude Sonnet 5.5 by default) and the provider (OpenRouter by default, or
Anthropic) can be switched at run time from the console, and a key for either can be typed there
too: it is held in this process's memory only, never written to disk, logged or returned, and
takes precedence over the provider's key in ``.env``. Haiku 5.5 is the fallback the SRE ladder
drops to.

Also the admission bucket that sits in front of every live call: a token bucket
for request rate plus the hourly spend cap. When it says no, the caller serves
an extractive answer instead of queueing, so a burst never turns into 429s.
"""

from __future__ import annotations

import contextlib
import re
import time
from collections.abc import Iterator
from contextvars import ContextVar
from dataclasses import dataclass, field
from typing import Any, Literal

from langchain_core.language_models.chat_models import BaseChatModel
from pydantic import SecretStr

from hcgraph.config import Settings
from hcgraph.llm.capabilities import capabilities, estimate_cost_usd
from hcgraph.llm.factory import (
    MODEL_CATALOGUE,
    PROVIDERS,
    SELECTABLE_MODELS,
    Connection,
    KeySource,
    Provider,
    build_chat_model,
    default_provider,
    env_key,
    resolve_connection,
)
from hcgraph.llm.mock import MOCK_MODEL_ID, MockChatModel
from hcgraph.llm.spend import SpendLedger

Role = Literal["primary", "fallback", "guard"]

#: Set for synthetic demo traffic: the router serves the mock model whatever the settings say.
_SYNTHETIC: ContextVar[bool] = ContextVar("hcgraph_synthetic_traffic", default=False)


@contextlib.contextmanager
def synthetic_traffic() -> Iterator[None]:
    """Requests made in this block (and the tasks they start) use the mock model: they cost nothing.

    The answer cache is keyed on the model, so what they cache is never served to a live question.
    """
    token = _SYNTHETIC.set(True)
    try:
        yield
    finally:
        _SYNTHETIC.reset(token)


def is_synthetic() -> bool:
    return _SYNTHETIC.get()


@dataclass
class TokenBucket:
    rate_per_s: float
    burst: int
    tokens: float = field(init=False)
    updated: float = field(init=False)
    rejected: int = 0

    def __post_init__(self) -> None:
        self.tokens = float(self.burst)
        self.updated = time.monotonic()

    def take(self) -> bool:
        now = time.monotonic()
        self.tokens = min(float(self.burst), self.tokens + (now - self.updated) * self.rate_per_s)
        self.updated = now
        if self.tokens >= 1.0:
            self.tokens -= 1.0
            return True
        self.rejected += 1
        return False


@dataclass(frozen=True)
class Admission:
    admitted: bool
    reason: str = ""


#: What one answered question costs, roughly (the CO-STAR prompt plus a cited answer).
TYPICAL_INPUT_TOKENS = 4000
TYPICAL_OUTPUT_TOKENS = 600
#: What each provider's keys look like; a key is checked before it is kept.
_KEY_FORMAT: dict[Provider, tuple[re.Pattern[str], str]] = {
    "openrouter": (re.compile(r"sk-or-[A-Za-z0-9_\-]{16,200}"), "an OpenRouter key (it starts with sk-or-)"),
    "anthropic": (re.compile(r"sk-ant-[A-Za-z0-9_\-]{16,300}"), "an Anthropic key (it starts with sk-ant-)"),
}


class ChatRouter:
    def __init__(self, settings: Settings, ledger: SpendLedger | None = None) -> None:
        self.settings = settings
        self.ledger = ledger
        self.bucket = TokenBucket(settings.llm_admission_rate_per_s, settings.llm_admission_burst)
        self._models: dict[tuple[str, str, int], BaseChatModel] = {}
        #: The model that answers questions; the console can switch it.
        self.primary_model = settings.llm_primary_model
        #: Which provider answers; the console can switch it.
        self.provider: Provider = default_provider(settings)
        #: Keys typed into the console, by provider. Memory only.
        self._console_keys: dict[Provider, SecretStr] = {}
        #: The outcome of the last live call, for the console's status line (no message text).
        self.last_error: str | None = None
        self.last_ok_at: float | None = None

    @property
    def connection(self) -> Connection | None:
        return resolve_connection(self.settings, self.provider, self._console_keys)

    @property
    def mock(self) -> bool:
        """Mock for synthetic traffic, without a key for the chosen provider, and in mock mode
        (``make demo``) until the console sets one."""
        if _SYNTHETIC.get() or self.connection is None:
            return True
        return self.settings.mock_llm and self.provider not in self._console_keys

    def model_id(self, role: Role) -> str:
        if self.mock:
            return MOCK_MODEL_ID
        return {
            "primary": self.primary_model,
            "fallback": self.settings.llm_fallback_model,
            "guard": self.settings.llm_guard_model,
        }[role]

    # --- run-time selection (the console's model panel) ------------------------------------

    def select_model(self, model_id: str) -> None:
        if model_id not in SELECTABLE_MODELS:
            raise ValueError(f"unknown model {model_id!r}; choose one of {', '.join(SELECTABLE_MODELS)}")
        self.primary_model = model_id

    def select_provider(self, provider: str) -> None:
        if provider not in PROVIDERS:
            raise ValueError(f"unknown provider {provider!r}; choose one of {', '.join(PROVIDERS)}")
        self.provider = provider
        self._reset()

    def set_key(self, provider: Provider, key: SecretStr | None) -> None:
        """Keep (or, with ``None``, forget) a console key for ``provider``. Raises on a malformed key;
        the message never contains the key."""
        if key is None:
            self._console_keys.pop(provider, None)
        else:
            value = key.get_secret_value().strip()
            pattern, described = _KEY_FORMAT[provider]
            if not pattern.fullmatch(value):
                raise ValueError(f"that does not look like {described}")
            self._console_keys[provider] = SecretStr(value)
        self._reset()

    def key_source(self, provider: Provider) -> KeySource | None:
        if provider in self._console_keys:
            return "console"
        return "env" if env_key(self.settings, provider) is not None else None

    def _reset(self) -> None:
        self._models.clear()
        self.last_error = None
        self.last_ok_at = None

    def note_call(self, error: BaseException | None) -> None:
        """Remember how the last live call went: the error's type and status only, never its text."""
        if error is None:
            self.last_error = None
            self.last_ok_at = time.time()
            return
        status = getattr(error, "status_code", None)
        self.last_error = f"{type(error).__name__}" + (f" (HTTP {status})" if status else "")

    def describe(self) -> dict[str, Any]:
        """What the console shows: provider, model, key state and the cost of a typical answer."""
        return {
            "mode": "mock" if self.mock else "live",
            "provider": self.provider,
            "key_source": self.key_source(self.provider),
            "providers": [
                {"id": provider, "label": label, "key_source": self.key_source(provider)}
                for provider, label in PROVIDERS.items()
            ],
            "model": self.primary_model,
            "fallback_model": self.settings.llm_fallback_model,
            "mock_mode": self.settings.mock_llm,
            "last_error": self.last_error,
            "last_ok_at": self.last_ok_at,
            "models": [
                {
                    "id": option.model_id,
                    "label": option.label,
                    "note": option.note,
                    "usd_per_mtok_input": capabilities(option.model_id).usd_per_mtok_input,
                    "usd_per_mtok_output": capabilities(option.model_id).usd_per_mtok_output,
                    "usd_per_question": round(
                        estimate_cost_usd(
                            option.model_id,
                            input_tokens=TYPICAL_INPUT_TOKENS,
                            output_tokens=TYPICAL_OUTPUT_TOKENS,
                        ),
                        4,
                    ),
                }
                for option in MODEL_CATALOGUE
            ],
        }

    def chat(
        self, model_id: str, *, max_tokens: int | None = None, timeout_s: float | None = None
    ) -> BaseChatModel:
        tokens = max_tokens or self.settings.llm_max_tokens
        key = (model_id, "chat", tokens)
        if key not in self._models:
            if self.mock or model_id == MOCK_MODEL_ID:
                self._models[key] = MockChatModel(latency_ms=self.settings.mock_llm_latency_ms)
            else:
                self._models[key] = build_chat_model(
                    model_id,
                    effort=self.settings.llm_effort_synthesis,
                    max_tokens=tokens,
                    timeout_s=timeout_s or self.settings.llm_timeout_s,
                    settings=self.settings,
                    connection=self.connection,
                ).model
        return self._models[key]

    def admit(
        self, model_id: str, expected_input_tokens: int = 4000, expected_output_tokens: int = 600
    ) -> Admission:
        """Rate and budget check before a call. Mock calls are always admitted."""
        if self.mock or model_id == MOCK_MODEL_ID:
            return Admission(True)
        if self.ledger is not None:
            estimate = estimate_cost_usd(
                model_id, input_tokens=expected_input_tokens, output_tokens=expected_output_tokens
            )
            if self.ledger.seconds_until_room(estimate) > 0:
                return Admission(False, "hourly LLM budget reached")
        if not self.bucket.take():
            return Admission(False, "LLM admission bucket empty")
        return Admission(True)

    def record_spend(self, model_id: str, usd: float, purpose: str) -> None:
        if self.ledger is not None and usd > 0 and model_id != MOCK_MODEL_ID:
            self.ledger.record(usd, model=model_id, purpose=purpose)
