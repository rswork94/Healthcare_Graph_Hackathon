"""``CacheBackend`` implementations: in-process, Redis, and Redis with an in-process fallback.

The in-process backend is the test and zero-Docker default. The Redis backend
keeps key-value entries as strings and semantic entries as hashes under one
RediSearch index per name, with tag filters, so the gated lookup is a single
command. ``ResilientCache`` puts the two together: a Redis failure costs a
cache hit, never an answer.
"""

from __future__ import annotations

import hashlib
import logging
import re
import time
from collections import OrderedDict
from collections.abc import Mapping
from typing import Any

import numpy as np

from hcgraph.config import Settings, get_settings
from hcgraph.logsetup import log
from hcgraph.reliability.breaker import BreakerState, CircuitBreaker
from hcgraph.reliability.dependency import Dependency, DependencyUnavailableError
from hcgraph.storage.faults import FaultInjector, FaultKind, InjectedFaultError
from hcgraph.storage.protocols import CacheBackend, Vector

logger = logging.getLogger(__name__)

_TAG_UNSAFE = re.compile(r"[^A-Za-z0-9_]")


def tag_value(value: str) -> str:
    """A filter value as a RediSearch tag: anything outside ``[A-Za-z0-9_]`` is hashed away."""
    if not _TAG_UNSAFE.search(value):
        return value
    return "h" + hashlib.sha1(value.encode(), usedforsecurity=False).hexdigest()[:24]


def _unit(vector: Vector) -> np.ndarray[Any, np.dtype[np.float32]]:
    array = np.asarray(vector, dtype=np.float32)
    norm = float(np.linalg.norm(array))
    return array if norm == 0.0 else array / norm


class InProcessCache:
    """A bounded dictionary with expiry and exact cosine search. One per process."""

    def __init__(self, max_entries: int = 20_000) -> None:
        self._max = max_entries
        self._values: OrderedDict[str, tuple[bytes, float | None]] = OrderedDict()
        self._vectors: dict[str, OrderedDict[str, tuple[Any, dict[str, str], float | None]]] = {}

    @staticmethod
    def _deadline(ttl_s: int | None) -> float | None:
        return None if ttl_s is None else time.monotonic() + ttl_s

    @staticmethod
    def _alive(deadline: float | None) -> bool:
        return deadline is None or deadline > time.monotonic()

    async def get(self, key: str) -> bytes | None:
        entry = self._values.get(key)
        if entry is None:
            return None
        if not self._alive(entry[1]):
            self._values.pop(key, None)
            return None
        self._values.move_to_end(key)
        return entry[0]

    async def set(self, key: str, value: bytes, ttl_s: int | None = None) -> None:
        self._values[key] = (value, self._deadline(ttl_s))
        self._values.move_to_end(key)
        while len(self._values) > self._max:
            self._values.popitem(last=False)

    async def delete(self, key: str) -> None:
        self._values.pop(key, None)

    async def incr(self, key: str, amount: int = 1, ttl_s: int | None = None) -> int:
        current = await self.get(key)
        value = (int(current) if current is not None else 0) + amount
        previous = self._values.get(key)
        deadline = previous[1] if previous is not None else self._deadline(ttl_s)
        self._values[key] = (str(value).encode(), deadline)
        return value

    async def vector_put(
        self, index: str, key: str, vector: Vector, fields: Mapping[str, str], ttl_s: int | None = None
    ) -> None:
        entries = self._vectors.setdefault(index, OrderedDict())
        entries[key] = (_unit(vector), dict(fields), self._deadline(ttl_s))
        entries.move_to_end(key)
        while len(entries) > self._max:
            entries.popitem(last=False)

    async def vector_search(
        self, index: str, vector: Vector, filters: Mapping[str, str], k: int = 1
    ) -> list[tuple[str, float, dict[str, str]]]:
        entries = self._vectors.get(index)
        if not entries:
            return []
        probe = _unit(vector)
        hits: list[tuple[str, float, dict[str, str]]] = []
        dead: list[str] = []
        for key, (stored, fields, deadline) in entries.items():
            if not self._alive(deadline):
                dead.append(key)
                continue
            if any(fields.get(name) != value for name, value in filters.items()):
                continue
            if stored.shape != probe.shape:
                continue
            hits.append((key, float(np.dot(stored, probe)), dict(fields)))
        for key in dead:
            entries.pop(key, None)
        hits.sort(key=lambda hit: -hit[1])
        return hits[:k]

    async def ping(self) -> bool:
        return True

    def clear(self) -> None:
        self._values.clear()
        self._vectors.clear()


