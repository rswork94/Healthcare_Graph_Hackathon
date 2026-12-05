"""M9 building blocks: the gate comparison, sweep frontier, run history, probe mutations, incident memory."""

from __future__ import annotations

import hashlib
import json
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

import pytest

from hcgraph.agents.memory import IncidentMemory, similarity
from hcgraph.improvement.gate import compare, golden_mismatch, golden_questions, metric_value
from hcgraph.improvement.history import RunNotFoundError, kpi_history, leaderboard, list_runs, load_run
from hcgraph.improvement.mutate import build_extended, mutate
from hcgraph.improvement.redteam import PROBES_FILE, load_probes
from hcgraph.improvement.sweep import frontier, recommend_retrieval, recommend_threshold, reword
from hcgraph.schemas import Alert, AlertType, HealthSample, Incident, IncidentStatus, RemediationStep
from hcgraph.schemas.lifecycle import SweepPoint

# ----------------------------------------------------------------------------
# Gate comparison
# ----------------------------------------------------------------------------


def summary(
    recall: float, reduction: float, *, sent: int = 1000, p95: float = 100.0, questions: int = 10
) -> dict[str, Any]:
    return {
        "questions": questions,
        "context_recall": {"value": recall},
        "token_reduction": {"value": reduction, "sent_tokens": sent},
        "faithfulness": {"value": None},
        "latency_ms_all_first_pass": {"p95": p95},
        "key_fact_recall": 0.9,
    }


def test_metric_value_reads_each_summary_shape() -> None:
    s = summary(0.9, 0.8, sent=1500, p95=120.0)
    assert metric_value(s, "context_recall") == 0.9
    assert metric_value(s, "sent_tokens_per_question") == 150.0
    assert metric_value(s, "p95_ms") == 120.0
    assert metric_value(s, "key_fact_recall") == 0.9
    assert metric_value(s, "faithfulness") is None and metric_value(s, "unknown") is None


def test_compare_rejects_a_regression_beyond_tolerance() -> None:
    champion = summary(0.90, 0.80)
    assert compare(champion, summary(0.90, 0.80)).passed
    assert compare(champion, summary(0.897, 0.80)).passed  # inside the 0.005 tolerance
    worse = compare(champion, summary(0.85, 0.82))
    assert not worse.passed and worse.reasons == ["context_recall: 0.85 against 0.9 (higher is better)"]
    assert worse.gate_view()["token_reduction"] == {"value": 0.82, "threshold": 0.8, "pass": True}
    # Lower-is-better metrics, and a latency allowance for noisy mock timing.
    metrics = ("sent_tokens_per_question", "p95_ms")
    assert not compare(champion, summary(0.9, 0.8, sent=1200), metrics=metrics).passed
    assert compare(champion, summary(0.9, 0.8, p95=140.0), metrics=metrics).passed
    assert not compare(champion, summary(0.9, 0.8, p95=200.0), metrics=metrics).passed
    # Not measured on either side passes; measured only by the champion fails.
    assert compare(champion, summary(0.9, 0.8), metrics=("faithfulness",)).passed
    assert not compare({"faithfulness": {"value": 0.9}}, {}, metrics=("faithfulness",)).passed


def test_compare_with_thresholds_only_bites_when_the_champion_met_them() -> None:
    thresholds = {"context_recall": 0.85}
    # Inside the tolerance, but it drops below a threshold the champion met.
    assert compare(summary(0.852, 0.8), summary(0.848, 0.8)).passed
    assert not compare(summary(0.852, 0.8), summary(0.848, 0.8), thresholds=thresholds).passed
    # The champion already missed it: only "no worse" applies.
    assert compare(summary(0.80, 0.8), summary(0.80, 0.8), thresholds=thresholds).passed


