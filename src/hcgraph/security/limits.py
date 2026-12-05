"""Request limits: per-key and per-tenant rate limits, daily quotas, budgets, repeated-attack throttling.

Checked once per query request, after authentication and before any work:

1. **Repeated attacks.** A key whose requests the guard blocked
   ``attack_flag_threshold`` times within ``attack_window_s`` is flagged (audit
   entry, event, webhook) and throttled to ``attack_throttle_per_minute`` for
   ``attack_cooldown_s``. This applies in every load profile.
2. **Per-key rate limit**: the key's own ``rate_limit_per_minute``, else the default.
3. **Per-tenant rate limit**: the tenant registry's, else the default.
4. **Daily request quota** per tenant (UTC day).

``HCGRAPH_LOAD_PROFILE=load_test`` skips 2 to 4, so a 1,000-VU run from a few
demo keys measures the SRE ladder and load shedding rather than the limiter.
The budget check (extractive-only past the daily LLM budget) is in the query
graph, not here: an over-budget tenant still gets answers.
"""

from __future__ import annotations

import time
from collections import Counter, deque
from collections.abc import Callable
from dataclasses import dataclass
from typing import TYPE_CHECKING, Any

from hcgraph.reliability.ratelimit import KeyedRateLimiter
from hcgraph.security.metering import TenantMeter, seconds_to_midnight
from hcgraph.security.tenants import TenantRegistry

if TYPE_CHECKING:
    from hcgraph.config import Settings


@dataclass(frozen=True)
class LimitDecision:
    allowed: bool
    scope: str = ""  # "key", "tenant", "quota", "attack"
    retry_after_s: float = 0.0
    detail: str = ""


class AttackTracker:
    def __init__(
        self,
        *,
        threshold: int,
        window_s: float,
        cooldown_s: float,
        clock: Callable[[], float] = time.monotonic,
    ) -> None:
        self.threshold = threshold
        self.window_s = window_s
        self.cooldown_s = cooldown_s
        self._clock = clock
        self._blocks: dict[str, deque[float]] = {}
        self._throttled_until: dict[str, float] = {}
        self._flags: dict[str, dict[str, Any]] = {}

    def record_block(self, key_id: str, category: str) -> bool:
        """Count one blocked attempt. True when this attempt flags (or re-flags) the key."""
        now = self._clock()
        attempts = self._blocks.setdefault(key_id, deque(maxlen=max(50, self.threshold * 4)))
        attempts.append(now)
        while attempts and attempts[0] < now - self.window_s:
            attempts.popleft()
        if len(attempts) < self.threshold or self.throttled(key_id):
            return False
        self._throttled_until[key_id] = now + self.cooldown_s
        flag = self._flags.setdefault(key_id, {"key_id": key_id, "times_flagged": 0, "categories": Counter()})
        flag["times_flagged"] += 1
        flag["categories"][category] += 1
        flag["last_flagged"] = time.time()
        flag["blocks_in_window"] = len(attempts)
        return True

    def throttled(self, key_id: str) -> bool:
        until = self._throttled_until.get(key_id)
        if until is None:
            return False
        if until <= self._clock():
            self._throttled_until.pop(key_id, None)
            return False
        return True

    def clear(self, key_id: str) -> None:
        self._throttled_until.pop(key_id, None)
        self._blocks.pop(key_id, None)

    def flagged(self) -> list[dict[str, Any]]:
        return [
            {
                **{k: v for k, v in flag.items() if k != "categories"},
                "categories": dict(flag["categories"]),
                "throttled": self.throttled(key_id),
            }
            for key_id, flag in self._flags.items()
        ]


class RequestLimiter:
    def __init__(
        self,
        settings: Settings,
        tenants: TenantRegistry,
        meter: TenantMeter,
        *,
        clock: Callable[[], float] = time.monotonic,
    ) -> None:
        self.settings = settings
        self.tenants = tenants
        self.meter = meter
        self._keys = KeyedRateLimiter(clock=clock)
        self._tenants = KeyedRateLimiter(clock=clock)
        self.attacks = AttackTracker(
            threshold=settings.attack_flag_threshold,
            window_s=settings.attack_window_s,
            cooldown_s=settings.attack_cooldown_s,
            clock=clock,
        )
        self.refused: Counter[str] = Counter()

    @property
    def load_test(self) -> bool:
        return self.settings.load_profile == "load_test"

    def tenant_limits(self, tenant: str) -> dict[str, Any]:
        record = self.tenants.get(tenant)
        s = self.settings

        def pick(value: Any, default: Any) -> Any:
            return default if value is None else value

        return {
            "rate_limit_per_minute": pick(
                record.rate_limit_per_minute if record else None, s.rate_limit_per_tenant_per_minute
            ),
            "daily_request_quota": pick(
                record.daily_request_quota if record else None, s.tenant_daily_request_quota
            ),
            "budget_usd_per_day": pick(
                record.budget_usd_per_day if record else None, s.tenant_budget_usd_per_day
            ),
            "status": record.status if record else "active",
        }

    def budget(self, tenant: str) -> tuple[float, float, bool]:
        """``(spent today, budget, exhausted)``. A budget of 0 means no model calls at all."""
        budget = float(self.tenant_limits(tenant)["budget_usd_per_day"])
        spent = self.meter.spent_today(tenant)
        return spent, budget, spent >= budget

    def check(self, key_id: str, tenant: str, key_limit_per_minute: int | None) -> LimitDecision:
        if self.attacks.throttled(key_id):
            allowed, retry = self._keys.check(f"attack:{key_id}", self.settings.attack_throttle_per_minute)
            if not allowed:
                return self._refuse(
                    "attack", retry, "this key is throttled after repeated blocked requests; try again later"
                )
        if self.load_test:
            return LimitDecision(True)
        limit = (
            key_limit_per_minute
            if key_limit_per_minute is not None
            else self.settings.rate_limit_per_key_per_minute
        )
        allowed, retry = self._keys.check(key_id, limit)
        if not allowed:
            return self._refuse("key", retry, f"rate limit of {limit} requests per minute for this key")
        limits = self.tenant_limits(tenant)
        allowed, retry = self._tenants.check(tenant, limits["rate_limit_per_minute"])
        if not allowed:
            return self._refuse(
                "tenant",
                retry,
                f"rate limit of {limits['rate_limit_per_minute']} requests per minute for the tenant",
            )
        quota = int(limits["daily_request_quota"])
        if quota and self.meter.requests_today(tenant) >= quota:
            return self._refuse(
                "quota",
                seconds_to_midnight(),
                f"daily request quota of {quota} reached; it resets at 00:00 UTC",
            )
        return LimitDecision(True)

    def _refuse(self, scope: str, retry_after_s: float, detail: str) -> LimitDecision:
        self.refused[scope] += 1
        return LimitDecision(False, scope, max(1.0, retry_after_s), detail)

    def describe(self) -> dict[str, Any]:
        return {
            "load_profile": self.settings.load_profile,
            "defaults": {
                "per_key_per_minute": self.settings.rate_limit_per_key_per_minute,
                "per_tenant_per_minute": self.settings.rate_limit_per_tenant_per_minute,
                "daily_request_quota": self.settings.tenant_daily_request_quota,
                "budget_usd_per_day": self.settings.tenant_budget_usd_per_day,
            },
            "refused": dict(self.refused),
            "flagged_keys": self.attacks.flagged(),
        }
