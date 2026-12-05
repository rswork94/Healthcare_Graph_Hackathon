"""Priority classes for load shedding: interactive first, then evaluation, then batch.

Every query holds an in-flight ticket while it runs. Each class may use only a
share of ``capacity``: batch stops being admitted first, then evaluation, and
interactive traffic is refused only when the whole capacity is in use. When
the SRE ladder is above normal the lower classes shrink further, so the
capacity that is left goes to people waiting for an answer.

A refused request gets ``ShedError`` (HTTP 503 with ``Retry-After``); it is
cheap and immediate, unlike a request that queues behind an overloaded model.
"""

from __future__ import annotations

from collections import Counter
from collections.abc import Iterator
from contextlib import contextmanager
from enum import StrEnum
from typing import Any


class Priority(StrEnum):
    INTERACTIVE = "interactive"
    EVALUATION = "evaluation"
    BATCH = "batch"

    @property
    def rank(self) -> int:
        return _RANK[self]

    @classmethod
    def resolve(cls, requested: str | None, ceiling: Priority) -> Priority:
        """A caller may lower its own priority (header), never raise it above its key's class."""
        if not requested:
            return ceiling
        try:
            asked = cls(requested.strip().lower())
        except ValueError:
            return ceiling
        return asked if asked.rank >= ceiling.rank else ceiling


_RANK = {Priority.INTERACTIVE: 0, Priority.EVALUATION: 1, Priority.BATCH: 2}

#: Share of capacity each class may use, by SRE ladder state.
SHARES: dict[str, dict[Priority, float]] = {
    "normal": {Priority.INTERACTIVE: 1.0, Priority.EVALUATION: 0.8, Priority.BATCH: 0.5},
    "elevated": {Priority.INTERACTIVE: 1.0, Priority.EVALUATION: 0.5, Priority.BATCH: 0.2},
    "open": {Priority.INTERACTIVE: 1.0, Priority.EVALUATION: 0.3, Priority.BATCH: 0.0},
}


class ShedError(RuntimeError):
    def __init__(self, priority: Priority, in_flight: int, limit: int, retry_after_s: int = 2) -> None:
        super().__init__(
            f"overloaded: {in_flight} requests in flight; {priority.value} traffic is admitted below {limit}"
        )
        self.priority = priority
        self.in_flight = in_flight
        self.limit = limit
        self.retry_after_s = retry_after_s


class LoadShedder:
    def __init__(self, capacity: int, *, batch_share: float = 0.5, evaluation_share: float = 0.8) -> None:
        self.capacity = max(1, capacity)
        self.shares = {state: dict(shares) for state, shares in SHARES.items()}
        self.shares["normal"][Priority.BATCH] = batch_share
        self.shares["normal"][Priority.EVALUATION] = evaluation_share
        self.in_flight = 0
        self.peak = 0
        self.admitted: Counter[str] = Counter()
        self.shed: Counter[str] = Counter()

    def limit_for(self, priority: Priority, ladder: str = "normal") -> int:
        share = self.shares.get(ladder, self.shares["normal"])[priority]
        return int(self.capacity * share)

    @contextmanager
    def admit(self, priority: Priority, ladder: str = "normal") -> Iterator[None]:
        limit = self.limit_for(priority, ladder)
        if self.in_flight >= limit:
            self.shed[priority.value] += 1
            raise ShedError(priority, self.in_flight, limit)
        self.in_flight += 1
        self.peak = max(self.peak, self.in_flight)
        self.admitted[priority.value] += 1
        try:
            yield
        finally:
            self.in_flight -= 1

    def describe(self) -> dict[str, Any]:
        return {
            "capacity": self.capacity,
            "in_flight": self.in_flight,
            "peak": self.peak,
            "limits": {p.value: self.limit_for(p) for p in Priority},
            "admitted": dict(self.admitted),
            "shed": dict(self.shed),
        }

    def prometheus(self) -> list[str]:
        lines = [
            "# HELP hcgraph_shedder_in_flight Queries holding an in-flight ticket.",
            "# TYPE hcgraph_shedder_in_flight gauge",
            f"hcgraph_shedder_in_flight {self.in_flight}",
            "# HELP hcgraph_shedder_capacity In-flight capacity before interactive traffic is shed.",
            "# TYPE hcgraph_shedder_capacity gauge",
            f"hcgraph_shedder_capacity {self.capacity}",
            "# HELP hcgraph_shed_total Requests refused by priority load shedding.",
            "# TYPE hcgraph_shed_total counter",
        ]
        lines += [f'hcgraph_shed_total{{priority="{p.value}"}} {self.shed[p.value]}' for p in Priority]
        lines += [
            "# HELP hcgraph_admitted_total Requests admitted, by priority class.",
            "# TYPE hcgraph_admitted_total counter",
        ]
        lines += [
            f'hcgraph_admitted_total{{priority="{p.value}"}} {self.admitted[p.value]}' for p in Priority
        ]
        return lines
