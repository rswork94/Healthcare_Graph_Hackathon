"""``RedisCache`` against a real Redis 8, and two engines sharing it (``make test-redis``).

Skipped unless ``HCGRAPH_TEST_REDIS_URL`` names a scratch database: the fixture
flushes it. ``make redis-up`` starts a local ``redis-server`` without Docker
(Homebrew's Redis 8 has vector sets built in; RediSearch is tested when the server
has it).

Covered: key-value entries and expiry; the semantic store on vector sets and, when
present, RediSearch (gate isolation, cosine, expiry, a partial gate finds nothing);
and replicas that share one Redis, so an answer computed by one is an exact, edge-path
hit on another and a paraphrase is a semantic hit there.
"""

from __future__ import annotations

import asyncio
import os
import uuid
from collections.abc import AsyncIterator
from typing import Any

import pytest

from hcgraph.cache.backend import SEMANTIC_FILTER_FIELDS, RedisCache, VectorBackend
from hcgraph.config import Settings, load_flags, load_hyperparameters
from hcgraph.graph.engine import QueryEngine
from hcgraph.schemas import AnswerMode, QueryRequest
from hcgraph.security import Principal, Role

REDIS_URL = os.environ.get("HCGRAPH_TEST_REDIS_URL", "")

pytestmark = [
    pytest.mark.redis,
    pytest.mark.enable_socket,
    pytest.mark.skipif(not REDIS_URL, reason="needs `make redis-up` and HCGRAPH_TEST_REDIS_URL"),
]

ALPHA = Principal(key_id="key_alpha", hospital_tenant_id="hosp_alpha", role=Role.OPERATOR)
QUESTION = "What prior authorization is required when clarithromycin is co-prescribed with apixaban?"
PARAPHRASE = "Which prior authorization is required when clarithromycin is co-prescribed with apixaban?"
GATE = {"tenant": "hosp_alpha", "namespace": "n1", "entity_key": "e1", "max_hops": "h2", "mode": "local"}


async def flush() -> None:
    cache = RedisCache(REDIS_URL, dim=4, filter_fields=SEMANTIC_FILTER_FIELDS)
    await cache._redis.flushdb()  # a scratch database, by contract of this module
    await cache.close()


async def available_backends() -> list[VectorBackend]:
    cache = RedisCache(REDIS_URL, dim=4, filter_fields=SEMANTIC_FILTER_FIELDS)
    found = await cache.vector_backend()
    await cache.close()
    return ["vset", "search"] if found == "search" else ["vset"]


@pytest.fixture
async def cache() -> AsyncIterator[RedisCache]:
    await flush()
    built = RedisCache(REDIS_URL, dim=4, filter_fields=SEMANTIC_FILTER_FIELDS)
    yield built
    await built.close()


@pytest.fixture(params=["vset", "search"])
async def vectors(request: pytest.FixtureRequest) -> AsyncIterator[RedisCache]:
    backend: VectorBackend = request.param
    if backend not in await available_backends():
        pytest.skip(f"this server has no {backend} support")
    await flush()
    built = RedisCache(REDIS_URL, dim=4, filter_fields=SEMANTIC_FILTER_FIELDS, vector_backend=backend)
    yield built
    await built.close()


def index() -> str:
    return "hcg_test_" + uuid.uuid4().hex[:8]


# --- key-value ----------------------------------------------------------------------------------


async def test_strings_round_trip_expire_and_count(cache: RedisCache) -> None:
    assert await cache.ping()
    assert await cache.get("k") is None
    await cache.set("k", b"\x00binary\xff")
    assert await cache.get("k") == b"\x00binary\xff"
    await cache.set("short", b"v", ttl_s=1)
    assert await cache.incr("n") == 1
    assert await cache.incr("n", 4, ttl_s=60) == 5
    await cache.delete("k")
    assert await cache.get("k") is None
    await asyncio.sleep(1.2)
    assert await cache.get("short") is None


# --- the semantic store -------------------------------------------------------------------------


