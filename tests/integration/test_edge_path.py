"""The edge path: an exact cache hit is served by the query graph's own nodes, without the scheduler.

``QueryPaths.edge`` must give what the compiled graph gives for the same hit (the same
nodes in the same order, the same answer), must still run the SRE gate and the guard, and
must stand aside for anything the exact key does not cover: threads, ``as_of``, internal
callers. A paraphrase answered by the semantic layer is stored as an alias, so its second
ask is an exact lookup that still reports ``cache_semantic`` and the hit's cosine.
"""

from __future__ import annotations

from collections.abc import AsyncIterator
from datetime import date
from typing import Any

import pytest

from hcgraph.agents.guard import Category, GuardVerdict
from hcgraph.config import Settings, load_flags, load_hyperparameters
from hcgraph.graph.engine import QueryEngine
from hcgraph.schemas import AnswerMode, QueryRequest, QueryResponse
from hcgraph.security import Principal, Role

ALPHA = Principal(key_id="key_alpha", hospital_tenant_id="hosp_alpha", role=Role.OPERATOR)
BETA = Principal(key_id="key_beta", hospital_tenant_id="hosp_beta", role=Role.VIEWER)
QUESTION = "What prior authorization is required when clarithromycin is co-prescribed with apixaban?"
PARAPHRASE = "Which prior authorization is required when clarithromycin is co-prescribed with apixaban?"
HIT_NODES = [
    "sre_gate",
    "red_team_guard",
    "phi_scrub_in",
    "understand_query",
    "entity_resolve",
    "cache_lookup",
    "phi_scrub_out",
    "cache_store",
]


@pytest.fixture
async def engine(isolated_settings: Settings) -> AsyncIterator[QueryEngine]:
    built = QueryEngine(isolated_settings, load_hyperparameters(), load_flags(), run_background=False)
    await built.start(["hosp_alpha"])
    yield built
    await built.close()


def nodes(response: QueryResponse) -> list[str]:
    return [event.node for event in response.trace]


def detail(response: QueryResponse, node: str) -> dict[str, Any]:
    return next(e.detail for e in response.trace if e.node == node)


async def ask(
    engine: QueryEngine, query: str = QUESTION, principal: Principal = ALPHA, **kwargs: Any
) -> QueryResponse:
    return await engine.answer(principal, QueryRequest(query=query, **kwargs))


async def test_an_exact_hit_takes_the_edge_path_and_matches_the_graph(engine: QueryEngine) -> None:
    first = await ask(engine)
    assert first.answer_mode is AnswerMode.LLM_PRIMARY
    assert engine.counters["edge_hits"] == 0

    edge = await ask(engine)
    assert engine.counters["edge_hits"] == 1
    assert edge.answer_mode is AnswerMode.CACHE_EXACT
    assert detail(edge, "cache_lookup") == {"hit": "exact", "stale": False, "path": "edge"}
    assert nodes(edge) == HIT_NODES

    # The same hit through the compiled graph: the same nodes, the same answer, no "path" marker.
    engine.settings = engine.settings.model_copy(update={"edge_cache": False})
    graph = await ask(engine)
    assert engine.counters["edge_hits"] == 1
    assert graph.answer_mode is AnswerMode.CACHE_EXACT
    assert nodes(graph) == HIT_NODES
    assert "path" not in detail(graph, "cache_lookup")
    per_request = {"trace_id", "created_at"}
    assert (edge.answer, edge.citations) == (graph.answer, graph.citations)
    assert edge.provenance.model_dump(exclude=per_request) == graph.provenance.model_dump(exclude=per_request)
    assert edge.answer == first.answer

    # One exact hit is counted once per request, whichever path served it.
    assert engine.caches.counters.answer_exact.hits == 2


async def test_the_edge_path_still_runs_the_guard(
    engine: QueryEngine, monkeypatch: pytest.MonkeyPatch
) -> None:
    await ask(engine)

    def block(*_: Any, **__: Any) -> GuardVerdict:
        return GuardVerdict("block", Category.JAILBREAK, layer="test")

    monkeypatch.setattr(engine.guard, "check", block)
    refused = await ask(engine)
    assert refused.answer_mode is AnswerMode.REFUSED
    assert "cache_lookup" not in nodes(refused)
    assert engine.counters["edge_hits"] == 1  # the guard answered on the edge path, before any cache read


async def test_threads_and_as_of_bypass_the_edge_path(engine: QueryEngine) -> None:
    await ask(engine)
    await ask(engine, thread_id="t-1")
    await ask(engine, as_of=date(2025, 6, 1))
    assert engine.counters["edge_hits"] == 0


async def test_an_exact_entry_never_crosses_tenants_on_the_edge_path(engine: QueryEngine) -> None:
    await ask(engine)
    beta = await ask(engine, principal=BETA)
    assert beta.answer_mode not in {AnswerMode.CACHE_EXACT, AnswerMode.CACHE_SEMANTIC}
    assert engine.counters["edge_hits"] == 0


async def test_a_semantic_hit_is_stored_as_an_alias_for_the_paraphrase(engine: QueryEngine) -> None:
    # Hashed test vectors need a lower threshold (as in test_query_graph).
    engine.hyperparameters = engine.hyperparameters.model_copy(update={"cache_cosine_threshold": 0.8})
    await ask(engine)
    semantic = await ask(engine, PARAPHRASE)
    assert semantic.answer_mode is AnswerMode.CACHE_SEMANTIC
    cosine = detail(semantic, "cache_lookup")["cosine"]

    alias = await ask(engine, PARAPHRASE)
    assert engine.counters["edge_hits"] == 1
    assert alias.answer_mode is AnswerMode.CACHE_SEMANTIC
    assert detail(alias, "cache_lookup") == {
        "hit": "semantic_alias",
        "stale": False,
        "cosine": pytest.approx(cosine, abs=1e-4),
        "path": "edge",
    }
    assert alias.answer == semantic.answer
    assert engine.caches.counters.answer_semantic.hits == 1  # the second ask never ran a vector search


async def test_aliases_can_be_switched_off(engine: QueryEngine) -> None:
    engine.hyperparameters = engine.hyperparameters.model_copy(update={"cache_cosine_threshold": 0.8})
    engine.settings = engine.settings.model_copy(update={"semantic_alias": False})
    await ask(engine)
    await ask(engine, PARAPHRASE)
    again = await ask(engine, PARAPHRASE)
    assert again.answer_mode is AnswerMode.CACHE_SEMANTIC
    assert detail(again, "cache_lookup")["hit"] == "semantic"
    assert engine.counters["edge_hits"] == 0
    assert engine.caches.counters.answer_semantic.hits == 2
