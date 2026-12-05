"""Service-level objectives, error budgets and multi-window burn-rate alerts.

Three SLOs, each a ratio of good events to all events:

- availability (99.5%): the request did not fail. Handled degradations, such
  as an extractive answer, count as good.
- latency (95%): the request finished within the P95 target (2,500 ms).
- faithfulness (95%): a model draft scored at or above the faithfulness target (0.95).

The error budget is ``1 - objective`` over the compliance period (7 days).
The burn rate of a window is its error ratio divided by the budget: 1.0 spends
the budget exactly over the period. Alerts use the multi-window, multi-burn-rate
rule of the Google SRE workbook: an alert fires only when both the long and the
short window burn above the factor, so it starts fast and stops fast.

| Long | Short | Burn factor | Severity |
|---|---|---|---|
| 1 h | 5 min | 14.4 | page |
| 6 h | 30 min | 6 | page |
| 1 day | 2 h | 3 | ticket |
| 3 days | 6 h | 1 | ticket |

``time_scale`` divides every window and the period, so a demo or a test can
see a burn in seconds (a scale of 60 turns one hour into one minute).
"""

from __future__ import annotations

import json
import math
import time
from collections import deque
from collections.abc import Callable
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any


@dataclass(frozen=True)
class Slo:
    name: str
    objective: float
    description: str
    #: The SRE alert type a burn of this SLO is raised as.
    alert_type: str

    @property
    def budget(self) -> float:
        return max(1e-9, 1.0 - self.objective)


@dataclass(frozen=True)
class BurnWindow:
    long_s: int
    short_s: int
    factor: float
    severity: str  # "page" or "ticket"

    @property
    def label(self) -> str:
        return f"{_span(self.long_s)}/{_span(self.short_s)}"


def _span(seconds: float) -> str:
    if seconds % 86400 == 0:
        return f"{int(seconds // 86400)}d"
    if seconds % 3600 == 0:
        return f"{int(seconds // 3600)}h"
    if seconds % 60 == 0:
        return f"{int(seconds // 60)}m"
    return f"{seconds:g}s"


BURN_WINDOWS = (
    BurnWindow(3600, 300, 14.4, "page"),
    BurnWindow(6 * 3600, 1800, 6.0, "page"),
    BurnWindow(24 * 3600, 2 * 3600, 3.0, "ticket"),
    BurnWindow(3 * 24 * 3600, 6 * 3600, 1.0, "ticket"),
)


@dataclass(frozen=True)
class BurnAlert:
    slo: str
    alert_type: str
    window: str
    severity: str
    factor: float
    burn_long: float
    burn_short: float
    events_short: int

    @property
    def message(self) -> str:
        return (
            f"SLO burn: {self.slo} error budget burning {self.burn_long:.1f}x over "
            f"{self.window.split('/')[0]} and {self.burn_short:.1f}x over {self.window.split('/')[1]} "
            f"(alert at {self.factor:g}x, {self.severity})"
        )


@dataclass
class _Bucket:
    start: int
    counts: dict[str, list[int]] = field(default_factory=dict)  # slo -> [good, total]


