"""Gap and drift reports: where the graph falls short, and what is moving.

**Gaps** (``hcgraph report gaps``, ``GET /reports/gaps``): questions the graph could not
ground (abstained, or no seed entity found), answers with low context recall, documents
past their review date, entities with no relation, and negative feedback nobody has
triaged yet. Questions appear as their PHI-scrubbed text, grouped by hash.

**Drift** (``hcgraph report drift``, ``GET /reports/drift``): quality and latency of the
last day against the week before (from the traces), the change between the two latest
evaluation runs of the same mode, and what the last promotion changed in the graph.

Both read what is already stored; neither calls a model.
"""

from __future__ import annotations

import statistics
from collections import Counter, defaultdict
from collections.abc import Sequence
from datetime import UTC, date, datetime, timedelta
from pathlib import Path
from typing import Any

from hcgraph.graph.engine import QueryEngine
from hcgraph.improvement.feedback import FeedbackStore
from hcgraph.improvement.history import kpi_history
from hcgraph.schemas import AnswerMode, QueryTrace, RetrievalMode
from hcgraph.schemas.lifecycle import ImprovementReport, ReportSection

LOW_RECALL = 0.5
UNGROUNDED = {AnswerMode.ABSTAINED}
#: A cache hit runs no retrieval, and the flat-RAG baseline retrieves passages without graph
#: seeds, so neither has seed entities in its plan: that is not a gap.
CACHED = {AnswerMode.CACHE_EXACT, AnswerMode.CACHE_SEMANTIC}
MAX_ITEMS = 25


def _question(trace: QueryTrace) -> str:
    text = trace.query_scrubbed.strip()
    return text if len(text) <= 160 else text[:157] + "..."


async def _traces(engine: QueryEngine, tenant: str | None, since: datetime) -> list[QueryTrace]:
    await engine.observability.flush(1.0)
    return await engine.telemetry.query_traces(hospital_tenant_id=tenant, since=since, limit=20_000)


def _grouped(traces: Sequence[QueryTrace], why: str) -> list[dict[str, Any]]:
    groups: dict[str, list[QueryTrace]] = defaultdict(list)
    for trace in traces:
        groups[trace.query_hash or trace.trace_id].append(trace)
    ranked = sorted(groups.items(), key=lambda kv: (-len(kv[1]), max(t.timestamp for t in kv[1])))
    return [
        {
            "query_hash": key[:16],
            "question": _question(found[-1]),
            "tenant": found[-1].hospital_tenant_id,
            "count": len(found),
            "last_seen": max(t.timestamp for t in found).isoformat(timespec="seconds"),
            "answer_modes": dict(Counter(t.answer_mode.value for t in found)),
            "why": why,
        }
        for key, found in ranked[:MAX_ITEMS]
    ]


async def gap_report(
    engine: QueryEngine,
    *,
    tenant: str | None,
    tenants: Sequence[str],
    feedback: FeedbackStore,
    days: int = 7,
    today: date | None = None,
) -> ImprovementReport:
    """``tenant=None`` reports every tenant in ``tenants`` (an admin)."""
    since = datetime.now(UTC) - timedelta(days=days)
    traces = await _traces(engine, tenant, since)
    asked = [t for t in traces if t.query_scrubbed]
    ungrounded = [
        t
        for t in asked
        if t.answer_mode in UNGROUNDED
        or (
            not t.plan.seed_entity_ids
            and t.answer_mode not in CACHED
            and t.plan.retrieval_mode != RetrievalMode.FLAT_BASELINE
        )
    ]
    ungrounded = [
        t for t in ungrounded if t.answer_mode not in {AnswerMode.REFUSED, AnswerMode.CLARIFICATION}
    ]
    low_recall = [
        t
        for t in asked
        if t.quality.context_recall is not None
        and t.quality.context_recall < LOW_RECALL
        and t not in ungrounded
        and t.answer_mode not in {AnswerMode.REFUSED, AnswerMode.CLARIFICATION}
    ]
    day = today or date.today()
    overdue: list[dict[str, Any]] = []
    isolated: list[dict[str, Any]] = []
    for name in [tenant] if tenant else list(tenants):
        snapshot = await engine.snapshot(name)
        if snapshot is None:
            continue
        for doc in snapshot.documents.values():
            if doc.review_due is not None and doc.review_due <= day:
                overdue.append(
                    {
                        "doc_id": doc.doc_id,
                        "title": doc.title,
                        "tenant": doc.hospital_tenant_id,
                        "review_due": doc.review_due.isoformat(),
                        "days_overdue": (day - doc.review_due).days,
                    }
                )
        linked = {n for e in snapshot.edges.values() for n in (e.head_id, e.tail_id)}
        for entity in snapshot.entities.values():
            if entity.entity_id not in linked:
                isolated.append(
                    {
                        "entity_id": entity.entity_id,
                        "name": entity.name,
                        "type": entity.type.value,
                        "tenant": name,
                    }
                )
    pending = [
        {
            "feedback_id": f.item.feedback_id,
            "trace_id": f.item.trace_id,
            "tenant": f.hospital_tenant_id,
            "reason": f.item.reason[:200],
            "created_at": f.item.created_at.isoformat(timespec="seconds"),
        }
        for f in feedback.visible(tenant)
        if f.item.status == "new" and f.item.rating < 0
    ]
    unique_overdue = {d["doc_id"]: d for d in overdue}
    return ImprovementReport(
        sections=[
            ReportSection(
                title=f"Questions the graph could not ground (last {days} days)",
                items=_grouped(ungrounded, "abstained or no seed entity"),
            ),
            ReportSection(
                title=f"Answers with context recall below {LOW_RECALL}",
                items=_grouped(low_recall, "low recall"),
            ),
            ReportSection(
                title="Documents past their review date",
                items=sorted(unique_overdue.values(), key=lambda d: -int(d["days_overdue"]))[:MAX_ITEMS],
            ),
            ReportSection(
                title="Entities with no relation",
                items=sorted(isolated, key=lambda e: (e["tenant"], e["name"]))[:MAX_ITEMS],
            ),
            ReportSection(title="Negative feedback not triaged", items=pending[:MAX_ITEMS]),
        ]
    )


