"""Incident lifecycle: open -> mitigated -> resolved -> reviewed, with recovery verified before resolve.

- open -> mitigated: the SRE agent (alert quiet for 3 checks) or an operator.
- mitigated -> resolved: the SRE agent or an operator, only with **recovery
  verified**: the alert's own signal is clean over the recovery window, no
  breaker of the dependency is open, and the ladder is back to normal.
- mitigated -> open: the SRE agent, when the alert comes back.
- resolved -> reviewed: an operator only, with a review note (the post-incident review).

Every transition is appended to ``var/ops/incident_lifecycle.jsonl`` with the
actor, the note and the verification evidence, so the history survives a
restart and an auditor can see why an incident was closed.
"""

from __future__ import annotations

import json
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

from hcgraph.agents.sre import Thresholds
from hcgraph.schemas import AlertType, BreakerState, HealthSample, Incident, IncidentStatus

ALLOWED: dict[IncidentStatus, set[IncidentStatus]] = {
    IncidentStatus.OPEN: {IncidentStatus.MITIGATED},
    IncidentStatus.MITIGATED: {IncidentStatus.RESOLVED, IncidentStatus.OPEN},
    IncidentStatus.RESOLVED: {IncidentStatus.REVIEWED},
    IncidentStatus.REVIEWED: set(),
}

#: Dependency breakers whose state matters for an alert type's recovery.
ALERT_DEPENDENCIES: dict[AlertType, tuple[str, ...]] = {
    AlertType.LLM_RATE_LIMIT: ("llm",),
    AlertType.COSMOS_THROTTLE: ("graph_store",),
    AlertType.MCP_TIMEOUT: ("mcp:",),
    AlertType.ERROR_RATE: ("llm", "graph_store", "mcp:"),
    AlertType.LATENCY_SPIKE: (),
    AlertType.LOW_FAITHFULNESS: (),
}


class TransitionError(ValueError):
    """The transition is not allowed, or recovery could not be verified."""

    def __init__(self, message: str, checks: dict[str, Any] | None = None) -> None:
        super().__init__(message)
        self.checks = checks or {}


def verify_recovery(
    alert_type: AlertType,
    sample: HealthSample,
    thresholds: Thresholds,
    *,
    open_breakers: list[str],
    ladder: BreakerState,
) -> tuple[bool, dict[str, Any]]:
    """Whether the incident's signal is clean now. Returns the individual checks as evidence."""
    checks: dict[str, Any] = {"window_s": sample.window_s, "requests": sample.requests}
    if alert_type is AlertType.LLM_RATE_LIMIT:
        checks["llm_429s"] = {"value": sample.llm_429s, "ok": sample.llm_429s == 0}
    elif alert_type is AlertType.COSMOS_THROTTLE:
        checks["cosmos_throttles"] = {"value": sample.cosmos_throttles, "ok": sample.cosmos_throttles == 0}
    elif alert_type is AlertType.MCP_TIMEOUT:
        checks["mcp_timeouts"] = {"value": sample.mcp_timeouts, "ok": sample.mcp_timeouts == 0}
    elif alert_type is AlertType.LATENCY_SPIKE:
        ok = sample.requests < thresholds.min_requests or sample.p95_ms <= thresholds.p95_ms
        checks["p95_ms"] = {"value": sample.p95_ms, "target": thresholds.p95_ms, "ok": ok}
    elif alert_type is AlertType.ERROR_RATE:
        ok = sample.error_rate <= thresholds.error_rate
        checks["error_rate"] = {"value": sample.error_rate, "target": thresholds.error_rate, "ok": ok}
    elif alert_type is AlertType.LOW_FAITHFULNESS:
        value = sample.rolling_faithfulness
        ok = value is None or value >= thresholds.faithfulness
        checks["rolling_faithfulness"] = {"value": value, "target": thresholds.faithfulness, "ok": ok}
    prefixes = ALERT_DEPENDENCIES.get(alert_type, ())
    blocking = [b for b in open_breakers if any(b.startswith(p) for p in prefixes)]
    checks["open_breakers"] = {"value": blocking, "ok": not blocking}
    checks["ladder"] = {"value": ladder.value, "ok": ladder is BreakerState.NORMAL}
    verified = all(c["ok"] for c in checks.values() if isinstance(c, dict))
    checks["verified"] = verified
    return verified, checks


class IncidentLifecycle:
    def __init__(self, path: Path | None) -> None:
        self.path = path
        self._events: dict[str, list[dict[str, Any]]] = {}
        self._load()

    def _load(self) -> None:
        if self.path is None or not self.path.exists():
            return
        for line in self.path.read_text(encoding="utf-8").splitlines():
            try:
                event = json.loads(line)
            except ValueError:
                continue
            self._events.setdefault(event["incident_id"], []).append(event)

    def history(self, incident_id: str) -> list[dict[str, Any]]:
        return list(self._events.get(incident_id, []))

    def opened(self, incident: Incident, actor: str = "sre-agent") -> dict[str, Any]:
        return self._append(incident.incident_id, None, IncidentStatus.OPEN, actor, "alert raised", {})

    def transition(
        self,
        incident: Incident,
        to: IncidentStatus,
        *,
        actor: str,
        note: str = "",
        evidence: dict[str, Any] | None = None,
    ) -> dict[str, Any]:
        """Move ``incident`` to ``to`` (mutating it) and record the step. Raises ``TransitionError``."""
        current = incident.status
        if to not in ALLOWED[current]:
            raise TransitionError(f"an incident cannot go from {current.value} to {to.value}")
        if to is IncidentStatus.RESOLVED and not (evidence or {}).get("verified"):
            raise TransitionError("recovery is not verified, so the incident stays mitigated", evidence)
        if to is IncidentStatus.REVIEWED and (actor.startswith("sre-agent") or not note.strip()):
            raise TransitionError("a review needs an operator and a review note")
        now = datetime.now(UTC)
        incident.status = to
        if to is IncidentStatus.MITIGATED and incident.mitigated_at is None:
            incident.mitigated_at = now
        if to is IncidentStatus.RESOLVED:
            incident.resolved_at = now
        if to is IncidentStatus.OPEN:
            incident.mitigated_at = None
        return self._append(incident.incident_id, current, to, actor, note, evidence or {})

    def _append(
        self,
        incident_id: str,
        before: IncidentStatus | None,
        to: IncidentStatus,
        actor: str,
        note: str,
        evidence: dict[str, Any],
    ) -> dict[str, Any]:
        event = {
            "incident_id": incident_id,
            "from": before.value if before else None,
            "to": to.value,
            "at": datetime.now(UTC).isoformat(timespec="seconds"),
            "actor": actor,
            "note": note[:500],
            "evidence": evidence,
        }
        self._events.setdefault(incident_id, []).append(event)
        if self.path is not None:
            self.path.parent.mkdir(parents=True, exist_ok=True)
            with self.path.open("a", encoding="utf-8") as handle:
                handle.write(json.dumps(event, default=str) + "\n")
        return event
