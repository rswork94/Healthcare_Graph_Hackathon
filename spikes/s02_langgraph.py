"""Spike 2: LangGraph 1.2 features the plan depends on.

Questions:
- Cyclic StateGraph with conditional edges and a loop counter.
- Checkpointers (in-memory, async SQLite) and state history, for the replay scrubber and resumable ingest.
- interrupt() / Command(resume=...), for human approval of risky remediation.
- Streaming: node updates plus custom events, for the live DAG view.
- A subgraph used as a node (the RCA subgraph).
- Per-invocation overhead of a 12-node graph: does the framework fit a < 400 ms cache-hit budget?
"""

from __future__ import annotations

import asyncio
import operator
import tempfile
from pathlib import Path
from typing import Annotated, Any, TypedDict

import langgraph
from _common import percentiles, write_result
from langgraph.checkpoint.memory import InMemorySaver
from langgraph.checkpoint.sqlite.aio import AsyncSqliteSaver
from langgraph.config import get_stream_writer
from langgraph.graph import END, START, StateGraph
from langgraph.types import Command, RetryPolicy, interrupt


class State(TypedDict, total=False):
    query: str
    hops: int
    max_hops: int
    sufficient: bool
    visited: Annotated[list[str], operator.add]
    approved: bool
    report: str


async def retrieve(state: State) -> dict[str, Any]:
    writer = get_stream_writer()
    hops = state.get("hops", 0) + 1
    writer({"event": "retrieve", "hops": hops})
    return {"hops": hops, "visited": [f"retrieve@{hops}"]}


async def sufficiency_check(state: State) -> dict[str, Any]:
    return {"sufficient": state["hops"] >= 2, "visited": ["sufficiency_check"]}


def route(state: State) -> str:
    if state["sufficient"] or state["hops"] >= state.get("max_hops", 3):
        return "reason"
    return "retrieve"


async def reason(state: State) -> dict[str, Any]:
    return {"visited": ["reason"]}


async def approval(state: State) -> dict[str, Any]:
    answer = interrupt({"question": "Flush the answer cache?", "action": "flush_cache"})
    return {"approved": bool(answer), "visited": ["approval"]}


def build_cyclic(checkpointer: Any = None, with_approval: bool = False) -> Any:
    g = StateGraph(State)
    g.add_node("retrieve", retrieve, retry_policy=RetryPolicy(max_attempts=2))
    g.add_node("sufficiency_check", sufficiency_check)
    g.add_node("reason", reason)
    g.add_edge(START, "retrieve")
    g.add_edge("retrieve", "sufficiency_check")
    g.add_conditional_edges("sufficiency_check", route, {"retrieve": "retrieve", "reason": "reason"})
    if with_approval:
        g.add_node("approval", approval)
        g.add_edge("reason", "approval")
        g.add_edge("approval", END)
    else:
        g.add_edge("reason", END)
    return g.compile(checkpointer=checkpointer)


def build_linear(n: int, checkpointer: Any = None) -> Any:
    async def noop(state: State) -> dict[str, Any]:
        return {"visited": ["n"]}

    g = StateGraph(State)
    names = [f"n{i}" for i in range(n)]
    for name in names:
        g.add_node(name, noop)
    g.add_edge(START, names[0])
    for a, b in zip(names, names[1:], strict=False):
        g.add_edge(a, b)
    g.add_edge(names[-1], END)
    return g.compile(checkpointer=checkpointer)


async def overhead(graph: Any, runs: int, with_thread: bool) -> dict[str, float]:
    import time

    samples = []
    for i in range(runs):
        cfg = {"configurable": {"thread_id": f"t{i}"}} if with_thread else {}
        start = time.perf_counter()
        await graph.ainvoke({"query": "q", "visited": []}, cfg)
        samples.append((time.perf_counter() - start) * 1000)
    return percentiles(samples[20:])


