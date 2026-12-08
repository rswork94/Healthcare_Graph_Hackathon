"""M9 gate: the improvement loops, end to end in mock mode (no model, no spend).

- a reviewed failure becomes a regression case that fails, then passes after the fix;
- the continuous gate passes the current configuration and rejects a worse
  configuration and a worse prompt;
- a champion/challenger shadow run reports the same verdicts;
- the hyperparameter sweep tunes on train and dev only and recommends a point;
- the graph promotion gate refuses a candidate version that lost facts.
"""

from __future__ import annotations

import asyncio
import json
import shutil
from pathlib import Path

import pytest
from test_lifecycle import FORMULARY, TENANT, Scenario, scenario  # noqa: F401 - the fixture

from hcgraph.config import get_settings, load_flags, load_hyperparameters
from hcgraph.graph.engine import QueryEngine
from hcgraph.improvement.evaluation import EvalConfig, run_eval, write_results
from hcgraph.improvement.gate import continuous_gate, golden_questions, graph_gate
from hcgraph.improvement.regression import add_case, load_cases, run_cases
from hcgraph.improvement.shadow import shadow_run
from hcgraph.improvement.sweep import RECALL_TOLERANCE, SMALL_GRID, frontier, run_sweep
from hcgraph.pipelines.loaders import TIER_EXTENSION
from hcgraph.versioning.lifecycle import GateNotPassedError

#: "Which drug must be tried before dabigatran ...": the tier is one hop past the step-therapy edge.
TWO_HOP_QUESTION = (
    "Which drug must be tried before dabigatran on our formulary, and which tier is that drug on?"
)
#: Dev questions for the gate: one-, two- and three-hop, both tenants; G2-043 needs two hops.
GATE_IDS = {"G1-023", "G1-035", "G2-006", "G2-016", "G2-043", "G3-002", "G3-022"}


def engine_with(**hyperparameters: int) -> QueryEngine:
    hp = load_hyperparameters().model_copy(update=hyperparameters)
    return QueryEngine(get_settings(), hp, load_flags(), run_background=False)


def test_a_regression_case_fails_then_passes_after_the_fix(tmp_path: Path) -> None:
    path = tmp_path / "regression.yaml"
    case = add_case(
        path,
        tenant="hosp_alpha",
        question=TWO_HOP_QUESTION,
        expect=[["tier 2"]],
        source="feedback fb-000000000001",
        note="The answer named the drug but not its tier.",
    )

    async def run() -> tuple[dict, dict]:  # type: ignore[type-arg]
        engine = engine_with(max_hops=1)  # the defect: traversal stops one hop short
        await engine.start(["hosp_alpha"])
        try:
            before = await run_cases(engine, load_cases(path))
            # The fix: two hops reach the tier of the drug the step-therapy edge names.
            engine.update_hyperparameters(load_hyperparameters().model_copy(update={"max_hops": 2}))
            after = await run_cases(engine, load_cases(path))
        finally:
            await engine.close()
        return before, after

    before, after = asyncio.run(run())
    assert before["failed"] == [case.id]
    assert before["results"][0]["missing"] == ["tier 2"]
    assert after["failed"] == [] and after["passed"] == 1


def test_every_evaluation_runs_the_regression_cases(tmp_path: Path) -> None:
    path = tmp_path / "regression.yaml"
    add_case(path, tenant="hosp_alpha", question=TWO_HOP_QUESTION, expect=[["tier 2"]])

    async def run() -> dict:  # type: ignore[type-arg]
        engine = engine_with()
        await engine.start(["hosp_alpha", "hosp_beta"])
        try:
            return await run_eval(
                engine, splits=("dev",), only_ids={"G1-023"}, cache_pass=False, regression_path=path
            )
        finally:
            await engine.close()

    report = asyncio.run(run())
    assert report["regression"]["cases"] == 1 and report["regression"]["failed"] == []
    assert report["versions"]["prompts"]["costar"].startswith("v3:")


