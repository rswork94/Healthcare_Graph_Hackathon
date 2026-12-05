"""Per-tenant metering: requests, model calls, tokens and estimated cost per UTC day.

The meter feeds three things: the daily request quota, the daily LLM budget
(past it the tenant gets extractive answers only, with a clear message), and
the usage view operators read. Counters live in memory and are written to
``var/metering/usage.json`` on every SRE tick and at shutdown, so a restart
keeps the day's totals. Only tenant IDs and numbers are stored.
"""

from __future__ import annotations

import json
import time
from collections.abc import Callable
from datetime import UTC, datetime, timedelta
from pathlib import Path
from typing import Any

_FIELDS = ("requests", "llm_calls", "input_tokens", "output_tokens", "usd")


def utc_day(at: float | None = None) -> str:
    return datetime.fromtimestamp(time.time() if at is None else at, UTC).strftime("%Y-%m-%d")


def seconds_to_midnight(at: float | None = None) -> float:
    now = datetime.fromtimestamp(time.time() if at is None else at, UTC)
    midnight = (now + timedelta(days=1)).replace(hour=0, minute=0, second=0, microsecond=0)
    return (midnight - now).total_seconds()


class TenantMeter:
    def __init__(
        self, path: Path | None, *, keep_days: int = 400, clock: Callable[[], float] = time.time
    ) -> None:
        self.path = path
        self.keep_days = keep_days
        self._clock = clock
        self._days: dict[str, dict[str, dict[str, float]]] = {}
        self._dirty = False
        self.load()

    def _cell(self, tenant: str, day: str | None = None) -> dict[str, float]:
        bucket = self._days.setdefault(day or utc_day(self._clock()), {})
        return bucket.setdefault(tenant, dict.fromkeys(_FIELDS, 0.0))

    def count_request(self, tenant: str) -> None:
        self._cell(tenant)["requests"] += 1
        self._dirty = True

    def record(
        self, tenant: str, *, usd: float = 0.0, input_tokens: int = 0, output_tokens: int = 0, llm_call: bool
    ) -> None:
        cell = self._cell(tenant)
        cell["usd"] += max(0.0, usd)
        cell["input_tokens"] += input_tokens
        cell["output_tokens"] += output_tokens
        cell["llm_calls"] += 1 if llm_call else 0
        self._dirty = True

    def today(self, tenant: str) -> dict[str, float]:
        return dict(self._days.get(utc_day(self._clock()), {}).get(tenant, dict.fromkeys(_FIELDS, 0.0)))

    def spent_today(self, tenant: str) -> float:
        return float(self.today(tenant)["usd"])

    def requests_today(self, tenant: str) -> int:
        return int(self.today(tenant)["requests"])

    def usage(self, days: int = 7, tenant: str | None = None) -> dict[str, dict[str, dict[str, float]]]:
        """``day -> tenant -> counters`` for the last ``days`` days, newest first."""
        chosen = sorted(self._days, reverse=True)[:days]
        return {
            day: {
                t: {k: round(v, 6) for k, v in c.items()}
                for t, c in self._days[day].items()
                if tenant is None or t == tenant
            }
            for day in chosen
        }

    def forget(self, tenant: str) -> None:
        """Offboarding: drop a tenant's counters."""
        for bucket in self._days.values():
            bucket.pop(tenant, None)
        self._dirty = True

    def flush(self) -> None:
        if self.path is None or not self._dirty:
            return
        horizon = utc_day(self._clock() - self.keep_days * 86400)
        self._days = {d: v for d, v in self._days.items() if d >= horizon}
        self.path.parent.mkdir(parents=True, exist_ok=True)
        tmp = self.path.with_suffix(".tmp")
        tmp.write_text(json.dumps({"days": self._days}, sort_keys=True), encoding="utf-8")
        tmp.replace(self.path)
        self._dirty = False

    def load(self) -> None:
        if self.path is None or not self.path.exists():
            return
        try:
            data: dict[str, Any] = json.loads(self.path.read_text(encoding="utf-8"))
        except (OSError, ValueError):
            return
        for day, tenants in (data.get("days") or {}).items():
            for tenant, counters in tenants.items():
                cell = self._cell(tenant, day)
                for name in _FIELDS:
                    cell[name] += float(counters.get(name, 0.0))
