"""Hyperparameter sweeps on the train and dev splits, never on test.

``hcgraph sweep`` (``make sweep``) measures, in mock mode and at no cost:

1. **Retrieval grid**: every combination of ``max_hops``, ``prune_top_k_edges`` and
   ``rrf_k`` (per-request overrides, so one engine serves the whole grid), scored on
   context recall, tokens sent per question, token reduction, key-fact recall and P95.
2. **Cache threshold scan**: for each ``cache_cosine_threshold``, every question is first
   answered uncached, then only half of them are cached, then every question is asked
   again reworded. A cached question served from the cache is a useful hit; a question
   that was not cached but is served from the cache got another question's answer (a
   foreign hit), and a wrong hit when that answer lost a key fact.

The Pareto frontier is computed on context recall, key-fact recall and tokens sent (all
deterministic in mock mode; latency breaks ties). Token reduction is reported but not
compared across hop radii: it is measured against the unpruned context of the same
radius, so a larger radius inflates it. Context recall alone is not enough either: at
one hop the facts are often still in the retrieved passages while the answers lose the
bridged ones, which key-fact recall shows. The recommendation is the frontier point that
sends the fewest tokens among those within ``RECALL_TOLERANCE`` of the best context
recall and of the best key-fact recall, and the threshold with the most useful hits and
no foreign hit (the strictest one on a tie). A person applies it (``PUT
/api/v1/config``); the continuous gate then checks it on the frozen test split.

The result is written to ``tests/eval/results/sweep.json`` and served at
``GET /api/v1/sweeps/latest``.
"""

from __future__ import annotations

import dataclasses
import itertools
import json
import time
from collections.abc import Callable, Sequence
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

from hcgraph.config import Hyperparameters
from hcgraph.graph.engine import QueryEngine
from hcgraph.improvement.evaluation import (
    RESULTS_DIR,
    EvalConfig,
    GoldenQuestion,
    QuestionResult,
    _clear_caches,
    _pct,
    _visible_docs,
    run_config,
    run_question,
    summarize,
)
from hcgraph.schemas.lifecycle import SweepPoint, SweepRecommendation, SweepResult

SWEEP_FILE = RESULTS_DIR / "sweep.json"
TUNING_SPLITS = ("train", "dev")
RECALL_TOLERANCE = 0.01


@dataclasses.dataclass(frozen=True)
class Grid:
    max_hops: tuple[int, ...] = (1, 2, 3)
    prune_top_k_edges: tuple[int, ...] = (5, 10, 15, 25)
    rrf_k: tuple[int, ...] = (20, 60, 120)
    cache_cosine_threshold: tuple[float, ...] = (0.86, 0.90, 0.94, 0.97)

    def retrieval(self) -> list[tuple[int, int, int]]:
        return list(itertools.product(self.max_hops, self.prune_top_k_edges, self.rrf_k))


FULL_GRID = Grid()
SMALL_GRID = Grid(max_hops=(1, 2), prune_top_k_edges=(10,), rrf_k=(60,), cache_cosine_threshold=(0.86, 0.97))

_REWORDINGS = (
    ("What ", "Which "),
    ("Does ", "Do you know if "),
    ("Is ", "Can you confirm whether "),
    (" required", " needed"),
    (" patient", " person"),
)


def reword(question: str) -> str:
    """A deterministic rewording: what a second user asking the same thing might type."""
    text = question
    for source, target in _REWORDINGS:
        if source in text:
            text = text.replace(source, target, 1)
            break
    return f"Quick check: {text[0].lower() + text[1:] if text else text}"


def _metric(summary: dict[str, Any], name: str) -> float | None:
    entry = summary.get(name)
    if isinstance(entry, dict):
        value = entry.get("value")
        return float(value) if value is not None else None
    return float(entry) if isinstance(entry, int | float) else None


def _point(summary: dict[str, Any], hp: tuple[int, int, int], threshold: float) -> SweepPoint:
    p95 = (summary.get("latency_ms_all_first_pass") or {}).get("p95")
    questions = summary.get("questions") or 0
    sent = (summary.get("token_reduction") or {}).get("sent_tokens")
    return SweepPoint(
        max_hops=hp[0],
        prune_top_k_edges=hp[1],
        rrf_k=hp[2],
        cache_cosine_threshold=threshold,
        context_recall=_metric(summary, "context_recall"),
        token_reduction=_metric(summary, "token_reduction"),
        sent_tokens_per_question=round(sent / questions, 1) if questions and sent is not None else None,
        key_fact_recall=_metric(summary, "key_fact_recall"),
        p95_ms=round(float(p95), 1) if p95 is not None else None,
    )


