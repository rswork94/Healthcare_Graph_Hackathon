"""Keyed rate limits: one token bucket per key (an API key, a tenant).

``limit_per_minute`` tokens refill evenly over a minute and the bucket holds
at most one minute's worth, so a key can burst up to its limit and then
sustains it. Buckets of idle keys are dropped beyond ``max_keys``.
"""

from __future__ import annotations

import time
from collections import OrderedDict
from collections.abc import Callable


class KeyedRateLimiter:
    def __init__(self, *, max_keys: int = 100_000, clock: Callable[[], float] = time.monotonic) -> None:
        self._buckets: OrderedDict[str, list[float]] = OrderedDict()  # key -> [tokens, updated]
        self._max_keys = max_keys
        self._clock = clock
        self.allowed = 0
        self.refused = 0

    def check(self, key: str, limit_per_minute: float, cost: float = 1.0) -> tuple[bool, float]:
        """``(allowed, retry_after_s)``. A limit of zero or less means unlimited."""
        if limit_per_minute <= 0:
            self.allowed += 1
            return True, 0.0
        now = self._clock()
        rate = limit_per_minute / 60.0
        bucket = self._buckets.get(key)
        if bucket is None:
            bucket = [float(limit_per_minute), now]
            self._buckets[key] = bucket
            while len(self._buckets) > self._max_keys:
                self._buckets.popitem(last=False)
        else:
            self._buckets.move_to_end(key)
            bucket[0] = min(float(limit_per_minute), bucket[0] + (now - bucket[1]) * rate)
            bucket[1] = now
        if bucket[0] >= cost:
            bucket[0] -= cost
            self.allowed += 1
            return True, 0.0
        self.refused += 1
        return False, (cost - bucket[0]) / rate

    def reset(self, key: str | None = None) -> None:
        if key is None:
            self._buckets.clear()
        else:
            self._buckets.pop(key, None)
