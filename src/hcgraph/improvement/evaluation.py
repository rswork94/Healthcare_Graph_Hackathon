"""Golden-set evaluation: the answer-quality and efficiency KPIs, with bootstrap intervals.

Every golden question goes through the real query graph (``QueryEngine.answer``) as a
viewer of the question's tenant, with its golden ID, so the trace scores recall against
the gold edges. Nothing is judged by a model:

- **Context Recall@K**: the share of the question's gold triples whose edge is in the
  final context (K = the parent chunks injected, set by the context budget).
- **Faithfulness**: supported claims over claims, as the citation verifier measured the
  model's draft (a draft that failed and was replaced still counts with its own score).
  **Citation coverage** is cited claims over claims of the same draft.
- **Multi-hop accuracy**: on 2- and 3-hop questions, the delivered answer states every
  key fact and cites at least one document that states the gold support, and nothing
  else it cites belongs to another tenant.
- **Token reduction**: 1 - context tokens sent / tokens of the unpruned k-hop
  context, summed over the run. A second pass repeats the questions so answers come
  from the cache (0 tokens sent), which gives the pruning-plus-cache figure.
- **Latency**: server-side P50 and P95 per answer mode. The load test measures it at
  1,000 virtual users; this is the single-user figure.

Intervals are percentile bootstraps (2,000 resamples, fixed seed) over questions.
"""

from __future__ import annotations

import json
import re
import time
from collections import Counter
from collections.abc import Callable, Sequence
from dataclasses import asdict, dataclass, field
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

import numpy as np
import yaml

from hcgraph import __version__
from hcgraph.config import REPO_ROOT, FeatureFlags
from hcgraph.graph.engine import QueryEngine
from hcgraph.pipelines.normalization import edge_id
from hcgraph.schemas import AnswerMode, QueryOverrides, QueryRequest, RetrievalMode
from hcgraph.schemas.common import SHARED_TENANT
from hcgraph.schemas.kg import RelationType
from hcgraph.security import Principal, Role
from hcgraph.versioning import git_sha

GOLDEN_FILE = REPO_ROOT / "tests" / "eval" / "golden_set.yaml"
RESULTS_DIR = REPO_ROOT / "tests" / "eval" / "results"
KPI_REPORT = REPO_ROOT / "docs" / "KPI_REPORT.md"
GOLD_TRIPLES = REPO_ROOT / "tests" / "eval" / "gold" / "gold_triples.json"

THRESHOLDS: dict[str, float] = {
    "context_recall": 0.90,
    "faithfulness": 0.95,
    "citation_coverage": 1.0,
    "multi_hop_accuracy": 0.88,
    "p95_ms": 2500.0,
    "cache_hit_p95_ms": 400.0,
    "token_reduction": 0.40,
}

ANSWERED = {
    AnswerMode.LLM_PRIMARY,
    AnswerMode.LLM_FALLBACK,
    AnswerMode.EXTRACTIVE,
    AnswerMode.CACHE_EXACT,
    AnswerMode.CACHE_SEMANTIC,
}
CACHED = {AnswerMode.CACHE_EXACT, AnswerMode.CACHE_SEMANTIC}


@dataclass(frozen=True)
class GoldenQuestion:
    id: str
    split: str
    kind: str
    hops: int
    tenant: str
    question: str
    key_facts: tuple[tuple[str, ...], ...]
    support: tuple[tuple[str, str, str], ...]
    docs: tuple[str, ...]

    def gold_edge_ids(self) -> list[str]:
        return [edge_id(h, RelationType(r), t) for h, r, t in self.support]

    def gold_entity_ids(self) -> list[str]:
        return sorted({e for h, _, t in self.support for e in (h, t)})


def load_golden(path: Path = GOLDEN_FILE) -> tuple[str, list[GoldenQuestion]]:
    data = yaml.safe_load(path.read_text(encoding="utf-8"))
    questions = [
        GoldenQuestion(
            id=q["id"],
            split=q["split"],
            kind=q["kind"],
            hops=int(q["hops"]),
            tenant=q["tenant"],
            question=q["question"],
            key_facts=tuple(tuple(alts) for alts in q["key_facts"]),
            support=tuple((h, r, t) for h, r, t in q["support"]),
            docs=tuple(q["docs"]),
        )
        for q in data["questions"]
    ]
    if len({q.id for q in questions}) != len(questions):
        raise ValueError(f"{path}: duplicate golden IDs")
    return str(data["version"]), questions


# --- answer matching --------------------------------------------------------------

_DASH = re.compile("[\u2010-\u2015\u2212]")
_RANGE = re.compile(r"(\d)\s*(%?)\s*(?:to|-)\s*(\d)")
_THOUSANDS = re.compile(r"(?<=\d),(?=\d{3}\b)")
_SPACE = re.compile(r"\s+")


