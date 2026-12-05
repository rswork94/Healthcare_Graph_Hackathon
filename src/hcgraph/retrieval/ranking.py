"""Ranking signals for candidate edges: BM25 (lexical), personalized PageRank (centrality), and RRF."""

from __future__ import annotations

import math
import re
from collections import Counter
from collections.abc import Iterable, Mapping, Sequence

import numpy as np

_TOKEN = re.compile(r"[a-z0-9]+(?:[.\-/][a-z0-9]+)*")


def tokenize(text: str) -> list[str]:
    """Lower-cased words; codes such as ``N18.4``, ``PA-A-101`` and ``99214`` stay whole."""
    return _TOKEN.findall(text.casefold())


def bm25_scores(
    query: str, documents: Mapping[str, str], k1: float = 1.2, b: float = 0.75
) -> dict[str, float]:
    """BM25 of ``query`` against each document; documents with no query term are left out."""
    terms = set(tokenize(query))
    if not terms or not documents:
        return {}
    tokens = {doc_id: tokenize(text) for doc_id, text in documents.items()}
    average = sum(len(t) for t in tokens.values()) / len(tokens) or 1.0
    frequency: Counter[str] = Counter()
    for words in tokens.values():
        frequency.update(set(words) & terms)
    n = len(tokens)
    scores: dict[str, float] = {}
    for doc_id, words in tokens.items():
        counts = Counter(w for w in words if w in terms)
        if not counts:
            continue
        score = 0.0
        for term, tf in counts.items():
            idf = math.log(1 + (n - frequency[term] + 0.5) / (frequency[term] + 0.5))
            score += idf * tf * (k1 + 1) / (tf + k1 * (1 - b + b * len(words) / average))
        scores[doc_id] = score
    return scores


def personalized_pagerank(
    edges: Iterable[tuple[str, str, float]],
    seeds: Sequence[str],
    damping: float = 0.85,
    iterations: int = 40,
    tolerance: float = 1e-8,
) -> dict[str, float]:
    """PageRank restarted at the seeds, on the undirected weighted graph of ``(head, tail, weight)``.

    Power iteration in numpy (the candidate subgraph is small; networkx would need scipy).
    """
    edge_list = [(h, t, max(w, 1e-6)) for h, t, w in edges]
    nodes = sorted({n for h, t, _ in edge_list for n in (h, t)} | set(seeds))
    if not nodes:
        return {}
    index = {n: i for i, n in enumerate(nodes)}
    size = len(nodes)
    matrix = np.zeros((size, size), dtype=np.float64)
    for head, tail, weight in edge_list:
        i, j = index[head], index[tail]
        matrix[i, j] += weight
        matrix[j, i] += weight
    out = matrix.sum(axis=1)
    dangling = out == 0
    out[dangling] = 1.0
    transition = matrix / out[:, None]
    restart = np.zeros(size)
    present = [index[s] for s in seeds if s in index]
    if present:
        restart[present] = 1.0 / len(present)
    else:
        restart[:] = 1.0 / size
    rank = restart.copy()
    for _ in range(iterations):
        leaked = rank[dangling].sum()
        updated = damping * (rank @ transition + leaked * restart) + (1 - damping) * restart
        if np.abs(updated - rank).sum() < tolerance:
            rank = updated
            break
        rank = updated
    return {n: float(rank[index[n]]) for n in nodes}


def ranks(scores: Mapping[str, float]) -> dict[str, int]:
    """1-based rank by descending score; ties broken by ID so the order is stable."""
    ordered = sorted(scores, key=lambda key: (-scores[key], key))
    return {key: position + 1 for position, key in enumerate(ordered)}


def rrf(rankings: Sequence[Mapping[str, int]], k: int, universe: Iterable[str]) -> dict[str, float]:
    """Reciprocal rank fusion: ``sum(1 / (k + rank))``. An item a ranking omits ranks after its last item."""
    fused: dict[str, float] = {}
    for item in universe:
        total = 0.0
        for ranking in rankings:
            total += 1.0 / (k + ranking.get(item, len(ranking) + 1))
        fused[item] = total
    return fused