def _sent(point: SweepPoint) -> float:
    return point.sent_tokens_per_question if point.sent_tokens_per_question is not None else float("inf")


def frontier(points: Sequence[SweepPoint]) -> list[SweepPoint]:
    """Points no other point beats on recall, key-fact recall and tokens sent (latency breaks ties)."""

    def axes(p: SweepPoint) -> tuple[float, float, float]:
        return (p.context_recall or 0.0, p.key_fact_recall or 0.0, -_sent(p))

    def beats(q: SweepPoint, p: SweepPoint) -> bool:
        qa, pa = axes(q), axes(p)
        if all(x >= y for x, y in zip(qa, pa, strict=True)) and qa != pa:
            return True
        return qa == pa and (q.p95_ms or 0.0) < (p.p95_ms or 0.0)

    return [p for p in points if not any(beats(q, p) for q in points if q is not p)]


def recommend_retrieval(points: Sequence[SweepPoint]) -> tuple[SweepPoint, str]:
    best_recall = max((p.context_recall or 0.0) for p in points)
    best_facts = max((p.key_fact_recall or 0.0) for p in points)

    def near(p: SweepPoint) -> bool:
        return (p.context_recall or 0.0) >= best_recall - RECALL_TOLERANCE and (
            p.key_fact_recall or 0.0
        ) >= best_facts - RECALL_TOLERANCE

    candidates = [p for p in points if p.on_frontier and near(p)] or [p for p in points if near(p)]
    candidates = candidates or list(points)
    chosen = min(
        candidates,
        key=lambda p: (_sent(p), -(p.context_recall or 0.0), p.p95_ms or 0.0, p.max_hops),
    )
    reason = (
        f"fewest tokens sent per question ({chosen.sent_tokens_per_question}) among the settings within "
        f"{RECALL_TOLERANCE} of the best context recall ({best_recall}) and of the best key-fact "
        f"recall ({best_facts})"
    )
    return chosen, reason


def recommend_threshold(points: Sequence[SweepPoint], current: float) -> tuple[float, str]:
    """The threshold with the most useful hits and no foreign hit; the strictest one on a tie."""
    safe = [p for p in points if not (p.foreign_cache_hits or 0) and not (p.wrong_cache_hits or 0)]
    if not safe:
        top = max(p.cache_cosine_threshold for p in points)
        return (
            top,
            f"every threshold served some question another question's answer; the strictest ({top}) is kept",
        )
    chosen = max(safe, key=lambda p: (p.cache_hit_ratio or 0.0, p.cache_cosine_threshold))
    return (
        chosen.cache_cosine_threshold,
        f"the most reworded questions served from the cache ({chosen.cache_hit_ratio}) with no question "
        f"served another question's answer, the strictest such threshold (current {current})",
    )


Progress = Callable[[str], None]


async def _cache_point(
    engine: QueryEngine,
    questions: Sequence[GoldenQuestion],
    config: EvalConfig,
    threshold: float,
    hp: tuple[int, int, int],
) -> SweepPoint:
    base = engine.hyperparameters
    engine.update_hyperparameters(
        Hyperparameters.model_validate({**base.model_dump(), "cache_cosine_threshold": threshold})
    )
    cached = [q for i, q in enumerate(questions) if i % 2 == 0]
    cached_ids = {q.id for q in cached}
    try:
        reference = await run_config(engine, questions, config)  # every question answered uncached
        await run_config(engine, cached, config)  # clears the caches, then caches half the questions
        docs = _visible_docs()
        second: list[QuestionResult] = []
        for question in questions:
            reworded = dataclasses.replace(question, question=reword(question.question))
            second.append(await run_question(engine, reworded, config, docs, pass_number=2))
    finally:
        engine.update_hyperparameters(base)
    found = {r.id: r.key_facts_found for r in reference}
    useful = [r for r in second if r.cache_hit and r.id in cached_ids]
    foreign = [r for r in second if r.cache_hit and r.id not in cached_ids]
    wrong = sum(1 for r in foreign if r.key_facts_found < found.get(r.id, 0))
    point = _point(summarize(reference), hp, threshold)
    return point.model_copy(
        update={
            "stage": "cache",
            "cache_hit_ratio": round(len(useful) / len(cached_ids), 4) if cached_ids else None,
            "foreign_cache_hits": len(foreign),
            "wrong_cache_hits": wrong,
            "p95_ms": _pct([r.latency_ms for r in second], 95),
        }
    )