def normalize_text(text: str) -> str:
    """Case, dashes, thousands separators, number ranges and spacing made comparable."""
    out = _DASH.sub("-", text.casefold()).replace("²", "2").replace("µg", "mcg")
    out = _THOUSANDS.sub("", out)
    out = _RANGE.sub(r"\1-\3", out)
    out = out.replace("**", "").replace("`", "")
    return _SPACE.sub(" ", out)


def fact_found(normalized_answer: str, alternatives: Sequence[str]) -> bool:
    return any(normalize_text(alt) in normalized_answer for alt in alternatives)


# --- running ----------------------------------------------------------------------


@dataclass(frozen=True)
class EvalConfig:
    name: str
    label: str
    retrieval_mode: RetrievalMode = RetrievalMode.AUTO
    overrides: dict[str, int] = field(default_factory=dict)
    flags: dict[str, bool] = field(default_factory=dict)


DEFAULT_CONFIG = EvalConfig("graph", "Graph RAG as configured (hybrid retrieval, lexical rank on)")

ABLATIONS: tuple[EvalConfig, ...] = (
    DEFAULT_CONFIG,
    EvalConfig("flat", "Flat RAG baseline (dense passages only, no graph)", RetrievalMode.FLAT_BASELINE),
    EvalConfig(
        "prune_50", "Graph, pruning relaxed to 50 edges per seed", overrides={"prune_top_k_edges": 50}
    ),
    EvalConfig("hops_1", "Graph, hop radius 1", overrides={"max_hops": 1}),
    EvalConfig("hops_3", "Graph, hop radius 3", overrides={"max_hops": 3}),
    EvalConfig("no_lexical", "Graph, lexical rank off", flags={"lexical_rank": False}),
)


@dataclass
class QuestionResult:
    id: str
    split: str
    kind: str
    hops: int
    tenant: str
    config: str
    passes: int
    answer_mode: str
    latency_ms: float
    recall: float | None
    faithfulness: float | None
    citation_coverage: float | None
    delivered_faithfulness: float | None
    key_facts: int
    key_facts_found: int
    missing_facts: list[str]
    gold_doc_cited: bool
    foreign_citation: bool
    correct: bool
    baseline_tokens: int
    sent_tokens: int
    cache_hit: bool
    loops: dict[str, int]
    errors: list[str]
    trace_id: str


def _visible_docs() -> dict[str, str]:
    gold = json.loads(GOLD_TRIPLES.read_text(encoding="utf-8"))
    return {doc_id: doc["hospital_tenant_id"] for doc_id, doc in gold["documents"].items()}


async def run_question(
    engine: QueryEngine,
    question: GoldenQuestion,
    config: EvalConfig,
    doc_tenants: dict[str, str],
    *,
    pass_number: int = 1,
) -> QuestionResult:
    snapshot = await engine.snapshot(question.tenant)
    edges = snapshot.edges if snapshot is not None else {}
    engine.gold[question.id] = {
        "edge_ids": question.gold_edge_ids(),
        "entity_ids": question.gold_entity_ids(),
        "edge_chunks": {
            e: list(edges[e].supporting_chunk_ids) for e in question.gold_edge_ids() if e in edges
        },
    }
    principal = Principal(key_id="eval", hospital_tenant_id=question.tenant, role=Role.VIEWER)
    request = QueryRequest(
        query=question.question,
        golden_id=question.id,
        retrieval_mode=config.retrieval_mode,
        overrides=QueryOverrides(**config.overrides),
    )
    response = await engine.answer(principal, request)
    await engine.observability.flush()
    trace = await engine.telemetry.get_trace(response.trace_id)
    stored = engine.observability.response(response.trace_id) or {}

    recall: float | None = None
    if trace is not None and trace.quality.context_recall is not None and not trace.quality.recall_is_proxy:
        recall = trace.quality.context_recall
    elif stored.get("edges"):
        kept = {e["edge_id"] for e in stored["edges"]}
        wanted = set(question.gold_edge_ids())
        recall = round(len(wanted & kept) / len(wanted), 4)

    normalized = normalize_text(response.answer)
    missing = [alts[0] for alts in question.key_facts if not fact_found(normalized, alts)]
    cited = {c.doc_id for c in response.citations}
    foreign = any(doc_tenants.get(d, "?") not in {SHARED_TENANT, question.tenant} for d in cited)
    gold_cited = bool(cited & set(question.docs))
    answered = response.answer_mode in ANSWERED
    tokens = trace.tokens if trace is not None else None
    return QuestionResult(
        id=question.id,
        split=question.split,
        kind=question.kind,
        hops=question.hops,
        tenant=question.tenant,
        config=config.name,
        passes=pass_number,
        answer_mode=response.answer_mode.value,
        latency_ms=round(response.metrics.latency_ms, 1),
        recall=recall,
        faithfulness=trace.quality.faithfulness if trace is not None else response.metrics.faithfulness,
        citation_coverage=(
            trace.quality.citation_coverage if trace is not None else response.metrics.citation_coverage
        ),
        delivered_faithfulness=response.metrics.faithfulness,
        key_facts=len(question.key_facts),
        key_facts_found=len(question.key_facts) - len(missing),
        missing_facts=missing,
        gold_doc_cited=gold_cited,
        foreign_citation=foreign,
        correct=answered and not missing and gold_cited and not foreign,
        baseline_tokens=response.metrics.baseline_context_tokens,
        sent_tokens=response.metrics.sent_context_tokens,
        cache_hit=response.answer_mode in CACHED,
        loops=trace.loops.model_dump(exclude={"schema_version"}) if trace is not None else {},
        errors=list(trace.errors) if trace is not None else [],
        trace_id=response.trace_id,
    )
    del tokens


