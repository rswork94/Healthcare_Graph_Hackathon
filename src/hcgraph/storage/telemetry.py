"""Telemetry: full traces, incidents, and ten-second rollups.

Two views of the same traffic:
- **Rollups** count every request in ten-second buckets (latency samples, answer
  modes, errors, cache hits, quality scores, tokens). They are cheap, so they
  stay exact under load. The SRE agent and the dashboards read them.
- **Traces** are the full per-query records. At low volume every one is kept;
  under load the Observability agent keeps a sample (and every error).

``LocalTelemetryStore`` keeps both in memory and appends traces and incidents to
files under ``var/telemetry``. Traces never hold raw query text.
"""

from __future__ import annotations

import asyncio
import json
import random
import time
from collections import Counter, deque
from collections.abc import Sequence
from dataclasses import dataclass, field
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

import numpy as np

from hcgraph.schemas import HealthSample, Incident, QueryTrace

BUCKET_S = 10
KEEP_BUCKETS = 6 * 60 * 6  # six hours
SAMPLES_PER_BUCKET = 400

STAGES = (
    "sre_gate",
    "guard",
    "phi_scrub",
    "understand_query",
    "entity_resolution",
    "cache_lookup",
    "embedding",
    "vector_search",
    "graph_traversal",
    "rrf_pruning",
    "llm_synthesis",
    "citation_verification",
)

CACHE_MODES = {"cache_exact", "cache_semantic"}


def percentile(values: Sequence[float], q: float) -> float:
    return float(np.percentile(np.asarray(values, dtype=np.float64), q)) if values else 0.0


#: Trace errors that record a degradation the system handled by design (a 429 answered by the
#: fallback, a draft replaced by an extractive answer, a passage screened out, output redacted,
#: an open LLM breaker or a full LLM pool answered extractively, a tenant past its budget).
#: They are not request failures and do not count towards the error rate.
HANDLED_ERRORS = (
    "llm: 429",
    "llm: breaker open",
    "llm: pool full",
    "admission:",
    "budget:",
    "verifier:",
    "indirect_injection:",
    "output:",
)


def request_failed(errors: list[str]) -> bool:
    return any(not e.startswith(HANDLED_ERRORS) for e in errors)


@dataclass
class _Reservoir:
    """A uniform sample of everything offered, so a percentile stays honest at any volume."""

    size: int = SAMPLES_PER_BUCKET
    seen: int = 0
    values: list[float] = field(default_factory=list)

    def add(self, value: float, rng: random.Random) -> None:
        self.seen += 1
        if len(self.values) < self.size:
            self.values.append(value)
            return
        slot = rng.randrange(self.seen)
        if slot < self.size:
            self.values[slot] = value


@dataclass
class _Bucket:
    start: int
    requests: int = 0
    errors: int = 0
    modes: Counter[str] = field(default_factory=Counter)
    tenants: Counter[str] = field(default_factory=Counter)
    guard_blocks: int = 0
    latency: _Reservoir = field(default_factory=_Reservoir)
    cache_latency: _Reservoir = field(default_factory=_Reservoir)
    stages: dict[str, _Reservoir] = field(default_factory=dict)
    llm_429s: int = 0
    cosmos_throttles: int = 0
    cosmos_ru: float = 0.0
    mcp_calls: int = 0
    mcp_timeouts: int = 0
    faith_sum: float = 0.0
    faith_n: int = 0
    coverage_sum: float = 0.0
    coverage_n: int = 0
    recall_sum: float = 0.0
    recall_n: int = 0
    baseline_tokens: int = 0
    sent_tokens: int = 0
    pruned_baseline_tokens: int = 0
    pruned_sent_tokens: int = 0
    provider_input: int = 0
    provider_output: int = 0
    cost_usd: float = 0.0
    in_flight_peak: int = 0


