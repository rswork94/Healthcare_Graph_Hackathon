"""Resilience primitives shared by every layer above the foundation (M11).

- ``breaker``: a circuit breaker per dependency (closed, open, half-open).
- ``dependency``: breaker + timeout + bounded worker pool, one per dependency.
- ``singleflight``: identical concurrent work runs once.
- ``shedding``: priority classes for load shedding (interactive > evaluation > batch).
- ``slo``: service-level objectives, error budgets and multi-window burn-rate alerts.
- ``ratelimit``: keyed sliding-window rate limits.
- ``notify``: the optional alert webhook.
- ``tracing``: OpenTelemetry spans with GenAI attributes (exporter off by default).

Nothing here imports a framework above ``config`` and ``logsetup``.
"""

from hcgraph.reliability.breaker import BreakerOpenError, BreakerState, CircuitBreaker
from hcgraph.reliability.dependency import (
    Bulkhead,
    BulkheadFullError,
    Dependency,
    DependencyRegistry,
    DependencyUnavailableError,
    build_dependencies,
)
from hcgraph.reliability.shedding import LoadShedder, Priority, ShedError
from hcgraph.reliability.singleflight import SingleFlight

__all__ = [
    "BreakerOpenError",
    "BreakerState",
    "Bulkhead",
    "BulkheadFullError",
    "CircuitBreaker",
    "Dependency",
    "DependencyRegistry",
    "DependencyUnavailableError",
    "LoadShedder",
    "Priority",
    "ShedError",
    "SingleFlight",
    "build_dependencies",
]
