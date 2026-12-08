"""Merge the load-test outputs into ``tests/load/results/summary.json``.

Inputs (each optional, but at least one of k6 and JMeter is needed; a path that does not exist is
skipped with a note, so the same command works when only one tool was run):

- ``--k6``: the JSON written by ``handleSummary`` in ``k6_stress_test.js`` (or a ``--summary-export``
  file);
- ``--jmeter``: the JMeter results file (``.jtl``, CSV) or the dashboard's ``statistics.json``;
- ``--timeline``: the JSONL written by ``collector.py``.

The top-level figures come from the primary tool (k6 when its results are there, else JMeter):
``p95_ms``, ``cache_hit_p95_ms``, ``peak_vus``, ``tool``, ``requests``, ``error_rate``,
``answer_modes``. ``breaker_opened`` and ``ladder_steps_seen`` combine the k6 SRE watcher and the
collector. ``GET /api/v1/kpis`` and ``docs/KPI_REPORT.md`` read this file. ::

    uv run python tests/load/summarize.py --k6 tests/load/results/k6_summary.json \\
        --jmeter tests/load/results/jmeter.jtl --timeline tests/load/results/collector_timeline.jsonl \\
        --out tests/load/results/summary.json
"""

from __future__ import annotations

import argparse
import csv
import json
import math
import sys
from collections import Counter, defaultdict
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

HERE = Path(__file__).resolve().parent
REPO_ROOT = HERE.parents[1]
RESULTS = HERE / "results"
LADDER = ("normal", "elevated", "open")
CACHE_MODES = ("cache_exact", "cache_semantic")
TARGETS = {"p95_ms": 2500.0, "cache_hit_p95_ms": 400.0, "error_rate": 0.01}
SCHEMA = "hcgraph-load-summary/1"


def percentile(ordered: list[float], q: float) -> float | None:
    """Linear interpolation between closest ranks (numpy's default) over sorted values."""
    if not ordered:
        return None
    pos = (len(ordered) - 1) * q / 100.0
    lo = math.floor(pos)
    hi = min(lo + 1, len(ordered) - 1)
    return ordered[lo] + (ordered[hi] - ordered[lo]) * (pos - lo)


def rnd(value: float | None, digits: int = 1) -> float | None:
    return None if value is None else round(float(value), digits)


def display_path(path: Path) -> str:
    """Repository-relative when inside the repository; otherwise the file name only."""
    resolved = path.resolve()
    return str(resolved.relative_to(REPO_ROOT)) if resolved.is_relative_to(REPO_ROOT) else resolved.name


def ladder_order(steps: set[str]) -> list[str]:
    return [s for s in LADDER if s in steps] + sorted(steps - set(LADDER))


# --- k6 ---------------------------------------------------------------------------------------------


def read_k6(path: Path) -> dict[str, Any]:
    data = json.loads(path.read_text(encoding="utf-8"))
    block = data.get("hcgraph")
    if isinstance(block, dict):
        out = {k: v for k, v in block.items() if k not in {"stages", "base_url"}}
        out["stages"] = block.get("stages")
        return out
    # A plain --summary-export file: derive what can be derived from the metrics.
    metrics: dict[str, Any] = data.get("metrics", {})

    def vals(name: str) -> dict[str, Any]:
        metric = metrics.get(name) or {}
        inner = metric.get("values", metric)
        return inner if isinstance(inner, dict) else {}

    duration = vals("http_req_duration{scenario:queries}") or vals("http_req_duration")
    modes = {
        name.split(":", 1)[1].rstrip("}"): int(vals(name).get("count", 0))
        for name in metrics
        if name.startswith("answers{answer_mode:") and vals(name).get("count")
    }
    hit = vals("answer_latency_ms{cache_hit:true}")
    level = vals("sre_breaker_level")
    return {
        "tool": "k6",
        "peak_vus": vals("vus").get("max"),
        "requests": duration.get("count") or sum(modes.values()),
        "p50_ms": rnd(duration.get("med")),
        "p95_ms": rnd(duration.get("p(95)")),
        "p99_ms": rnd(duration.get("p(99)")),
        "max_ms": rnd(duration.get("max")),
        "cache_hit_p95_ms": rnd(hit.get("p(95)")) if hit.get("count") else None,
        "error_rate": rnd(vals("query_errors").get("rate", vals("http_req_failed").get("rate")), 4),
        "answer_modes": modes,
        "breaker_opened": bool(vals("sre_breaker_opened").get("count")) or level.get("max", 0) >= 2,
        "ladder_steps_seen": [s for s in LADDER if vals(f"sre_step_{s}").get("count")],
    }


