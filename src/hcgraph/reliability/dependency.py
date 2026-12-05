"""One guarded dependency: a circuit breaker, a timeout and a bounded worker pool.

Every external thing the service leans on (the LLM, the cache backend, the
graph store, the embedding model, each MCP server, the telemetry sink, the
alert webhook) gets its own ``Dependency``. Its pool is separate from every
other pool, so a slow dependency fills only its own slots and cannot starve
the rest:

- **async pool** (``Bulkhead``): at most ``max_concurrent`` calls in flight;
  a caller waits at most ``max_wait_s`` for a slot, then gets
  ``BulkheadFullError`` and takes its fallback.
- **thread pool** (``threads`` > 0): blocking work (ONNX inference, snapshot
  builds) runs on the dependency's own executor, not the shared default one.
"""

from __future__ import annotations

import asyncio
import functools
import time
from collections.abc import AsyncIterator, Awaitable, Callable, Iterator
from concurrent.futures import ThreadPoolExecutor
from contextlib import asynccontextmanager
from typing import TYPE_CHECKING, Any, TypeVar

from hcgraph.reliability.breaker import STATE_LEVEL, BreakerState, CircuitBreaker

if TYPE_CHECKING:
    from hcgraph.config import Settings

T = TypeVar("T")

_DEFAULT: Any = object()


class DependencyUnavailableError(RuntimeError):
    """The call was not attempted: the breaker is open or the pool is full."""

    def __init__(self, name: str, reason: str) -> None:
        super().__init__(f"{name} unavailable: {reason}")
        self.name = name
        self.reason = reason


class BulkheadFullError(DependencyUnavailableError):
    pass


class Bulkhead:
    def __init__(self, name: str, max_concurrent: int, max_wait_s: float = 0.05) -> None:
        self.name = name
        self.max_concurrent = max(1, max_concurrent)
        self.max_wait_s = max(0.0, max_wait_s)
        self._semaphore = asyncio.Semaphore(self.max_concurrent)
        self.in_use = 0
        self.peak = 0
        self.rejected = 0

    @asynccontextmanager
    async def slot(self) -> AsyncIterator[None]:
        if self._semaphore.locked():
            if self.max_wait_s <= 0:
                self.rejected += 1
                raise BulkheadFullError(self.name, f"all {self.max_concurrent} slots busy")
            try:
                await asyncio.wait_for(self._semaphore.acquire(), timeout=self.max_wait_s)
            except TimeoutError:
                self.rejected += 1
                raise BulkheadFullError(
                    self.name, f"all {self.max_concurrent} slots busy for {self.max_wait_s:g} s"
                ) from None
        else:
            await self._semaphore.acquire()
        self.in_use += 1
        self.peak = max(self.peak, self.in_use)
        try:
            yield
        finally:
            self.in_use -= 1
            self._semaphore.release()


