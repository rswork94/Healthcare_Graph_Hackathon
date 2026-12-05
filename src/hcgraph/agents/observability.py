"""The Observability agent: turns each finished query into a trace and keeps it, off the hot path.

- Rollups are updated synchronously (a few counter increments), so the SRE agent
  sees the request on its next tick.
- Full traces go through a bounded queue to a background writer. Below
  ``trace_full_below_rps`` every trace is kept; above it a sample is kept, plus
  every trace with an error or a non-cache answer mode. A full queue drops the
  trace and counts the drop; it never blocks a request.
- The last responses are kept for the DAG replay view.
"""

from __future__ import annotations

import asyncio
import contextlib
import logging
import random
from collections import OrderedDict
from typing import Any

from hcgraph.config import Settings
from hcgraph.logsetup import log
from hcgraph.schemas import QueryResponse, QueryTrace
from hcgraph.storage.telemetry import LocalTelemetryStore

logger = logging.getLogger(__name__)


class ObservabilityAgent:
    def __init__(
        self, telemetry: LocalTelemetryStore, settings: Settings, keep_responses: int = 3000
    ) -> None:
        self.telemetry = telemetry
        self.settings = settings
        self.queue: asyncio.Queue[QueryTrace] = asyncio.Queue(maxsize=20_000)
        self.responses: OrderedDict[str, dict[str, Any]] = OrderedDict()
        self.keep_responses = keep_responses
        self.dropped = 0
        self.sampled_out = 0
        self.written = 0
        self.in_flight = 0
        self._random = random.Random(5)  # noqa: S311 - sampling, not security
        self._task: asyncio.Task[None] | None = None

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

    async def _run(self) -> None:
        while True:
            batch = [await self.queue.get()]
            while not self.queue.empty() and len(batch) < 500:
                batch.append(self.queue.get_nowait())
            try:
                await self.telemetry.write_traces(batch)
                self.written += len(batch)
            except Exception as exc:
                log(logger, logging.ERROR, "trace write failed", error=type(exc).__name__, traces=len(batch))

    def start(self) -> None:
        if self._task is None:
            self._task = asyncio.create_task(self._run(), name="observability-writer")

    async def flush(self, timeout_s: float = 5.0) -> None:
        deadline = asyncio.get_running_loop().time() + timeout_s
        while not self.queue.empty() and asyncio.get_running_loop().time() < deadline:  # noqa: ASYNC110
            await asyncio.sleep(0.02)
        if self._task is None and not self.queue.empty():
            batch = []
            while not self.queue.empty():
                batch.append(self.queue.get_nowait())
            await self.telemetry.write_traces(batch)
            self.written += len(batch)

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
        }