@pytest.fixture
def baseline(tmp_path: Path) -> Path:
    """A baseline run of the gate's questions, measured with this test's (hashed) embeddings."""

    async def run() -> dict:  # type: ignore[type-arg]
        engine = engine_with()
        await engine.start(["hosp_alpha", "hosp_beta"])
        try:
            return await run_eval(
                engine,
                splits=("dev",),
                only_ids=GATE_IDS,
                cache_pass=False,
                configs=(EvalConfig("graph", "Graph RAG"),),
            )
        finally:
            await engine.close()

    return write_results(asyncio.run(run()), tmp_path / "results", name="baseline")


def worse_prompts(tmp_path: Path) -> Path:
    """A copy of the prompts with a newer CO-STAR version that drops the evidence block."""
    target = tmp_path / "prompts"
    shutil.copytree(get_settings().prompts_dir, target)
    latest = max(int(p.stem.rsplit(".v", 1)[1]) for p in target.glob("costar.v*.md"))
    text = (target / f"costar.v{latest}.md").read_text(encoding="utf-8")
    # The last <evidence> element is the block in the dynamic part (the static part mentions the tag).
    start, end = text.rindex("<evidence>"), text.rindex("</evidence>") + len("</evidence>")
    (target / f"costar.v{latest + 1}.md").write_text(text[:start] + text[end:], encoding="utf-8")
    return target


def test_continuous_gate_passes_the_baseline_and_rejects_regressions(tmp_path: Path, baseline: Path) -> None:
    settings = get_settings()
    out = tmp_path / "gate-runs"

    def gate(**kwargs: object) -> dict:  # type: ignore[type-arg]
        return asyncio.run(continuous_gate(settings, baseline, only_ids=GATE_IDS, out_dir=out, **kwargs))  # type: ignore[arg-type]

    same = gate()
    assert same["passed"], same["decision"]
    assert same["notes"] == []

    fewer_hops = gate(hyperparameters=load_hyperparameters().model_copy(update={"max_hops": 1}))
    assert not fewer_hops["passed"]
    assert any(
        r.startswith(("context_recall", "multi_hop_accuracy", "key_fact_recall"))
        for r in fewer_hops["decision"]["reasons"]
    )

    no_evidence = gate(prompts_dir=worse_prompts(tmp_path))
    assert not no_evidence["passed"]
    failed = {c["metric"] for c in no_evidence["decision"]["checks"] if not c["passed"]}
    # Retrieval is unchanged; what the model is given (and so the answer) is worse.
    assert "context_recall" not in failed and failed & {
        "key_fact_recall",
        "faithfulness",
        "citation_coverage",
    }

    # Every gate run is stored for the run list and the KPI history.
    stored = sorted(out.glob("gate-ci-*.json"))
    assert stored and json.loads(stored[-1].read_text(encoding="utf-8"))["kind"] == "continuous_gate"

    # A baseline measured with other embeddings is not comparable: the gate says so.
    run = json.loads(baseline.read_text(encoding="utf-8"))
    run["embedding_model"] = "BAAI/bge-small-en-v1.5"
    other = tmp_path / "other.json"
    other.write_text(json.dumps(run), encoding="utf-8")
    verdict = asyncio.run(continuous_gate(settings, other, only_ids=GATE_IDS, out_dir=out))
    assert not verdict["passed"] and "re-record the baseline" in verdict["decision"]["reasons"][0]


def deterministic_checks(verdict: dict) -> dict[str, bool]:  # type: ignore[type-arg]
    """Pass or fail per metric, leaving out P95 (wall-clock timing is noise in a unit-sized run)."""
    return {c["metric"]: c["passed"] for c in verdict["decision"]["checks"] if c["metric"] != "p95_ms"}


def test_shadow_run_compares_champion_and_challenger(tmp_path: Path) -> None:
    settings = get_settings()
    same = asyncio.run(shadow_run(settings, only_ids=GATE_IDS, out_dir=tmp_path))
    assert same["questions"] == len(GATE_IDS) and all(deterministic_checks(same).values())
    worse = asyncio.run(
        shadow_run(settings, set_values={"max_hops": "1"}, only_ids=GATE_IDS, out_dir=tmp_path)
    )
    assert not worse["passed"] and not all(deterministic_checks(worse).values())
    with pytest.raises(ValueError, match="unknown hyperparameters"):
        asyncio.run(shadow_run(settings, set_values={"hops": "1"}, only_ids=GATE_IDS, out_dir=tmp_path))