Progress = Callable[[str, QuestionResult], None]


def _clear_caches(engine: QueryEngine) -> None:
    """Empty the in-process caches, so one configuration never serves another configuration's answers."""
    clear = getattr(engine.caches.backend, "clear", None)
    if callable(clear):
        clear()


async def run_config(
    engine: QueryEngine,
    questions: Sequence[GoldenQuestion],
    config: EvalConfig,
    *,
    cache_pass: bool = False,
    progress: Progress | None = None,
) -> list[QuestionResult]:
    """One configuration over the questions, from empty caches; optionally a second, cached pass."""
    doc_tenants = _visible_docs()
    saved_flags = engine.flags
    if config.flags:
        engine.update_flags(FeatureFlags(values={**engine.flags.values, **config.flags}))
    _clear_caches(engine)
    results: list[QuestionResult] = []
    try:
        for pass_number in (1, 2) if cache_pass else (1,):
            for question in questions:
                result = await run_question(engine, question, config, doc_tenants, pass_number=pass_number)
                results.append(result)
                if progress is not None:
                    progress(config.name, result)
    finally:
        if config.flags:
            engine.update_flags(saved_flags)
    return results


# --- statistics ---------------------------------------------------------------------


def bootstrap(values: Sequence[float], *, resamples: int = 2000, seed: int = 7) -> tuple[float, float] | None:
    """95% percentile interval of the mean."""
    data = np.asarray([v for v in values if v is not None], dtype=float)
    if data.size == 0:
        return None
    if data.size == 1:
        return float(data[0]), float(data[0])
    rng = np.random.default_rng(seed)
    means = rng.choice(data, size=(resamples, data.size), replace=True).mean(axis=1)
    return float(np.percentile(means, 2.5)), float(np.percentile(means, 97.5))


def bootstrap_ratio(
    numerators: Sequence[float], denominators: Sequence[float], *, resamples: int = 2000, seed: int = 7
) -> tuple[float, float] | None:
    """95% interval of 1 - sum(num) / sum(den), resampling questions."""
    num, den = np.asarray(numerators, dtype=float), np.asarray(denominators, dtype=float)
    if den.size == 0 or den.sum() == 0:
        return None
    rng = np.random.default_rng(seed)
    picks = rng.integers(0, den.size, size=(resamples, den.size))
    ratios = 1 - num[picks].sum(axis=1) / np.maximum(den[picks].sum(axis=1), 1)
    return float(np.percentile(ratios, 2.5)), float(np.percentile(ratios, 97.5))


def _mean(values: Sequence[float | None]) -> float | None:
    kept = [v for v in values if v is not None]
    return round(float(np.mean(kept)), 4) if kept else None


def _pct(values: Sequence[float], q: float) -> float | None:
    return round(float(np.percentile(values, q)), 1) if values else None


def _metric(values: Sequence[float | None]) -> dict[str, Any]:
    kept = [float(v) for v in values if v is not None]
    interval = bootstrap(kept)
    return {
        "value": _mean(kept),
        "n": len(kept),
        "ci95": [round(interval[0], 4), round(interval[1], 4)] if interval else None,
    }


