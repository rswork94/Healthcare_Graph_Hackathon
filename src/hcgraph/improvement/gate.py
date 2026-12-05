"""The evaluation gates: no regression against what is in force, measured without spending.

Three gates share one comparison (``compare``):

- **Graph promotion gate** (``graph_gate``): the tenant's golden questions are answered
  twice in mock mode, once from the active graph version and once from the
  candidate. Retrieval recall and token reduction must not fall. A version is
  promoted only after it passed (``hcgraph graph promote``, ``POST /versions/promote``).
- **Continuous gate** (``continuous_gate``, ``make eval-gate``, part of ``make ci``): the
  frozen test split in mock mode against the committed baseline run
  (``tests/eval/results/mock-test.json``) and the KPI thresholds. A worse configuration,
  flag set or prompt fails it.
- **Champion and challenger** (``hcgraph.improvement.shadow``): the same comparison with
  token and latency checks added.

Mock mode answers deterministically from the evidence in the prompt, so retrieval
recall, token reduction, citation coverage, faithfulness of the drafts and key facts
are reproducible run to run; latency is not, so it is compared with a tolerance.
"""

from __future__ import annotations

import json
import time
from collections.abc import Sequence
from dataclasses import asdict, dataclass, field
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

from hcgraph import __version__
from hcgraph.config import FeatureFlags, Hyperparameters, Settings, load_flags, load_hyperparameters
from hcgraph.graph.engine import QueryEngine
from hcgraph.improvement.engines import scoped_engine
from hcgraph.improvement.evaluation import (
    DEFAULT_CONFIG,
    GOLDEN_FILE,
    THRESHOLDS,
    EvalConfig,
    GoldenQuestion,
    QuestionResult,
    load_golden,
    run_config,
    summarize,
)
from hcgraph.versioning import git_sha
from hcgraph.versioning.lifecycle import VersionRegistry

#: Metrics where more is better, and the ones where less is better.
HIGHER = (
    "context_recall",
    "token_reduction",
    "faithfulness",
    "citation_coverage",
    "multi_hop_accuracy",
    "key_fact_recall",
)
LOWER = ("sent_tokens_per_question", "p95_ms")

RETRIEVAL_METRICS = ("context_recall", "token_reduction")
DETERMINISTIC_METRICS = (
    *RETRIEVAL_METRICS,
    "faithfulness",
    "citation_coverage",
    "multi_hop_accuracy",
    "key_fact_recall",
)

#: A challenger's P95 may be this much slower before it counts as a regression (mock timing is noisy).
LATENCY_RATIO = 1.25
LATENCY_SLACK_MS = 25.0


def metric_value(summary: dict[str, Any], name: str) -> float | None:
    if name == "sent_tokens_per_question":
        questions = summary.get("questions") or 0
        return round(summary["token_reduction"]["sent_tokens"] / questions, 1) if questions else None
    if name == "p95_ms":
        value = summary.get("latency_ms_all_first_pass", {}).get("p95")
        return float(value) if value is not None else None
    if name == "key_fact_recall":
        value = summary.get("key_fact_recall")
        return float(value) if value is not None else None
    entry = summary.get(name)
    if isinstance(entry, dict):
        value = entry.get("value")
        return float(value) if value is not None else None
    return None


@dataclass
class Check:
    metric: str
    champion: float | None
    challenger: float | None
    passed: bool
    note: str = ""


@dataclass
class GateDecision:
    passed: bool
    checks: list[Check] = field(default_factory=list)
    reasons: list[str] = field(default_factory=list)

    def to_dict(self) -> dict[str, Any]:
        return {"passed": self.passed, "reasons": self.reasons, "checks": [asdict(c) for c in self.checks]}

    def gate_view(self) -> dict[str, Any]:
        """The ``gate`` field of a stored run: metric -> value, threshold (the champion), pass."""
        return {
            c.metric: {"value": c.challenger, "threshold": c.champion, "pass": c.passed} for c in self.checks
        }


def compare(
    champion: dict[str, Any],
    challenger: dict[str, Any],
    *,
    metrics: Sequence[str] = RETRIEVAL_METRICS,
    tolerance: float = 0.005,
    thresholds: dict[str, float] | None = None,
) -> GateDecision:
    """``challenger`` passes when no metric is worse than ``champion`` beyond the tolerance.

    With ``thresholds`` a metric must also meet its absolute KPI threshold, unless the
    champion already missed it (then only "no worse" applies: the gate stops regressions,
    it does not demand that one change fixes everything).
    """
    checks: list[Check] = []
    for metric in metrics:
        before, after = metric_value(champion, metric), metric_value(challenger, metric)
        if before is None and after is None:
            checks.append(Check(metric, before, after, True, "not measured"))
            continue
        if after is None:
            checks.append(Check(metric, before, after, False, "not measured for the challenger"))
            continue
        if before is None:
            checks.append(Check(metric, before, after, True, "no champion value"))
            continue
        if metric == "p95_ms":
            ok = after <= before * LATENCY_RATIO + LATENCY_SLACK_MS
            note = f"allowed up to {before * LATENCY_RATIO + LATENCY_SLACK_MS:.0f} ms"
        elif metric in LOWER:
            ok = after <= before * (1 + tolerance) + 1e-9
            note = "lower is better"
        else:
            ok = after >= before - tolerance - 1e-9
            note = "higher is better"
        threshold = (thresholds or {}).get(metric)
        if ok and threshold is not None and after < threshold <= before:
            ok, note = False, f"below the KPI threshold {threshold}"
        checks.append(Check(metric, before, after, ok, note))
    reasons = [f"{c.metric}: {c.challenger} against {c.champion} ({c.note})" for c in checks if not c.passed]
    return GateDecision(passed=not reasons, checks=checks, reasons=reasons)