# --- JMeter -----------------------------------------------------------------------------------------


def mode_of(label: str) -> str:
    """``query [cache_exact]`` -> ``cache_exact``; the plan labels each sample by its answer mode."""
    if "[" in label and label.endswith("]"):
        return label[label.index("[") + 1 : -1]
    return "unlabelled"


def read_jtl(path: Path) -> dict[str, Any]:
    elapsed: list[float] = []
    cache_elapsed: list[float] = []
    modes: Counter[str] = Counter()
    errors = 0
    peak_threads = 0
    first_ts: int | None = None
    last_ts: int | None = None
    groups: dict[str, dict[str, Any]] = defaultdict(lambda: {"elapsed": [], "errors": 0, "threads": 0})
    # The cache-miss stream ("miss [mode]" samples) is reported on its own, never mixed into the above.
    miss_elapsed: list[float] = []
    miss_modes: Counter[str] = Counter()
    miss_errors = 0
    with path.open(newline="", encoding="utf-8") as handle:
        reader = csv.DictReader(handle)
        if not reader.fieldnames or "elapsed" not in reader.fieldnames:
            raise SystemExit(
                f"{path} is not a CSV JTL with a header row (set jmeter.save.saveservice.output_format=csv)"
            )
        for row in reader:
            label = row.get("label") or ""
            if label.startswith("miss"):
                miss_elapsed.append(float(row["elapsed"]))
                miss_modes[mode_of(label)] += 1
                miss_errors += 0 if (row.get("success") or "").lower() == "true" else 1
                continue
            if not label.startswith("query"):
                continue  # the setUp sampler that fetches demo keys
            ms = float(row["elapsed"])
            ok = (row.get("success") or "").lower() == "true"
            mode = mode_of(label)
            elapsed.append(ms)
            modes[mode] += 1
            if mode in CACHE_MODES and ok:
                cache_elapsed.append(ms)
            if not ok:
                errors += 1
            threads = int(row.get("allThreads") or 0)
            peak_threads = max(peak_threads, threads)
            stamp = int(row.get("timeStamp") or 0)
            first_ts = stamp if first_ts is None else min(first_ts, stamp)
            last_ts = max(last_ts or 0, stamp + int(ms))
            group = (row.get("threadName") or "").rsplit(" ", 1)[0] or "unknown"
            groups[group]["elapsed"].append(ms)
            groups[group]["errors"] += 0 if ok else 1
            groups[group]["threads"] = max(groups[group]["threads"], int(row.get("grpThreads") or 0))
    elapsed.sort()
    cache_elapsed.sort()
    span_s = (last_ts - first_ts) / 1000 if first_ts is not None and last_ts else 0.0
    requests = len(elapsed)
    by_group = {}
    for name, g in sorted(groups.items()):
        values = sorted(g["elapsed"])
        by_group[name] = {
            "requests": len(values),
            "p95_ms": rnd(percentile(values, 95)),
            "error_rate": rnd(g["errors"] / len(values), 4) if values else None,
            "peak_threads": g["threads"],
        }
    answered = requests - modes.get("refused", 0)
    miss_elapsed.sort()
    misses = (
        {
            "requests": len(miss_elapsed),
            "p50_ms": rnd(percentile(miss_elapsed, 50)),
            "p95_ms": rnd(percentile(miss_elapsed, 95)),
            "p99_ms": rnd(percentile(miss_elapsed, 99)),
            "max_ms": rnd(miss_elapsed[-1]),
            "error_rate": rnd(miss_errors / len(miss_elapsed), 4),
            "cache_hits": sum(miss_modes.get(m, 0) for m in CACHE_MODES),
            "answer_modes": dict(sorted(miss_modes.items())),
        }
        if miss_elapsed
        else None
    )
    return {
        "tool": "JMeter",
        "source": "jtl",
        "peak_vus": peak_threads,
        "requests": requests,
        "duration_s": rnd(span_s),
        "throughput_rps": rnd(requests / span_s, 2) if span_s else None,
        "p50_ms": rnd(percentile(elapsed, 50)),
        "p90_ms": rnd(percentile(elapsed, 90)),
        "p95_ms": rnd(percentile(elapsed, 95)),
        "p99_ms": rnd(percentile(elapsed, 99)),
        "max_ms": rnd(elapsed[-1] if elapsed else None),
        "cache_hit_p95_ms": rnd(percentile(cache_elapsed, 95)),
        "cache_hit_requests": len(cache_elapsed),
        "cache_hit_ratio": rnd(len(cache_elapsed) / answered, 4) if answered > 0 else None,
        "error_rate": rnd(errors / requests, 4) if requests else None,
        "answer_modes": dict(sorted(modes.items())),
        "by_thread_group": by_group,
        "misses": misses,
    }