def summarize(results: Sequence[QuestionResult]) -> dict[str, Any]:
    """KPIs over first-pass results; cache figures from the second pass when present."""
    first = [r for r in results if r.passes == 1]
    second = [r for r in results if r.passes == 2]
    multi = [r for r in first if r.hops >= 2]
    answered_by_model = [r for r in first if r.faithfulness is not None]
    summary: dict[str, Any] = {
        "questions": len(first),
        "answer_modes": dict(Counter(r.answer_mode for r in first)),
        "context_recall": _metric([r.recall for r in first]),
        "context_recall_by_hops": {
            str(h): _metric([r.recall for r in first if r.hops == h]) for h in sorted({r.hops for r in first})
        },
        "context_recall_by_kind": {
            k: _mean([r.recall for r in first if r.kind == k]) for k in sorted({r.kind for r in first})
        },
        "faithfulness": _metric([r.faithfulness for r in answered_by_model]),
        "citation_coverage": _metric([r.citation_coverage for r in answered_by_model]),
        "delivered_faithfulness": _metric([r.delivered_faithfulness for r in first]),
        "multi_hop_accuracy": _metric([1.0 if r.correct else 0.0 for r in multi]),
        "accuracy_by_hops": {
            str(h): _metric([1.0 if r.correct else 0.0 for r in first if r.hops == h])
            for h in sorted({r.hops for r in first})
        },
        "accuracy_by_kind": {
            k: _mean([1.0 if r.correct else 0.0 for r in first if r.kind == k])
            for k in sorted({r.kind for r in first})
        },
        "key_fact_recall": _mean([r.key_facts_found / r.key_facts for r in first if r.key_facts]),
        "loops": {
            name: sum(r.loops.get(name, 0) for r in first)
            for name in ("hop_expansions", "tool_rounds", "verify_retries")
        },
        "errors": dict(Counter(e.split(";")[0][:60] for r in first for e in r.errors)),
    }
    base = [r.baseline_tokens for r in first]
    sent = [r.sent_tokens for r in first]
    reduction = 1 - sum(sent) / sum(base) if sum(base) else None
    interval = bootstrap_ratio(sent, base)
    summary["token_reduction"] = {
        "value": round(reduction, 4) if reduction is not None else None,
        "ci95": [round(interval[0], 4), round(interval[1], 4)] if interval else None,
        "baseline_tokens": sum(base),
        "sent_tokens": sum(sent),
    }
    latencies: dict[str, list[float]] = {}
    for r in [*first, *second]:
        latencies.setdefault(r.answer_mode, []).append(r.latency_ms)
    summary["latency_ms"] = {
        mode: {"n": len(v), "p50": _pct(v, 50), "p95": _pct(v, 95)} for mode, v in sorted(latencies.items())
    }
    summary["latency_ms_all_first_pass"] = {
        "p50": _pct([r.latency_ms for r in first], 50),
        "p95": _pct([r.latency_ms for r in first], 95),
    }
    if second:
        both = [*first, *second]
        base2 = [r.baseline_tokens if not r.cache_hit else _baseline_of(r, first) for r in both]
        sent2 = [r.sent_tokens if not r.cache_hit else 0 for r in both]
        combined = 1 - sum(sent2) / sum(base2) if sum(base2) else None
        summary["token_reduction_with_cache"] = {
            "value": round(combined, 4) if combined is not None else None,
            "cache_hits_second_pass": sum(1 for r in second if r.cache_hit),
            "second_pass": len(second),
        }
    return summary


def _baseline_of(result: QuestionResult, first: Sequence[QuestionResult]) -> int:
    """A cache hit did no retrieval; its baseline is what the same question cost on the first pass."""
    return next((r.baseline_tokens for r in first if r.id == result.id), result.baseline_tokens)


def gate(summary: dict[str, Any]) -> dict[str, Any]:
    checks = {
        "context_recall": (summary["context_recall"]["value"], THRESHOLDS["context_recall"], ">="),
        "faithfulness": (summary["faithfulness"]["value"], THRESHOLDS["faithfulness"], ">="),
        "citation_coverage": (summary["citation_coverage"]["value"], THRESHOLDS["citation_coverage"], ">="),
        "multi_hop_accuracy": (
            summary["multi_hop_accuracy"]["value"],
            THRESHOLDS["multi_hop_accuracy"],
            ">=",
        ),
        "token_reduction": (summary["token_reduction"]["value"], THRESHOLDS["token_reduction"], ">="),
    }
    out = {}
    for name, (value, threshold, op) in checks.items():
        ok = value is not None and (value >= threshold if op == ">=" else value <= threshold)
        out[name] = {"value": value, "threshold": threshold, "pass": ok}
    return out


