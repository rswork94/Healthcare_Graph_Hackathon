"""Fault injection for chaos tests: LLM 429s and latency, Cosmos throttling, MCP timeouts, low faithfulness.

Faults are off unless an operator switches one on through the chaos endpoint
(feature flag ``chaos``, scope ``chaos``). Each has a rate, an end time and,
for latency, a delay. Code that can fail asks ``hit(kind)`` at the point where
the real failure would surface, so the handling path that runs is the real one.
"""

from __future__ import annotations

import random
import time
from dataclasses import dataclass
from enum import StrEnum


class FaultKind(StrEnum):
    LLM_429 = "llm_429"
    LLM_LATENCY = "llm_latency"
    COSMOS_THROTTLE = "cosmos_throttle"
    MCP_TIMEOUT = "mcp_timeout"
    LOW_FAITHFULNESS = "low_faithfulness"
    REDIS_DOWN = "redis_down"


@dataclass(frozen=True)
class Fault:
    kind: FaultKind
    rate: float
    until: float
    latency_ms: int = 0

    @property
    def remaining_s(self) -> float:
        return max(0.0, self.until - time.monotonic())


class InjectedFaultError(RuntimeError):
    """Raised where the real dependency would have failed."""

    def __init__(self, kind: FaultKind, message: str) -> None:
        super().__init__(message)
        self.kind = kind


class FaultInjector:
    def __init__(self, seed: int = 7) -> None:
        self._faults: dict[FaultKind, Fault] = {}
        self._random = random.Random(seed)  # noqa: S311 - not security: a repeatable failure pattern
        self.counts: dict[str, int] = {}

    def inject(
        self, kind: FaultKind, *, rate: float = 1.0, duration_s: float = 60.0, latency_ms: int = 0
    ) -> Fault:
        fault = Fault(
            kind=kind,
            rate=min(1.0, max(0.0, rate)),
            until=time.monotonic() + max(1.0, min(duration_s, 900.0)),
            latency_ms=max(0, min(latency_ms, 30_000)),
        )
        self._faults[kind] = fault
        return fault

    def clear(self, kind: FaultKind | None = None) -> None:
        if kind is None:
            self._faults.clear()
        else:
            self._faults.pop(kind, None)

    def active(self) -> list[Fault]:
        now = time.monotonic()
        for kind in [k for k, f in self._faults.items() if f.until <= now]:
            self._faults.pop(kind, None)
        return list(self._faults.values())

    def hit(self, kind: FaultKind) -> Fault | None:
        """The fault to apply to this call, if it is active and the dice say so."""
        fault = self._faults.get(kind)
        if fault is None:
            return None
        if fault.until <= time.monotonic():
            self._faults.pop(kind, None)
            return None
        if fault.rate < 1.0 and self._random.random() >= fault.rate:
            return None
        self.counts[kind.value] = self.counts.get(kind.value, 0) + 1
        return fault
