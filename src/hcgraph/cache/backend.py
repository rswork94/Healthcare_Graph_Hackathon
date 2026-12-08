"""``CacheBackend`` implementations: in-process, Redis, and Redis with an in-process fallback.

The in-process backend is the test and zero-Docker default. The Redis backend
keeps key-value entries as strings. Semantic entries go to one of two places,
each a single command per lookup:

- **RediSearch** (``FT.*``, the search module of Redis Stack and of Redis 8 builds
  with modules): hashes under one index per name, tag-filtered KNN.
- **Vector sets** (``VADD``/``VSIM``, built into every Redis 8, Homebrew's
  included): one vector set per index and filter combination, so the gate is the
  key itself and one tenant's set never holds another's vectors. Each element
  carries its expiry as an attribute and ``VSIM ... FILTER`` skips expired ones,
  which is what a hash TTL does under RediSearch.

``redis_vector_backend="auto"`` uses RediSearch when the server has it, else
vector sets. ``ResilientCache`` puts Redis and the in-process cache together: a
Redis failure costs a cache hit, never an answer.
"""

from __future__ import annotations

import hashlib
import json
import logging
import re
import time
from collections import OrderedDict
from collections.abc import Mapping
from typing import Any, Literal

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


VectorBackend = Literal["auto", "search", "vset"]


class RedisCache:
    """Redis 8: strings for key-value entries; vectors under RediSearch or in vector sets."""

    def __init__(
        self,
        url: str,
        *,
        dim: int,
        filter_fields: tuple[str, ...],
        timeout_s: float = 0.25,
        vector_backend: VectorBackend = "auto",
    ) -> None:
        import redis.asyncio as redis_async

        self._redis = redis_async.Redis.from_url(
            url, socket_timeout=timeout_s, socket_connect_timeout=timeout_s, decode_responses=False
        )
        self._dim = dim
        self._filter_fields = filter_fields
        self._indexes: set[str] = set()
        self._vector_backend: VectorBackend = vector_backend

    async def vector_backend(self) -> Literal["search", "vset"]:
        """Which semantic store this server gets; ``auto`` is settled once, on first use."""
        if self._vector_backend == "auto":
            names: set[str] = set()
            for module in await self._redis.module_list() or []:
                if isinstance(module, dict):
                    raw = module.get(b"name", module.get("name", b""))
                    names.add(raw.decode() if isinstance(raw, bytes) else str(raw))
            self._vector_backend = "search" if "search" in names else "vset"
        return "search" if self._vector_backend == "search" else "vset"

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
        if await self.vector_backend() == "vset":
            await self._vset_put(index, key, vector, fields, ttl_s)
            return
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
        if await self.vector_backend() == "vset":
            return await self._vset_search(index, vector, filters, k)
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

    # --- vector sets (Redis 8 built-in) ---------------------------------------

    def _vset_key(self, index: str, gate: Mapping[str, str]) -> str:
        """One vector set per index and filter combination: the gate is part of the key."""
        canonical = json.dumps({name: str(gate[name]) for name in self._filter_fields}, sort_keys=True)
        return f"{index}:vset:" + hashlib.sha1(canonical.encode(), usedforsecurity=False).hexdigest()

    async def _vset_put(
        self, index: str, key: str, vector: Vector, fields: Mapping[str, str], ttl_s: int | None
    ) -> None:
        if any(name not in fields for name in self._filter_fields):
            raise ValueError(f"a vector-set entry needs every filter field: {self._filter_fields}")
        name = self._vset_key(index, fields)
        attributes = {**{f: str(v) for f, v in fields.items()}, "exp": time.time() + ttl_s if ttl_s else 0}
        pipe = self._redis.pipeline()
        pipe.execute_command(
            "VADD", name, "FP32", _unit(vector).tobytes(), key, "NOQUANT", "SETATTR", json.dumps(attributes)
        )
        if ttl_s is not None:
            # The set lives as long as its longest-lived entry: NX sets the first expiry, GT only
            # ever extends it. Expired entries inside a live set are skipped by ``exp``.
            pipe.expire(name, ttl_s, nx=True)
            pipe.expire(name, ttl_s, gt=True)
        await pipe.execute()

    async def _vset_search(
        self, index: str, vector: Vector, filters: Mapping[str, str], k: int
    ) -> list[tuple[str, float, dict[str, str]]]:
        if set(filters) != set(self._filter_fields):
            # The gate is the key: a search that does not name every filter field cannot match one.
            return []
        reply = await self._redis.execute_command(
            "VSIM",
            self._vset_key(index, filters),
            "FP32",
            _unit(vector).tobytes(),
            "WITHSCORES",
            "WITHATTRIBS",
            "COUNT",
            k,
            "FILTER",
            f"(.exp == 0) or (.exp > {time.time():.3f})",
        )
        hits: list[tuple[str, float, dict[str, str]]] = []
        for element, score, raw_attributes in _vsim_entries(reply):
            attributes = json.loads(raw_attributes) if raw_attributes else {}
            attributes.pop("exp", None)
            # VSIM scores similarity as (1 + cosine) / 2.
            cosine = 2.0 * float(score) - 1.0
            name = element.decode() if isinstance(element, bytes) else str(element)
            hits.append((name, cosine, {str(f): str(v) for f, v in attributes.items()}))
        return hits

    async def ping(self) -> bool:
        return bool(await self._redis.ping())

    async def close(self) -> None:
        await self._redis.aclose()


