"""SRE, incident and RCA records."""

from __future__ import annotations

from datetime import datetime
from enum import StrEnum

from pydantic import Field

from hcgraph.schemas.common import Record, utcnow


class BreakerState(StrEnum):
    """The degrade ladder: normal -> elevated -> open."""

    NORMAL = "normal"
    ELEVATED = "elevated"
    OPEN = "open"


class AlertType(StrEnum):
    LATENCY_SPIKE = "latency_spike"
    LLM_RATE_LIMIT = "llm_rate_limit"
    COSMOS_THROTTLE = "cosmos_throttle"
    MCP_TIMEOUT = "mcp_timeout"
    ERROR_RATE = "error_rate"
    LOW_FAITHFULNESS = "low_faithfulness"


class IncidentStatus(StrEnum):
    OPEN = "open"
    MITIGATED = "mitigated"
    RESOLVED = "resolved"
    REVIEWED = "reviewed"


class SreState(Record):
    """Shared across workers (Redis); read by ``sre_gate`` on every request."""

    state: BreakerState = BreakerState.NORMAL
    effective_max_hops: int = Field(default=2, ge=1, le=3)
    model: str = ""
    deadline_ms: int | None = None
    since: datetime = Field(default_factory=utcnow)
    reason: str = ""


class HealthSample(Record):
    """What ``sre_health_check`` computes on each tick."""

    window_s: int
    requests: int = 0
    p95_ms: float = 0.0
    p95_by_stage_ms: dict[str, float] = Field(default_factory=dict)
    error_rate: float = 0.0
    llm_429s: int = 0
    cosmos_throttles: int = 0
    cosmos_ru_charge: float = 0.0
    mcp_timeouts: int = 0
    in_flight: int = 0
    cache_hit_ratio: float = 0.0
    rolling_faithfulness: float | None = None
    citation_coverage: float | None = None


class Alert(Record):
    alert_id: str
    type: AlertType
    raised_at: datetime = Field(default_factory=utcnow)
    severity: str = "warning"
    message: str
    sample: HealthSample


class RemediationStep(Record):
    kind: str  # "immediate" | "preventive"
    action: str
    #: Risky actions (flush cache, roll back graph, change routing) need human approval.
    requires_approval: bool = False
    done: bool = False


class Incident(Record):
    incident_id: str
    alert: Alert
    status: IncidentStatus = IncidentStatus.OPEN
    opened_at: datetime = Field(default_factory=utcnow)
    mitigated_at: datetime | None = None
    resolved_at: datetime | None = None
    root_cause: str = ""
    confidence: float = Field(default=0.0, ge=0.0, le=1.0)
    remediation: list[RemediationStep] = Field(default_factory=list)
    report_markdown: str = ""
    trace_ids: list[str] = Field(default_factory=list)