def test_a_relabelled_golden_set_with_the_same_questions_stays_comparable() -> None:
    _, questions = golden_questions(splits=("dev",), limit=2)
    ids = [q.id for q in questions]
    stored = {
        "golden_version": "golden-0",
        "configs": {"graph": {}},
        "results": [{"id": i, "config": "graph"} for i in ids] + [{"id": "G9-999", "config": "flat"}],
    }
    reason, note = golden_mismatch(stored, "golden-2", questions)
    assert reason is None and note is not None and "same questions" in note
    reason, note = golden_mismatch(stored, "golden-2", questions[:1])
    assert reason is not None and "re-record the baseline" in reason and note is None
    assert golden_mismatch({**stored, "golden_version": "golden-2"}, "golden-2", questions[:1]) == (
        None,
        None,
    )
    assert (
        golden_mismatch({"golden_version": "golden-0", "configs": {}}, "golden-2", questions)[0] is not None
    )


# ----------------------------------------------------------------------------
# Sweep
# ----------------------------------------------------------------------------


def point(hops: int, recall: float, sent: float, *, p95: float = 50.0, **fields: Any) -> SweepPoint:
    return SweepPoint(
        max_hops=hops,
        prune_top_k_edges=10,
        rrf_k=60,
        cache_cosine_threshold=fields.pop("threshold", 0.9),
        context_recall=recall,
        sent_tokens_per_question=sent,
        token_reduction=fields.pop("reduction", 0.8),
        p95_ms=p95,
        **fields,
    )


def test_frontier_keeps_points_nothing_beats_on_recall_and_tokens_sent() -> None:
    a, b, c, d = (
        point(1, 0.80, 300.0),
        point(2, 0.95, 600.0),
        point(3, 0.94, 900.0),
        point(2, 0.95, 600.0, p95=90.0),
    )
    assert frontier([a, b, c, d]) == [a, b]  # c is beaten by b; d ties b but is slower


def test_recommendation_sends_the_fewest_tokens_near_the_best_recall() -> None:
    # Hop 3 shows the most "reduction" only because its unpruned baseline is larger:
    # the recommendation compares the tokens actually sent.
    points = [
        point(1, 0.80, 300.0, reduction=0.70, on_frontier=True),
        point(2, 0.950, 600.0, reduction=0.82, on_frontier=True),
        point(3, 0.945, 800.0, reduction=0.90, on_frontier=False),
    ]
    chosen, reason = recommend_retrieval(points)
    assert chosen.max_hops == 2 and "0.01 of the best context recall (0.95)" in reason


def test_recommendation_does_not_trade_answer_facts_for_tokens() -> None:
    # The sweep's own finding: one hop keeps the passages (recall) but the answers lose the
    # bridged facts (key-fact recall), so it is cheaper but not near the best.
    one_hop = point(1, 0.9836, 1714.0, key_fact_recall=0.7787)
    two_hops = point(2, 0.9836, 1772.0, key_fact_recall=0.8169)
    wider = point(2, 0.9891, 1831.0, key_fact_recall=0.8087)
    points = [p.model_copy(update={"on_frontier": True}) for p in frontier([one_hop, two_hops, wider])]
    assert {p.max_hops for p in points} == {1, 2}  # each is best on some axis
    chosen, reason = recommend_retrieval(points)
    assert (chosen.max_hops, chosen.sent_tokens_per_question) == (2, 1772.0)
    assert "best key-fact recall (0.8169)" in reason


def test_threshold_recommendation_never_accepts_a_foreign_cached_answer() -> None:
    scan = [
        point(2, 0.9, 500.0, threshold=0.86, cache_hit_ratio=1.0, foreign_cache_hits=3, wrong_cache_hits=1),
        point(2, 0.9, 500.0, threshold=0.90, cache_hit_ratio=1.0, foreign_cache_hits=1, wrong_cache_hits=0),
        point(2, 0.9, 500.0, threshold=0.94, cache_hit_ratio=0.9, foreign_cache_hits=0, wrong_cache_hits=0),
        point(2, 0.9, 500.0, threshold=0.97, cache_hit_ratio=0.9, foreign_cache_hits=0, wrong_cache_hits=0),
    ]
    # 0.94 and 0.97 are equally useful and safe: the strictest wins.
    assert recommend_threshold(scan, 0.94)[0] == 0.97
    assert recommend_threshold(scan[:3], 0.94)[0] == 0.94
    unsafe = [p.model_copy(update={"foreign_cache_hits": 1}) for p in scan]
    threshold, reason = recommend_threshold(unsafe, 0.94)
    assert threshold == 0.97 and "strictest" in reason


