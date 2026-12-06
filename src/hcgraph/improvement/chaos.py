"""Chaos run: inject failures, let the SRE and RCA agents react, write ``docs/RCA_report.md``.

Two scenarios, run through the real query graph and the real ops graph:

1. **Low faithfulness.** Every measured faithfulness is multiplied by 0.6, so drafts fail
   the citation verifier, are retried once and then answered extractively. The rolling
   faithfulness drops below the 0.95 target: the SRE agent raises an alert (which does
   not move the degrade ladder) and the RCA agent writes an incident report.
2. **LLM rate limiting.** Every model call returns HTTP 429. The router falls back to
   Haiku 5.5, which is also limited, so answers are extractive. The 429 count trips the
   breaker (normal -> elevated or open) and the RCA agent writes a second report.

In live mode the RCA report is written by the selected Claude model using the telemetry
MCP tools; in mock mode, or when the admission bucket refuses, by the deterministic template.
"""

from __future__ import annotations

import time
from collections import Counter
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

from hcgraph.config import REPO_ROOT
from hcgraph.graph.engine import QueryEngine
from hcgraph.schemas import BreakerState, QueryRequest
from hcgraph.security import Principal, Role
from hcgraph.storage.faults import FaultKind

RCA_REPORT = REPO_ROOT / "docs" / "RCA_report.md"

QUESTIONS = [
    "What prior authorization is required when clarithromycin is co-prescribed with apixaban?",
    "What INR monitoring does warfarin need when fluconazole is started?",
    "Which patients with CKD stage 4 need an apixaban dose reduction?",
    "Does dabigatran need prior authorization, and what step therapy applies?",
    "What is the renal dose adjustment for metformin when eGFR is between 30 and 45?",
    "Why should simvastatin not be combined with clarithromycin?",
    "Which CYP450 enzyme does fluconazole inhibit, and which anticoagulants are affected?",
    "What should a clinician do when the interaction alert for warfarin and amiodarone fires?",
]

SCENARIOS: list[dict[str, Any]] = [
    {
        "name": "low_faithfulness",
        "title": "Forced low faithfulness",
        "fault": FaultKind.LOW_FAITHFULNESS,
        "queries": 4,
    },
    {
        "name": "llm_rate_limit",
        "title": "LLM rate limiting (HTTP 429)",
        "fault": FaultKind.LLM_429,
        "queries": 8,
    },
]


async def run_chaos_rca(engine: QueryEngine, *, tenant: str = "hosp_alpha") -> dict[str, Any]:
    principal = Principal(key_id="chaos-run", hospital_tenant_id=tenant, role=Role.OPERATOR)
    spend_before = engine.ledger.last_hour_usd()
    results: list[dict[str, Any]] = []
    for scenario_index, scenario in enumerate(SCENARIOS):
        engine.faults.clear()
        engine.sre.set_level(BreakerState.NORMAL, "chaos run: start of scenario")
        kind: FaultKind = scenario["fault"]
        engine.add_event("chaos", f"{kind.value} rate=1.0 for 300s (chaos run)")
        engine.faults.inject(kind, rate=1.0, duration_s=300)
        started = time.perf_counter()
        modes: Counter[str] = Counter()
        trace_ids: list[str] = []
        for n in range(scenario["queries"]):
            question = QUESTIONS[(n + scenario_index * 3) % len(QUESTIONS)]
            # A distinct question each time, so no answer comes from the cache.
            response = await engine.answer(
                principal, QueryRequest(query=f"{question} (chaos run {scenario['name']} {n})")
            )
            modes[response.answer_mode.value] += 1
            trace_ids.append(response.trace_id)
        await engine.observability.flush()
        before = engine.sre.state.state.value
        tick = await engine.ops_tick()
        incident = tick.get("incident")
        engine.faults.clear()
        results.append(
            {
                "name": scenario["name"],
                "title": scenario["title"],
                "fault": kind.value,
                "queries": scenario["queries"],
                "answer_modes": dict(modes),
                "trace_ids": trace_ids,
                "ladder_before": before,
                "ladder_after": engine.sre.state.state.value,
                "transition_reason": engine.sre.state.reason,
                "alerts": [a.type.value for a in engine.sre.last_alerts],
                "incident": incident.model_dump(mode="json") if incident is not None else None,
                "duration_s": round(time.perf_counter() - started, 1),
            }
        )
    engine.sre.set_level(BreakerState.NORMAL, "chaos run finished")
    return {
        "run_at": datetime.now(UTC).isoformat(timespec="seconds"),
        "mode": "mock" if engine.router.mock else "live",
        "models": {
            "primary": engine.router.model_id("primary"),
            "fallback": engine.router.model_id("fallback"),
        },
        "spend_usd": round(max(0.0, engine.ledger.last_hour_usd() - spend_before), 4),
        "scenarios": results,
    }