class Dependency:
    def __init__(
        self,
        name: str,
        *,
        breaker: CircuitBreaker,
        timeout_s: float | None,
        max_concurrent: int,
        max_wait_s: float = 0.05,
        threads: int = 0,
    ) -> None:
        self.name = name
        self.breaker = breaker
        self.timeout_s = timeout_s
        self.bulkhead = Bulkhead(name, max_concurrent, max_wait_s)
        self.executor: ThreadPoolExecutor | None = (
            ThreadPoolExecutor(max_workers=threads, thread_name_prefix=f"dep-{name}") if threads > 0 else None
        )
        self.threads = threads
        self.calls = 0
        self.successes = 0
        self.failures = 0
        self.timeouts = 0
        self.fallbacks = 0
        self.latency_ms_sum = 0.0
        self.latency_ms_max = 0.0

    # --- outcomes recorded by callers that manage the call themselves ----------------

    def allow(self) -> bool:
        return self.breaker.allow()

    def success(self, latency_ms: float = 0.0) -> None:
        self.calls += 1
        self.successes += 1
        self.latency_ms_sum += latency_ms
        self.latency_ms_max = max(self.latency_ms_max, latency_ms)
        self.breaker.record_success()

    def failure(self, error: BaseException | str, latency_ms: float = 0.0, *, timeout: bool = False) -> None:
        self.calls += 1
        self.failures += 1
        if timeout:
            self.timeouts += 1
        self.latency_ms_sum += latency_ms
        self.latency_ms_max = max(self.latency_ms_max, latency_ms)
        text = (
            error if isinstance(error, str) else (type(error).__name__ + (f": {error}" if str(error) else ""))
        )
        self.breaker.record_failure(text)

    def fell_back(self) -> None:
        """The caller served its fallback instead of this dependency."""
        self.fallbacks += 1

    # --- guarded calls ------------------------------------------------------------------

    async def call(
        self,
        factory: Callable[[], Awaitable[T]],
        *,
        timeout_s: float | None = _DEFAULT,
        is_failure: Callable[[BaseException], bool] | None = None,
    ) -> T:
        """Run ``factory()`` under the breaker, the pool and the timeout.

        Raises ``DependencyUnavailableError`` (not attempted), ``TimeoutError`` or the
        dependency's own exception. A cancelled call (a client that went away) is
        neither a success nor a failure.
        """
        if not self.breaker.allow():
            raise DependencyUnavailableError(self.name, "circuit breaker open")
        limit = self.timeout_s if timeout_s is _DEFAULT else timeout_s
        try:
            async with self.bulkhead.slot():
                started = time.perf_counter()
                try:
                    if limit:
                        result = await asyncio.wait_for(factory(), timeout=limit)
                    else:
                        result = await factory()
                except asyncio.CancelledError:
                    self.breaker.release_trial()
                    raise
                except TimeoutError as exc:
                    self.failure(exc or "timeout", (time.perf_counter() - started) * 1000, timeout=True)
                    raise
                except Exception as exc:
                    if is_failure is None or is_failure(exc):
                        self.failure(exc, (time.perf_counter() - started) * 1000)
                    else:
                        self.success((time.perf_counter() - started) * 1000)
                    raise
                self.success((time.perf_counter() - started) * 1000)
                return result
        except BulkheadFullError:
            self.breaker.release_trial()
            raise

    async def run_blocking(
        self, fn: Callable[..., T], *args: Any, timeout_s: float | None = _DEFAULT, **kwargs: Any
    ) -> T:
        """Blocking work on this dependency's own thread pool (the default executor when it has none)."""
        loop = asyncio.get_running_loop()

        def factory() -> Awaitable[T]:
            return loop.run_in_executor(self.executor, functools.partial(fn, *args, **kwargs))

        return await self.call(factory, timeout_s=timeout_s)

    @asynccontextmanager
    async def slot(self) -> AsyncIterator[None]:
        """Just the pool, for callers that time and record the call themselves."""
        async with self.bulkhead.slot():
            yield

    def close(self) -> None:
        if self.executor is not None:
            self.executor.shutdown(wait=False, cancel_futures=True)

    def describe(self) -> dict[str, Any]:
        return {
            "name": self.name,
            "breaker": self.breaker.describe(),
            "timeout_s": self.timeout_s,
            "pool": {
                "max_concurrent": self.bulkhead.max_concurrent,
                "in_use": self.bulkhead.in_use,
                "peak": self.bulkhead.peak,
                "rejected": self.bulkhead.rejected,
                "threads": self.threads,
            },
            "calls": self.calls,
            "failures": self.failures,
            "timeouts": self.timeouts,
            "fallbacks": self.fallbacks,
            "mean_latency_ms": round(self.latency_ms_sum / self.calls, 2) if self.calls else 0.0,
            "max_latency_ms": round(self.latency_ms_max, 2),
        }