async def test_the_gate_isolates_tenants_and_cosine_is_exact(vectors: RedisCache) -> None:
    name = index()
    await vectors.vector_put(name, "k:a", [1, 0, 0, 0], GATE, ttl_s=60)
    await vectors.vector_put(name, "k:b", [0.8, 0.6, 0, 0], GATE, ttl_s=60)
    await vectors.vector_put(name, "k:beta", [1, 0, 0, 0], {**GATE, "tenant": "hosp_beta"}, ttl_s=60)

    hits = await vectors.vector_search(name, [1, 0, 0, 0], GATE, k=5)
    assert [h[0] for h in hits] == ["k:a", "k:b"]
    assert hits[0][1] == pytest.approx(1.0, abs=1e-3)
    assert hits[1][1] == pytest.approx(0.8, abs=1e-3)
    assert hits[0][2] == GATE

    beta = await vectors.vector_search(name, [1, 0, 0, 0], {**GATE, "tenant": "hosp_beta"}, k=5)
    assert [h[0] for h in beta] == ["k:beta"]
    for field in ("namespace", "entity_key", "max_hops", "mode"):
        assert await vectors.vector_search(name, [1, 0, 0, 0], {**GATE, field: "other"}, k=5) == []


async def test_expired_vectors_are_skipped_and_live_ones_kept(vectors: RedisCache) -> None:
    name = index()
    await vectors.vector_put(name, "k:live", [1, 0, 0, 0], GATE, ttl_s=60)
    await vectors.vector_put(name, "k:old", [1, 0.01, 0, 0], GATE, ttl_s=1)
    assert {h[0] for h in await vectors.vector_search(name, [1, 0, 0, 0], GATE, k=5)} == {"k:live", "k:old"}
    await asyncio.sleep(1.3)
    # A short TTL on one entry must not shorten the life of the others in the same set.
    assert [h[0] for h in await vectors.vector_search(name, [1, 0, 0, 0], GATE, k=5)] == ["k:live"]


async def test_vector_sets_need_the_whole_gate(cache: RedisCache) -> None:
    vset = RedisCache(REDIS_URL, dim=4, filter_fields=SEMANTIC_FILTER_FIELDS, vector_backend="vset")
    name = index()
    await vset.vector_put(name, "k:a", [1, 0, 0, 0], GATE, ttl_s=60)
    partial = {k: v for k, v in GATE.items() if k != "entity_key"}
    assert await vset.vector_search(name, [1, 0, 0, 0], partial, k=5) == []
    with pytest.raises(ValueError, match="entity_key"):
        await vset.vector_put(name, "k:b", [1, 0, 0, 0], partial, ttl_s=60)
    await vset.close()


# --- replicas sharing one Redis -----------------------------------------------------------------


async def replica(settings: Settings) -> QueryEngine:
    engine = QueryEngine(settings, load_hyperparameters(), load_flags(), run_background=False)
    await engine.start(["hosp_alpha"])
    return engine


async def ask(engine: QueryEngine, query: str = QUESTION, **kwargs: Any) -> Any:
    return await engine.answer(ALPHA, QueryRequest(query=query, **kwargs))


async def test_replicas_share_exact_and_semantic_answers(isolated_settings: Settings) -> None:
    await flush()
    shared = isolated_settings.model_copy(update={"redis_url": REDIS_URL})
    one, two = await replica(shared), await replica(shared)
    try:
        for engine in (one, two):
            engine.hyperparameters = engine.hyperparameters.model_copy(update={"cache_cosine_threshold": 0.8})
        first = await ask(one)
        assert first.answer_mode is AnswerMode.LLM_PRIMARY

        # The second replica has never seen the question: its answer comes from Redis, on the edge path.
        exact = await ask(two)
        assert exact.answer_mode is AnswerMode.CACHE_EXACT
        assert exact.answer == first.answer
        assert two.counters["edge_hits"] == 1

        # A paraphrase on the second replica: the vector the first one stored, then an alias in Redis
        # that makes the paraphrase an exact hit on the first replica too.
        semantic = await ask(two, PARAPHRASE)
        assert semantic.answer_mode is AnswerMode.CACHE_SEMANTIC
        alias = await ask(one, PARAPHRASE)
        assert alias.answer_mode is AnswerMode.CACHE_SEMANTIC
        assert one.counters["edge_hits"] == 1
        assert not (one.caches.backend.degraded or two.caches.backend.degraded)  # type: ignore[attr-defined]
    finally:
        await one.close()
        await two.close()
