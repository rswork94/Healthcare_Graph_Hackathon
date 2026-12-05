"""A circuit breaker for one dependency.

Closed: calls go through; failures are counted. The breaker opens after
``failure_threshold`` consecutive failures, or when at least half of the last
``window`` calls failed (and at least ``min_calls`` were made). Open: calls are
refused at once for ``open_s`` seconds. Half-open: one trial call is let
through; its success closes the breaker, its failure opens it again.

This sits under the SRE degrade ladder: the ladder reacts to a health sample
every few seconds; a breaker reacts to the very next call, so a dead dependency
stops costing its timeout on every request.
"""

from __future__ import annotations

import time
from collections import deque
from collections.abc import Callable
from enum import StrEnum
from typing import Any


class BreakerState(StrEnum):
    CLOSED = "closed"
    HALF_OPEN = "half_open"
    OPEN = "open"


#: Prometheus encoding of the state.
STATE_LEVEL = {BreakerState.CLOSED: 0, BreakerState.HALF_OPEN: 1, BreakerState.OPEN: 2}


class BreakerOpenError(RuntimeError):
    """The breaker refused the call without trying the dependency."""

    def __init__(self, name: str) -> None:
        super().__init__(f"circuit breaker for {name} is open")
        self.name = name


class CircuitBreaker:
    def __init__(
        self,
        name: str,
        *,
        failure_threshold: int = 5,
        failure_rate: float = 0.5,
        window: int = 20,
        min_calls: int = 10,
        open_s: float = 10.0,
        clock: Callable[[], float] = time.monotonic,
        on_transition: Callable[[str, BreakerState, BreakerState, str], None] | None = None,
    ) -> None:
        self.name = name
        self.failure_threshold = max(1, failure_threshold)
        self.failure_rate = failure_rate
        self.min_calls = max(1, min_calls)
        self.open_s = open_s
        self._clock = clock
        self._results: deque[bool] = deque(maxlen=max(1, window))
        self._consecutive = 0
        self._opened_at = 0.0
        self._trial_in_flight = False
        self.state = BreakerState.CLOSED
        self.on_transition = on_transition
        self.last_error = ""
        self.opened_total = 0
        self.short_circuits = 0
        self.transitions: deque[dict[str, Any]] = deque(maxlen=50)

    # --- state ------------------------------------------------------------------

    def _move(self, to: BreakerState, reason: str) -> None:
        if to is self.state:
            return
        before = self.state
        self.state = to
        if to is BreakerState.OPEN:
            self._opened_at = self._clock()
            self.opened_total += 1
        if to is BreakerState.CLOSED:
            self._results.clear()
            self._consecutive = 0
        self.transitions.append({"from": before.value, "to": to.value, "reason": reason, "at": time.time()})
        if self.on_transition is not None:
            self.on_transition(self.name, before, to, reason)

    def current(self) -> BreakerState:
        """The state now (an open breaker whose wait is over reads as half-open)."""
        if self.state is BreakerState.OPEN and self._clock() - self._opened_at >= self.open_s:
            self._move(BreakerState.HALF_OPEN, f"{self.open_s:g} s elapsed; one trial call allowed")
        return self.state

    @property
    def retry_in_s(self) -> float:
        if self.state is not BreakerState.OPEN:
            return 0.0
        return max(0.0, self.open_s - (self._clock() - self._opened_at))

    # --- calls ----------------------------------------------------------------------

    def allow(self) -> bool:
        """Whether a call may go to the dependency now. Counts a refusal as a short circuit."""
        state = self.current()
        if state is BreakerState.CLOSED:
            return True
        if state is BreakerState.HALF_OPEN and not self._trial_in_flight:
            self._trial_in_flight = True
            return True
        self.short_circuits += 1
        return False

    def record_success(self) -> None:
        self._trial_in_flight = False
        self._consecutive = 0
        self._results.append(True)
        if self.state is not BreakerState.CLOSED:
            self._move(BreakerState.CLOSED, "trial call succeeded")

    def record_failure(self, error: str = "") -> None:
        self._trial_in_flight = False
        self._consecutive += 1
        self._results.append(False)
        self.last_error = error[:120]
        if self.state is BreakerState.HALF_OPEN:
            self._move(BreakerState.OPEN, f"trial call failed: {self.last_error}")
            return
        if self.state is BreakerState.OPEN:
            return
        failures = self._results.count(False)
        if self._consecutive >= self.failure_threshold:
            self._move(BreakerState.OPEN, f"{self._consecutive} consecutive failures ({self.last_error})")
        elif len(self._results) >= self.min_calls and failures / len(self._results) >= self.failure_rate:
            self._move(
                BreakerState.OPEN,
                f"{failures} of the last {len(self._results)} calls failed ({self.last_error})",
            )

    def release_trial(self) -> None:
        """A trial call ended without an outcome (it was cancelled): let the next one try."""
        self._trial_in_flight = False

    def force(self, state: BreakerState, reason: str) -> None:
        """Operator override (or a test)."""
        self._trial_in_flight = False
        self._move(state, reason)

    def describe(self) -> dict[str, Any]:
        state = self.current()
        return {
            "state": state.value,
            "consecutive_failures": self._consecutive,
            "recent_failure_rate": round(self._results.count(False) / len(self._results), 3)
            if self._results
            else 0.0,
            "retry_in_s": round(self.retry_in_s, 2),
            "opened_total": self.opened_total,
            "short_circuits": self.short_circuits,
            "last_error": self.last_error,
            "transitions": list(self.transitions)[-5:],
        }