def golden_questions(
    *,
    tenant: str | None = None,
    splits: Sequence[str] = ("test",),
    only_ids: set[str] | None = None,
    limit: int | None = None,
    golden_path: Path = GOLDEN_FILE,
) -> tuple[str, list[GoldenQuestion]]:
    version, questions = load_golden(golden_path)
    chosen = [
        q
        for q in questions
        if q.split in splits
        and (tenant is None or q.tenant == tenant)
        and (only_ids is None or q.id in only_ids)
    ]
    return version, chosen[:limit] if limit else chosen


async def evaluate(
    engine: QueryEngine, questions: Sequence[GoldenQuestion], config: EvalConfig = DEFAULT_CONFIG
) -> tuple[dict[str, Any], list[QuestionResult]]:
    results = await run_config(engine, questions, config, cache_pass=False)
    return summarize(results), results


def run_record(
    *,
    kind: str,
    engine: QueryEngine,
    golden_version: str,
    splits: Sequence[str],
    configs: dict[str, dict[str, Any]],
    decision: GateDecision,
    started: float,
    extra: dict[str, Any] | None = None,
) -> dict[str, Any]:
    """A stored run in the shape of an evaluation run, so the run list and the UI can open it.

    ``engine`` is the one that measured the challenger: its versions are the run's versions.
    """
    describe = engine.describe()
    return {
        "kind": kind,
        "run_at": datetime.now(UTC).isoformat(timespec="seconds"),
        "mode": "mock" if engine.router.mock else "live",
        "golden_version": golden_version,
        "splits": list(splits),
        "models": {
            "primary": engine.router.model_id("primary"),
            "fallback": engine.router.model_id("fallback"),
        },
        "embedding_model": engine.embedding_model,
        "graph_versions": {t: g["graph_version"] for t, g in describe["graph"].items()},
        "versions": {"app": __version__, "git_sha": git_sha(), "prompts": dict(engine.prompt_ids)},
        "hyperparameters": engine.hyperparameters.model_dump(mode="json", exclude={"schema_version"}),
        "duration_s": round(time.perf_counter() - started, 1),
        "spend_usd": 0.0,
        "thresholds": THRESHOLDS,
        "gate": decision.gate_view(),
        "decision": decision.to_dict(),
        "configs": configs,
        **(extra or {}),
    }


def write_run(record: dict[str, Any], directory: Path, name: str) -> Path:
    directory.mkdir(parents=True, exist_ok=True)
    path = directory / f"{name}.json"
    path.write_text(json.dumps(record, indent=2) + "\n", encoding="utf-8")
    return path


# ----------------------------------------------------------------------------
# Graph promotion gate
# ----------------------------------------------------------------------------


async def graph_gate(
    settings: Settings,
    tenant: str,
    candidate: str,
    *,
    splits: Sequence[str] = ("test",),
    limit: int | None = None,
    only_ids: set[str] | None = None,
    hyperparameters: Hyperparameters | None = None,
    flags: FeatureFlags | None = None,
    out_dir: Path | None = None,
) -> dict[str, Any]:
    """Evaluate ``candidate`` against the tenant's active version and record the verdict."""
    registry = VersionRegistry(settings.var_dir / "versions")
    state = registry.load(tenant)
    if state.entry(candidate) is None:
        raise KeyError(f"{candidate} is not a registered version of {tenant}")
    active = state.active or candidate
    golden_version, questions = golden_questions(tenant=tenant, splits=splits, only_ids=only_ids, limit=limit)
    hp = hyperparameters or load_hyperparameters(settings.hyperparameters_file)
    fl = flags or load_flags(settings.flags_file)
    started = time.perf_counter()
    summaries: dict[str, dict[str, Any]] = {}
    for label, version in (("champion", active), ("challenger", candidate)):
        async with scoped_engine(
            settings, tenants=[tenant], hyperparameters=hp, flags=fl, pins={tenant: version}
        ) as engine:
            summary, _ = await evaluate(engine, questions)
            summaries[label] = {
                "label": f"{label}: graph {version}",
                "graph_version": version,
                "summary": summary,
            }
            last = engine
    decision = compare(summaries["champion"]["summary"], summaries["challenger"]["summary"])
    if not questions:
        decision = GateDecision(
            passed=False, reasons=[f"no golden questions for {tenant} in {', '.join(splits)}"]
        )
    name = f"gate-{tenant}-{candidate}-{datetime.now(UTC):%Y%m%d%H%M%S}"
    record = run_record(
        kind="graph_gate",
        engine=last,
        golden_version=golden_version,
        splits=splits,
        configs=summaries,
        decision=decision,
        started=started,
        extra={
            "tenant": tenant,
            "graph_versions": {tenant: candidate},
            "active": active,
            "candidate": candidate,
        },
    )
    path = write_run(record, out_dir or settings.var_dir / "eval", name)
    registry.record_gate(tenant, candidate, passed=decision.passed, run=name)
    return {
        "name": name,
        "path": str(path),
        "passed": decision.passed,
        "decision": decision.to_dict(),
        "questions": len(questions),
    }


