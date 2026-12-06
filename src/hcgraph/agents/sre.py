"""The SRE agent: health checks over the rollups, the degrade ladder, and incidents.

Ladder:
- **normal**: the selected model (Claude Sonnet 5.5 by default), the configured ``max_hops``, no deadline.
- **elevated**: ``max_hops`` 1, Claude Haiku 5.5, a 1.8 s deadline (a late answer still fills the cache).
- **open**: no model call; a deterministic extractive answer built from the pruned triples, with citations.

Any alert moves the ladder up one step; a critical one, or an alert that
persists while elevated, opens the breaker. After ``recover_ticks`` healthy
ticks it steps down one level, so recovery is gradual and a fault that is still
there sends it straight back up. A low-faithfulness alert opens an incident
and an RCA but does not move the ladder: fewer hops would not fix it.
"""

from __future__ import annotations

import time
import uuid
from collections import deque
from collections.abc import Callable, Sequence
from dataclasses import dataclass
from datetime import UTC, datetime
from typing import Any

from hcgraph.config import Hyperparameters, Settings
from hcgraph.schemas import Alert, AlertType, BreakerState, HealthSample, Incident, IncidentStatus, SreState

_ORDER = [BreakerState.NORMAL, BreakerState.ELEVATED, BreakerState.OPEN]


@dataclass(frozen=True)
class Thresholds:
    p95_ms: float = 2500.0
    min_requests: int = 5
    #: Latency degrades the ladder only under load: a few slow live answers in a quiet minute
    #: are the model's speed, and fewer hops or the fallback model would only make them worse.
    latency_min_requests: int = 30
    llm_429s: int = 3
    cosmos_throttles: int = 3
    mcp_timeouts: int = 3
    error_rate: float = 0.05
    faithfulness: float = 0.95
    critical_429s: int = 10
    critical_error_rate: float = 0.25
    critical_timeouts: int = 10


