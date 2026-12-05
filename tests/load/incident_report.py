"""Collect the SRE agent's load-test incidents and their RCA reports into ``docs/RCA_load_test.md``.

Incidents live in each API replica's telemetry store, and the replicas are restarted between the k6 and
the JMeter run, so this works in two steps:

1. ``--save``: right after a run, before stopping the replicas, read ``GET /api/v1/incidents`` and each
   ``GET /api/v1/incidents/{id}`` of every replica, keep the incidents opened inside the run's window
   (from its collector timelines, or ``--since``) and write them to a JSON file. ::

       uv run python tests/load/incident_report.py --run k6 --save tests/load/results/incidents_k6.json \\
           --base-url http://127.0.0.1:8101 http://127.0.0.1:8102 \\
           --timeline tests/load/results/collector_timeline_k6_*.jsonl --note "mock model"

2. ``--from``: render one markdown report from the saved runs, reproducing the RCA agent's reports as
   written. No server is needed. ::

       uv run python tests/load/incident_report.py --from tests/load/results/incidents_*.json

Without ``--save`` or ``--from`` it does both for a single run. Like ``collector.py`` it takes the demo
operator key when no ``--key`` (or ``KEY_OPERATOR``) is given; keys are never written out.
"""

from __future__ import annotations

import argparse
import json
import os
import sys
from collections import Counter
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

import httpx
from collector import demo_operator_key  # the sibling script in tests/load

HERE = Path(__file__).resolve().parent
REPO_ROOT = HERE.parents[1]
DEFAULT_OUT = REPO_ROOT / "docs" / "RCA_load_test.md"


def window(timelines: list[Path]) -> tuple[str | None, str | None]:
    starts, ends = [], []
    for path in timelines:
        if not path.exists():
            continue
        rows = [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines() if line.strip()]
        if rows:
            starts.append(str(rows[0]["at"]))
            ends.append(str(rows[-1]["at"]))
    return (min(starts) if starts else None, max(ends) if ends else None)


def collect(
    base_urls: list[str], key: str | None, since: str | None, until: str | None, limit: int
) -> list[dict[str, Any]]:
    found: list[dict[str, Any]] = []
    for base_url in base_urls:
        with httpx.Client(base_url=base_url, timeout=30.0) as client:
            headers = {"X-API-Key": key or demo_operator_key(client)}
            listed = client.get("/api/v1/incidents", params={"limit": limit}, headers=headers)
            listed.raise_for_status()
            for i in listed.json()["incidents"]:
                opened = str(i["opened_at"])
                if (since is None or opened >= since[:19]) and (until is None or opened[:19] <= until[:19]):
                    detail = client.get(f"/api/v1/incidents/{i['incident_id']}", headers=headers)
                    detail.raise_for_status()
                    found.append({**detail.json(), "replica": base_url.rsplit(":", 1)[-1]})
    found.sort(key=lambda i: str(i["opened_at"]))
    return found


def render_run(run: dict[str, Any]) -> list[str]:
    incidents: list[dict[str, Any]] = run["incidents"]
    urls: list[str] = run["base_urls"]
    served_by = (
        f"the API at {urls[0]}"
        if len(urls) == 1
        else f"{len(urls)} API replicas ({', '.join(u.rsplit(':', 1)[-1] for u in urls)})"
    )
    lines = [
        f"## {run['run']} run",
        "",
        f"Incidents opened between {run['since'] or 'the start'} and {run['until'] or 'the end'} on "
        f"{served_by}." + (f" Run conditions: {run['note']}." if run.get("note") else ""),
        "",
    ]
    if not incidents:
        return [*lines, "No incident was opened during the run.", ""]
    kinds = Counter(i["alert"]["type"] for i in incidents)
    lines += [
        f"{len(incidents)} incident(s): " + ", ".join(f"{k} {n}" for k, n in kinds.most_common()) + ".",
        "",
        "| Incident | Replica | Opened (UTC) | Alert | Severity | Status | Root cause (confidence) |",
        "|---|---|---|---|---|---|---|",
    ]
    for i in incidents:
        cause = (i.get("root_cause") or "").replace("|", "/").replace("\n", " ")
        lines.append(
            f"| `{i['incident_id']}` | {i['replica']} | {i['opened_at'][:19].replace('T', ' ')} | "
            f"{i['alert']['type']} | {i['alert']['severity']} | {i['status']} | {cause[:160]} "
            f"({i.get('confidence', 0):.2f}) |"
        )
    for i in incidents:
        lines += ["", f"### Incident {i['incident_id']}: {i['alert']['type']} (replica {i['replica']})", ""]
        lines.append(f"- Alert ({i['alert']['severity']}): {i['alert']['message']}")
        if traces := i.get("trace_ids"):
            more = " ..." if len(traces) > 4 else ""
            lines.append(f"- Traces: {', '.join(f'`{t}`' for t in traces[:4])}{more}")
        lines.append("")
        body = (i.get("report_markdown") or "").strip()
        # The agent's report starts at "#": push its headings below this incident's "###".
        lines += [("##" + line) if line.startswith("#") else line for line in body.splitlines()] or [
            "The RCA agent wrote no report for this incident."
        ]
    lines.append("")
    return lines


