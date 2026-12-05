"""Single-flight: identical concurrent work runs once; the other callers wait for its result.

Used for identical concurrent cache misses (an expiry storm or a burst of the
same question): one leader computes, followers wait on the leader's future and
then read what it stored.
"""

from __future__ import annotations

import asyncio
from collections.abc import Awaitable, Callable
from typing import Any


class SingleFlight[T]:
    def __init__(self) -> None:
        self._flights: dict[str, asyncio.Future[Any]] = {}
        self.leaders = 0
        self.joined = 0

    def in_flight(self, key: str) -> bool:
        return key in self._flights

    async def do(self, key: str, fn: Callable[[], Awaitable[T]]) -> tuple[T, bool]:
        """``(result, shared)``. ``shared`` is true for a follower that reused a leader's result."""
        existing = self._flights.get(key)
        if existing is not None:
            self.joined += 1
            try:
                return await asyncio.shield(existing), True
            except asyncio.CancelledError:
                if not existing.cancelled():
                    raise  # this caller was cancelled
            return await fn(), False  # the leader's client went away: do the work here
        future: asyncio.Future[Any] = asyncio.get_running_loop().create_future()
        self._flights[key] = future
        self.leaders += 1
        try:
            result = await fn()
        except BaseException as exc:
            if not future.done():
                if isinstance(exc, asyncio.CancelledError):
                    future.cancel()
                else:
                    future.set_exception(exc)
                    future.exception()  # mark retrieved: followers may not exist
            raise
        else:
            future.set_result(result)
            return result, False
        finally:
            self._flights.pop(key, None)

    # --- leader / follower, for work that spans several steps --------------------------

    def lead(self, key: str) -> bool:
        """Become the leader for ``key`` unless someone already is. Call ``finish`` when done."""
        if key in self._flights:
            return False
        self._flights[key] = asyncio.get_running_loop().create_future()
        self.leaders += 1
        return True

    async def wait(self, key: str, timeout_s: float) -> bool:
        """Follower: wait for the leader of ``key`` to finish. False on timeout or no leader."""
        future = self._flights.get(key)
        if future is None:
            return False
        self.joined += 1
        try:
            await asyncio.wait_for(asyncio.shield(future), timeout=timeout_s)
        except TimeoutError:
            return False
        except asyncio.CancelledError:
            if future.cancelled():  # the leader was cancelled, not this caller
                return False
            raise
        except Exception:
            return False
        return True

    def finish(self, key: str) -> None:
        future = self._flights.pop(key, None)
        if future is not None and not future.done():
            future.set_result(None)

    def stats(self) -> dict[str, int]:
        return {"in_flight": len(self._flights), "leaders": self.leaders, "joined": self.joined}
