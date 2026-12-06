"""Which chat model answers: Opus 5.5, Sonnet 5.5 as the fallback, or the mock.

Also the admission bucket that sits in front of every live call: a token bucket
for request rate plus the hourly spend cap. When it says no, the caller serves
an extractive answer instead of queueing, so a burst never turns into 429s.
"""

from __future__ import annotations

import contextlib
import time
from collections.abc import Iterator
from contextvars import ContextVar
from dataclasses import dataclass, field
from typing import Literal

from langchain_core.language_models.chat_models import BaseChatModel

from hcgraph.config import Settings
from hcgraph.llm.capabilities import estimate_cost_usd
from hcgraph.llm.factory import build_chat_model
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


class ChatRouter:
    def __init__(self, settings: Settings, ledger: SpendLedger | None = None) -> None:
        self.settings = settings
        self.ledger = ledger
        self.bucket = TokenBucket(settings.llm_admission_rate_per_s, settings.llm_admission_burst)
        self._models: dict[tuple[str, str, int], BaseChatModel] = {}

    @property
    def mock(self) -> bool:
        return self.settings.mock_llm or _SYNTHETIC.get()

    def model_id(self, role: Role) -> str:
        if self.mock:
            return MOCK_MODEL_ID
        return {
            "primary": self.settings.llm_primary_model,
            "fallback": self.settings.llm_fallback_model,
            "guard": self.settings.llm_guard_model,
        }[role]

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