def render(runs: list[dict[str, Any]]) -> str:
    total = sum(len(r["incidents"]) for r in runs)
    lines = [
        "# RCA report: incidents from the load tests",
        "",
        f"Generated by `tests/load/incident_report.py` on {datetime.now(UTC).isoformat(timespec='seconds')} "
        f"from {len(runs)} load run(s): {total} incident(s) in all.",
        "",
        "Each API replica's SRE agent raised these alerts from its own health samples during the run, "
        "opened an incident for each, and the RCA agent collected evidence through the "
        "`mcp-telemetry-store` server, correlated it and wrote the report reproduced below. With the mock "
        "model the RCA agent writes its deterministic template report; with a live model it is written by "
        "Claude (see [RCA_report.md](RCA_report.md) for live reports from injected faults).",
        "",
    ]
    for run in runs:
        lines += render_run(run)
    return "\n".join(lines)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Write load-test incidents and RCA reports to markdown.")
    parser.add_argument(
        "--base-url", nargs="+", default=["http://127.0.0.1:8100"], help="every replica that served the run"
    )
    parser.add_argument("--key", default=os.environ.get("KEY_OPERATOR"))
    parser.add_argument("--timeline", type=Path, nargs="*", default=[], help="the run's collector timelines")
    parser.add_argument("--since", default=None, help="ISO time; overrides the timelines' start")
    parser.add_argument("--run", default="load", help="the run's name, e.g. k6 or JMeter")
    parser.add_argument("--note", default="")
    parser.add_argument("--limit", type=int, default=50)
    parser.add_argument("--save", type=Path, default=None, help="write the run's incidents to this JSON file")
    parser.add_argument(
        "--from", dest="saved", type=Path, nargs="+", default=None, help="saved runs to render"
    )
    parser.add_argument("--out", type=Path, default=DEFAULT_OUT)
    args = parser.parse_args(argv)

    if args.saved:
        runs = [json.loads(p.read_text(encoding="utf-8")) for p in args.saved if p.exists()]
        if not runs:
            raise SystemExit("none of the --from files exists")
        runs.sort(key=lambda r: str(r.get("since") or ""))
    else:
        since, until = window(args.timeline)
        since = args.since or since
        base_urls = [url.rstrip("/") for url in args.base_url]
        incidents = collect(base_urls, args.key, since, until, args.limit)
        run = {
            "run": args.run,
            "base_urls": base_urls,
            "since": since,
            "until": until,
            "note": args.note,
            "incidents": incidents,
        }
        if args.save:
            args.save.parent.mkdir(parents=True, exist_ok=True)
            args.save.write_text(json.dumps(run, indent=1, sort_keys=True) + "\n", encoding="utf-8")
            print(f"wrote {args.save}: {len(incidents)} incident(s)", file=sys.stderr)
            return 0
        runs = [run]
    args.out.parent.mkdir(parents=True, exist_ok=True)
    args.out.write_text(render(runs), encoding="utf-8")
    print(f"wrote {args.out}: {sum(len(r['incidents']) for r in runs)} incident(s)", file=sys.stderr)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