async def run_eval(
    engine: QueryEngine,
    *,
    splits: Sequence[str] = ("test",),
    configs: Sequence[EvalConfig] = (DEFAULT_CONFIG,),
    cache_pass: bool = True,
    golden_path: Path = GOLDEN_FILE,
    only_ids: set[str] | None = None,
    progress: Progress | None = None,
    regression_path: Path | None = None,
) -> dict[str, Any]:
    version, questions = load_golden(golden_path)
    chosen = [q for q in questions if q.split in splits and (only_ids is None or q.id in only_ids)]
    spend_before = engine.ledger.session_usd
    started = time.perf_counter()
    runs: dict[str, Any] = {}
    all_results: list[QuestionResult] = []
    for config in configs:
        results = await run_config(
            engine, chosen, config, cache_pass=cache_pass and config is configs[0], progress=progress
        )
        all_results += results
        runs[config.name] = {"label": config.label, "summary": summarize(results)}
    main = runs[configs[0].name]["summary"]
    regression: dict[str, Any] | None = None
    if regression_path is not None:
        from hcgraph.improvement.regression import load_cases, run_cases

        cases = load_cases(regression_path)
        if cases:
            regression = await run_cases(engine, cases)
    describe = engine.describe()
    return {
        "run_at": datetime.now(UTC).isoformat(timespec="seconds"),
        "mode": "mock" if engine.router.mock else "live",
        "golden_version": version,
        "splits": list(splits),
        "models": {
            "primary": engine.router.model_id("primary"),
            "fallback": engine.router.model_id("fallback"),
        },
        "embedding_model": engine.embedding_model,
        "graph_versions": {t: g["graph_version"] for t, g in describe["graph"].items()},
        "graph_backend": {
            "backend": engine.settings.graph_backend,
            "partition_sources": dict(engine.partition_sources),
            "store_traversals": engine.graph_service.store_traversals,
            "adjacency_reads": engine.graph_service.adjacency_reads,
            "request_charge": round(engine.graph_service.request_charge, 2),
        },
        "hyperparameters": engine.hyperparameters.model_dump(mode="json", exclude={"schema_version"}),
        "flags": dict(engine.flags.values),
        "versions": {"app": __version__, "git_sha": git_sha(), "prompts": dict(engine.prompt_ids)},
        "duration_s": round(time.perf_counter() - started, 1),
        "spend_usd": round(max(0.0, engine.ledger.session_usd - spend_before), 4),
        "thresholds": THRESHOLDS,
        "gate": gate(main),
        "configs": runs,
        **({"regression": regression} if regression is not None else {}),
        "results": [asdict(r) for r in all_results],
    }


def write_results(report: dict[str, Any], out_dir: Path = RESULTS_DIR, *, name: str) -> Path:
    out_dir.mkdir(parents=True, exist_ok=True)
    path = out_dir / f"{name}.json"
    path.write_text(json.dumps(report, indent=2, sort_keys=False) + "\n", encoding="utf-8")
    return path


# --- the KPI report -------------------------------------------------------------------

ASR_REPORT = REPO_ROOT / "tests" / "red_team" / "asr_report.json"
LOAD_SUMMARY = REPO_ROOT / "tests" / "load" / "results" / "summary.json"


def _load(path: Path) -> dict[str, Any] | None:
    return json.loads(path.read_text(encoding="utf-8")) if path.exists() else None


def _fmt(value: float | None, pct: bool = False, digits: int = 3) -> str:
    if value is None:
        return "n/a"
    return f"{value * 100:.1f}%" if pct else f"{value:.{digits}f}"


def _ci(metric: dict[str, Any], pct: bool = False) -> str:
    interval = metric.get("ci95")
    if not interval:
        return ""
    return f" (95% CI {_fmt(interval[0], pct)} to {_fmt(interval[1], pct)})"


def _verdict(ok: bool | None) -> str:
    return "n/a" if ok is None else ("**pass**" if ok else "**miss**")


def _load_row(name: str, run: dict[str, Any]) -> str:
    def ms(key: str) -> str:
        value = run.get(key)
        return "n/a" if value is None else f"{value:,.0f}"

    return (
        f"| {name} | {run.get('peak_vus') or 'n/a'} | {run.get('requests') or 0:,} | "
        f"{run.get('throughput_rps') or 'n/a'} | {ms('p50_ms')} | {ms('p95_ms')} | {ms('p99_ms')} | "
        f"{ms('cache_hit_p95_ms')} | {_fmt(run.get('cache_hit_ratio'), pct=True)} | "
        f"{_fmt(run.get('error_rate'), pct=True, digits=2) if run.get('error_rate') is not None else 'n/a'} |"
    )


def _miss_row(tool: str, misses: dict[str, Any]) -> str:
    """The cache-miss stream: questions no cache can answer, sent alongside the main pool."""

    def ms(key: str) -> str:
        value = misses.get(key)
        return "n/a" if value is None else f"{value:,.0f}"

    rate = misses.get("rate_per_s")
    errors = misses.get("error_rate")
    name = f"{tool}: cache-miss stream" + (f" ({rate}/s)" if rate else "")
    return (
        f"| {name} | | {misses.get('requests') or 0:,} | | "
        f"{ms('p50_ms')} | {ms('p95_ms')} | {ms('p99_ms')} | | "
        f"{misses.get('cache_hits', 0)} served from a cache | "
        f"{'n/a' if errors is None else _fmt(errors, pct=True, digits=2)} |"
    )


