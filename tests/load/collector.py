"""Record the API's own view of a load run as a JSONL timeline.

Every ``--interval`` seconds the collector reads ``GET /api/v1/telemetry/summary`` (the rolling
rollups, the cache counters and the engine state) and the SRE agent's state (``GET /api/v1/sre/state``
when the API serves it, otherwise ``GET /api/v1/sre``), and appends one line per poll:

- traffic and latency over the last ``--window`` seconds: requests, throughput, P50/P95/P99,
  cache-hit P95, error rate, cache-hit ratio, answer modes;
- the degrade ladder: breaker state, effective hop radius, model, deadline, the reason of the last
  move, new transitions since the previous poll and the active alert types;
- the in-process caches (embedding, subgraph, exact and semantic answer: hits, misses, ratio),
  the trace writer (dropped, sampled out, in flight) and the LLM admission rejections.

It needs a key with the ``telemetry:read`` scope (operator or admin). Without ``--key`` (or
``KEY_OPERATOR``) it takes the demo operator key from ``GET /api/v1/demo/keys`` (demo mode, local
only). Keys are never written to the timeline. Run it next to k6 or JMeter::

    uv run python tests/load/collector.py --base-url http://127.0.0.1:8100 \\
        --duration 1020 --out tests/load/results/collector_timeline.jsonl

Stop it with Ctrl-C (or SIGTERM) when ``--duration`` is 0; the file is flushed after every line.
"""

from __future__ import annotations

import argparse
import json
import os
import signal
import sys
import time
from datetime import UTC, datetime
from pathlib import Path
from types import FrameType
from typing import Any

import httpx

DEFAULT_OUT = Path(__file__).resolve().parent / "results" / "collector_timeline.jsonl"
SRE_PATHS = ("/api/v1/sre/state", "/api/v1/sre")
LADDER = ("normal", "elevated", "open")


class Stop:
    """Set by SIGINT or SIGTERM; the loop finishes the current poll and exits."""

    requested = False

    @classmethod
    def handle(cls, signum: int, frame: FrameType | None) -> None:
        cls.requested = True


def demo_operator_key(client: httpx.Client) -> str:
    response = client.get("/api/v1/demo/keys")
    if response.status_code != 200:
        raise SystemExit(
            f"no --key given and /api/v1/demo/keys answered {response.status_code}: "
            "pass an operator key (--key or KEY_OPERATOR) or start the API with HCGRAPH_DEMO_MODE=true"
        )
    issued: dict[str, str] = response.json().get("keys", {})
    for word in ("operator", "admin"):
        for label in sorted(issued):
            if word in label:
                return issued[label]
    raise SystemExit("the demo keys hold no operator or admin key")


def sre_view(body: dict[str, Any]) -> tuple[dict[str, Any], dict[str, Any]]:
    """Split an SRE answer into (state, describe). Accepts ``describe()`` or a bare ``SreState``."""
    state = body.get("state")
    if isinstance(state, dict):
        return state, body
    return body, {}


def find_sre_path(client: httpx.Client, headers: dict[str, str], wanted: str | None) -> str | None:
    for path in (wanted,) if wanted else SRE_PATHS:
        try:
            response = client.get(path, headers=headers)
        except httpx.HTTPError:
            continue
        if response.status_code == 200:
            state, _ = sre_view(response.json())
            if isinstance(state.get("state"), str):
                return path
    return None