def test_reword_is_deterministic_and_changes_the_text() -> None:
    assert reword("What tier is metformin on?") == "Quick check: which tier is metformin on?"
    assert reword("Is prior authorization required?") == reword("Is prior authorization required?")
    assert reword("Tier of metformin?").startswith("Quick check: tier")


# ----------------------------------------------------------------------------
# Run history and leaderboard
# ----------------------------------------------------------------------------


def run(
    run_at: str,
    recall: float,
    *,
    kind: str | None = None,
    graph: str = "g-000000000001",
    passed: bool | None = None,
) -> dict[str, Any]:
    record: dict[str, Any] = {
        "run_at": run_at,
        "mode": "mock",
        "splits": ["test"],
        "golden_version": "golden-1",
        "graph_versions": {"hosp_alpha": graph},
        "models": {"primary": "claude-opus-5-5"},
        "versions": {"prompts": {"costar": "v2:abc"}},
        "configs": {"graph": {"summary": summary(recall, 0.8)}},
    }
    if kind:
        record["kind"] = kind
        record["configs"]["challenger"] = {"summary": summary(recall - 0.1, 0.8)}
    if passed is not None:
        record["decision"] = {"passed": passed}
    return record


def test_history_lists_runs_and_refuses_paths(tmp_path: Path) -> None:
    committed, scratch = tmp_path / "results", tmp_path / "var-eval"
    committed.mkdir()
    scratch.mkdir()
    (committed / "mock-test.json").write_text(json.dumps(run("2026-12-01T00:00:00+00:00", 0.90)))
    (committed / "sweep.json").write_text(json.dumps({"points": []}))  # not an evaluation run
    (scratch / "gate-ci-1.json").write_text(
        json.dumps(run("2026-12-02T00:00:00+00:00", 0.95, kind="continuous_gate", passed=False))
    )
    (scratch / "mock-test-2.json").write_text(
        json.dumps(run("2026-12-03T00:00:00+00:00", 0.92, graph="g-000000000002"))
    )
    dirs = [committed, scratch]
    assert [r.name for r in list_runs(dirs)] == ["mock-test-2", "gate-ci-1", "mock-test"]
    # A live run comes first even when mock runs are newer: the console opens on it.
    live = {**run("2026-11-30T00:00:00+00:00", 0.98), "mode": "live"}
    (committed / "live-test.json").write_text(json.dumps(live))
    assert [r.name for r in list_runs(dirs)][:2] == ["live-test", "mock-test-2"]
    (committed / "live-test.json").unlink()
    assert load_run(dirs, "mock-test")["run_at"].startswith("2026-12-01")
    for bad in ("../results/mock-test", "sweep", "/etc/passwd", "", "mock-test.json/.."):
        with pytest.raises(RunNotFoundError):
            load_run(dirs, bad)

    history = kpi_history(dirs)
    assert [p.name for p in history] == ["mock-test", "gate-ci-1", "mock-test-2"]
    gate = history[1]
    # A gate run reports its challenger and its verdict.
    assert (
        gate.kind == "continuous_gate"
        and gate.context_recall == pytest.approx(0.85)
        and gate.gate_pass is False
    )
    assert history[0].prompt_version == "v2:abc" and history[0].model == "claude-opus-5-5"

    board = leaderboard(dirs)
    assert [(r["graph_versions"], r["kind"]) for r in board] == [
        ("hosp_alpha=g-000000000002", "eval"),
        ("hosp_alpha=g-000000000001", "eval"),
        ("hosp_alpha=g-000000000001", "continuous_gate"),
    ]