class SloTracker:
    def __init__(
        self,
        slos: list[Slo],
        *,
        period_days: float = 7.0,
        time_scale: float = 1.0,
        windows: tuple[BurnWindow, ...] = BURN_WINDOWS,
        min_events: int = 10,
        clock: Callable[[], float] = time.time,
    ) -> None:
        self.slos = {s.name: s for s in slos}
        self.time_scale = max(1e-6, time_scale)
        self.period_s = period_days * 86400 / self.time_scale
        self.windows = windows
        self.min_events = min_events
        self.bucket_s = max(1, int(60 / self.time_scale))
        self._clock = clock
        self._buckets: deque[_Bucket] = deque(maxlen=math.ceil(self.period_s / self.bucket_s) + 2)
        self.firing: list[BurnAlert] = []

    def scaled(self, seconds: float) -> float:
        return seconds / self.time_scale

    # --- events ---------------------------------------------------------------

    def _bucket(self, at: float) -> _Bucket:
        start = int(at // self.bucket_s) * self.bucket_s
        if not self._buckets or self._buckets[-1].start < start:
            self._buckets.append(_Bucket(start=start))
            return self._buckets[-1]
        for bucket in reversed(self._buckets):
            if bucket.start <= start:
                return bucket
        return self._buckets[0]

    def record(self, slo: str, good: bool, *, at: float | None = None, count: int = 1) -> None:
        if slo not in self.slos or count <= 0:
            return
        cell = self._bucket(self._clock() if at is None else at).counts.setdefault(slo, [0, 0])
        cell[0] += count if good else 0
        cell[1] += count

    def counts(self, slo: str, window_s: float, now: float | None = None) -> tuple[int, int]:
        end = self._clock() if now is None else now
        good = total = 0
        for bucket in reversed(self._buckets):
            if bucket.start + self.bucket_s <= end - window_s:
                break
            cell = bucket.counts.get(slo)
            if cell is not None and bucket.start <= end:
                good += cell[0]
                total += cell[1]
        return good, total

    def burn_rate(self, slo: str, window_s: float, now: float | None = None) -> tuple[float, int]:
        good, total = self.counts(slo, window_s, now)
        if total == 0:
            return 0.0, 0
        return ((total - good) / total) / self.slos[slo].budget, total

    # --- evaluation -------------------------------------------------------------

    def evaluate(self, now: float | None = None) -> list[BurnAlert]:
        """The burn alerts firing now: at most one per SLO, the most urgent window first."""
        alerts: list[BurnAlert] = []
        for slo in self.slos.values():
            for window in self.windows:
                burn_long, _ = self.burn_rate(slo.name, self.scaled(window.long_s), now)
                burn_short, events = self.burn_rate(slo.name, self.scaled(window.short_s), now)
                if events >= self.min_events and burn_long >= window.factor and burn_short >= window.factor:
                    alerts.append(
                        BurnAlert(
                            slo=slo.name,
                            alert_type=slo.alert_type,
                            window=window.label,
                            severity=window.severity,
                            factor=window.factor,
                            burn_long=round(burn_long, 2),
                            burn_short=round(burn_short, 2),
                            events_short=events,
                        )
                    )
                    break
        self.firing = alerts
        return alerts

    def budget(self, slo: str, now: float | None = None) -> dict[str, Any]:
        spec = self.slos[slo]
        good, total = self.counts(slo, self.period_s, now)
        sli = good / total if total else None
        spent = ((total - good) / total) / spec.budget if total else 0.0
        return {
            "objective": spec.objective,
            "description": spec.description,
            "period_s": round(self.period_s),
            "good": good,
            "total": total,
            "sli": round(sli, 5) if sli is not None else None,
            "error_budget_remaining": round(1.0 - spent, 4),
            "burn_rates": {
                w.label: {
                    "long": round(self.burn_rate(slo, self.scaled(w.long_s), now)[0], 3),
                    "short": round(self.burn_rate(slo, self.scaled(w.short_s), now)[0], 3),
                    "factor": w.factor,
                    "severity": w.severity,
                }
                for w in self.windows
            },
        }

    def describe(self, now: float | None = None) -> dict[str, Any]:
        return {
            "time_scale": self.time_scale,
            "slos": {name: self.budget(name, now) for name in self.slos},
            "firing": [a.__dict__ | {"message": a.message} for a in self.firing],
        }

    def prometheus(self, now: float | None = None) -> list[str]:
        lines = [
            "# HELP hcgraph_slo_objective Target ratio of good events.",
            "# TYPE hcgraph_slo_objective gauge",
        ]
        lines += [f'hcgraph_slo_objective{{slo="{n}"}} {s.objective}' for n, s in self.slos.items()]
        lines += [
            "# HELP hcgraph_slo_error_budget_remaining Share of the error budget left (can go negative).",
            "# TYPE hcgraph_slo_error_budget_remaining gauge",
        ]
        budgets = {n: self.budget(n, now) for n in self.slos}
        lines += [
            f'hcgraph_slo_error_budget_remaining{{slo="{n}"}} {b["error_budget_remaining"]}'
            for n, b in budgets.items()
        ]
        lines += [
            "# HELP hcgraph_slo_burn_rate Error-budget burn rate over a window (1.0 spends the budget "
            "exactly over the period).",
            "# TYPE hcgraph_slo_burn_rate gauge",
        ]
        seen: set[tuple[str, float]] = set()
        for name in self.slos:
            for w in self.windows:
                for span in (w.long_s, w.short_s):
                    if (name, span) in seen:
                        continue
                    seen.add((name, span))
                    rate, _ = self.burn_rate(name, self.scaled(span), now)
                    lines.append(f'hcgraph_slo_burn_rate{{slo="{name}",window="{_span(span)}"}} {rate:.4f}')
        lines += [
            "# HELP hcgraph_slo_burn_alert A multi-window burn-rate alert is firing (1) or not (0).",
            "# TYPE hcgraph_slo_burn_alert gauge",
        ]
        firing = {(a.slo, a.severity) for a in self.firing}
        for name in self.slos:
            for severity in ("page", "ticket"):
                value = 1 if (name, severity) in firing else 0
                lines.append(f'hcgraph_slo_burn_alert{{slo="{name}",severity="{severity}"}} {value}')
        return lines

    # --- persistence --------------------------------------------------------------

    def save(self, path: Path) -> None:
        path.parent.mkdir(parents=True, exist_ok=True)
        payload = {
            "bucket_s": self.bucket_s,
            "buckets": [{"start": b.start, "counts": b.counts} for b in self._buckets if b.counts],
        }
        tmp = path.with_suffix(".tmp")
        tmp.write_text(json.dumps(payload), encoding="utf-8")
        tmp.replace(path)

    def load(self, path: Path) -> int:
        """Restore the counters written by ``save`` (same bucket size only). Returns buckets loaded."""
        if not path.exists():
            return 0
        try:
            payload = json.loads(path.read_text(encoding="utf-8"))
        except (OSError, ValueError):
            return 0
        if payload.get("bucket_s") != self.bucket_s:
            return 0
        horizon = self._clock() - self.period_s
        loaded = 0
        for item in payload.get("buckets", []):
            if item["start"] < horizon:
                continue
            bucket = self._bucket(float(item["start"]))
            for name, (good, total) in item["counts"].items():
                if name in self.slos:
                    cell = bucket.counts.setdefault(name, [0, 0])
                    cell[0] += int(good)
                    cell[1] += int(total)
            loaded += 1
        return loaded


def default_slos(availability: float, latency: float, faithfulness: float, p95_ms: float) -> list[Slo]:
    return [
        Slo(
            "availability",
            availability,
            "requests that did not fail (handled degradations count as good)",
            "error_rate",
        ),
        Slo("latency", latency, f"requests answered within {p95_ms:.0f} ms", "latency_spike"),
        Slo(
            "faithfulness",
            faithfulness,
            "model drafts at or above the faithfulness target",
            "low_faithfulness",
        ),
    ]