class Rollups:
    def __init__(self, seed: int = 11) -> None:
        self._buckets: deque[_Bucket] = deque(maxlen=KEEP_BUCKETS)
        self._rng = random.Random(seed)  # noqa: S311 - sampling, not security
        self.total_requests = 0

    def _bucket(self, at: float) -> _Bucket:
        start = int(at // BUCKET_S) * BUCKET_S
        if not self._buckets or self._buckets[-1].start < start:
            self._buckets.append(_Bucket(start=start))
        for bucket in reversed(self._buckets):
            if bucket.start == start:
                return bucket
            if bucket.start < start:
                break
        return self._buckets[-1]

    def add(self, trace: QueryTrace, *, in_flight: int = 0) -> None:
        bucket = self._bucket(trace.timestamp.timestamp())
        self.total_requests += 1
        bucket.requests += 1
        mode = trace.answer_mode.value
        bucket.modes[mode] += 1
        bucket.tenants[trace.hospital_tenant_id] += 1
        if request_failed(trace.errors):
            bucket.errors += 1
        if trace.guard_verdict == "block":
            bucket.guard_blocks += 1
        total = trace.latency_ms.total
        bucket.latency.add(total, self._rng)
        if mode in CACHE_MODES:
            bucket.cache_latency.add(total, self._rng)
        for stage in STAGES:
            value = float(getattr(trace.latency_ms, stage))
            if value > 0:
                bucket.stages.setdefault(stage, _Reservoir(size=120)).add(value, self._rng)
        bucket.llm_429s += trace.sre.llm_429s
        bucket.cosmos_throttles += trace.sre.cosmos_throttles
        bucket.cosmos_ru += trace.sre.cosmos_ru_charge
        bucket.mcp_calls += len(trace.mcp_calls)
        bucket.mcp_timeouts += sum(1 for call in trace.mcp_calls if call.status == "timeout")
        if trace.quality.faithfulness is not None:
            bucket.faith_sum += trace.quality.faithfulness
            bucket.faith_n += 1
        if trace.quality.citation_coverage is not None:
            bucket.coverage_sum += trace.quality.citation_coverage
            bucket.coverage_n += 1
        if trace.quality.context_recall is not None and not trace.quality.recall_is_proxy:
            bucket.recall_sum += trace.quality.context_recall
            bucket.recall_n += 1
        bucket.baseline_tokens += trace.tokens.baseline_context
        bucket.sent_tokens += trace.tokens.sent_context
        if mode not in CACHE_MODES and trace.tokens.baseline_context > 0:
            bucket.pruned_baseline_tokens += trace.tokens.baseline_context
            bucket.pruned_sent_tokens += trace.tokens.sent_context
        bucket.provider_input += trace.tokens.provider_input
        bucket.provider_output += trace.tokens.provider_output
        bucket.cost_usd += trace.tokens.estimated_cost_usd
        bucket.in_flight_peak = max(bucket.in_flight_peak, in_flight)

    def _window(self, window_s: int, now: float | None = None) -> list[_Bucket]:
        """The buckets overlapping the window, oldest first. Walks back from the newest bucket and
        stops at the window's start, so a short window does not scan six hours of buckets."""
        end = now if now is not None else time.time()
        found: list[_Bucket] = []
        for bucket in reversed(self._buckets):
            if bucket.start > end:
                continue
            if end - window_s > bucket.start + BUCKET_S:
                break
            found.append(bucket)
        found.reverse()
        return found

    def light(self, window_s: int = 60, now: float | None = None) -> dict[str, Any]:
        """Counts and means only, no percentiles: cheap enough to read on every request.

        ``summary`` reports the same fields with the same arithmetic, so the two never disagree.
        """
        return self._light(self._window(window_s, now), window_s)

    @staticmethod
    def _light(buckets: Sequence[_Bucket], window_s: int) -> dict[str, Any]:
        requests = sum(b.requests for b in buckets)
        modes: Counter[str] = Counter()
        for bucket in buckets:
            modes.update(bucket.modes)
        answered = requests - modes.get("refused", 0)
        cache_hits = sum(modes[m] for m in CACHE_MODES)
        faith_n = sum(b.faith_n for b in buckets)
        recall_n = sum(b.recall_n for b in buckets)
        return {
            "requests": requests,
            "throughput_rps": round(requests / window_s, 3) if window_s else 0.0,
            "cache_hit_ratio": round(cache_hits / answered, 4) if answered > 0 else 0.0,
            "faithfulness": round(sum(b.faith_sum for b in buckets) / faith_n, 4) if faith_n else None,
            "context_recall": round(sum(b.recall_sum for b in buckets) / recall_n, 4) if recall_n else None,
        }

    def summary(self, window_s: int = 60, now: float | None = None) -> dict[str, Any]:
        """Everything the dashboards and the SRE agent read, over the last ``window_s`` seconds."""
        buckets = self._window(window_s, now)
        light = self._light(buckets, window_s)
        requests = light["requests"]
        latencies = [v for b in buckets for v in b.latency.values]
        cache_latencies = [v for b in buckets for v in b.cache_latency.values]
        modes: Counter[str] = Counter()
        tenants: Counter[str] = Counter()
        for bucket in buckets:
            modes.update(bucket.modes)
            tenants.update(bucket.tenants)
        stage_names = sorted({name for b in buckets for name in b.stages})
        faith_n = sum(b.faith_n for b in buckets)
        coverage_n = sum(b.coverage_n for b in buckets)
        baseline = sum(b.baseline_tokens for b in buckets)
        sent = sum(b.sent_tokens for b in buckets)
        pruned_baseline = sum(b.pruned_baseline_tokens for b in buckets)
        pruned_sent = sum(b.pruned_sent_tokens for b in buckets)
        return {
            "window_s": window_s,
            "requests": requests,
            "throughput_rps": light["throughput_rps"],
            "errors": sum(b.errors for b in buckets),
            "error_rate": round(sum(b.errors for b in buckets) / requests, 4) if requests else 0.0,
            "p50_ms": round(percentile(latencies, 50), 2),
            "p95_ms": round(percentile(latencies, 95), 2),
            "p99_ms": round(percentile(latencies, 99), 2),
            "cache_hit_p95_ms": round(percentile(cache_latencies, 95), 2),
            "p95_by_stage_ms": {
                name: round(
                    percentile([v for b in buckets for v in b.stages.get(name, _Reservoir()).values], 95), 2
                )
                for name in stage_names
            },
            "answer_modes": dict(modes),
            "tenants": dict(tenants),
            "guard_blocks": sum(b.guard_blocks for b in buckets),
            "cache_hit_ratio": light["cache_hit_ratio"],
            "llm_429s": sum(b.llm_429s for b in buckets),
            "cosmos_throttles": sum(b.cosmos_throttles for b in buckets),
            "cosmos_ru_charge": round(sum(b.cosmos_ru for b in buckets), 2),
            "mcp_calls": sum(b.mcp_calls for b in buckets),
            "mcp_timeouts": sum(b.mcp_timeouts for b in buckets),
            "faithfulness": light["faithfulness"],
            "faithfulness_samples": faith_n,
            "citation_coverage": round(sum(b.coverage_sum for b in buckets) / coverage_n, 4)
            if coverage_n
            else None,
            "context_recall": light["context_recall"],
            "baseline_context_tokens": baseline,
            "sent_context_tokens": sent,
            "token_reduction_pct": round(100.0 * (1 - sent / baseline), 2) if baseline else 0.0,
            "token_reduction_pruning_only_pct": (
                round(100.0 * (1 - pruned_sent / pruned_baseline), 2) if pruned_baseline else 0.0
            ),
            "provider_input_tokens": sum(b.provider_input for b in buckets),
            "provider_output_tokens": sum(b.provider_output for b in buckets),
            "estimated_cost_usd": round(sum(b.cost_usd for b in buckets), 4),
            "in_flight_peak": max((b.in_flight_peak for b in buckets), default=0),
        }

    def health(self, window_s: int = 60, *, in_flight: int = 0, now: float | None = None) -> HealthSample:
        s = self.summary(window_s, now)
        return HealthSample(
            window_s=window_s,
            requests=s["requests"],
            p95_ms=s["p95_ms"],
            p95_by_stage_ms=s["p95_by_stage_ms"],
            error_rate=s["error_rate"],
            llm_429s=s["llm_429s"],
            cosmos_throttles=s["cosmos_throttles"],
            cosmos_ru_charge=s["cosmos_ru_charge"],
            mcp_timeouts=s["mcp_timeouts"],
            in_flight=in_flight,
            cache_hit_ratio=s["cache_hit_ratio"],
            rolling_faithfulness=s["faithfulness"],
            citation_coverage=s["citation_coverage"],
        )

    def series(self, window_s: int = 900, now: float | None = None) -> list[dict[str, Any]]:
        """One point per bucket, for the dashboard charts."""
        points: list[dict[str, Any]] = []
        for bucket in self._window(window_s, now):
            cache_hits = sum(bucket.modes[m] for m in CACHE_MODES)
            answered = bucket.requests - bucket.modes.get("refused", 0)
            points.append(
                {
                    "t": datetime.fromtimestamp(bucket.start, UTC).isoformat(),
                    "requests": bucket.requests,
                    "rps": round(bucket.requests / BUCKET_S, 2),
                    "errors": bucket.errors,
                    "p50_ms": round(percentile(bucket.latency.values, 50), 1),
                    "p95_ms": round(percentile(bucket.latency.values, 95), 1),
                    "cache_hit_ratio": round(cache_hits / answered, 4) if answered > 0 else 0.0,
                    "llm_429s": bucket.llm_429s,
                    "cosmos_throttles": bucket.cosmos_throttles,
                    "mcp_timeouts": bucket.mcp_timeouts,
                    "faithfulness": round(bucket.faith_sum / bucket.faith_n, 4) if bucket.faith_n else None,
                    "modes": dict(bucket.modes),
                    "in_flight_peak": bucket.in_flight_peak,
                }
            )
        return points


METRICS = (
    "requests", "throughput_rps", "error_rate", "p50_ms", "p95_ms", "p99_ms", "cache_hit_p95_ms",
    "p95_by_stage_ms", "answer_modes", "cache_hit_ratio", "llm_429s", "cosmos_throttles", "mcp_timeouts",
    "faithfulness", "citation_coverage", "context_recall", "token_reduction_pct",
    "token_reduction_pruning_only_pct", "estimated_cost_usd", "guard_blocks",
)  # fmt: skip


class LocalTelemetryStore:
    """``TelemetryStore`` in memory, mirrored to files under ``directory`` when one is given."""

    def __init__(self, directory: Path | None = None, *, max_traces: int = 20_000) -> None:
        self._directory = directory
        self._traces: deque[QueryTrace] = deque(maxlen=max_traces)
        self._by_id: dict[str, QueryTrace] = {}
        self._incidents: dict[str, Incident] = {}
        self.rollups = Rollups()
        self._lock = asyncio.Lock()
        if directory is not None:
            self._load()

    # --- files ----------------------------------------------------------------

    def _trace_file(self, when: datetime) -> Path:
        assert self._directory is not None
        return self._directory / f"traces-{when.astimezone(UTC):%Y%m%d}.jsonl"

    def _load(self) -> None:
        assert self._directory is not None
        incidents = self._directory / "incidents"
        if incidents.is_dir():
            for path in sorted(incidents.glob("*.json")):
                try:
                    incident = Incident.model_validate_json(path.read_text(encoding="utf-8"))
                except ValueError:
                    continue
                self._incidents[incident.incident_id] = incident
        files = sorted(self._directory.glob("traces-*.jsonl"))[-2:]
        for path in files:
            try:
                lines = path.read_text(encoding="utf-8").splitlines()[-5000:]
            except OSError:
                continue
            for line in lines:
                try:
                    self._remember(QueryTrace.model_validate_json(line))
                except ValueError:
                    continue

    def _remember(self, trace: QueryTrace) -> None:
        if len(self._traces) == self._traces.maxlen:
            self._by_id.pop(self._traces[0].trace_id, None)
        self._traces.append(trace)
        self._by_id[trace.trace_id] = trace

    def _append(self, traces: Sequence[QueryTrace]) -> None:
        assert self._directory is not None
        self._directory.mkdir(parents=True, exist_ok=True)
        by_file: dict[Path, list[str]] = {}
        for trace in traces:
            by_file.setdefault(self._trace_file(trace.timestamp), []).append(trace.model_dump_json())
        for path, lines in by_file.items():
            with path.open("a", encoding="utf-8") as handle:
                handle.write("\n".join(lines) + "\n")

    # --- TelemetryStore -------------------------------------------------------

    async def write_traces(self, traces: Sequence[QueryTrace]) -> None:
        if not traces:
            return
        for trace in traces:
            self._remember(trace)
        if self._directory is not None:
            async with self._lock:
                await asyncio.to_thread(self._append, list(traces))

    async def get_trace(self, trace_id: str) -> QueryTrace | None:
        return self._by_id.get(trace_id)

    async def query_traces(
        self,
        *,
        hospital_tenant_id: str | None = None,
        since: datetime | None = None,
        until: datetime | None = None,
        answer_mode: str | None = None,
        errors_only: bool = False,
        limit: int = 200,
    ) -> list[QueryTrace]:
        found: list[QueryTrace] = []
        for trace in reversed(self._traces):
            if hospital_tenant_id is not None and trace.hospital_tenant_id != hospital_tenant_id:
                continue
            if since is not None and trace.timestamp < since:
                break
            if until is not None and trace.timestamp > until:
                continue
            if answer_mode is not None and trace.answer_mode.value != answer_mode:
                continue
            if errors_only and not trace.errors:
                continue
            found.append(trace)
            if len(found) >= limit:
                break
        return found

    async def write_incident(self, incident: Incident) -> None:
        self._incidents[incident.incident_id] = incident
        if self._directory is not None:
            target = self._directory / "incidents"

            def save() -> None:
                target.mkdir(parents=True, exist_ok=True)
                (target / f"{incident.incident_id}.json").write_text(
                    incident.model_dump_json(indent=1), encoding="utf-8"
                )

            await asyncio.to_thread(save)

    async def get_incident(self, incident_id: str) -> Incident | None:
        return self._incidents.get(incident_id)

    async def list_incidents(self, *, status: str | None = None, limit: int = 50) -> list[Incident]:
        incidents = sorted(self._incidents.values(), key=lambda i: i.opened_at, reverse=True)
        if status is not None:
            incidents = [i for i in incidents if i.status.value == status]
        return incidents[:limit]

    async def close(self) -> None:
        """Nothing to release here; remote stores close their clients."""

    def trace_count(self) -> int:
        return len(self._traces)


def trace_digest(trace: QueryTrace) -> dict[str, Any]:
    """The part of a trace an agent or a dashboard row needs. No query text, scrubbed or not."""
    return {
        "trace_id": trace.trace_id,
        "timestamp": trace.timestamp.isoformat(),
        "hospital_tenant_id": trace.hospital_tenant_id,
        "answer_mode": trace.answer_mode.value,
        "guard_verdict": trace.guard_verdict,
        "latency_ms": {k: v for k, v in trace.latency_ms.model_dump().items() if v and k != "schema_version"},
        "breaker_state": trace.sre.breaker_state,
        "model_used": trace.sre.model_used,
        "effective_max_hops": trace.sre.effective_max_hops,
        "llm_429s": trace.sre.llm_429s,
        "cosmos_throttles": trace.sre.cosmos_throttles,
        "mcp_timeouts": sum(1 for call in trace.mcp_calls if call.status == "timeout"),
        "cache": {k: v for k, v in trace.cache.model_dump().items() if k.endswith("_hit") and v},
        "faithfulness": trace.quality.faithfulness,
        "citation_coverage": trace.quality.citation_coverage,
        "token_reduction_pct": trace.tokens.reduction_pct,
        "loops": {k: v for k, v in trace.loops.model_dump().items() if v and k != "schema_version"},
        "versions": {
            "graph": trace.versions.graph,
            "config": trace.versions.config_snapshot,
            "model": trace.versions.model,
        },
        "errors": trace.errors[:3],
    }


def json_safe(value: dict[str, Any]) -> dict[str, Any]:
    """A JSON round trip: dates, enums and numpy numbers become plain JSON values."""
    loaded: dict[str, Any] = json.loads(json.dumps(value, default=str))
    return loaded