class SreController:
    def __init__(self, settings: Settings, hyperparameters: Hyperparameters, recover_ticks: int = 3) -> None:
        self.settings = settings
        self.hyperparameters = hyperparameters
        self.thresholds = Thresholds(p95_ms=settings.p95_target_ms, faithfulness=settings.faithfulness_target)
        self.recover_ticks = recover_ticks
        #: The model a role uses now (the engine points this at its router; the console can switch it).
        self.model_for: Callable[[str], str] = lambda role: (
            settings.llm_primary_model if role == "primary" else settings.llm_fallback_model
        )
        self.state = self._state_for(BreakerState.NORMAL, "start")
        self.healthy_ticks = 0
        self.persisting_ticks = 0
        self.transitions: deque[dict[str, Any]] = deque(maxlen=200)
        self.last_sample: HealthSample | None = None
        self.last_alerts: list[Alert] = []
        self.ticks = 0
        #: ``(level, monotonic deadline)`` while an approved routing change holds the ladder.
        self.pinned: tuple[BreakerState, float] | None = None
        #: A demo drill (faults injected by synthetic traffic): until when its faults last, and
        #: the latest moment it can still be holding the ladder up.
        self.drill_fault_until = 0.0
        self.drill_until = 0.0

    def _state_for(self, level: BreakerState, reason: str) -> SreState:
        hops = self.hyperparameters.max_hops
        if level is BreakerState.NORMAL:
            return SreState(
                state=level, effective_max_hops=hops, model=self.model_for("primary"), reason=reason
            )
        if level is BreakerState.ELEVATED:
            return SreState(
                state=level,
                effective_max_hops=1,
                model=self.model_for("fallback"),
                deadline_ms=self.settings.elevated_deadline_ms,
                reason=reason,
            )
        return SreState(state=level, effective_max_hops=1, model="", reason=reason)

    def refresh_model(self) -> None:
        """The selected model changed: show it on the current level (the level and its age stay)."""
        level = self.state.state
        role = "primary" if level is BreakerState.NORMAL else "fallback"
        model = "" if level is BreakerState.OPEN else self.model_for(role)
        self.state = self.state.model_copy(update={"model": model})

    def set_level(self, level: BreakerState, reason: str) -> SreState:
        previous = self.state.state
        if level is not previous:
            self.state = self._state_for(level, reason)
            self.transitions.append(
                {
                    "at": datetime.now(UTC).isoformat(),
                    "from": previous.value,
                    "to": level.value,
                    "reason": reason,
                }
            )
        return self.state

    # --- demo drills -----------------------------------------------------------------

    def start_drill(self, fault_s: float, recovery_s: float = 240.0) -> None:
        """Synthetic traffic injected a fault: whatever the ladder does until it has recovered
        is the drill's, and real requests are answered as if it were normal."""
        now = time.monotonic()
        self.drill_fault_until = max(self.drill_fault_until, now + fault_s)
        self.drill_until = max(self.drill_until, self.drill_fault_until + recovery_s)

    def drill_active(self) -> bool:
        now = time.monotonic()
        if now >= self.drill_until:
            return False
        return now < self.drill_fault_until or self.state.state is not BreakerState.NORMAL

    def state_for_request(self, synthetic: bool) -> SreState:
        """The ladder as one request sees it: a drill degrades synthetic traffic only."""
        if synthetic or self.state.state is BreakerState.NORMAL or not self.drill_active():
            return self.state
        return self._state_for(BreakerState.NORMAL, "a demo drill is degrading synthetic traffic only")

    def update_hyperparameters(self, hyperparameters: Hyperparameters) -> None:
        self.hyperparameters = hyperparameters
        if self.state.state is BreakerState.NORMAL:
            self.state = self._state_for(BreakerState.NORMAL, "configuration changed")

    # --- health -------------------------------------------------------------------

    def alerts_for(self, sample: HealthSample) -> tuple[list[Alert], bool]:
        t = self.thresholds
        alerts: list[Alert] = []
        critical = False

        def raise_alert(kind: AlertType, message: str, severity: str = "warning") -> None:
            alerts.append(
                Alert(
                    alert_id=f"alt-{uuid.uuid4().hex[:10]}",
                    type=kind,
                    severity=severity,
                    message=message,
                    sample=sample,
                )
            )

        if sample.requests >= t.latency_min_requests and sample.p95_ms > t.p95_ms:
            severe = sample.p95_ms > 2 * t.p95_ms
            critical |= severe
            raise_alert(
                AlertType.LATENCY_SPIKE,
                f"P95 {sample.p95_ms:.0f} ms over {sample.window_s} s exceeds the {t.p95_ms:.0f} ms target",
                "critical" if severe else "warning",
            )
        if sample.llm_429s >= t.llm_429s:
            severe = sample.llm_429s >= t.critical_429s
            critical |= severe
            raise_alert(
                AlertType.LLM_RATE_LIMIT,
                f"{sample.llm_429s} LLM rate-limit responses (HTTP 429) in {sample.window_s} s",
                "critical" if severe else "warning",
            )
        if sample.cosmos_throttles >= t.cosmos_throttles:
            raise_alert(
                AlertType.COSMOS_THROTTLE,
                f"{sample.cosmos_throttles} graph-store throttling responses "
                f"(HTTP 429) in {sample.window_s} s",
            )
        if sample.mcp_timeouts >= t.mcp_timeouts:
            severe = sample.mcp_timeouts >= t.critical_timeouts
            critical |= severe
            raise_alert(
                AlertType.MCP_TIMEOUT,
                f"{sample.mcp_timeouts} MCP tool calls timed out in {sample.window_s} s",
                "critical" if severe else "warning",
            )
        if sample.requests >= 2 * t.min_requests and sample.error_rate > t.error_rate:
            severe = sample.error_rate > t.critical_error_rate
            critical |= severe
            raise_alert(
                AlertType.ERROR_RATE,
                f"error rate {sample.error_rate:.1%} over {sample.requests} requests",
                "critical" if severe else "warning",
            )
        if (
            sample.rolling_faithfulness is not None
            and sample.requests >= 3
            and sample.rolling_faithfulness < t.faithfulness
        ):
            raise_alert(
                AlertType.LOW_FAITHFULNESS,
                f"rolling faithfulness {sample.rolling_faithfulness:.3f} is "
                f"below the {t.faithfulness:.2f} target",
            )
        return alerts, critical

    def pin(self, level: BreakerState, duration_s: float, reason: str) -> SreState:
        """Hold the ladder at ``level`` or above for ``duration_s`` (an approved routing change)."""
        self.pinned = (level, time.monotonic() + max(1.0, duration_s))
        return self.set_level(max(level, self.state.state, key=_ORDER.index), f"pinned: {reason}")

    def _pinned_level(self) -> BreakerState | None:
        if self.pinned is None:
            return None
        level, until = self.pinned
        if time.monotonic() >= until:
            self.pinned = None
            return None
        return level

    def tick(
        self, sample: HealthSample, extra_alerts: Sequence[Alert] = ()
    ) -> tuple[list[Alert], str | None]:
        """Evaluate one health sample. Returns the alerts and the ladder transition, if any.

        ``extra_alerts`` come from the SLO burn-rate check and the dependency breakers. An
        alert of severity ``info`` (a slow, ticket-level burn) opens an incident but does not
        move the ladder; neither does a low-faithfulness alert.
        """
        self.ticks += 1
        self.last_sample = sample
        alerts, critical = self.alerts_for(sample)
        alerts = [*alerts, *extra_alerts]
        self.last_alerts = alerts
        ladder_alerts = [
            a for a in alerts if a.type is not AlertType.LOW_FAITHFULNESS and a.severity != "info"
        ]
        before = self.state.state
        pinned = self._pinned_level()
        if pinned is not None and not ladder_alerts:
            self.healthy_ticks = 0
            return alerts, None
        if ladder_alerts:
            self.healthy_ticks = 0
            reason = "; ".join(a.message for a in ladder_alerts)
            if critical or (before is BreakerState.ELEVATED and self.persisting_ticks >= 2):
                self.set_level(BreakerState.OPEN, reason)
            elif before is BreakerState.NORMAL:
                self.set_level(BreakerState.ELEVATED, reason)
            self.persisting_ticks = self.persisting_ticks + 1 if before is not BreakerState.NORMAL else 0
        else:
            self.persisting_ticks = 0
            self.healthy_ticks += 1
            if before is not BreakerState.NORMAL and self.healthy_ticks >= self.recover_ticks:
                self.healthy_ticks = 0
                self.set_level(
                    _ORDER[_ORDER.index(before) - 1],
                    f"recovered: no alerts for {self.recover_ticks} health checks",
                )
        after = self.state.state
        return alerts, None if after is before else f"{before.value}->{after.value}"

    def describe(self) -> dict[str, Any]:
        return {
            "state": self.state.model_dump(mode="json"),
            "ticks": self.ticks,
            "healthy_ticks": self.healthy_ticks,
            "last_sample": self.last_sample.model_dump(mode="json") if self.last_sample else None,
            "last_alerts": [a.model_dump(mode="json", exclude={"sample"}) for a in self.last_alerts],
            "transitions": list(self.transitions)[-20:],
            "drill": (
                {"remaining_s": round(max(0.0, self.drill_fault_until - time.monotonic()), 1)}
                if self.drill_active()
                else None
            ),
            "pinned": (
                {"level": self.pinned[0].value, "remaining_s": round(self.pinned[1] - time.monotonic(), 1)}
                if self._pinned_level() is not None and self.pinned is not None
                else None
            ),
        }


def new_incident(alert: Alert) -> Incident:
    return Incident(
        incident_id=f"inc-{datetime.now(UTC):%Y%m%d%H%M%S}-{uuid.uuid4().hex[:6]}",
        alert=alert,
        status=IncidentStatus.OPEN,
    )