def render_rca_report(run: dict[str, Any]) -> str:
    lines = [
        "# RCA report",
        "",
        f"Generated by `hcgraph chaos-rca` on {run['run_at']} in **{run['mode']}** mode "
        f"(primary model `{run['models']['primary']}`, fallback `{run['models']['fallback']}`). "
        f"Model spend for this run: USD {run['spend_usd']:.2f}.",
        "",
        "Each scenario injects one failure through the chaos endpoint's fault injector, sends "
        "questions through the real query graph, then runs one tick of the ops graph: the SRE agent "
        "reads the health sample, raises alerts and moves the degrade ladder; the RCA agent collects "
        "evidence through the `mcp-telemetry-store` server, correlates it, forms a hypothesis and "
        "writes the report below. The reports are reproduced as the agent wrote them.",
        "",
    ]
    if (RCA_REPORT.parent / "RCA_load_test.md").exists():
        lines += [
            "The incidents the SRE agent opened by itself during the 1,000-VU load test, with the RCA "
            "agent's reports, are in [RCA_load_test.md](RCA_load_test.md).",
            "",
        ]
    lines += [
        "| Scenario | Answers during the fault | Alerts raised | Ladder | Incident |",
        "|---|---|---|---|---|",
    ]
    for s in run["scenarios"]:
        modes = ", ".join(f"{k} {v}" for k, v in sorted(s["answer_modes"].items()))
        incident = s["incident"]["incident_id"] if s["incident"] else "none"
        ladder = (
            f"{s['ladder_before']} -> {s['ladder_after']}"
            if s["ladder_before"] != s["ladder_after"]
            else s["ladder_after"]
        )
        lines.append(
            f"| {s['title']} | {modes} | {', '.join(s['alerts']) or 'none'} | {ladder} | {incident} |"
        )
    for s in run["scenarios"]:
        lines += ["", f"## Scenario: {s['title']}", ""]
        incident = s["incident"]
        if incident is None:
            lines.append("No incident was opened.")
            continue
        lines += [
            f"- Incident `{incident['incident_id']}`, alert `{incident['alert']['type']}` "
            f"({incident['alert']['severity']}): {incident['alert']['message']}",
            f"- Root cause (confidence {incident['confidence']:.2f}): {incident['root_cause']}",
            (
                f"- Ladder: {s['ladder_before']} -> {s['ladder_after']} ({s['transition_reason']})"
                if s["ladder_before"] != s["ladder_after"]
                else f"- Ladder: unchanged at {s['ladder_after']} (this alert type does not move the ladder)"
            ),
            f"- Traces: {', '.join(f'`{t}`' for t in s['trace_ids'][:4])}"
            + (" ..." if len(s["trace_ids"]) > 4 else ""),
            "",
        ]
        body = incident["report_markdown"].strip()
        # Demote the agent's headings two levels so they sit under this scenario.
        lines += [("##" + line) if line.startswith("#") else line for line in body.splitlines()]
    lines.append("")
    return "\n".join(lines)


def write_rca_report(run: dict[str, Any], path: Path = RCA_REPORT) -> Path:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(render_rca_report(run), encoding="utf-8")
    return path
