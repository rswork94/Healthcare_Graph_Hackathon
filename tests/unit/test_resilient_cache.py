"""``ResilientCache`` with a remote primary keeps its fallback warm (the near cache).

Under load, a Redis call can time out because the event loop is saturated, not
because Redis is down. A cold fallback then turns cache hits into model calls, and
the extra work keeps the timeouts firing. These tests use an in-process primary
that can be taken down or slowed, standing in for a Redis shared by replicas.
"""

from __future__ import annotations

import asyncio
from collections.abc import Mapping
from typing import Any

from hcgraph.cache.backend import InProcessCache, ResilientCache, build_cache_backend
from hcgraph.config import Settings
from hcgraph.reliability.breaker import CircuitBreaker
from hcgraph.reliability.dependency import Dependency
from hcgraph.storage.protocols import Vector


class Remote(InProcessCache):
    """A shared store another replica also writes to; ``down`` fails every call, ``delay_s`` slows it."""

    def __init__(self) -> None:
        super().__init__()
        self.down = False
        self.delay_s = 0.0

    async def _gate(self) -> None:
        if self.down:
            raise ConnectionError("redis unreachable")
        if self.delay_s:
            await asyncio.sleep(self.delay_s)

    async def get(self, key: str) -> bytes | None:
        await self._gate()
        return await super().get(key)

    async def set(self, key: str, value: bytes, ttl_s: int | None = None) -> None:
        await self._gate()
        await super().set(key, value, ttl_s)

    async def vector_search(
        self, index: str, vector: Vector, filters: Mapping[str, str], k: int = 1
    ) -> list[tuple[str, float, dict[str, str]]]:
        await self._gate()
        return await super().vector_search(index, vector, filters, k)


def resilient(remote: Remote, near_ttl_s: int | None = 60, timeout_s: float | None = None) -> ResilientCache:
    dependency = Dependency(
        "cache",
        breaker=CircuitBreaker("cache", failure_threshold=1, open_s=60),
        timeout_s=timeout_s,
        max_concurrent=64,
    )
    return ResilientCache(remote, InProcessCache(), dependency=dependency, near_ttl_s=near_ttl_s)


async def test_writes_go_to_both_and_a_dead_primary_still_serves_the_hit() -> None:
    remote = Remote()
    cache = resilient(remote)
    await cache.set("answer", b"verified", 3600)
    await cache.vector_put("semantic", "answer", [1.0, 0.0], {"tenant": "t"}, 3600)
    assert await remote.get("answer") == b"verified"

    remote.down = True
    assert await cache.get("answer") == b"verified"
    assert await cache.vector_search("semantic", [1.0, 0.0], {"tenant": "t"}) == [
        ("answer", 1.0, {"tenant": "t"})
    ]
    assert cache.degraded and cache.failures == 1


async def test_another_replicas_entry_is_kept_once_read() -> None:
    remote = Remote()
    cache = resilient(remote)
    await remote.set("answer", b"from replica two", 3600)
    assert await cache.fallback.get("answer") is None
    assert await cache.get("answer") == b"from replica two"

    remote.down = True
    assert await cache.get("answer") == b"from replica two"


async def test_the_primary_stays_the_source_of_truth_while_it_answers() -> None:
    remote = Remote()
    cache = resilient(remote)
    await cache.set("answer", b"v1", 3600)
    await remote.set("answer", b"v2 (refreshed elsewhere)", 3600)
    assert await cache.get("answer") == b"v2 (refreshed elsewhere)"
    await cache.delete("answer")
    remote.down = True
    assert await cache.get("answer") is None, "a delete reaches the near copy too"


async def test_a_slow_primary_times_out_into_the_warm_copy() -> None:
    remote = Remote()
    cache = resilient(remote, timeout_s=0.02)
    await cache.set("answer", b"verified", 3600)
    remote.delay_s = 0.5
    assert await cache.get("answer") == b"verified"
    assert cache.dependency.timeouts == 1


async def test_without_a_near_ttl_the_fallback_starts_cold() -> None:
    remote = Remote()
    cache = resilient(remote, near_ttl_s=None)
    await cache.set("answer", b"verified", 3600)
    remote.down = True
    assert await cache.get("answer") is None


def test_only_a_remote_primary_gets_a_near_cache() -> None:
    settings = Settings(_env_file=None, redis_url="redis://127.0.0.1:1/0", cache_near_ttl_s=90)
    dependency = Dependency("cache", breaker=CircuitBreaker("cache"), timeout_s=None, max_concurrent=1)
    remote: Any = build_cache_backend(settings, dependency=dependency)
    assert isinstance(remote, ResilientCache) and remote.remote and remote.near_ttl_s == 90
    local: Any = build_cache_backend(Settings(_env_file=None), dependency=dependency)
    assert isinstance(local, ResilientCache) and not local.remote and local.near_ttl_s is None