def _vsim_entries(reply: Any) -> list[tuple[Any, Any, Any]]:
    """``(element, score, attributes)`` from a ``VSIM ... WITHSCORES WITHATTRIBS`` reply, nearest first.

    redis-py parses the reply into ``{element: [score, attributes]}``; a raw RESP2 reply is a flat
    ``element, score, attributes, ...`` list. Both keep the server's order.
    """
    if isinstance(reply, dict):
        return [
            (element, value[0], value[1]) if isinstance(value, list | tuple) else (element, value, None)
            for element, value in reply.items()
        ]
    items = list(reply or [])
    return [(items[at], items[at + 1], items[at + 2]) for at in range(0, len(items) - 2, 3)]


#: ``ResilientCache._try_primary``'s marker for "the primary did not answer".
_FELL_BACK: Any = object()


class ResilientCache:
    """The primary cache first; on any failure the call is served by the in-process cache instead.

    The primary is guarded by the ``cache`` dependency (M11): a circuit breaker, a
    timeout (remote backends only) and its own pool. Once the breaker opens, the
    primary is left alone until a single trial call succeeds, so a dead server
    does not add its timeout to every request. ``faults`` lets the chaos endpoint
    take the primary down (``redis_down``) to prove the fallback.

    With a remote primary the fallback is also a **near cache** (``near_ttl_s``):
    every write goes to both, and a value read from the primary is copied into
    the fallback for ``near_ttl_s`` seconds. Reads still go to the primary first,
    so replicas see each other's entries and the primary stays the source of truth.
    When a call fails (a Redis outage, or a timeout because the event loop is
    saturated) the fallback already holds what this replica wrote or read
    recently, and a cache hit stays a hit. Without it, the fallback starts cold,
    hits turn into model calls, and the extra load keeps the timeouts firing.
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
        near_ttl_s: int | None = None,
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
        self.near_ttl_s = near_ttl_s if near_ttl_s and near_ttl_s > 0 else None
        self.failures = 0

    @property
    def degraded(self) -> bool:
        return self.dependency.breaker.state is not BreakerState.CLOSED

    async def _primary(self, name: str, *args: Any, **kwargs: Any) -> Any:
        if self.faults is not None and self.faults.hit(FaultKind.REDIS_DOWN) is not None:
            raise InjectedFaultError(FaultKind.REDIS_DOWN, "cache backend unreachable (injected)")
        return await getattr(self.primary, name)(*args, **kwargs)

    async def _try_primary(self, name: str, *args: Any, **kwargs: Any) -> Any:
        """The primary's result, or ``_FELL_BACK`` when it failed or its breaker refused the call."""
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
        return _FELL_BACK

    async def _call(self, name: str, *args: Any, **kwargs: Any) -> Any:
        result = await self._try_primary(name, *args, **kwargs)
        if result is _FELL_BACK:
            return await getattr(self.fallback, name)(*args, **kwargs)
        return result

    async def get(self, key: str) -> bytes | None:
        if self.near_ttl_s is None:
            value: bytes | None = await self._call("get", key)
            return value
        result = await self._try_primary("get", key)
        if result is _FELL_BACK:
            return await self.fallback.get(key)
        if result is not None:
            await self.fallback.set(key, result, self.near_ttl_s)
        return result  # type: ignore[no-any-return]

    async def set(self, key: str, value: bytes, ttl_s: int | None = None) -> None:
        if self.near_ttl_s is None:
            await self._call("set", key, value, ttl_s)
            return
        await self.fallback.set(key, value, ttl_s)
        await self._try_primary("set", key, value, ttl_s)

    async def delete(self, key: str) -> None:
        if self.near_ttl_s is not None:
            await self.fallback.delete(key)
        await self._call("delete", key)

    async def incr(self, key: str, amount: int = 1, ttl_s: int | None = None) -> int:
        return int(await self._call("incr", key, amount, ttl_s))

    async def vector_put(
        self, index: str, key: str, vector: Vector, fields: Mapping[str, str], ttl_s: int | None = None
    ) -> None:
        if self.near_ttl_s is None:
            await self._call("vector_put", index, key, vector, fields, ttl_s)
            return
        await self.fallback.vector_put(index, key, vector, fields, ttl_s)
        await self._try_primary("vector_put", index, key, vector, fields, ttl_s)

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
            primary = RedisCache(
                cfg.redis_url,
                dim=cfg.embedding_dim,
                filter_fields=SEMANTIC_FILTER_FIELDS,
                vector_backend=cfg.redis_vector_backend,
            )
        except Exception as exc:
            log(
                logger,
                logging.WARNING,
                "redis client could not be built; using the in-process cache",
                error=type(exc).__name__,
            )
    if primary is not None:
        return ResilientCache(
            primary,
            local,
            dependency=dependency,
            faults=faults,
            remote=True,
            near_ttl_s=cfg.cache_near_ttl_s,
        )
    if dependency is None:
        return local
    return ResilientCache(local, InProcessCache(), dependency=dependency, faults=faults, remote=False)