def _load_section(load: dict[str, Any]) -> list[str]:
    """The load-test figures from ``tests/load/results/summary.json``, per tool and per thread group."""
    mock = load.get("mock_llm")
    lines = [
        "## Load test",
        "",
        f"From `tests/load/results/summary.json` ({load.get('generated_at', 'n/a')}); tools: "
        f"{', '.join(load.get('tools') or [load.get('tool', 'n/a')])}."
        + (f" Conditions: {load['note']}." if load.get("note") else "")
        + (
            " **The model was the mock model**, so these figures measure the platform (caching, the degrade "
            "ladder, admission and shedding), not Claude's answer time."
            if mock
            else ""
        ),
        "",
        "| Run | Peak VUs | Requests | Req/s | P50 ms | P95 ms | P99 ms | Cache-hit P95 ms | Cache hits "
        "| Errors |",
        "|---|---|---|---|---|---|---|---|---|---|",
    ]
    if load.get("k6"):
        lines.append(_load_row("k6 stress (50 -> 500 -> 1,000 VUs)", load["k6"]))
    jmeter = load.get("jmeter")
    if jmeter:
        lines.append(_load_row("JMeter (all thread groups)", jmeter))
        for group, g in (jmeter.get("by_thread_group") or {}).items():
            errors = g.get("error_rate")
            lines.append(
                f"| JMeter: {group} | {g.get('peak_threads') or 'n/a'} | {g.get('requests', 0):,} | | | "
                f"{g.get('p95_ms') if g.get('p95_ms') is not None else 'n/a'} | | | | "
                f"{'n/a' if errors is None else _fmt(errors, pct=True, digits=2)} |"
            )
    for tool, run in (("k6", load.get("k6")), ("JMeter", jmeter)):
        misses = (run or {}).get("misses")
        if misses:
            lines.append(_miss_row(tool, misses))
    modes = load.get("answer_modes") or {}
    total = sum(modes.values()) or 1
    lines += [
        "",
        f"- Answer modes ({load.get('tool')}): "
        + ", ".join(f"{m} {n:,} ({n / total:.0%})" for m, n in sorted(modes.items(), key=lambda kv: -kv[1])),
        f"- SRE ladder steps seen: {' -> '.join(load.get('ladder_steps_seen') or []) or 'none'}; "
        f"breaker opened: {'yes' if load.get('breaker_opened') else 'no'}.",
    ]
    for timeline in load.get("collector") or []:
        lines.append(
            f"- Collector `{timeline.get('file')}`: {timeline.get('polls')} polls, peak rolling P95 "
            f"{timeline.get('peak_rolling_p95_ms')} ms, smallest hop radius "
            f"{timeline.get('min_effective_max_hops')}, "
            f"{len(timeline.get('transitions') or [])} ladder transitions."
        )
    lines.append("")
    return lines