def _window(traces: Sequence[QueryTrace]) -> dict[str, float | None]:
    answered = [t for t in traces if t.answer_mode not in {AnswerMode.REFUSED, AnswerMode.CLARIFICATION}]
    faith = [t.quality.faithfulness for t in answered if t.quality.faithfulness is not None]
    recall = [t.quality.context_recall for t in answered if t.quality.context_recall is not None]
    latency = sorted(t.latency_ms.total for t in answered)
    cached = [t for t in answered if t.answer_mode in {AnswerMode.CACHE_EXACT, AnswerMode.CACHE_SEMANTIC}]
    abstained = [t for t in answered if t.answer_mode is AnswerMode.ABSTAINED]
    n = len(answered)
    return {
        "queries": float(n),
        "faithfulness": round(statistics.fmean(faith), 4) if faith else None,
        "context_recall": round(statistics.fmean(recall), 4) if recall else None,
        "p95_ms": round(latency[min(n - 1, int(0.95 * n))], 1) if n else None,
        "cache_hit_ratio": round(len(cached) / n, 4) if n else None,
        "abstain_rate": round(len(abstained) / n, 4) if n else None,
    }


def _delta(recent: float | None, baseline: float | None) -> float | None:
    return round(recent - baseline, 4) if recent is not None and baseline is not None else None


async def drift_report(
    engine: QueryEngine,
    *,
    tenant: str | None,
    tenants: Sequence[str],
    results_dirs: Sequence[Path],
    recent_hours: int = 24,
    baseline_days: int = 7,
) -> ImprovementReport:
    now = datetime.now(UTC)
    traces = await _traces(
        engine, tenant, now - timedelta(hours=recent_hours) - timedelta(days=baseline_days)
    )
    cut = now - timedelta(hours=recent_hours)
    recent = _window([t for t in traces if t.timestamp >= cut])
    baseline = _window([t for t in traces if t.timestamp < cut])
    quality = [
        {
            "metric": metric,
            "recent": recent[metric],
            "baseline": baseline[metric],
            "change": _delta(recent[metric], baseline[metric]),
        }
        for metric in recent
    ]

    runs: list[dict[str, Any]] = []
    by_mode: dict[str, list[Any]] = defaultdict(list)
    for point in kpi_history(results_dirs):
        if point.context_recall is not None and not point.name.startswith("gate-"):
            by_mode[point.mode].append(point)
    for mode, points in sorted(by_mode.items()):
        if len(points) < 2:
            continue
        before, after = points[-2], points[-1]
        for metric in ("context_recall", "faithfulness", "multi_hop_accuracy", "token_reduction"):
            old, new = getattr(before, metric), getattr(after, metric)
            runs.append(
                {
                    "mode": mode,
                    "metric": metric,
                    "from_run": before.name,
                    "to_run": after.name,
                    "before": old,
                    "after": new,
                    "change": _delta(new, old),
                }
            )

    graph: list[dict[str, Any]] = []
    for name in [tenant] if tenant else list(tenants):
        state = engine.lifecycle.registry.load(name)
        if not state.active or not state.previous:
            continue
        try:
            diff = await engine.lifecycle.diff(name, state.previous[-1], state.active)
        except (KeyError, LookupError):
            continue
        graph.append(
            {
                "tenant": name,
                "from_version": diff.from_version,
                "to_version": diff.to_version,
                "entities_added": len(diff.entities_added),
                "entities_removed": len(diff.entities_removed),
                "edges_added": len(diff.edges_added),
                "edges_removed": len(diff.edges_removed),
                "edges_changed": len(diff.edges_changed),
                "documents_changed": diff.documents_changed[:MAX_ITEMS],
            }
        )
    return ImprovementReport(
        sections=[
            ReportSection(
                title=f"Live quality: last {recent_hours} hours against the {baseline_days} days before",
                items=quality,
            ),
            ReportSection(title="Evaluation KPIs: latest run against the one before", items=runs),
            ReportSection(title="Graph: what the last promotion changed", items=graph),
        ]
    )