class RedisCache:
    """Redis 8: strings for key-value entries, hashes under a RediSearch index for vectors."""

    def __init__(
        self, url: str, *, dim: int, filter_fields: tuple[str, ...], timeout_s: float = 0.25
    ) -> None:
        import redis.asyncio as redis_async

        self._redis = redis_async.Redis.from_url(
            url, socket_timeout=timeout_s, socket_connect_timeout=timeout_s, decode_responses=False
        )
        self._dim = dim
        self._filter_fields = filter_fields
        self._indexes: set[str] = set()

    async def get(self, key: str) -> bytes | None:
        value = await self._redis.get(key)
        return bytes(value) if value is not None else None

    async def set(self, key: str, value: bytes, ttl_s: int | None = None) -> None:
        await self._redis.set(key, value, ex=ttl_s)

    async def delete(self, key: str) -> None:
        await self._redis.delete(key)

    async def incr(self, key: str, amount: int = 1, ttl_s: int | None = None) -> int:
        value = int(await self._redis.incrby(key, amount))
        if ttl_s is not None and value == amount:
            await self._redis.expire(key, ttl_s)
        return value

    async def _ensure_index(self, index: str) -> None:
        if index in self._indexes:
            return
        from redis.commands.search.field import TagField, VectorField
        from redis.commands.search.index_definition import IndexDefinition, IndexType
        from redis.exceptions import ResponseError

        fields: list[Any] = [TagField(name) for name in self._filter_fields]
        fields.append(
            VectorField(
                "vec",
                "HNSW",
                {"TYPE": "FLOAT32", "DIM": self._dim, "DISTANCE_METRIC": "COSINE", "M": 16},
            )
        )
        try:
            await self._redis.ft(index).create_index(
                fields, definition=IndexDefinition(prefix=[f"{index}:"], index_type=IndexType.HASH)
            )
        except ResponseError as exc:
            if "already exists" not in str(exc).lower():
                raise
        self._indexes.add(index)

    async def vector_put(
        self, index: str, key: str, vector: Vector, fields: Mapping[str, str], ttl_s: int | None = None
    ) -> None:
        await self._ensure_index(index)
        mapping: dict[str, bytes | str] = {"vec": _unit(vector).tobytes(), "_key": key}
        for name, value in fields.items():
            mapping[name] = tag_value(value) if name in self._filter_fields else value
        name = f"{index}:{hashlib.sha1(key.encode(), usedforsecurity=False).hexdigest()}"
        pipe = self._redis.pipeline()
        pipe.hset(name, mapping=mapping)
        if ttl_s is not None:
            pipe.expire(name, ttl_s)
        await pipe.execute()

    async def vector_search(
        self, index: str, vector: Vector, filters: Mapping[str, str], k: int = 1
    ) -> list[tuple[str, float, dict[str, str]]]:
        from redis.commands.search.query import Query

        await self._ensure_index(index)
        clause = " ".join(f"@{name}:{{{tag_value(value)}}}" for name, value in sorted(filters.items())) or "*"
        query = Query(f"({clause})=>[KNN {k} @vec $v AS dist]").sort_by("dist").dialect(2)
        result = await self._redis.ft(index).search(query, query_params={"v": _unit(vector).tobytes()})
        hits: list[tuple[str, float, dict[str, str]]] = []
        for doc in result.docs:
            raw = {name: value for name, value in vars(doc).items() if name not in {"id", "payload", "vec"}}
            fields = {
                str(name): value.decode() if isinstance(value, bytes) else str(value)
                for name, value in raw.items()
            }
            distance = float(fields.pop("dist", "1"))
            hits.append((fields.pop("_key", str(doc.id)), 1.0 - distance, fields))
        return hits

    async def ping(self) -> bool:
        return bool(await self._redis.ping())

    async def close(self) -> None:
        await self._redis.aclose()


