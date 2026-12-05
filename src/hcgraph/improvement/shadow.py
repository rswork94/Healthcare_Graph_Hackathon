"""Champion and challenger: an offline shadow run of a proposed change before it is served.

The champion is the configuration in force (hyperparameters, flags, prompts). The
challenger is the same with the proposed change: ``--set max_hops=3``, ``--flag
lexical_rank=false``, ``--costar-version 1`` or ``--prompts-dir``. Both answer the same
golden questions in mock mode, each from its own engine and empty caches; the run
compares quality (recall, faithfulness, coverage, multi-hop accuracy, key facts),
tokens (reduction and context tokens per question) and P95 latency (with a tolerance:
mock timing is noisy).

The challenger may be promoted only if nothing regresses. Promotion stays a person's
decision (``PUT /api/v1/config``, ``PUT /api/v1/flags`` or a new prompt file); the run is
stored under ``var/eval/`` and listed with the other runs.
"""

from __future__ import annotations

import time
from collections.abc import Sequence
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

from hcgraph.config import FeatureFlags, Hyperparameters, Settings, load_flags, load_hyperparameters
from hcgraph.improvement.engines import scoped_engine
from hcgraph.improvement.gate import (
    DETERMINISTIC_METRICS,
    compare,
    evaluate,
    golden_questions,
    run_record,
    write_run,
)

SHADOW_METRICS = (*DETERMINISTIC_METRICS, "sent_tokens_per_question", "p95_ms")


def parse_assignments(values: Sequence[str]) -> dict[str, str]:
    out: dict[str, str] = {}
    for value in values:
        name, sep, raw = value.partition("=")
        if not sep or not name.strip():
            raise ValueError(f"expected name=value, got {value!r}")
        out[name.strip()] = raw.strip()
    return out


def challenger_hyperparameters(base: Hyperparameters, changes: dict[str, str]) -> Hyperparameters:
    unknown = sorted(set(changes) - set(Hyperparameters.model_fields))
    if unknown:
        raise ValueError(f"unknown hyperparameters: {', '.join(unknown)}")
    typed: dict[str, Any] = {}
    for name, raw in changes.items():
        kind = type(getattr(base, name))
        typed[name] = kind(float(raw)) if kind is int else kind(raw)
    return Hyperparameters.model_validate({**base.model_dump(), **typed})


def challenger_flags(base: FeatureFlags, changes: dict[str, str]) -> FeatureFlags:
    unknown = sorted(set(changes) - set(base.values))
    if unknown:
        raise ValueError(f"unknown flags: {', '.join(unknown)}")
    parsed = {k: v.casefold() in {"1", "true", "on", "yes"} for k, v in changes.items()}
    return FeatureFlags(values={**base.values, **parsed})


async def shadow_run(
    settings: Settings,
    *,
    set_values: dict[str, str] | None = None,
    flag_values: dict[str, str] | None = None,
    prompts_dir: Path | None = None,
    costar_version: int | None = None,
    splits: Sequence[str] = ("dev",),
    limit: int | None = None,
    only_ids: set[str] | None = None,
    out_dir: Path | None = None,
) -> dict[str, Any]:
    champion_hp = load_hyperparameters(settings.hyperparameters_file)
    champion_flags = load_flags(settings.flags_file)
    challenger_hp = challenger_hyperparameters(champion_hp, set_values or {})
    challenger_fl = challenger_flags(champion_flags, flag_values or {})
    golden_version, questions = golden_questions(splits=splits, limit=limit, only_ids=only_ids)
    tenants = sorted({q.tenant for q in questions})
    started = time.perf_counter()
    summaries: dict[str, dict[str, Any]] = {}
    change = {
        "set": set_values or {},
        "flags": flag_values or {},
        "prompts_dir": str(prompts_dir) if prompts_dir else None,
        "costar_version": costar_version,
    }
    async with scoped_engine(
        settings, tenants=tenants, hyperparameters=champion_hp, flags=champion_flags
    ) as engine:
        summary, _ = await evaluate(engine, questions)
        summaries["champion"] = {"label": "champion: the configuration in force", "summary": summary}
    async with scoped_engine(
        settings,
        tenants=tenants,
        hyperparameters=challenger_hp,
        flags=challenger_fl,
        prompts_dir=prompts_dir,
        costar_version=costar_version,
    ) as engine:
        summary, _ = await evaluate(engine, questions)
        summaries["challenger"] = {"label": f"challenger: {change}", "summary": summary}
        decision = compare(summaries["champion"]["summary"], summary, metrics=SHADOW_METRICS)
        record = run_record(
            kind="shadow",
            engine=engine,
            golden_version=golden_version,
            splits=splits,
            configs=summaries,
            decision=decision,
            started=started,
            extra={"change": change},
        )
    name = f"shadow-{datetime.now(UTC):%Y%m%d%H%M%S}"
    path = write_run(record, out_dir or settings.var_dir / "eval", name)
    return {
        "name": name,
        "path": str(path),
        "passed": decision.passed,
        "decision": decision.to_dict(),
        "questions": len(questions),
    }
