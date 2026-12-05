"""The RCA agent: evidence, correlation, hypothesis and a written report for each incident.

1. **Collect evidence** through ``mcp-telemetry-store`` (``query_metrics``,
   ``get_traces``, ``list_incidents``) under the ``system`` tenant, plus the
   rollups of the alert window and of the window before it, and the operator
   events (chaos injections, configuration changes) of the last half hour.
2. **Correlate** deterministically: which stage's P95 moved most, which error
   counters rose, which events happened just before the alert.
3. **Hypothesize**: a rule per alert type picks the root cause the evidence
   supports best and states its confidence; remediation is split into immediate
   and preventive steps, and risky steps are marked as needing approval.
4. **Write the report**. With a live model the RCA prompt (``prompts/rca.v1.md``)
   is given the telemetry tools and the correlation findings; if the model is
   unavailable, over budget or in mock mode, a template report is written from
   the same evidence, so an incident always has a report.
"""

from __future__ import annotations

import json
import time
from dataclasses import dataclass, field
from datetime import UTC, datetime
from typing import Any

from hcgraph.schemas import Alert, AlertType, Incident, RemediationStep
from hcgraph.storage.telemetry import STAGES

REPORT_SECTIONS = ("Summary", "Timeline", "Evidence", "Root cause", "Remediation", "Follow-ups")


@dataclass
class Evidence:
    current: dict[str, Any]
    previous: dict[str, Any]
    metrics: dict[str, Any] = field(default_factory=dict)
    traces: list[dict[str, Any]] = field(default_factory=list)
    incidents: list[dict[str, Any]] = field(default_factory=list)
    events: list[dict[str, Any]] = field(default_factory=list)
    transitions: list[dict[str, Any]] = field(default_factory=list)


@dataclass
class Hypothesis:
    root_cause: str
    confidence: float
    remediation: list[RemediationStep]
    alternatives: list[str] = field(default_factory=list)


def _delta(current: dict[str, Any], previous: dict[str, Any], key: str) -> float:
    return float(current.get(key) or 0) - float(previous.get(key) or 0)


def correlate(alert: Alert, evidence: Evidence) -> list[str]:
    """Plain-language findings comparing the alert window with the window before it."""
    cur, prev = evidence.current, evidence.previous
    findings: list[str] = []
    findings.append(
        f"Requests: {cur.get('requests', 0)} in the alert window versus {prev.get('requests', 0)} before; "
        f"P95 {cur.get('p95_ms', 0):.0f} ms versus {prev.get('p95_ms', 0):.0f} ms."
    )
    stage_now = cur.get("p95_by_stage_ms", {}) or {}
    stage_before = prev.get("p95_by_stage_ms", {}) or {}
    moved = sorted(
        (
            (s, float(stage_now.get(s, 0.0)) - float(stage_before.get(s, 0.0)))
            for s in STAGES
            if s in stage_now
        ),
        key=lambda item: -item[1],
    )
    if moved and moved[0][1] > 50:
        stage, change = moved[0]
        findings.append(
            f"The stage whose P95 rose most is {stage}: {stage_now.get(stage, 0):.0f} ms, up {change:.0f} ms."
        )
    for key, label in (
        ("llm_429s", "LLM rate-limit responses (HTTP 429)"),
        ("cosmos_throttles", "graph-store throttling responses"),
        ("mcp_timeouts", "MCP tool-call timeouts"),
    ):
        change = _delta(cur, prev, key)
        if cur.get(key):
            findings.append(
                f"{label}: {cur.get(key)} in the alert window ({change:+.0f} against the previous window)."
            )
    if cur.get("error_rate"):
        findings.append(f"Error rate {float(cur['error_rate']):.1%}.")
    hit_change = _delta(cur, prev, "cache_hit_ratio")
    if abs(hit_change) >= 0.1:
        findings.append(
            f"Cache hit ratio moved {hit_change:+.2f} to {float(cur.get('cache_hit_ratio') or 0):.2f}."
        )
    if cur.get("faithfulness") is not None:
        findings.append(f"Rolling faithfulness {cur['faithfulness']}.")
    modes = cur.get("answer_modes", {}) or {}
    if modes:
        findings.append(
            "Answer modes in the window: " + ", ".join(f"{k} {v}" for k, v in sorted(modes.items())) + "."
        )
    for event in evidence.events[-6:]:
        findings.append(
            f"Operator event at {event.get('at', '?')}: {event.get('kind')} {event.get('detail', '')}".strip()
        )
    for transition in evidence.transitions[-3:]:
        findings.append(
            f"Degrade ladder moved {transition['from']} -> {transition['to']} at {transition['at']} "
            f"({transition['reason'][:120]})."
        )
    error_traces = [t for t in evidence.traces if t.get("errors")]
    if error_traces:
        sample = ", ".join(t["trace_id"] for t in error_traces[:3])
        findings.append(f"{len(error_traces)} recent traces carry errors, for example {sample}.")
    return findings