class ResilientCache:
    """The primary cache first; on any failure the call is served by the in-process cache instead.

    The primary is guarded by the ``cache`` dependency (M11): a circuit breaker, a
    timeout (remote backends only) and its own pool. Once the breaker opens, the
    primary is left alone until a single trial call succeeds, so a dead server
    does not add its timeout to every request. ``faults`` lets the chaos endpoint
    take the primary down (``redis_down``) to prove the fallback.
    """

    def __init__(
        self,
        primary: CacheBackend,
        fallback: InProcessCache,
        retry_after_s: float = 5.0,
        *,
        dependency: Dependency | None = None,
        faults: FaultInjector | None = None,
        remote: bool = True,
    ) -> None:
        self.primary = primary
        self.fallback = fallback
        self.dependency = dependency or Dependency(
            "cache",
            breaker=CircuitBreaker("cache", failure_threshold=1, open_s=retry_after_s),
            timeout_s=None,
            max_concurrent=512,
            max_wait_s=0.02,
        )
        self.faults = faults
        self.remote = remote
        self.failures = 0

    @property
    def degraded(self) -> bool:
        return self.dependency.breaker.state is not BreakerState.CLOSED

    async def _primary(self, name: str, *args: Any, **kwargs: Any) -> Any:
        if self.faults is not None and self.faults.hit(FaultKind.REDIS_DOWN) is not None:
            raise InjectedFaultError(FaultKind.REDIS_DOWN, "cache backend unreachable (injected)")
        return await getattr(self.primary, name)(*args, **kwargs)

    async def _call(self, name: str, *args: Any, **kwargs: Any) -> Any:
        try:
            return await self.dependency.call(
                lambda: self._primary(name, *args, **kwargs),
                timeout_s=self.dependency.timeout_s if self.remote else None,
            )
        except DependencyUnavailableError:
            pass
        except Exception as exc:
            self.failures += 1
            log(
                logger,
                logging.WARNING,
                "cache backend failed; using the in-process cache",
                operation=name,
                error=type(exc).__name__,
            )
        self.dependency.fell_back()
        return await getattr(self.fallback, name)(*args, **kwargs)

    async def get(self, key: str) -> bytes | None:
        value: bytes | None = await self._call("get", key)
        return value

    async def set(self, key: str, value: bytes, ttl_s: int | None = None) -> None:
        await self._call("set", key, value, ttl_s)

    async def delete(self, key: str) -> None:
        await self._call("delete", key)

    async def incr(self, key: str, amount: int = 1, ttl_s: int | None = None) -> int:
        return int(await self._call("incr", key, amount, ttl_s))

    async def vector_put(
        self, index: str, key: str, vector: Vector, fields: Mapping[str, str], ttl_s: int | None = None
    ) -> None:
        await self._call("vector_put", index, key, vector, fields, ttl_s)

    async def vector_search(
        self, index: str, vector: Vector, filters: Mapping[str, str], k: int = 1
    ) -> list[tuple[str, float, dict[str, str]]]:
        hits: list[tuple[str, float, dict[str, str]]] = await self._call(
            "vector_search", index, vector, filters, k
        )
        return hits

    async def ping(self) -> bool:
        if self.degraded:
            return False
        try:
            return bool(await self.primary.ping())
        except Exception:
            return False

    def clear(self) -> None:
        """Empty every in-process tier (evaluation runs start each configuration from empty caches).

        A remote primary is left alone: its entries are namespaced and expire on their own.
        """
        for tier in (self.primary, self.fallback):
            if isinstance(tier, InProcessCache):
                tier.clear()


#: Tag fields of the semantic answer index. The lookup is gated on all of them before cosine is read.
SEMANTIC_FILTER_FIELDS = ("tenant", "namespace", "entity_key", "max_hops", "mode")


def build_cache_backend(
    settings: Settings | None = None,
    *,
    dependency: Dependency | None = None,
    faults: FaultInjector | None = None,
) -> CacheBackend:
    """Redis when ``HCGRAPH_REDIS_URL`` is set (with an in-process fallback), else in-process only.

    With a ``dependency`` (the engine passes its ``cache`` dependency) the backend is
    always wrapped in ``ResilientCache``, also in-process: the chaos endpoint can then
    take the primary down and the fallback path is the real one.
    """
    cfg = settings or get_settings()
    local = InProcessCache()
    primary: CacheBackend | None = None
    if cfg.redis_url:
        try:
            primary = RedisCache(cfg.redis_url, dim=cfg.embedding_dim, filter_fields=SEMANTIC_FILTER_FIELDS)
        except Exception as exc:
            log(
                logger,
                logging.WARNING,
                "redis client could not be built; using the in-process cache",
                error=type(exc).__name__,
            )
    if primary is not None:
        return ResilientCache(primary, local, dependency=dependency, faults=faults, remote=True)
    if dependency is None:
        return local
    return ResilientCache(local, InProcessCache(), dependency=dependency, faults=faults, remote=False)
