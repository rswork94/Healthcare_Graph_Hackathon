"""The Observability agent: turns each finished query into a trace and keeps it, off the hot path.

- Rollups are updated synchronously (a few counter increments), so the SRE agent
  sees the request on its next tick.
- Full traces go through a bounded queue to a background writer. Below
  ``trace_full_below_rps`` every trace is kept; above it a sample is kept, plus
  every trace with an error or a non-cache answer mode. A full queue drops the
  trace and counts the drop; it never blocks a request.
- The last responses are kept for the DAG replay view.
- The trace sink is the ``telemetry_sink`` dependency (M11). When a write fails
  or its breaker is open, the batch is **buffered to disk** under
  ``var/telemetry/spool/`` and replayed, oldest first, once a write succeeds
  again. Rollups never depend on the sink, so the SRE agent keeps seeing traffic.
"""

from __future__ import annotations

import asyncio
import contextlib
import functools
import logging
import random
import time
from collections import OrderedDict
from collections.abc import Sequence
from pathlib import Path
from typing import Any

from hcgraph.config import Settings
from hcgraph.logsetup import log
from hcgraph.reliability.dependency import Dependency
from hcgraph.schemas import QueryResponse, QueryTrace
from hcgraph.storage.faults import FaultInjector, FaultKind, InjectedFaultError
from hcgraph.storage.telemetry import LocalTelemetryStore

logger = logging.getLogger(__name__)


class ObservabilityAgent:
    def __init__(
        self,
        telemetry: LocalTelemetryStore,
        settings: Settings,
        keep_responses: int = 3000,
        *,
        dependency: Dependency | None = None,
        faults: FaultInjector | None = None,
        spool_dir: Path | None = None,
    ) -> None:
        self.telemetry = telemetry
        self.settings = settings
        self.dependency = dependency
        self.faults = faults
        self.spool_dir = spool_dir or settings.var_dir / "telemetry" / "spool"
        self.spooled = 0
        self.replayed = 0
        self._spool_seq = 0
        self.queue: asyncio.Queue[QueryTrace] = asyncio.Queue(maxsize=20_000)
        self.responses: OrderedDict[str, dict[str, Any]] = OrderedDict()
        self.keep_responses = keep_responses
        self.dropped = 0
        self.sampled_out = 0
        self.written = 0
        self.in_flight = 0
        self._random = random.Random(5)  # noqa: S311 - sampling, not security
        self._task: asyncio.Task[None] | None = None
        self._writing = False

    def record(
        self, trace: QueryTrace, response: QueryResponse | None = None, extra: dict[str, Any] | None = None
    ) -> None:
        self.telemetry.rollups.add(trace, in_flight=self.in_flight)
        if response is not None:
            entry = {
                "response": response.model_dump(mode="json"),
                "query_scrubbed": trace.query_scrubbed,
                "hospital_tenant_id": trace.hospital_tenant_id,
                **(extra or {}),
            }
            self.responses[trace.trace_id] = entry
            while len(self.responses) > self.keep_responses:
                self.responses.popitem(last=False)
        if not self._keep(trace):
            self.sampled_out += 1
            return
        try:
            self.queue.put_nowait(trace)
        except asyncio.QueueFull:
            self.dropped += 1

    def _keep(self, trace: QueryTrace) -> bool:
        if trace.errors or trace.answer_mode.value not in {"cache_exact", "cache_semantic"}:
            return True
        rate = self.telemetry.rollups.summary(10)["throughput_rps"]
        if rate < self.settings.trace_full_below_rps:
            return True
        return self._random.random() < self.settings.trace_sample_rate

    def response(self, trace_id: str) -> dict[str, Any] | None:
        return self.responses.get(trace_id)

    async def _sink(self, batch: Sequence[QueryTrace]) -> None:
        if self.faults is not None and self.faults.hit(FaultKind.TELEMETRY_DOWN) is not None:
            raise InjectedFaultError(FaultKind.TELEMETRY_DOWN, "telemetry sink unreachable (injected)")
        await self.telemetry.write_traces(batch)

    async def write(self, batch: Sequence[QueryTrace]) -> bool:
        """Write a batch to the sink; on any failure buffer it to disk. True when the sink took it."""
        try:
            if self.dependency is None:
                await self._sink(batch)
            else:
                await self.dependency.call(lambda: self._sink(batch))
        except Exception as exc:
            log(logger, logging.WARNING, "trace sink failed; spooling to disk", error=type(exc).__name__)
            await asyncio.to_thread(self._spool, list(batch))
            return False
        self.written += len(batch)
        if self.spool_files():
            await self.replay_spool()
        return True

    def _spool(self, batch: list[QueryTrace]) -> None:
        self.spool_dir.mkdir(parents=True, exist_ok=True)
        self._spool_seq += 1
        path = self.spool_dir / f"spool-{time.time_ns()}-{self._spool_seq:06d}.jsonl"
        path.write_text("\n".join(t.model_dump_json() for t in batch) + "\n", encoding="utf-8")
        self.spooled += len(batch)

    def spool_files(self) -> list[Path]:
        if not self.spool_dir.is_dir():
            return []
        return sorted(self.spool_dir.glob("spool-*.jsonl"))

    async def replay_spool(self) -> int:
        """Send buffered batches to the sink, oldest first; stop at the first failure."""
        sent = 0
        for path in self.spool_files():
            traces: list[QueryTrace] = []
            for line in path.read_text(encoding="utf-8").splitlines():
                with contextlib.suppress(ValueError):
                    traces.append(QueryTrace.model_validate_json(line))
            try:
                if self.dependency is None:
                    await self._sink(traces)
                else:
                    await self.dependency.call(functools.partial(self._sink, traces))
            except Exception:
                break
            path.unlink(missing_ok=True)
            sent += len(traces)
        self.replayed += sent
        self.written += sent
        return sent

    async def _run(self) -> None:
        while True:
            batch = [await self.queue.get()]
            while not self.queue.empty() and len(batch) < 500:
                batch.append(self.queue.get_nowait())
            self._writing = True
            try:
                await self.write(batch)
            except Exception as exc:
                log(logger, logging.ERROR, "trace write failed", error=type(exc).__name__, traces=len(batch))
            finally:
                self._writing = False

    def start(self) -> None:
        if self._task is None:
            self._task = asyncio.create_task(self._run(), name="observability-writer")

    async def flush(self, timeout_s: float = 5.0) -> None:
        deadline = asyncio.get_running_loop().time() + timeout_s
        # Until the queue is empty and the batch being written (or spooled) is done.
        while (not self.queue.empty() or self._writing) and asyncio.get_running_loop().time() < deadline:  # noqa: ASYNC110
            await asyncio.sleep(0.02)
        if self._task is None and not self.queue.empty():
            batch = []
            while not self.queue.empty():
                batch.append(self.queue.get_nowait())
            await self.write(batch)

    async def stop(self) -> None:
        await self.flush()
        if self._task is not None:
            self._task.cancel()
            with contextlib.suppress(asyncio.CancelledError):
                await self._task
            self._task = None

    def stats(self) -> dict[str, int]:
        return {
            "queued": self.queue.qsize(),
            "written": self.written,
            "dropped": self.dropped,
            "sampled_out": self.sampled_out,
            "kept_responses": len(self.responses),
            "in_flight": self.in_flight,
            "spooled": self.spooled,
            "replayed": self.replayed,
            "spool_files": len(self.spool_files()),
        }