def _event_kinds(evidence: Evidence) -> set[str]:
    return {str(e.get("detail", "")).split(" ")[0] for e in evidence.events if e.get("kind") == "chaos"} | {
        str(e.get("kind")) for e in evidence.events
    }


def hypothesize(alert: Alert, evidence: Evidence) -> Hypothesis:
    cur = evidence.current
    kinds = _event_kinds(evidence)
    config_change = "config_change" in kinds

    def step(kind: str, action: str, approval: bool = False, done: bool = False) -> RemediationStep:
        return RemediationStep(kind=kind, action=action, requires_approval=approval, done=done)

    if alert.type is AlertType.LLM_RATE_LIMIT:
        injected = "llm_429" in kinds
        cause = "The LLM provider answered with HTTP 429 (rate limit). " + (
            "The 429s were injected by an operator chaos run (llm_429), so the provider itself was healthy."
            if injected
            else "Request volume exceeded the provider's rate limit for the account."
        )
        return Hypothesis(
            cause,
            0.92 if injected else 0.75,
            [
                step(
                    "immediate",
                    "Degrade ladder moved to elevated: one hop, Sonnet 5.5 fallback, 1.8 s deadline.",
                    done=True,
                ),
                step(
                    "immediate",
                    "Keep serving cache hits and extractive answers until 429s stay below 3 per minute.",
                ),
                step(
                    "preventive",
                    "Lower the admission bucket rate (llm_admission_rate_per_s) "
                    "to stay under the provider limit.",
                ),
                step(
                    "preventive",
                    "Ask the provider for a higher rate limit, or route overflow to a second deployment.",
                    approval=True,
                ),
            ],
            ["A traffic spike from one tenant", "A retry storm (ruled out: SDK retries are off)"],
        )
    if alert.type is AlertType.COSMOS_THROTTLE:
        injected = "cosmos_throttle" in kinds
        return Hypothesis(
            "The graph store returned throttling responses (HTTP 429): the request-unit budget was exhausted."
            + (" The throttling was injected by an operator chaos run." if injected else ""),
            0.9 if injected else 0.7,
            [
                step(
                    "immediate",
                    "Traversals fell back to the in-memory snapshot through the MCP direct path.",
                    done=True,
                ),
                step("immediate", "Raise the subgraph cache TTL while the store is throttled."),
                step(
                    "preventive",
                    "Raise the container's provisioned or autoscale RU/s ceiling.",
                    approval=True,
                ),
                step(
                    "preventive",
                    "Keep graph_backend=snapshot on the hot path; use the store for writes and cold reads.",
                ),
            ],
        )
    if alert.type is AlertType.MCP_TIMEOUT:
        injected = "mcp_timeout" in kinds
        return Hypothesis(
            "MCP tool calls exceeded their timeout"
            + (" (injected by an operator chaos run)." if injected else "."),
            0.88 if injected else 0.65,
            [
                step(
                    "immediate",
                    "Each timed-out call was retried directly "
                    "against the service function, so answers continued.",
                    done=True,
                ),
                step(
                    "preventive",
                    "Investigate the MCP server's event loop "
                    "for blocking work; keep tool bodies non-blocking.",
                ),
            ],
        )
    if alert.type is AlertType.LOW_FAITHFULNESS:
        injected = "low_faithfulness" in kinds
        cause = (
            "Answers failed claim-level citation verification more often than the target allows."
            + (" The drop was injected by an operator chaos run (low_faithfulness)." if injected else "")
            + (
                " A configuration change happened shortly before the alert and is the first suspect."
                if config_change
                else ""
            )
        )
        return Hypothesis(
            cause,
            0.9 if injected else (0.7 if config_change else 0.55),
            [
                step(
                    "immediate",
                    "Drafts that failed verification were replaced "
                    "by extractive answers; nothing unverified was cached.",
                    done=True,
                ),
                step("immediate", "Flush the semantic answer cache for the affected tenant.", approval=True),
                step(
                    "preventive",
                    "Roll back the last prompt or graph version if the drop follows a release.",
                    approval=True,
                ),
                step("preventive", "Add the failing questions to the golden set and re-run the evaluation."),
            ],
        )
    if alert.type is AlertType.ERROR_RATE:
        return Hypothesis(
            "Requests failed at an elevated rate; the error strings in the sampled traces "
            "point at the failing dependency.",
            0.6,
            [
                step(
                    "immediate",
                    "Degrade ladder stepped up to shed load from the failing dependency.",
                    done=True,
                ),
                step("preventive", "Add a targeted health check for the failing dependency."),
            ],
        )
    # Latency spike: blame the stage that moved most, and say what moved with it.
    stage_now = cur.get("p95_by_stage_ms", {}) or {}
    stage_before = evidence.previous.get("p95_by_stage_ms", {}) or {}
    worst = max(STAGES, key=lambda s: float(stage_now.get(s, 0.0)) - float(stage_before.get(s, 0.0)))
    cause = f"End-to-end P95 rose because the {worst} stage slowed down."
    if worst == "llm_synthesis":
        cause += " Model latency dominates: " + (
            "an injected llm_latency fault was active."
            if "llm_latency" in kinds
            else "live answers take several seconds, so a burst of cache misses pushes P95 over the target."
        )
    elif cur.get("in_flight_peak", 0) and cur.get("in_flight_peak", 0) > 200:
        cause += f" Concurrency peaked at {cur.get('in_flight_peak')} requests in flight."
    return Hypothesis(
        cause,
        0.8 if "llm_latency" in kinds else 0.6,
        [
            step(
                "immediate",
                "Degrade ladder moved to elevated: one hop, Sonnet 5.5 fallback, 1.8 s deadline.",
                done=True,
            ),
            step(
                "immediate",
                "Serve extractive answers for cache misses if "
                "P95 stays above twice the target (breaker open).",
            ),
            step(
                "preventive",
                "Pre-warm the answer cache with the most frequent questions after each graph release.",
            ),
            step(
                "preventive",
                "Scale out replicas before the load ramp (Container Apps KEDA HTTP rule).",
                approval=True,
            ),
        ],
    )


