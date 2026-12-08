"""The query-time caches (the fifth, the extraction cache, belongs to ingest).

| Layer | Key | Holds |
|---|---|---|
| L0 query embedding | model + hash of the scrubbed query | the query vector |
| L1 answer, exact | namespace + normalized query + answer-changing settings | a verified answer or L2 alias |
| L2 answer, semantic | tenant, namespace, entity set, hops, mode; then cosine | a verified answer |
| L3 subgraph | namespace + seeds + hop radius + pruning settings | the retrieved context |

Every key starts with the cache namespace, which carries the tenant and the
graph, prompt and model versions, so a new version retires old entries and one
tenant can never read another's. Only scrubbed text reaches a key or a value.
"""

from __future__ import annotations

import hashlib
import json
import re
from collections import deque
from dataclasses import dataclass, field
from typing import Any

import numpy as np

from hcgraph.storage.protocols import CacheBackend

SEMANTIC_INDEX = "hcg_semantic"
#: Field of an exact entry written for a paraphrase after a semantic hit: the cosine of that hit.
SEMANTIC_ALIAS = "semantic_alias"

_WS = re.compile(r"\s+")
_TRAILING = re.compile(r"[\s?.!]+$")


def normalize_query(text: str) -> str:
    """Case, spacing and trailing punctuation do not make a different question."""
    return _TRAILING.sub("", _WS.sub(" ", text.casefold()).strip())


def _digest(*parts: object) -> str:
    return hashlib.sha256("\x1f".join(str(p) for p in parts).encode()).hexdigest()


def entity_key(entity_ids: list[str] | tuple[str, ...]) -> str:
    """Order-free identity of the resolved entity set (the semantic gate)."""
    return _digest(*sorted(set(entity_ids)))[:32] if entity_ids else "none"


@dataclass
class LayerCounter:
    hits: int = 0
    misses: int = 0

    def record(self, hit: bool) -> None:
        if hit:
            self.hits += 1
        else:
            self.misses += 1

    @property
    def ratio(self) -> float:
        total = self.hits + self.misses
        return self.hits / total if total else 0.0


@dataclass
class CacheCounters:
    embedding: LayerCounter = field(default_factory=LayerCounter)
    subgraph: LayerCounter = field(default_factory=LayerCounter)
    answer_exact: LayerCounter = field(default_factory=LayerCounter)
    answer_semantic: LayerCounter = field(default_factory=LayerCounter)
    #: The short negative cache of "no evidence" abstentions (M11).
    negative: LayerCounter = field(default_factory=LayerCounter)
    #: The last answer lookups (exact or semantic hit = True), for the rolling ratio in traces.
    recent_answers: deque[bool] = field(default_factory=lambda: deque(maxlen=500))

    @property
    def rolling_hit_ratio(self) -> float:
        return sum(self.recent_answers) / len(self.recent_answers) if self.recent_answers else 0.0

    def to_dict(self) -> dict[str, Any]:
        return {
            name: {"hits": layer.hits, "misses": layer.misses, "ratio": round(layer.ratio, 4)}
            for name, layer in (
                ("embedding", self.embedding),
                ("subgraph", self.subgraph),
                ("answer_exact", self.answer_exact),
                ("answer_semantic", self.answer_semantic),
                ("negative", self.negative),
            )
        } | {"rolling_answer_hit_ratio": round(self.rolling_hit_ratio, 4)}