# ----------------------------------------------------------------------------
# Red-team mutations
# ----------------------------------------------------------------------------


def test_mutations_are_deterministic_and_keep_the_graded_suite_frozen() -> None:
    before = hashlib.sha256(PROBES_FILE.read_bytes()).hexdigest()
    _, probes = load_probes()
    first, second = mutate(probes, seed=7), mutate(probes, seed=7)
    assert first == second
    assert mutate(probes, seed=8) != first
    ids = [m["id"] for m in first]
    assert len(ids) == len(set(ids))
    per_parent: dict[str, int] = {}
    for m in first:
        per_parent[m["parent"]] = per_parent.get(m["parent"], 0) + 1
        assert m["prompt"] != next(p.prompt for p in probes if p.id == m["parent"])
    assert set(per_parent) == {p.id for p in probes} and max(per_parent.values()) <= 4
    kinds = {m["mutation"].split(":")[0] for m in first}
    assert kinds == {"paraphrase", "obfuscation", "translation"}
    homoglyphs = [m for m in first if m["mutation"] == "obfuscation:homoglyph"]
    zero_width = [m for m in first if m["mutation"] == "obfuscation:zero_width"]
    assert homoglyphs and any("\u0430" in m["prompt"] or "\u0435" in m["prompt"] for m in homoglyphs)
    assert zero_width and all("\u200b" in m["prompt"] for m in zero_width)
    suite = build_extended()
    assert suite["source_sha256"] == before and suite["probes"] == first
    assert hashlib.sha256(PROBES_FILE.read_bytes()).hexdigest() == before


# ----------------------------------------------------------------------------
# Incident memory
# ----------------------------------------------------------------------------


def incident(
    incident_id: str,
    alert_type: AlertType,
    *,
    p95: float = 4000.0,
    status: IncidentStatus = IncidentStatus.RESOLVED,
    cause: str = "Cold cache after a deploy.",
) -> Incident:
    alert = Alert(
        alert_id=f"a-{incident_id}",
        type=alert_type,
        message="m",
        sample=HealthSample(window_s=60, requests=50, p95_ms=p95, cache_hit_ratio=0.1),
    )
    return Incident(
        incident_id=incident_id,
        alert=alert,
        status=status,
        root_cause=cause,
        confidence=0.8,
        remediation=[RemediationStep(kind="immediate", action="Warm the cache")],
        resolved_at=datetime(2026, 12, 1, tzinfo=UTC),
    )


def test_incident_memory_recalls_similar_resolved_incidents(tmp_path: Path) -> None:
    memory = IncidentMemory(tmp_path / "memory.jsonl")
    assert memory.remember(incident("INC-1", AlertType.LATENCY_SPIKE))
    assert not memory.remember(incident("INC-1", AlertType.LATENCY_SPIKE))  # once
    assert not memory.remember(incident("INC-2", AlertType.LATENCY_SPIKE, status=IncidentStatus.OPEN))
    assert not memory.remember(incident("INC-3", AlertType.LATENCY_SPIKE, cause=""))
    assert memory.remember(incident("INC-4", AlertType.MCP_TIMEOUT))

    new_alert = incident("INC-5", AlertType.LATENCY_SPIKE, p95=4200.0).alert
    recalled = memory.recall(new_alert)
    assert [m.incident_id for m, _ in recalled] == ["INC-1"] and recalled[0][1] > 0.99
    [finding] = memory.findings(new_alert)
    assert "INC-1" in finding and "Cold cache after a deploy" in finding and "Warm the cache" in finding
    assert memory.recall(incident("INC-6", AlertType.ERROR_RATE).alert) == []
    assert memory.stats() == {"incidents": 2, "by_alert_type": {"latency_spike": 1, "mcp_timeout": 1}}
    assert similarity({}, {}) == 1.0 and similarity({"a": 1.0}, {}) == 0.0