def template_report(
    incident: Incident, evidence: Evidence, findings: list[str], hypothesis: Hypothesis
) -> str:
    alert = incident.alert
    s = alert.sample
    lines = [
        f"# RCA {incident.incident_id}: {alert.type.value}",
        "",
        "## Summary",
        "",
        f"{alert.message}. Severity {alert.severity}. {hypothesis.root_cause}",
        "",
        "## Timeline",
        "",
        f"- {incident.opened_at:%Y-%m-%d %H:%M:%S} UTC: alert {alert.alert_id} raised by the SRE agent.",
    ]
    for event in evidence.events[-6:]:
        lines.append(
            f"- {event.get('at', '?')}: operator event {event.get('kind')} {event.get('detail', '')}".rstrip()
        )
    for transition in evidence.transitions[-4:]:
        lines.append(f"- {transition['at']}: degrade ladder {transition['from']} -> {transition['to']}.")
    lines += [
        "",
        "## Evidence",
        "",
        f"Health sample over {s.window_s} s: {s.requests} requests, P95 {s.p95_ms:.0f} ms, "
        f"error rate {s.error_rate:.1%}, "
        f"LLM 429s {s.llm_429s}, graph-store throttles {s.cosmos_throttles}, MCP timeouts {s.mcp_timeouts}, "
        f"cache hit ratio {s.cache_hit_ratio:.2f}, rolling faithfulness {s.rolling_faithfulness}.",
        "",
        *[f"- {finding}" for finding in findings],
        "",
        "## Root cause",
        "",
        f"{hypothesis.root_cause}",
        "",
        f"Confidence: {hypothesis.confidence:.2f}.",
    ]
    if hypothesis.alternatives:
        lines += ["", "Alternatives considered: " + "; ".join(hypothesis.alternatives) + "."]
    lines += ["", "## Remediation", "", "### Immediate", ""]
    lines += [
        f"- [{'x' if r.done else ' '}] {r.action}" + (" (requires approval)" if r.requires_approval else "")
        for r in hypothesis.remediation
        if r.kind == "immediate"
    ]
    lines += ["", "### Preventive", ""]
    lines += [
        f"- [ ] {r.action}" + (" (requires approval)" if r.requires_approval else "")
        for r in hypothesis.remediation
        if r.kind == "preventive"
    ]
    lines += [
        "",
        "## Follow-ups",
        "",
        "- Confirm the metric returns under its threshold for three consecutive health checks, "
        "then resolve the incident.",
        "- Review the traces listed above in the DAG replay view.",
        "",
        "_Report written from telemetry by the RCA agent (template path)._",
    ]
    return "\n".join(lines)


def has_report_sections(markdown: str) -> bool:
    lowered = markdown.casefold()
    return all(
        f"## {section.casefold()}" in lowered or f"# {section.casefold()}" in lowered
        for section in REPORT_SECTIONS
    )


def incident_brief(incident: Incident) -> str:
    """What the RCA prompt is told about the incident (metrics only; no query text)."""
    data = {
        "incident_id": incident.incident_id,
        "opened_at": incident.opened_at.isoformat(),
        "alert": incident.alert.model_dump(mode="json"),
    }
    return json.dumps(data, indent=2)


def now_iso() -> str:
    return datetime.now(UTC).isoformat(timespec="seconds")


def elapsed_ms(started: float) -> float:
    return (time.perf_counter() - started) * 1000