def test_sweep_tunes_on_train_and_dev_only() -> None:
    _, questions = golden_questions(splits=("train", "dev"), only_ids=GATE_IDS | {"G2-022", "G2-023"})

    async def run(chosen: list) -> object:  # type: ignore[type-arg]
        engine = engine_with()
        await engine.start(["hosp_alpha", "hosp_beta"])
        try:
            return await run_sweep(engine, chosen, grid=SMALL_GRID)
        finally:
            await engine.close()

    result = asyncio.run(run(questions))
    retrieval = [p for p in result.points if p.stage == "retrieval"]  # type: ignore[attr-defined]
    cache = [p for p in result.points if p.stage == "cache"]  # type: ignore[attr-defined]
    assert [(p.max_hops, p.prune_top_k_edges, p.rrf_k) for p in retrieval] == [(1, 10, 60), (2, 10, 60)]
    assert [p.cache_cosine_threshold for p in cache] == [0.86, 0.97]
    assert {id(p) for p in frontier(retrieval)} == {id(p) for p in retrieval if p.on_frontier}
    assert all(p.sent_tokens_per_question for p in retrieval)
    assert all(p.cache_hit_ratio is not None and p.foreign_cache_hits is not None for p in cache)
    recommended = result.recommended  # type: ignore[attr-defined]
    # The rule: the fewest tokens sent among the settings near the best recall and key-fact recall.
    best = max(p.context_recall or 0.0 for p in retrieval)
    facts = max(p.key_fact_recall or 0.0 for p in retrieval)
    near = [
        p
        for p in retrieval
        if (p.context_recall or 0.0) >= best - RECALL_TOLERANCE
        and (p.key_fact_recall or 0.0) >= facts - RECALL_TOLERANCE
    ]
    assert recommended.sent_tokens_per_question == min(p.sent_tokens_per_question for p in near)  # type: ignore[type-var]
    assert recommended.foreign_cache_hits == 0 or recommended.cache_cosine_threshold == 0.97
    assert recommended.reason.startswith("retrieval: fewest tokens sent")
    assert result.splits == ["dev", "train"] and result.mode == "mock"  # type: ignore[attr-defined]

    _, test_questions = golden_questions(splits=("test",), limit=1)
    with pytest.raises(ValueError, match="test split is for the gate"):
        asyncio.run(run(test_questions))


def strip_tiers(corpus: Path) -> None:
    path = corpus / TENANT / f"{FORMULARY}.json"
    bundle = json.loads(path.read_text(encoding="utf-8"))
    for entry in bundle["entry"]:
        resource = entry["resource"]
        if "extension" in resource:
            resource["extension"] = [
                e for e in resource["extension"] if not str(e.get("url", "")).endswith(TIER_EXTENSION)
            ]
    path.write_text(json.dumps(bundle, indent=2), encoding="utf-8")


def test_graph_gate_refuses_a_version_that_lost_facts(scenario: Scenario) -> None:  # noqa: F811
    _, questions = golden_questions(tenant=TENANT, splits=("train", "dev", "test"))
    formulary_ids = {q.id for q in questions if FORMULARY in q.docs}

    async def run() -> None:
        first = await scenario.ingest()
        engine = scenario.engine()
        await engine.start([TENANT])
        try:
            strip_tiers(scenario.corpus)
            second = await scenario.ingest()
            await engine.lifecycle.sync(TENANT)
            verdict = await graph_gate(
                scenario.settings,
                TENANT,
                second.graph_version,
                splits=("train", "dev", "test"),
                only_ids=formulary_ids,
            )
            assert not verdict["passed"]
            assert any(r.startswith("context_recall") for r in verdict["decision"]["reasons"])
            registry = engine.lifecycle.registry
            with pytest.raises(GateNotPassedError, match="failed its evaluation gate"):
                registry.promote(TENANT, second.graph_version, actor="test")
            assert registry.load(TENANT).active == first.graph_version
        finally:
            await engine.close()

    asyncio.run(run())