class DependencyRegistry:
    def __init__(self, dependencies: list[Dependency]) -> None:
        self._by_name = {d.name: d for d in dependencies}

    def __getitem__(self, name: str) -> Dependency:
        return self._by_name[name]

    def get(self, name: str) -> Dependency | None:
        return self._by_name.get(name)

    def __iter__(self) -> Iterator[Dependency]:
        return iter(self._by_name.values())

    def names(self) -> list[str]:
        return list(self._by_name)

    def open_breakers(self) -> list[Dependency]:
        return [d for d in self if d.breaker.current() is BreakerState.OPEN]

    def describe(self) -> dict[str, Any]:
        return {name: dep.describe() for name, dep in self._by_name.items()}

    def prometheus(self) -> list[str]:
        """Service-wide metric lines (no tenant data)."""
        lines = [
            "# HELP hcgraph_dependency_breaker_state Circuit breaker per dependency: "
            "0 closed, 1 half-open, 2 open.",
            "# TYPE hcgraph_dependency_breaker_state gauge",
        ]
        lines += [
            f'hcgraph_dependency_breaker_state{{dependency="{d.name}"}} {STATE_LEVEL[d.breaker.current()]}'
            for d in self
        ]
        counters = (
            ("calls", "calls", "Calls attempted against the dependency."),
            ("failures", "failures", "Calls that failed (errors and timeouts)."),
            ("timeouts", "timeouts", "Calls that hit the dependency timeout."),
            ("fallbacks", "fallbacks", "Requests served by the documented fallback instead."),
        )
        for metric, attr, help_text in counters:
            lines += [
                f"# HELP hcgraph_dependency_{metric}_total {help_text}",
                f"# TYPE hcgraph_dependency_{metric}_total counter",
            ]
            lines += [
                f'hcgraph_dependency_{metric}_total{{dependency="{d.name}"}} {getattr(d, attr)}' for d in self
            ]
        lines += [
            "# HELP hcgraph_dependency_short_circuits_total Calls refused by an open breaker.",
            "# TYPE hcgraph_dependency_short_circuits_total counter",
        ]
        lines += [
            f'hcgraph_dependency_short_circuits_total{{dependency="{d.name}"}} {d.breaker.short_circuits}'
            for d in self
        ]
        lines += [
            "# HELP hcgraph_dependency_pool_in_use Slots in use in the dependency's worker pool.",
            "# TYPE hcgraph_dependency_pool_in_use gauge",
        ]
        lines += [
            f'hcgraph_dependency_pool_in_use{{dependency="{d.name}"}} {d.bulkhead.in_use}' for d in self
        ]
        lines += [
            "# HELP hcgraph_dependency_pool_rejected_total Calls refused because the pool was full.",
            "# TYPE hcgraph_dependency_pool_rejected_total counter",
        ]
        lines += [
            f'hcgraph_dependency_pool_rejected_total{{dependency="{d.name}"}} {d.bulkhead.rejected}'
            for d in self
        ]
        return lines

    def close(self) -> None:
        for dependency in self:
            dependency.close()


#: Names of the dependencies every engine has (MCP servers are added by name).
LLM = "llm"
CACHE = "cache"
GRAPH_STORE = "graph_store"
EMBEDDING = "embedding"
TELEMETRY_SINK = "telemetry_sink"
WEBHOOK = "webhook"


def mcp_dependency(server: str) -> str:
    return f"mcp:{server}"


def build_dependencies(
    settings: Settings,
    *,
    mcp_servers: list[str],
    on_transition: Callable[[str, BreakerState, BreakerState, str], None] | None = None,
    clock: Callable[[], float] = time.monotonic,
) -> DependencyRegistry:
    def breaker(name: str, open_s: float | None = None) -> CircuitBreaker:
        return CircuitBreaker(
            name,
            failure_threshold=settings.breaker_failure_threshold,
            failure_rate=settings.breaker_failure_rate,
            window=settings.breaker_window,
            min_calls=max(1, settings.breaker_window // 2),
            open_s=settings.breaker_open_s if open_s is None else open_s,
            clock=clock,
            on_transition=on_transition,
        )

    deps = [
        Dependency(
            LLM,
            breaker=breaker(LLM),
            timeout_s=settings.llm_timeout_s,
            max_concurrent=settings.llm_max_concurrency,
            max_wait_s=0.05,
        ),
        Dependency(
            CACHE,
            breaker=breaker(CACHE),
            timeout_s=settings.cache_timeout_ms / 1000,
            max_concurrent=512,
            max_wait_s=0.02,
        ),
        Dependency(
            GRAPH_STORE,
            breaker=breaker(GRAPH_STORE),
            timeout_s=settings.graph_store_timeout_ms / 1000,
            max_concurrent=settings.graph_store_max_concurrency,
            max_wait_s=0.25,
            threads=2,
        ),
        Dependency(
            EMBEDDING,
            breaker=breaker(EMBEDDING),
            timeout_s=None,
            max_concurrent=max(1, settings.embedding_threads),
            max_wait_s=5.0,
            threads=max(1, min(4, settings.embedding_threads)),
        ),
        *(
            Dependency(
                mcp_dependency(server),
                breaker=breaker(mcp_dependency(server)),
                timeout_s=settings.mcp_timeout_ms / 1000,
                max_concurrent=settings.mcp_max_concurrency,
                max_wait_s=0.05,
            )
            for server in mcp_servers
        ),
        Dependency(
            TELEMETRY_SINK,
            breaker=breaker(TELEMETRY_SINK),
            timeout_s=10.0,
            max_concurrent=2,
            max_wait_s=1.0,
        ),
        Dependency(
            WEBHOOK,
            breaker=breaker(WEBHOOK, open_s=max(30.0, settings.breaker_open_s)),
            timeout_s=settings.alert_webhook_timeout_s,
            max_concurrent=4,
            max_wait_s=0.0,
        ),
    ]
    return DependencyRegistry(deps)