class QueryCaches:
    def __init__(
        self,
        backend: CacheBackend,
        *,
        answer_ttl_s: int = 3600,
        subgraph_ttl_s: int = 900,
        embedding_ttl_s: int = 86_400,
    ) -> None:
        self.backend = backend
        self.answer_ttl_s = answer_ttl_s
        self.subgraph_ttl_s = subgraph_ttl_s
        self.embedding_ttl_s = embedding_ttl_s
        self.counters = CacheCounters()

    # --- L0: query embedding -------------------------------------------------

    @staticmethod
    def embedding_key(model_id: str, text: str) -> str:
        return "hcg:emb:" + _digest(model_id, normalize_query(text))

    async def get_embedding(self, model_id: str, text: str) -> list[float] | None:
        raw = await self.backend.get(self.embedding_key(model_id, text))
        self.counters.embedding.record(raw is not None)
        if raw is None:
            return None
        return [float(x) for x in np.frombuffer(raw, dtype=np.float32)]

    async def put_embedding(self, model_id: str, text: str, vector: list[float]) -> None:
        payload = np.asarray(vector, dtype=np.float32).tobytes()
        await self.backend.set(self.embedding_key(model_id, text), payload, self.embedding_ttl_s)

    # --- L1: exact answer ----------------------------------------------------

    @staticmethod
    def answer_key(namespace: str, query: str, **settings: object) -> str:
        shape = json.dumps(settings, sort_keys=True, default=str)
        return f"{namespace}:ans:" + _digest(normalize_query(query), shape)

    async def get_answer_exact(self, key: str) -> dict[str, Any] | None:
        entry = await self.peek_answer_exact(key)
        self.counters.answer_exact.record(entry is not None)
        return entry

    async def peek_answer_exact(self, key: str) -> dict[str, Any] | None:
        """The entry without counting a hit or a miss (the edge path's check; ``cache_lookup`` counts)."""
        raw = await self.backend.get(key)
        return json.loads(raw) if raw is not None else None

    async def put_answer_exact(self, key: str, payload: dict[str, Any]) -> None:
        await self.backend.set(key, json.dumps(payload, default=str).encode(), self.answer_ttl_s)

    async def put_answer_alias(self, key: str, payload: dict[str, Any], similarity: float) -> None:
        """An exact entry for a paraphrase that a semantic hit answered: the same verified answer,
        marked with the hit's cosine. It keeps the original ``stored_at``, so it goes stale (and is
        refreshed) with the answer it copies, and it lives in the same namespace, so a new graph,
        prompt or model version retires it with everything else."""
        await self.put_answer_exact(key, {**payload, SEMANTIC_ALIAS: round(similarity, 4)})

    # --- L1n: negative cache (M11) --------------------------------------------

    @staticmethod
    def negative_key(answer_key: str) -> str:
        return f"{answer_key}:neg"

    async def get_negative(self, answer_key: str) -> dict[str, Any] | None:
        """A recent "no evidence" abstention for exactly this question and these settings."""
        raw = await self.backend.get(self.negative_key(answer_key))
        self.counters.negative.record(raw is not None)
        return json.loads(raw) if raw is not None else None

    async def put_negative(self, answer_key: str, payload: dict[str, Any], ttl_s: int) -> None:
        if ttl_s > 0:
            await self.backend.set(self.negative_key(answer_key), json.dumps(payload).encode(), ttl_s)

    # --- L2: semantic answer -------------------------------------------------

    @staticmethod
    def semantic_filters(
        namespace: str, tenant: str, entity_ids: list[str], max_hops: int, mode: str
    ) -> dict[str, str]:
        return {
            "tenant": tenant,
            "namespace": _digest(namespace)[:32],
            "entity_key": entity_key(entity_ids),
            "max_hops": f"h{max_hops}",
            "mode": mode,
        }

    async def find_answer_semantic(
        self, filters: dict[str, str], vector: list[float], threshold: float
    ) -> tuple[dict[str, Any], float] | None:
        """The nearest stored answer behind the gate, if its cosine reaches ``threshold``."""
        hits = await self.backend.vector_search(SEMANTIC_INDEX, vector, filters, k=1)
        found: tuple[dict[str, Any], float] | None = None
        if hits and hits[0][1] >= threshold:
            raw = await self.backend.get(hits[0][0])
            if raw is not None:
                found = (json.loads(raw), hits[0][1])
        self.counters.answer_semantic.record(found is not None)
        return found

    async def put_answer_semantic(self, filters: dict[str, str], vector: list[float], exact_key: str) -> None:
        """Index the question's vector; the entry points at the exact-cache record that holds the answer."""
        await self.backend.vector_put(SEMANTIC_INDEX, exact_key, vector, filters, self.answer_ttl_s)

    def record_answer_lookup(self, hit: bool) -> None:
        self.counters.recent_answers.append(hit)

    # --- L3: subgraph --------------------------------------------------------

    @staticmethod
    def subgraph_key(namespace: str, seeds: list[str], **settings: object) -> str:
        shape = json.dumps(settings, sort_keys=True, default=str)
        return f"{namespace}:sub:" + _digest(",".join(sorted(seeds)), shape)

    async def get_subgraph(self, key: str) -> dict[str, Any] | None:
        raw = await self.backend.get(key)
        self.counters.subgraph.record(raw is not None)
        return json.loads(raw) if raw is not None else None

    async def put_subgraph(self, key: str, payload: dict[str, Any]) -> None:
        await self.backend.set(key, json.dumps(payload, default=str).encode(), self.subgraph_ttl_s)