def poll(
    client: httpx.Client,
    headers: dict[str, str],
    window_s: int,
    sre_path: str | None,
    seen: set[str],
) -> dict[str, Any]:
    record: dict[str, Any] = {"errors": []}
    summary: dict[str, Any] = {}
    try:
        response = client.get("/api/v1/telemetry/summary", params={"window_s": window_s}, headers=headers)
        if response.status_code == 200:
            summary = response.json()
        else:
            record["errors"].append(f"telemetry/summary HTTP {response.status_code}")
    except httpx.HTTPError as exc:
        record["errors"].append(f"telemetry/summary {type(exc).__name__}")
    engine: dict[str, Any] = summary.get("engine") or {}
    describe: dict[str, Any] = engine.get("sre") or {}
    state: dict[str, Any] = describe.get("state") or {}
    if sre_path:
        try:
            response = client.get(sre_path, headers=headers)
            if response.status_code == 200:
                state, polled = sre_view(response.json())
                describe = polled or describe
            else:
                record["errors"].append(f"{sre_path} HTTP {response.status_code}")
        except httpx.HTTPError as exc:
            record["errors"].append(f"{sre_path} {type(exc).__name__}")

    transitions = []
    for t in describe.get("transitions") or []:
        key = f"{t.get('at')}|{t.get('from')}|{t.get('to')}"
        if key not in seen:
            seen.add(key)
            transitions.append({k: t.get(k) for k in ("at", "from", "to", "reason")})
    spend = engine.get("spend") or {}
    record.update(
        {
            "window_s": window_s,
            "requests": summary.get("requests"),
            "throughput_rps": summary.get("throughput_rps"),
            "p50_ms": summary.get("p50_ms"),
            "p95_ms": summary.get("p95_ms"),
            "p99_ms": summary.get("p99_ms"),
            "cache_hit_p95_ms": summary.get("cache_hit_p95_ms"),
            "error_rate": summary.get("error_rate"),
            "cache_hit_ratio": summary.get("cache_hit_ratio"),
            "answer_modes": summary.get("answer_modes"),
            "llm_429s": summary.get("llm_429s"),
            "mcp_timeouts": summary.get("mcp_timeouts"),
            "cosmos_throttles": summary.get("cosmos_throttles"),
            "cosmos_ru_charge": summary.get("cosmos_ru_charge"),
            "in_flight_peak": summary.get("in_flight_peak"),
            "breaker_state": state.get("state"),
            "effective_max_hops": state.get("effective_max_hops"),
            "model": state.get("model"),
            "deadline_ms": state.get("deadline_ms"),
            "ladder_reason": state.get("reason"),
            "alerts": [a.get("type") for a in describe.get("last_alerts") or []],
            "transitions": transitions,
            "caches": engine.get("caches"),
            "observability": engine.get("observability"),
            "admission_rejected": spend.get("admission_rejected"),
            "mock_llm": engine.get("mock_llm"),
        }
    )
    return record


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description="Poll the API's telemetry and SRE state into a JSONL timeline."
    )
    parser.add_argument("--base-url", default=os.environ.get("BASE_URL", "http://127.0.0.1:8100"))
    parser.add_argument("--key", default=os.environ.get("KEY_OPERATOR"), help="operator or admin API key")
    parser.add_argument("--interval", type=float, default=5.0, help="seconds between polls")
    parser.add_argument(
        "--window", type=int, default=60, help="rolling window of the figures, seconds (>= 10)"
    )
    parser.add_argument("--duration", type=float, default=0.0, help="stop after this many seconds; 0 = never")
    parser.add_argument("--sre-path", default=None, help="SRE state endpoint (default: auto-detect)")
    parser.add_argument("--out", type=Path, default=DEFAULT_OUT, help="JSONL timeline to write")
    parser.add_argument("--quiet", action="store_true", help="no line per poll on stdout")
    args = parser.parse_args(argv)
    if args.window < 10:
        parser.error("--window must be at least 10 seconds")

    signal.signal(signal.SIGINT, Stop.handle)
    signal.signal(signal.SIGTERM, Stop.handle)
    args.out.parent.mkdir(parents=True, exist_ok=True)
    started = time.monotonic()
    lines = 0
    worst_level = -1
    worst_p95 = 0.0
    seen: set[str] = set()
    with (
        httpx.Client(base_url=args.base_url.rstrip("/"), timeout=10.0) as client,
        args.out.open("w", encoding="utf-8") as out,
    ):
        headers = {"X-API-Key": args.key or demo_operator_key(client)}
        sre_path = find_sre_path(client, headers, args.sre_path)
        if sre_path is None:
            print("no readable SRE endpoint; the ladder is read from the telemetry summary", file=sys.stderr)
        while not Stop.requested:
            tick = time.monotonic()
            record = {
                "at": datetime.now(UTC).isoformat(timespec="milliseconds"),
                "elapsed_s": round(tick - started, 1),
                **poll(client, headers, args.window, sre_path, seen),
            }
            out.write(json.dumps(record, sort_keys=True) + "\n")
            out.flush()
            lines += 1
            state = record["breaker_state"]
            if state in LADDER:
                worst_level = max(worst_level, LADDER.index(state))
            worst_p95 = max(worst_p95, float(record["p95_ms"] or 0.0))
            if not args.quiet:
                print(
                    f"{record['elapsed_s']:>7.1f}s  req {record['requests']}  P95 {record['p95_ms']} ms  "
                    f"hit P95 {record['cache_hit_p95_ms']} ms  hit ratio {record['cache_hit_ratio']}  "
                    f"err {record['error_rate']}  ladder {state} (hops {record['effective_max_hops']})"
                    + (f"  errors: {'; '.join(record['errors'])}" if record["errors"] else ""),
                    flush=True,
                )
            if args.duration and time.monotonic() - started >= args.duration:
                break
            pause = args.interval - (time.monotonic() - tick)
            deadline = time.monotonic() + max(0.0, pause)
            while not Stop.requested and time.monotonic() < deadline:
                time.sleep(min(0.2, max(0.0, deadline - time.monotonic())))
    worst = LADDER[worst_level] if worst_level >= 0 else "unknown"
    print(
        f"wrote {lines} polls to {args.out}; highest ladder step {worst}; highest rolling P95 {worst_p95} ms"
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