async def run_sweep(
    engine: QueryEngine,
    questions: Sequence[GoldenQuestion],
    *,
    grid: Grid = FULL_GRID,
    progress: Progress | None = None,
) -> SweepResult:
    splits = sorted({q.split for q in questions})
    if "test" in splits:
        raise ValueError("a sweep tunes on train and dev only: the test split is for the gate")
    points: list[SweepPoint] = []
    for hp in grid.retrieval():
        config = EvalConfig(
            name=f"h{hp[0]}-k{hp[1]}-r{hp[2]}",
            label="sweep",
            overrides={"max_hops": hp[0], "prune_top_k_edges": hp[1], "rrf_k": hp[2]},
        )
        started = time.perf_counter()
        results = await run_config(engine, questions, config)
        point = _point(summarize(results), hp, engine.hyperparameters.cache_cosine_threshold)
        points.append(point)
        if progress is not None:
            progress(
                f"{config.name}: recall {point.context_recall} sent {point.sent_tokens_per_question} "
                f"tokens (reduction {point.token_reduction}) p95 {point.p95_ms} ms "
                f"({time.perf_counter() - started:.1f} s)"
            )
    on_frontier = {id(p) for p in frontier(points)}
    points = [p.model_copy(update={"on_frontier": id(p) in on_frontier}) for p in points]
    best, reason = recommend_retrieval(points)

    hp = (best.max_hops, best.prune_top_k_edges, best.rrf_k)
    config = EvalConfig(
        name="cache-scan",
        label="sweep",
        overrides={"max_hops": hp[0], "prune_top_k_edges": hp[1], "rrf_k": hp[2]},
    )
    cache_points = []
    for threshold in grid.cache_cosine_threshold:
        point = await _cache_point(engine, questions, config, threshold, hp)
        cache_points.append(point)
        if progress is not None:
            progress(
                f"threshold {threshold}: cached half served from the cache {point.cache_hit_ratio}, "
                f"foreign hits {point.foreign_cache_hits}, wrong {point.wrong_cache_hits}"
            )
    _clear_caches(engine)
    current = engine.hyperparameters
    threshold, why = recommend_threshold(cache_points, current.cache_cosine_threshold)
    chosen_cache = next(p for p in cache_points if p.cache_cosine_threshold == threshold)
    cache_fields = {"cache_cosine_threshold", "cache_hit_ratio", "foreign_cache_hits", "wrong_cache_hits"}
    recommended = SweepRecommendation(
        **best.model_dump(exclude={"schema_version", *cache_fields}),
        cache_cosine_threshold=threshold,
        cache_hit_ratio=chosen_cache.cache_hit_ratio,
        foreign_cache_hits=chosen_cache.foreign_cache_hits,
        wrong_cache_hits=chosen_cache.wrong_cache_hits,
        reason=f"retrieval: {reason}; cache: {why}",
    )
    return SweepResult(
        run_at=datetime.now(UTC).isoformat(timespec="seconds"),
        points=[*points, *cache_points],
        recommended=recommended,
        mode="mock" if engine.router.mock else "live",
        splits=splits,
        questions=len(questions),
        current={
            k: v
            for k, v in current.model_dump().items()
            if k in {"max_hops", "prune_top_k_edges", "rrf_k", "cache_cosine_threshold"}
        },
    )


def write_sweep(result: SweepResult, path: Path = SWEEP_FILE) -> Path:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(result.model_dump(mode="json"), indent=2) + "\n", encoding="utf-8")
    return path


def latest_sweep(directory: Path = RESULTS_DIR) -> SweepResult | None:
    path = directory / SWEEP_FILE.name
    if not path.exists():
        return None
    return SweepResult.model_validate_json(path.read_text(encoding="utf-8"))