def read_jmeter_statistics(path: Path) -> dict[str, Any]:
    """The HTML dashboard's ``statistics.json``: per-label aggregates only, so percentiles are not merged."""
    data: dict[str, Any] = json.loads(path.read_text(encoding="utf-8"))
    rows = {label: v for label, v in data.items() if label.startswith("query")}
    requests = sum(int(v.get("sampleCount", 0)) for v in rows.values())
    errors = sum(int(v.get("errorCount", 0)) for v in rows.values())
    modes = {mode_of(label): int(v.get("sampleCount", 0)) for label, v in rows.items()}
    cache_rows = [v for label, v in rows.items() if mode_of(label) in CACHE_MODES]
    total = data.get("Total") or {}
    return {
        "tool": "JMeter",
        "source": "statistics.json",
        "peak_vus": None,
        "requests": requests,
        "throughput_rps": rnd(total.get("throughput"), 2),
        "p50_ms": rnd(total.get("medianResTime")),
        "p95_ms": rnd(total.get("pct2ResTime")),
        "p99_ms": rnd(total.get("pct3ResTime")),
        "max_ms": rnd(total.get("maxResTime")),
        # The highest per-label P95 of the two cache modes: an upper bound, not a merged percentile.
        "cache_hit_p95_ms": rnd(max(float(v.get("pct2ResTime", 0)) for v in cache_rows))
        if cache_rows
        else None,
        "error_rate": rnd(errors / requests, 4) if requests else None,
        "answer_modes": dict(sorted(modes.items())),
        "note": "P95 is JMeter's Total row (all labels); cache-hit P95 is the highest per-mode P95",
    }


def read_jmeter(path: Path) -> dict[str, Any]:
    return read_jmeter_statistics(path) if path.suffix == ".json" else read_jtl(path)


# --- collector timeline -------------------------------------------------------------------------------


def read_timeline(path: Path) -> dict[str, Any]:
    rows = [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines() if line.strip()]
    transitions: list[dict[str, Any]] = []
    hops: list[int] = []
    for row in rows:
        if isinstance(row.get("effective_max_hops"), int):
            hops.append(row["effective_max_hops"])
        transitions.extend(row.get("transitions") or [])
    # The first poll also reports transitions of earlier runs: keep those from the first poll on.
    start = rows[0]["at"] if rows else ""
    in_run = [t for t in transitions if str(t.get("at", "")) >= start[:19]]
    steps = {row["breaker_state"] for row in rows if isinstance(row.get("breaker_state"), str)}
    steps |= {t["to"] for t in in_run if isinstance(t.get("to"), str)}
    p95s = [float(r["p95_ms"]) for r in rows if isinstance(r.get("p95_ms"), int | float)]
    last = rows[-1] if rows else {}
    return {
        "polls": len(rows),
        "first_at": rows[0]["at"] if rows else None,
        "last_at": last.get("at"),
        "poll_errors": sum(1 for r in rows if r.get("errors")),
        "mock_llm": last.get("mock_llm"),
        "peak_rolling_p95_ms": rnd(max(p95s)) if p95s else None,
        "peak_rolling_error_rate": max((float(r.get("error_rate") or 0) for r in rows), default=None),
        "last_cache_hit_ratio": last.get("cache_hit_ratio"),
        "caches_at_end": last.get("caches"),
        "trace_writer_at_end": last.get("observability"),
        "admission_rejected_at_end": last.get("admission_rejected"),
        "breaker_opened": "open" in steps,
        "ladder_steps_seen": ladder_order(steps),
        "min_effective_max_hops": min(hops) if hops else None,
        "transitions": in_run,
    }


# --- merge -----------------------------------------------------------------------------------------


def verdicts(primary: dict[str, Any]) -> dict[str, bool | None]:
    out: dict[str, bool | None] = {}
    for name, target in TARGETS.items():
        value = primary.get(name)
        out[name] = None if value is None else float(value) < target
    return out