async def main() -> None:
    result: dict[str, Any] = {"langgraph_version": getattr(langgraph, "__version__", "see uv.lock")}

    # 1. cycle
    out = await build_cyclic().ainvoke({"query": "q", "max_hops": 3, "visited": []})
    result["cycle"] = {
        "hops": out["hops"],
        "visited": out["visited"],
        "looped": out["visited"].count("sufficiency_check") == 2,
    }

    # 2. streaming: updates + custom events
    events: list[str] = []
    async for mode, chunk in build_cyclic().astream(
        {"query": "q", "max_hops": 3, "visited": []}, stream_mode=["updates", "custom"]
    ):
        events.append(f"{mode}:{next(iter(chunk))}" if isinstance(chunk, dict) else f"{mode}:{chunk}")
    result["streaming"] = {"events": events, "has_custom": any(e.startswith("custom") for e in events)}

    # 3. interrupt / resume with a checkpointer, plus state history
    graph = build_cyclic(InMemorySaver(), with_approval=True)
    cfg = {"configurable": {"thread_id": "approval-1"}}
    first = await graph.ainvoke({"query": "q", "max_hops": 3, "visited": []}, cfg)
    interrupted = "__interrupt__" in first
    resumed = await graph.ainvoke(Command(resume=True), cfg)
    history = [s async for s in graph.aget_state_history(cfg)]
    result["interrupt"] = {
        "paused": interrupted,
        "payload": first["__interrupt__"][0].value if interrupted else None,
        "approved_after_resume": resumed.get("approved"),
        "checkpoints_in_history": len(history),
        "history_next_nodes": [list(s.next) for s in reversed(history)],
    }

    # 4. async SQLite checkpointer (durable)
    with tempfile.TemporaryDirectory() as tmp:
        db = Path(tmp) / "ckpt.sqlite"
        async with AsyncSqliteSaver.from_conn_string(str(db)) as saver:
            g2 = build_cyclic(saver)
            cfg2 = {"configurable": {"thread_id": "durable-1"}}
            await g2.ainvoke({"query": "q", "max_hops": 3, "visited": []}, cfg2)
            snap = await g2.aget_state(cfg2)
            result["sqlite_checkpointer"] = {"ok": snap.values["hops"] == 2, "file_bytes": db.stat().st_size}

    # 5. subgraph as a node
    class Ops(TypedDict, total=False):
        alert: str
        report: str

    async def collect(state: Ops) -> dict[str, Any]:
        return {"report": f"evidence for {state['alert']}"}

    async def write(state: Ops) -> dict[str, Any]:
        return {"report": state["report"] + " -> report written"}

    rca = StateGraph(Ops)
    rca.add_node("collect_evidence", collect)
    rca.add_node("write_report", write)
    rca.add_edge(START, "collect_evidence")
    rca.add_edge("collect_evidence", "write_report")
    rca.add_edge("write_report", END)

    async def health(state: Ops) -> dict[str, Any]:
        return {"alert": "latency_spike"}

    ops = StateGraph(Ops)
    ops.add_node("sre_health_check", health)
    ops.add_node("rca", rca.compile())
    ops.add_edge(START, "sre_health_check")
    ops.add_conditional_edges(
        "sre_health_check", lambda s: "rca" if s.get("alert") else END, {"rca": "rca", END: END}
    )
    ops.add_edge("rca", END)
    ops_out = await ops.compile().ainvoke({})
    result["subgraph"] = {"report": ops_out["report"]}
    result["mermaid_available"] = "graph TD" in ops.compile().get_graph(xray=True).draw_mermaid()

    # 6. framework overhead, 12 no-op nodes
    result["overhead_12_nodes"] = {
        "no_checkpointer": await overhead(build_linear(12), 220, with_thread=False),
        "in_memory_checkpointer": await overhead(build_linear(12, InMemorySaver()), 220, with_thread=True),
    }

    # 7. node timeout support
    async def slow(state: State) -> dict[str, Any]:
        await asyncio.sleep(0.5)
        return {"visited": ["slow"]}

    g3 = StateGraph(State)
    g3.add_node("slow", slow, timeout=0.05)
    g3.add_edge(START, "slow")
    g3.add_edge("slow", END)
    try:
        await g3.compile().ainvoke({"visited": []})
        result["node_timeout"] = "not enforced"
    except Exception as exc:
        result["node_timeout"] = f"enforced: {type(exc).__name__}"

    write_result("s02_langgraph", result)


if __name__ == "__main__":
    asyncio.run(main())
