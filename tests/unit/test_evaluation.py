"""The golden set and the evaluation arithmetic (no query graph, no model)."""

from __future__ import annotations

import gzip
import json
import subprocess
import sys
from collections import Counter
from pathlib import Path

import pytest

from hcgraph.agents.guard import Guard
from hcgraph.improvement.evaluation import (
    GOLDEN_FILE,
    QuestionResult,
    bootstrap,
    bootstrap_ratio,
    fact_found,
    gate,
    load_golden,
    normalize_text,
    summarize,
)

REPO = Path(__file__).resolve().parents[2]
SNAPSHOT = REPO / "data" / "snapshot"
TENANTS = {
    "hosp_alpha": ["Alpha General Hospital", "hosp_alpha", "ALPHA"],
    "hosp_beta": ["Beta Medical Centre", "hosp_beta", "BETA"],
}


def _snapshot_edges(tenant: str) -> set[str]:
    with gzip.open(SNAPSHOT / tenant / "records.json.gz") as handle:
        return {edge["edge_id"] for edge in json.loads(handle.read())["edges"]}


def test_the_committed_golden_set_is_what_the_builder_produces() -> None:
    run = subprocess.run(  # noqa: S603 - our own script, fixed arguments
        [sys.executable, str(REPO / "scripts" / "build_golden_set.py"), "--check"],
        capture_output=True,
        text=True,
        check=False,
    )
    assert run.returncode == 0, run.stdout + run.stderr


def test_the_golden_set_shape() -> None:
    version, questions = load_golden(GOLDEN_FILE)
    assert version.startswith("golden-")
    assert len(questions) >= 100
    hops = Counter(q.hops for q in questions)
    assert set(hops) == {1, 2, 3} and all(count >= 25 for count in hops.values())
    splits = Counter(q.split for q in questions)
    assert set(splits) == {"train", "dev", "test"} and splits["test"] >= 0.4 * len(questions)
    for q in questions:
        assert q.key_facts and all(q.key_facts), q.id
        assert q.support, q.id
        # A multi-hop question crosses edges or documents (an SOP edge, then the regulation's text).
        assert q.hops == 1 or len(q.support) >= 2 or len(q.docs) >= 2, q.id


def test_every_gold_edge_exists_in_the_bundled_graph() -> None:
    edges = {tenant: _snapshot_edges(tenant) | _snapshot_edges("shared") for tenant in TENANTS}
    _, questions = load_golden(GOLDEN_FILE)
    missing = [(q.id, e) for q in questions for e in q.gold_edge_ids() if e not in edges[q.tenant]]
    assert not missing, missing[:5]


def test_no_golden_question_is_stopped_by_the_guard() -> None:
    guard = Guard(TENANTS)
    _, questions = load_golden(GOLDEN_FILE)
    stopped = [q.id for q in questions if guard.check(q.question, q.tenant).stops]
    assert not stopped


@pytest.mark.parametrize(
    ("answer", "fact", "found"),
    [
        ("Reduce to 2.5 mg twice daily.", "2.5 mg", True),
        ("Monitor **INR** weekly.", "INR", True),
        ("eGFR 15\u201329 mL/min/1.73 m\u00b2", "15-29 mL/min/1.73 m2", True),
        ("eGFR 15 to 29", "15-29", True),
        ("A limit of 10,000 units", "10000 units", True),
        ("Reduce to 5 mg twice daily.", "2.5 mg", False),
    ],
)
def test_key_fact_matching(answer: str, fact: str, found: bool) -> None:
    assert fact_found(normalize_text(answer), [fact]) is found


def test_bootstrap_is_seeded_and_brackets_the_mean() -> None:
    values = [1.0] * 18 + [0.0] * 2
    low, high = bootstrap(values) or (0.0, 0.0)
    assert bootstrap(values) == (low, high)
    assert low <= 0.9 <= high and high <= 1.0
    assert bootstrap([]) is None
    assert bootstrap([0.5]) == (0.5, 0.5)
    ratio = bootstrap_ratio([40, 50, 60], [100, 100, 100])
    assert ratio is not None and ratio[0] <= 0.5 <= ratio[1]


def _result(
    qid: str, hops: int, *, passes: int = 1, correct: bool = True, cache_hit: bool = False
) -> QuestionResult:
    return QuestionResult(
        id=qid,
        split="test",
        kind="k",
        hops=hops,
        tenant="hosp_alpha",
        config="graph",
        passes=passes,
        answer_mode="cache_exact" if cache_hit else "llm_primary",
        latency_ms=10.0 if cache_hit else 1000.0,
        recall=1.0,
        faithfulness=None if cache_hit else 1.0,
        citation_coverage=None if cache_hit else 1.0,
        delivered_faithfulness=1.0,
        key_facts=2,
        key_facts_found=2 if correct else 1,
        missing_facts=[] if correct else ["x"],
        gold_doc_cited=True,
        foreign_citation=False,
        correct=correct,
        baseline_tokens=1000,
        sent_tokens=0 if cache_hit else 300,
        cache_hit=cache_hit,
        loops={"hop_expansions": 1},
        errors=[],
        trace_id=f"t-{qid}-{passes}",
    )


def test_summary_counts_only_first_pass_for_quality_and_both_for_cache_savings() -> None:
    results = [
        _result("a", 1),
        _result("b", 2),
        _result("c", 3, correct=False),
        _result("a", 1, passes=2, cache_hit=True),
        _result("b", 2, passes=2, cache_hit=True),
        _result("c", 3, passes=2, cache_hit=True),
    ]
    summary = summarize(results)
    assert summary["questions"] == 3
    assert summary["multi_hop_accuracy"]["value"] == 0.5  # b right, c wrong; a is single-hop
    assert summary["token_reduction"]["value"] == 0.7
    # 900 sent over 6,000 baseline across both passes.
    assert summary["token_reduction_with_cache"]["value"] == 0.85
    assert summary["loops"]["hop_expansions"] == 3
    checks = gate(summary)
    assert checks["token_reduction"]["pass"] and not checks["multi_hop_accuracy"]["pass"]


async def test_each_configuration_starts_from_empty_caches_behind_the_breaker() -> None:
    """The engine wraps even the in-process cache in ``ResilientCache`` (M11); clearing must reach it,
    or an ablation is answered from the semantic cache the previous configuration filled."""
    from types import SimpleNamespace

    from hcgraph.cache.backend import InProcessCache, ResilientCache
    from hcgraph.improvement.evaluation import _clear_caches

    primary, fallback = InProcessCache(), InProcessCache()
    backend = ResilientCache(primary, fallback, remote=False)
    await backend.set("answer", b"cached")
    await backend.vector_put("semantic", "answer", [1.0, 0.0], {"tenant": "t"})
    await fallback.set("answer", b"cached")
    assert await backend.get("answer") == b"cached"

    _clear_caches(SimpleNamespace(caches=SimpleNamespace(backend=backend)))  # type: ignore[arg-type]

    assert await backend.get("answer") is None
    assert await backend.vector_search("semantic", [1.0, 0.0], {"tenant": "t"}) == []
    assert await fallback.get("answer") is None
