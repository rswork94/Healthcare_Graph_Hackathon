"""Stored evaluation runs: the run list, KPI history and the version leaderboard.

Runs are the JSON files ``hcgraph eval`` commits to ``tests/eval/results/`` and the
gate and shadow runs written under ``var/eval/``. Nothing here runs a model: the
history is read from those files, oldest first.
"""

from __future__ import annotations

import json
import re
from collections.abc import Iterable, Sequence
from pathlib import Path
from typing import Any

from hcgraph.schemas.lifecycle import EvalRunInfo, KpiPoint

#: A run name as stored: letters, digits, dot, dash, underscore and plus. No path separators.
RUN_NAME = re.compile(r"^[A-Za-z0-9][A-Za-z0-9._+-]{0,80}$")


class RunNotFoundError(KeyError):
    pass


def _runs(directories: Iterable[Path]) -> dict[str, tuple[Path, dict[str, Any]]]:
    """name -> (path, run) for every stored evaluation run (sweeps and other files are skipped)."""
    out: dict[str, tuple[Path, dict[str, Any]]] = {}
    for directory in directories:
        if not directory.is_dir():
            continue
        for path in sorted(directory.glob("*.json")):
            if not RUN_NAME.match(path.stem):
                continue
            try:
                data = json.loads(path.read_text(encoding="utf-8"))
            except (OSError, ValueError):
                continue
            if isinstance(data, dict) and "configs" in data and "run_at" in data:
                out.setdefault(path.stem, (path, data))
    return out


def list_runs(directories: Sequence[Path]) -> list[EvalRunInfo]:
    """Live-model runs first (they hold the KPIs of record), then newest first."""
    infos = [
        EvalRunInfo(
            name=name,
            run_at=str(run.get("run_at", "")),
            mode=str(run.get("mode", "")),
            splits=list(run.get("splits") or []),
            golden_version=str(run.get("golden_version", "")),
            gate=dict(run.get("gate") or {}),
        )
        for name, (_, run) in _runs(directories).items()
    ]
    return sorted(infos, key=lambda i: (i.mode == "live", i.run_at, i.name), reverse=True)


def load_run(directories: Sequence[Path], name: str) -> dict[str, Any]:
    """The stored JSON of one run. Names are matched against the list, never joined as paths."""
    if not RUN_NAME.match(name):
        raise RunNotFoundError(name)
    found = _runs(directories).get(name)
    if found is None:
        raise RunNotFoundError(name)
    return found[1]


def _value(summary: dict[str, Any], metric: str) -> float | None:
    entry = summary.get(metric)
    if isinstance(entry, dict):
        value = entry.get("value")
        return float(value) if value is not None else None
    return float(entry) if isinstance(entry, int | float) else None


def kpi_point(name: str, run: dict[str, Any]) -> KpiPoint:
    configs: list[dict[str, Any]] = list((run.get("configs") or {}).values())
    main: dict[str, Any] = (configs[0].get("summary") or {}) if configs else {}
    if configs and run.get("kind") in {"continuous_gate", "shadow", "graph_gate"}:
        # A gate stores champion and challenger: the challenger is what the run measured.
        main = configs[-1].get("summary") or main
    gate = run.get("gate") or {}
    versions = run.get("versions") or {}
    prompts = versions.get("prompts") or {}
    decision = run.get("decision") or {}
    passed: bool | None
    if "passed" in decision:
        passed = bool(decision["passed"])
    elif gate:
        passed = all(bool(check.get("pass")) for check in gate.values() if isinstance(check, dict))
    else:
        passed = None
    return KpiPoint(
        run_at=str(run.get("run_at", "")),
        name=name,
        mode=str(run.get("mode", "")),
        kind=str(run.get("kind") or "eval"),
        graph_versions={str(k): str(v) for k, v in (run.get("graph_versions") or {}).items()},
        prompt_version=prompts.get("costar"),
        model=str((run.get("models") or {}).get("primary", "")),
        context_recall=_value(main, "context_recall"),
        faithfulness=_value(main, "faithfulness"),
        multi_hop_accuracy=_value(main, "multi_hop_accuracy"),
        token_reduction=_value(main, "token_reduction"),
        gate_pass=passed,
    )


def kpi_history(directories: Sequence[Path]) -> list[KpiPoint]:
    """Oldest first, one point per stored run."""
    points = [kpi_point(name, run) for name, (_, run) in _runs(directories).items()]
    return sorted(points, key=lambda p: (p.run_at, p.name))


def leaderboard(directories: Sequence[Path]) -> list[dict[str, Any]]:
    """One row per (graph versions, prompt, model, mode, kind): best recall and reduction, last run.

    Ranked by recall, then token reduction. Gate runs measure a subset of the golden set,
    so they get rows of their own (``kind``) and are never mixed with full evaluations.
    """
    rows: dict[tuple[str, str, str, str, str], dict[str, Any]] = {}
    for point in kpi_history(directories):
        if point.context_recall is None:
            continue
        graph = ",".join(f"{t}={v}" for t, v in sorted(point.graph_versions.items())) or "unrecorded"
        key = (graph, point.prompt_version or "unrecorded", point.model, point.mode, point.kind)
        row = rows.setdefault(
            key,
            {
                "graph_versions": graph,
                "prompt_version": key[1],
                "model": point.model,
                "mode": point.mode,
                "kind": point.kind,
                "runs": 0,
                "best_context_recall": None,
                "best_token_reduction": None,
                "last_run": "",
                "last_gate_pass": None,
            },
        )
        row["runs"] += 1
        for metric, value in (
            ("best_context_recall", point.context_recall),
            ("best_token_reduction", point.token_reduction),
        ):
            if value is not None and (row[metric] is None or value > row[metric]):
                row[metric] = value
        if point.run_at >= row["last_run"]:
            row["last_run"], row["last_gate_pass"] = point.run_at, point.gate_pass
    return sorted(
        rows.values(),
        key=lambda r: (r["best_context_recall"] or 0.0, r["best_token_reduction"] or 0.0),
        reverse=True,
    )
