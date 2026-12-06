"""Fault injection for chaos tests: one fault per dependency the service leans on.

- ``llm_429`` / ``llm_latency`` / ``llm_down`` (the model call): the Sonnet
  fallback, then an extractive answer; the LLM breaker.
- ``redis_down`` (every cache backend call): the in-process cache; the cache breaker.
- ``cosmos_throttle`` / ``graph_store_down`` (graph store reads): the in-memory
  snapshot or the bundled partition; the graph-store breaker.
- ``mcp_timeout`` / ``mcp_down`` (an MCP tool call; ``target`` names one server,
  or none for all): one retry, then the direct service call; a breaker per server.
- ``telemetry_down`` (the trace sink): traces spooled to disk, replayed on recovery.
- ``low_faithfulness`` (the citation verifier's score): a retry, then an extractive answer.

Faults are off unless an operator switches one on through the chaos endpoint
(feature flag ``chaos``, scope ``chaos``). Each has a rate, an end time,
optionally a target and, for latency, a delay. Code that can fail asks
``hit(kind)`` at the point where the real failure would surface, so the
handling path that runs is the real one.

A fault injected by synthetic demo traffic (a *drill*) is ``synthetic_only``: it hits only
synthetic requests, so a person using the console during the drill is not affected.
"""

from __future__ import annotations

import random
import time
from collections.abc import Callable
from dataclasses import dataclass
from enum import StrEnum


class FaultKind(StrEnum):
    LLM_429 = "llm_429"
    LLM_LATENCY = "llm_latency"
    COSMOS_THROTTLE = "cosmos_throttle"
    MCP_TIMEOUT = "mcp_timeout"
    LOW_FAITHFULNESS = "low_faithfulness"
    REDIS_DOWN = "redis_down"
    LLM_DOWN = "llm_down"
    MCP_DOWN = "mcp_down"
    GRAPH_STORE_DOWN = "graph_store_down"
    TELEMETRY_DOWN = "telemetry_down"


@dataclass(frozen=True)
class Fault:
    kind: FaultKind
    rate: float
    until: float
    latency_ms: int = 0
    #: Only this target (an MCP server name) fails; ``None`` means every target.
    target: str | None = None
    #: A demo drill: only synthetic requests are hit.
    synthetic_only: bool = False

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
        #: Whether the current request is synthetic demo traffic (the engine wires this up).
        self.in_synthetic: Callable[[], bool] = lambda: False

    def inject(
        self,
        kind: FaultKind,
        *,
        rate: float = 1.0,
        duration_s: float = 60.0,
        latency_ms: int = 0,
        target: str | None = None,
        synthetic_only: bool = False,
    ) -> Fault:
        fault = Fault(
            kind=kind,
            rate=min(1.0, max(0.0, rate)),
            until=time.monotonic() + max(1.0, min(duration_s, 900.0)),
            latency_ms=max(0, min(latency_ms, 30_000)),
            target=target or None,
            synthetic_only=synthetic_only,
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

    def hit(self, kind: FaultKind, target: str | None = None) -> Fault | None:
        """The fault to apply to this call, if it is active, aimed at ``target`` and the dice say so."""
        fault = self._faults.get(kind)
        if fault is None:
            return None
        if fault.target is not None and target is not None and fault.target != target:
            return None
        if fault.synthetic_only and not self.in_synthetic():
            return None
        if fault.until <= time.monotonic():
            self._faults.pop(kind, None)
            return None
        if fault.rate < 1.0 and self._random.random() >= fault.rate:
            return None
        self.counts[kind.value] = self.counts.get(kind.value, 0) + 1
        return fault