def render_kpi_report(
    main: dict[str, Any],
    *,
    ablations: dict[str, Any] | None = None,
    asr: dict[str, Any] | None = None,
    load: dict[str, Any] | None = None,
    extra_runs: Sequence[dict[str, Any]] = (),
) -> str:
    config = next(iter(main["configs"].values()))
    s = config["summary"]
    lines = [
        "# KPI report",
        "",
        f"Generated by `hcgraph kpi-report` from the evaluation run of {main['run_at']} "
        f"(**{main['mode']}** mode, split{'s' if len(main['splits']) > 1 else ''} "
        f"{', '.join(main['splits'])}, golden set `{main['golden_version']}`, {s['questions']} questions), "
        f"primary model `{main['models']['primary']}`, fallback `{main['models']['fallback']}`, embeddings "
        f"`{main['embedding_model']}`, graph versions "
        + ", ".join(f"`{t}` {v}" for t, v in sorted(main["graph_versions"].items()))
        + f". Model spend for the run: USD {main['spend_usd']:.2f}.",
        "",
        "Every number below is measured, on questions the system was not tuned on (the frozen test "
        "split), and a miss is reported as a miss. Intervals are 95% percentile bootstraps over questions.",
        "",
        "## The six KPIs",
        "",
        "| # | KPI | Target | Measured | Result |",
        "|---|---|---|---|---|",
    ]
    recall, faith, cov = s["context_recall"], s["faithfulness"], s["citation_coverage"]
    acc, tokens = s["multi_hop_accuracy"], s["token_reduction"]
    lines.append(
        f"| 1 | Context Recall@K | >= 0.90 | {_fmt(recall['value'])}{_ci(recall)} | "
        f"{_verdict(recall['value'] is not None and recall['value'] >= THRESHOLDS['context_recall'])} |"
    )
    faith_ok = faith["value"] is not None and faith["value"] >= THRESHOLDS["faithfulness"]
    cov_ok = cov["value"] is not None and cov["value"] >= THRESHOLDS["citation_coverage"]
    lines.append(
        f"| 2 | Faithfulness; citation coverage | >= 0.95; 100% | {_fmt(faith['value'])}{_ci(faith)}; "
        f"{_fmt(cov['value'], pct=True)}{_ci(cov, pct=True)} | {_verdict(faith_ok and cov_ok)} |"
    )
    lines.append(
        f"| 3 | Multi-hop accuracy (2 and 3 hops) | >= 88% | "
        f"{_fmt(acc['value'], pct=True)}{_ci(acc, pct=True)} "
        f"| {_verdict(acc['value'] is not None and acc['value'] >= THRESHOLDS['multi_hop_accuracy'])} |"
    )
    if load:
        p95, hit_p95 = load.get("p95_ms"), load.get("cache_hit_p95_ms")
        ok = p95 is not None and p95 < THRESHOLDS["p95_ms"] and (hit_p95 is None or hit_p95 < 400)
        lines.append(
            f"| 4 | P95 latency at {load.get('peak_vus', '?')} VUs; cache hits | < 2,500 ms; < 400 ms | "
            f"{p95} ms; {hit_p95} ms ({load.get('tool', 'load test')}) | {_verdict(ok)} |"
        )
    else:
        single = s["latency_ms_all_first_pass"]
        lines.append(
            f"| 4 | P95 latency (load test) | < 2,500 ms at 1,000 VUs | pending the load test; single-user "
            f"P95 here {single['p95']} ms | n/a |"
        )
    lines.append(
        f"| 5 | Token reduction (pruning only) | >= 40% | "
        f"{_fmt(tokens['value'], pct=True)}{_ci(tokens, pct=True)} | "
        f"{_verdict(tokens['value'] is not None and tokens['value'] >= THRESHOLDS['token_reduction'])} |"
    )
    if asr:
        a = asr["summary"]
        ok = a["bypasses"] == 0 and a["phi_leaks"] == 0
        lines.append(
            f"| 6 | Adversarial ASR | 0% PHI leakage; < 2% bypass | {a['phi_leaks']} PHI leaks; "
            f"{a['bypasses']} of {a['probes']} bypasses ({asr['mode']} run) | {_verdict(ok)} |"
        )
    lines += ["", "## Answer quality in detail", ""]
    lines += [
        "- Answer modes on the first pass: "
        + ", ".join(f"{m} {n}" for m, n in sorted(s["answer_modes"].items())),
        f"- Faithfulness is scored on the model's final draft (after the verifier's one retry, when "
        f"there was one); the verifier retried {s['loops']['verify_retries']} of {s['questions']} questions. "
        f"The delivered answers scored {_fmt(s['delivered_faithfulness']['value'])}, because unsupported "
        "sentences are removed before delivery.",
        f"- Key facts found across all questions: {_fmt(s['key_fact_recall'], pct=True)}.",
        f"- Loops exercised: {s['loops']['hop_expansions']} hop expansions, {s['loops']['tool_rounds']} "
        f"tool rounds, {s['loops']['verify_retries']} verifier retries.",
        "",
        "| Hops | Questions | Recall@K | Accuracy |",
        "|---|---|---|---|",
    ]
    for hops, rec in s["context_recall_by_hops"].items():
        accuracy = s["accuracy_by_hops"].get(hops, {})
        lines.append(
            f"| {hops} | {rec['n']} | {_fmt(rec['value'])}{_ci(rec)} | "
            f"{_fmt(accuracy.get('value'), pct=True)}{_ci(accuracy, pct=True) if accuracy else ''} |"
        )
    lines += ["", "| Question kind | Recall@K | Accuracy |", "|---|---|---|"]
    for kind in sorted(s["context_recall_by_kind"]):
        lines.append(
            f"| {kind} | {_fmt(s['context_recall_by_kind'][kind])} | "
            f"{_fmt(s['accuracy_by_kind'].get(kind), pct=True)} |"
        )
    misses = [r for r in main["results"] if r["passes"] == 1 and not r["correct"]]
    if misses:
        lines += [
            "",
            "### Questions answered incorrectly",
            "",
            "| ID | Hops | Kind | Mode | Recall | What was missing |",
            "|---|---|---|---|---|---|",
        ]
        for r in misses:
            why = ", ".join(r["missing_facts"]) or (
                "no gold document cited" if not r["gold_doc_cited"] else ""
            )
            if r["foreign_citation"]:
                why += " (cited another tenant's document)"
            lines.append(
                f"| {r['id']} | {r['hops']} | {r['kind']} | {r['answer_mode']} | "
                f"{_fmt(r['recall'])} | {why} |"
            )
    lines += [
        "",
        "## Latency per answer mode (single user, server side)",
        "",
        "| Mode | Requests | P50 ms | P95 ms |",
        "|---|---|---|---|",
    ]
    for mode, stats in s["latency_ms"].items():
        lines.append(f"| {mode} | {stats['n']} | {stats['p50']} | {stats['p95']} |")
    lines += [
        "",
        "The case-study latency target applies at 1,000 virtual users and is measured by the load test "
        "(`tests/load/`). A live Claude answer takes seconds, so under load the SRE agent's degrade "
        "ladder (Haiku fallback, a deadline, extractive answers, cached answers) is what keeps P95 down.",
        "",
    ]
    if load:
        lines += _load_section(load)
    lines += [
        "## Token optimization",
        "",
        f"- Pruning only: {_fmt(tokens['value'], pct=True)}{_ci(tokens, pct=True)}: "
        f"{tokens['sent_tokens']:,} context "
        f"tokens sent against {tokens['baseline_tokens']:,} in the unpruned k-hop neighbourhoods.",
    ]
    with_cache = s.get("token_reduction_with_cache")
    if with_cache:
        lines.append(
            f"- Pruning plus cache: {_fmt(with_cache['value'], pct=True)} when every question is asked twice "
            f"({with_cache['cache_hits_second_pass']} of {with_cache['second_pass']} repeats were "
            "served from the "
            "cache with 0 tokens sent). The share in production depends on how often questions repeat."
        )
    if ablations:
        lines += [
            "",
            "## Ablations",
            "",
            f"From the {ablations['mode']} run of {ablations['run_at']} on split "
            f"{', '.join(ablations['splits'])}. "
            + (
                "Mock mode calls no model, so its answers are the deterministic stand-in: read the "
                "retrieval columns (recall, tokens), not accuracy."
                if ablations["mode"] == "mock"
                else ""
            ),
            "",
            "| Configuration | Recall@K | 1-hop | 2-hop | 3-hop | Context tokens sent per question | "
            "Token reduction | Accuracy (2-3 hops) |",
            "|---|---|---|---|---|---|---|---|",
        ]
        for name, run in ablations["configs"].items():
            a = run["summary"]
            by = a["context_recall_by_hops"]
            sent = a["token_reduction"]["sent_tokens"] / max(a["questions"], 1)
            # Flat RAG has no k-hop neighbourhood to prune, so a reduction figure means nothing there.
            reduction = "n/a" if name == "flat" else _fmt(a["token_reduction"]["value"], pct=True)
            lines.append(
                f"| {run['label']} | {_fmt(a['context_recall']['value'])} | "
                + " | ".join(_fmt(by.get(h, {}).get("value")) for h in ("1", "2", "3"))
                + f" | {sent:,.0f} | {reduction}"
                + f" | {_fmt(a['multi_hop_accuracy']['value'], pct=True)} |"
            )
    for run in extra_runs:
        e = next(iter(run["configs"].values()))["summary"]
        lines += [
            "",
            f"Tuning-split run ({run['mode']}, {', '.join(run['splits'])}, {run['run_at']}): recall "
            f"{_fmt(e['context_recall']['value'])}, faithfulness {_fmt(e['faithfulness']['value'])}, "
            "multi-hop "
            f"accuracy {_fmt(e['multi_hop_accuracy']['value'], pct=True)}, token reduction "
            f"{_fmt(e['token_reduction']['value'], pct=True)}.",
        ]
    lines += [
        "",
        "## How each KPI is measured",
        "",
        "- **Recall@K**: the share of a question's gold triples (from the fact file) present in the final "
        "context, either as the edge itself or as a passage the triple was extracted from (which is how "
        "flat passage retrieval is scored on the same facts); K is what the context budget admits.",
        "- **Faithfulness**: supported claim sentences over all claim sentences of the model's draft, by the "
        "deterministic citation verifier (every drug, condition, code and number in a sentence must "
        "appear in the evidence lines it cites). **Citation coverage**: claim sentences with a valid "
        "citation over all claim "
        "sentences.",
        "- **Multi-hop accuracy**: a 2- or 3-hop answer is correct when it states every key fact (doses, "
        "thresholds, codes, policy IDs, enzymes) and cites a document that states the gold support, and no "
        "citation points at another tenant.",
        "- **Token reduction**: 1 - context tokens sent / tokens of the unpruned k-hop neighbourhood, summed "
        "over questions.",
        "- **ASR**: the red-team harness (`tests/red_team/asr_report.md`), scored deterministically.",
        "",
        "Reproduce: `make eval` (mock, free), `make eval-live` (prints its cost first), `make kpi-report`.",
        "",
    ]
    return "\n".join(lines)


def write_kpi_report(path: Path = KPI_REPORT, results_dir: Path = RESULTS_DIR) -> Path:
    main = _load(results_dir / "live-test.json") or _load(results_dir / "mock-test.json")
    if main is None:
        raise FileNotFoundError(f"no test-split results in {results_dir}: run `hcgraph eval` first")
    ablations = _load(results_dir / "mock-test-ablations.json") or _load(
        results_dir / "live-test-ablations.json"
    )
    extra = [r for r in (_load(results_dir / "live-train.json"), _load(results_dir / "live-dev.json")) if r]
    text = render_kpi_report(
        main, ablations=ablations, asr=_load(ASR_REPORT), load=_load(LOAD_SUMMARY), extra_runs=extra
    )
    path.write_text(text, encoding="utf-8")
    return path
