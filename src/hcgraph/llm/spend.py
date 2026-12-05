"""A file-backed ledger of LLM spend with a rolling one-hour cap.

Every paid call is appended here with its measured cost, so the hourly cap
(``llm_budget_usd_per_hour``) holds across processes and across a resumed
ingest. A batch job asks ``wait_for_room`` before each call and sleeps when the
last hour is full; it never raises the cap. The admission bucket of the query
path (M3) reads the same ledger.
"""

from __future__ import annotations

import asyncio
import json
import time
from collections.abc import Callable
from pathlib import Path

WINDOW_S = 3600.0


class SpendLedger:
    def __init__(self, path: Path, cap_usd_per_hour: float, clock: Callable[[], float] = time.time) -> None:
        self._path = path
        self._cap = cap_usd_per_hour
        self._clock = clock
        self._entries: list[tuple[float, float]] = []
        self._total = 0.0
        if path.exists():
            for line in path.read_text(encoding="utf-8").splitlines():
                try:
                    row = json.loads(line)
                    self._entries.append((float(row["ts"]), float(row["usd"])))
                except (ValueError, KeyError, TypeError):
                    continue  # a torn last line after a crash is ignored

    @property
    def cap_usd_per_hour(self) -> float:
        return self._cap

    @property
    def session_usd(self) -> float:
        """Spend recorded by this process."""
        return self._total

    def last_hour_usd(self) -> float:
        cutoff = self._clock() - WINDOW_S
        return sum(usd for ts, usd in self._entries if ts >= cutoff)

    def record(self, usd: float, *, model: str, purpose: str) -> None:
        now = self._clock()
        self._entries.append((now, usd))
        self._total += usd
        self._path.parent.mkdir(parents=True, exist_ok=True)
        with self._path.open("a", encoding="utf-8") as handle:
            handle.write(
                json.dumps({"ts": now, "usd": round(usd, 6), "model": model, "purpose": purpose}) + "\n"
            )

    def seconds_until_room(self, next_call_usd: float) -> float:
        """0 when a call of this size fits in the last hour; else how long until enough spend ages out."""
        used = self.last_hour_usd()
        if used + next_call_usd <= self._cap:
            return 0.0
        cutoff = self._clock() - WINDOW_S
        freed = 0.0
        for ts, usd in sorted(e for e in self._entries if e[0] >= cutoff):
            freed += usd
            if used - freed + next_call_usd <= self._cap:
                return max(1.0, ts + WINDOW_S - self._clock())
        return WINDOW_S

    async def wait_for_room(
        self, next_call_usd: float, on_wait: Callable[[float], None] | None = None
    ) -> None:
        if next_call_usd > self._cap:
            # Waiting cannot help: no hour has room for this call. The cap is never raised here.
            raise ValueError(
                f"one call is estimated at USD {next_call_usd:.2f}, "
                f"above the hourly cap of USD {self._cap:.2f}"
            )
        while True:
            delay = self.seconds_until_room(next_call_usd)
            if delay <= 0:
                return
            if on_wait is not None:
                on_wait(delay)
            await asyncio.sleep(min(delay, 60.0))