def build_summary(
    k6: dict[str, Any] | None,
    jmeter: dict[str, Any] | None,
    timelines: list[dict[str, Any]],
    *,
    primary_tool: str,
    inputs: dict[str, Any],
    note: str | None,
) -> dict[str, Any]:
    if primary_tool == "auto":
        primary_tool = "k6" if k6 else "jmeter"
    primary = k6 if primary_tool == "k6" else jmeter
    if primary is None:
        raise SystemExit(f"--primary {primary_tool}: no {primary_tool} results were read")
    steps: set[str] = set()
    opened = False
    for part in [k6, *timelines]:
        if part:
            steps |= set(part.get("ladder_steps_seen") or [])
            opened |= bool(part.get("breaker_opened"))
    tools = [name for name, part in (("k6", k6), ("JMeter", jmeter)) if part]
    mock = {t.get("mock_llm") for t in timelines if t.get("mock_llm") is not None}
    return {
        "schema": SCHEMA,
        "generated_at": datetime.now(UTC).isoformat(timespec="seconds"),
        "tool": primary["tool"],
        "tools": tools,
        "peak_vus": primary.get("peak_vus"),
        "requests": primary.get("requests"),
        "throughput_rps": primary.get("throughput_rps"),
        "p50_ms": primary.get("p50_ms"),
        "p95_ms": primary.get("p95_ms"),
        "p99_ms": primary.get("p99_ms"),
        "max_ms": primary.get("max_ms"),
        "cache_hit_p95_ms": primary.get("cache_hit_p95_ms"),
        "cache_hit_ratio": primary.get("cache_hit_ratio"),
        "error_rate": primary.get("error_rate"),
        "answer_modes": primary.get("answer_modes") or {},
        #: Questions no cache could answer, sent alongside the main pool (k6 "misses" scenario,
        #: JMeter "Cache-miss stream"); their latency is the uncached path under the same load.
        "misses": primary.get("misses"),
        "breaker_opened": opened,
        "ladder_steps_seen": ladder_order(steps),
        "targets": TARGETS,
        "passed": verdicts(primary),
        "mock_llm": mock.pop() if len(mock) == 1 else None,
        "note": note,
        "k6": k6,
        "jmeter": jmeter,
        "collector": timelines,
        "inputs": inputs,
    }


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Merge k6, JMeter and collector outputs into summary.json.")
    parser.add_argument("--k6", type=Path, default=RESULTS / "k6_summary.json")
    parser.add_argument(
        "--jmeter", type=Path, default=RESULTS / "jmeter.jtl", help=".jtl (CSV) or statistics.json"
    )
    parser.add_argument(
        "--timeline",
        type=Path,
        nargs="+",
        default=[RESULTS / "collector_timeline.jsonl"],
        help="one or more collector timelines (one per tool run)",
    )
    parser.add_argument("--out", type=Path, default=RESULTS / "summary.json")
    parser.add_argument("--primary", choices=("auto", "k6", "jmeter"), default="auto")
    parser.add_argument("--note", default=None, help="run conditions, e.g. the server settings used")
    args = parser.parse_args(argv)

    def present(name: str, path: Path) -> bool:
        if path.exists():
            return True
        print(f"skipped {name}: {path} does not exist", file=sys.stderr)
        return False

    inputs: dict[str, Any] = {}
    k6 = read_k6(args.k6) if present("k6", args.k6) else None
    jmeter = read_jmeter(args.jmeter) if present("jmeter", args.jmeter) else None
    if k6 is None and jmeter is None:
        print("no k6 or JMeter results to summarize", file=sys.stderr)
        return 2
    if k6 is not None:
        inputs["k6"] = display_path(args.k6)
    if jmeter is not None:
        inputs["jmeter"] = display_path(args.jmeter)
    timelines = []
    for path in args.timeline:
        if present("timeline", path):
            timelines.append({"file": display_path(path), **read_timeline(path)})
    inputs["timelines"] = [t["file"] for t in timelines]
    summary = build_summary(k6, jmeter, timelines, primary_tool=args.primary, inputs=inputs, note=args.note)
    args.out.parent.mkdir(parents=True, exist_ok=True)
    args.out.write_text(json.dumps(summary, indent=2) + "\n", encoding="utf-8")
    passed = summary["passed"]
    print(
        f"wrote {args.out}: {summary['tool']} at {summary['peak_vus']} VUs, {summary['requests']} requests, "
        f"P95 {summary['p95_ms']} ms, cache-hit P95 {summary['cache_hit_p95_ms']} ms, "
        f"errors {summary['error_rate']}, breaker opened {summary['breaker_opened']}, "
        f"ladder {' -> '.join(summary['ladder_steps_seen']) or 'not observed'}; "
        f"targets met: {', '.join(f'{k}={v}' for k, v in passed.items())}"
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
