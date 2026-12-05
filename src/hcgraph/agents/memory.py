"""Incident memory: resolved incidents, kept so that later RCAs can learn from them.

When an incident is resolved (the SRE agent saw the alert stay quiet and the
ladder back at normal), its alert signature, root cause and remediation are
written here. The RCA agent's correlation step then retrieves the most similar
past incidents for a new alert and adds them to its findings: "this looked like
INC-..., which was caused by ... and fixed by ...".

Similarity is deterministic: the same alert type is required, and the health
samples are compared as vectors of their scaled counters (no model, no embedding).
Entries hold metrics and agent-written text only, never query text.
"""

from __future__ import annotations

import json
import math
import threading
from dataclasses import asdict, dataclass, field
from pathlib import Path
from typing import Any

from hcgraph.schemas import Alert, Incident, IncidentStatus

#: Health-sample counters compared, with the scale that makes them comparable.
_SIGNATURE: dict[str, float] = {
    "p95_ms": 2500.0,
    "error_rate": 0.05,
    "llm_429s": 10.0,
    "cosmos_throttles": 10.0,
    "mcp_timeouts": 10.0,
    "cache_hit_ratio": 1.0,
}


@dataclass
class Memory:
    incident_id: str
    alert_type: str
    signature: dict[str, float]
    root_cause: str
    confidence: float
    remediation: list[str] = field(default_factory=list)
    resolved_at: str = ""
    opened_at: str = ""
    #: The rolling faithfulness at the alert (low-faithfulness incidents).
    faithfulness: float | None = None


def signature(alert: Alert) -> dict[str, float]:
    sample = alert.sample
    return {name: float(getattr(sample, name, 0.0) or 0.0) / scale for name, scale in _SIGNATURE.items()}


def similarity(a: dict[str, float], b: dict[str, float]) -> float:
    """Cosine of the two signatures; two all-zero signatures are identical."""
    keys = sorted(set(a) | set(b))
    va = [a.get(k, 0.0) for k in keys]
    vb = [b.get(k, 0.0) for k in keys]
    na, nb = math.sqrt(sum(x * x for x in va)), math.sqrt(sum(x * x for x in vb))
    if na == 0 and nb == 0:
        return 1.0
    if na == 0 or nb == 0:
        return 0.0
    return sum(x * y for x, y in zip(va, vb, strict=True)) / (na * nb)


class IncidentMemory:
    def __init__(self, path: Path) -> None:
        self.path = path
        self._lock = threading.Lock()

    def entries(self) -> list[Memory]:
        if not self.path.exists():
            return []
        out = []
        for line in self.path.read_text(encoding="utf-8").splitlines():
            if line.strip():
                out.append(Memory(**json.loads(line)))
        return out

    def remember(self, incident: Incident) -> bool:
        """Keep a resolved incident that has a root cause. Returns whether it was added."""
        if (
            incident.status not in (IncidentStatus.RESOLVED, IncidentStatus.REVIEWED)
            or not incident.root_cause
        ):
            return False
        with self._lock:
            if any(m.incident_id == incident.incident_id for m in self.entries()):
                return False
            memory = Memory(
                incident_id=incident.incident_id,
                alert_type=incident.alert.type.value,
                signature=signature(incident.alert),
                root_cause=incident.root_cause,
                confidence=incident.confidence,
                remediation=[step.action for step in incident.remediation][:6],
                resolved_at=incident.resolved_at.isoformat() if incident.resolved_at else "",
                opened_at=incident.opened_at.isoformat(),
                faithfulness=incident.alert.sample.rolling_faithfulness,
            )
            self.path.parent.mkdir(parents=True, exist_ok=True)
            with self.path.open("a", encoding="utf-8") as handle:
                handle.write(json.dumps(asdict(memory)) + "\n")
            return True

    def recall(self, alert: Alert, k: int = 3, min_similarity: float = 0.5) -> list[tuple[Memory, float]]:
        """The most similar resolved incidents of the same alert type, best first."""
        wanted = signature(alert)
        scored = [
            (memory, round(similarity(wanted, memory.signature), 4))
            for memory in self.entries()
            if memory.alert_type == alert.type.value
        ]
        scored = [(m, s) for m, s in scored if s >= min_similarity]
        scored.sort(key=lambda item: (-item[1], item[0].resolved_at), reverse=False)
        return scored[:k]

    def findings(self, alert: Alert, k: int = 2) -> list[str]:
        """Plain-language findings for the RCA report."""
        out = []
        for memory, score in self.recall(alert, k):
            fix = "; ".join(memory.remediation[:2]) or "see its report"
            out.append(
                f"Similar resolved incident {memory.incident_id} (similarity {score:.2f}, resolved "
                f"{memory.resolved_at[:10] or 'earlier'}): root cause was {memory.root_cause.rstrip('.')}; "
                f"it was fixed by: {fix}."
            )
        return out

    def stats(self) -> dict[str, Any]:
        entries = self.entries()
        by_type: dict[str, int] = {}
        for memory in entries:
            by_type[memory.alert_type] = by_type.get(memory.alert_type, 0) + 1
        return {"incidents": len(entries), "by_alert_type": by_type}
