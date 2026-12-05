"""The frozen state contracts compile into a LangGraph StateGraph and their reducers work."""

from __future__ import annotations

from typing import Any

from langgraph.graph import END, START, StateGraph

from hcgraph.graph.state import IngestState, OpsState, QueryState
from hcgraph.schemas import AnswerMode, TraceEvent


async def test_query_state_cycles_and_appends_trace() -> None:
    async def retrieve(state: QueryState) -> dict[str, Any]:
        radius = state.get("hop_radius", 0) + 1
        return {
            "hop_radius": radius,
            "trace": [TraceEvent(node="hybrid_retrieve", started_ms=0, duration_ms=1)],
        }

    async def check(state: QueryState) -> dict[str, Any]:
        return {"sufficient": state["hop_radius"] >= state["effective_max_hops"]}

    async def finish(state: QueryState) -> dict[str, Any]:
        return {"answer": "ok", "answer_mode": AnswerMode.EXTRACTIVE, "errors": ["none"]}

    graph = StateGraph(QueryState)
    graph.add_node("hybrid_retrieve", retrieve)
    graph.add_node("sufficiency_check", check)
    graph.add_node("finish", finish)
    graph.add_edge(START, "hybrid_retrieve")
    graph.add_edge("hybrid_retrieve", "sufficiency_check")
    graph.add_conditional_edges(
        "sufficiency_check",
        lambda s: "finish" if s["sufficient"] else "hybrid_retrieve",
        {"finish": "finish", "hybrid_retrieve": "hybrid_retrieve"},
    )
    graph.add_edge("finish", END)

    out = await graph.compile().ainvoke(
        {"trace_id": "t", "hospital_tenant_id": "hosp_alpha", "effective_max_hops": 3}
    )
    assert out["hop_radius"] == 3
    assert [e.node for e in out["trace"]] == ["hybrid_retrieve"] * 3
    assert out["answer_mode"] is AnswerMode.EXTRACTIVE and out["errors"] == ["none"]


def test_other_states_compile() -> None:
    for schema in (IngestState, OpsState):
        graph = StateGraph(schema)
        graph.add_node("noop", lambda state: {})
        graph.add_edge(START, "noop")
        graph.add_edge("noop", END)
        assert graph.compile() is not None