# ----------------------------------------------------------------------------
# Continuous gate (make ci)
# ----------------------------------------------------------------------------


def baseline_summary(path: Path) -> tuple[dict[str, Any], dict[str, Any]]:
    """``(run, summary of its main configuration)`` of a stored evaluation run."""
    run = json.loads(path.read_text(encoding="utf-8"))
    return run, next(iter(run["configs"].values()))["summary"]


def baseline_question_ids(run: dict[str, Any]) -> set[str] | None:
    """The golden question IDs the baseline's main configuration answered (None when not stored)."""
    main = next(iter(run.get("configs") or {}), None)
    results = run.get("results")
    if main is None or not isinstance(results, list):
        return None
    return {
        str(r["id"]) for r in results if isinstance(r, dict) and r.get("config", main) == main and "id" in r
    }


def golden_mismatch(
    run: dict[str, Any], golden_version: str, questions: Sequence[GoldenQuestion]
) -> tuple[str | None, str | None]:
    """``(reason the baseline is not comparable, note)`` for the golden questions of the two runs.

    The same question IDs under a new golden-set label are comparable (a note says so);
    a different set of questions is not.
    """
    if golden_version == run.get("golden_version"):
        return None, None
    stored = baseline_question_ids(run)
    if stored is not None and stored == {q.id for q in questions}:
        return None, (
            f"the baseline was labelled {run.get('golden_version')}, the golden set is now {golden_version}; "
            "it asks the same questions, so the runs are compared (re-record with make eval to relabel)"
        )
    return (
        f"golden set {golden_version} differs from the baseline's {run.get('golden_version')}: "
        "re-record the baseline (make eval)",
        None,
    )


async def continuous_gate(
    settings: Settings,
    baseline: Path,
    *,
    hyperparameters: Hyperparameters | None = None,
    flags: FeatureFlags | None = None,
    prompts_dir: Path | None = None,
    splits: Sequence[str] | None = None,
    limit: int | None = None,
    only_ids: set[str] | None = None,
    out_dir: Path | None = None,
) -> dict[str, Any]:
    """The current (or a proposed) configuration against the last stored baseline run.

    ``limit`` and ``only_ids`` measure a subset; the baseline must cover the same subset.
    """
    base_run, base = baseline_summary(baseline)
    chosen_splits = list(splits or base_run.get("splits") or ["test"])
    golden_version, questions = golden_questions(splits=chosen_splits, limit=limit, only_ids=only_ids)
    started = time.perf_counter()
    tenants = sorted({q.tenant for q in questions})
    async with scoped_engine(
        settings, tenants=tenants, hyperparameters=hyperparameters, flags=flags, prompts_dir=prompts_dir
    ) as engine:
        notes: list[str] = []
        incomparable: list[str] = []
        if engine.embedding_model != base_run.get("embedding_model"):
            incomparable.append(
                f"the baseline was measured with {base_run.get('embedding_model')}, "
                f"this run uses {engine.embedding_model}: re-record the baseline (make eval)"
            )
        reason, note = golden_mismatch(base_run, golden_version, questions)
        incomparable += [reason] if reason else []
        notes += [note] if note else []
        summary, _ = await evaluate(engine, questions)
        decision = compare(base, summary, metrics=DETERMINISTIC_METRICS, thresholds=THRESHOLDS)
        if incomparable:
            decision = GateDecision(
                passed=False, checks=decision.checks, reasons=incomparable + decision.reasons
            )
        if base.get("questions") is not None and len(questions) != base.get("questions"):
            notes.append(
                f"measured {len(questions)} questions, the baseline covers {base.get('questions')}: "
                "the comparison is indicative only"
            )
        record = run_record(
            kind="continuous_gate",
            engine=engine,
            golden_version=golden_version,
            splits=chosen_splits,
            configs={
                "baseline": {
                    "label": f"baseline {baseline.name} ({base_run.get('run_at')})",
                    "summary": base,
                },
                "current": {"label": "this checkout", "summary": summary},
            },
            decision=decision,
            started=started,
            extra={"notes": notes},
        )
    name = f"gate-ci-{datetime.now(UTC):%Y%m%d%H%M%S}"
    path = write_run(record, out_dir or settings.var_dir / "eval", name)
    return {
        "name": name,
        "path": str(path),
        "passed": decision.passed,
        "decision": decision.to_dict(),
        "notes": notes,
    }
