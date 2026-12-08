"""One place that owns the three MCP servers and every way of calling them.

- **Fixed path** (the query graph's own steps): ``call()`` goes through the
  in-process MCP client, guarded per server by a circuit breaker, a timeout
  and a bounded pool (M11). A timeout or a server error is retried once (with
  half the timeout), then falls back to calling the same service function
  directly, so a slow MCP layer costs latency, never an answer. With the
  server's breaker open the direct call is made at once (status ``bypassed``).
  Every call is recorded as an ``McpCall``.
- **Model path**: ``model_tools()`` are LangChain tools backed by the MCP
  servers, bound to the reasoning model and run by a LangGraph ``ToolNode``.
- **HTTP**: ``http_apps()`` are mounted at ``/mcp/<name>/`` behind API-key bearer tokens.

The tenant travels in a context variable set by ``tenant_scope``; no tool takes it.
"""

from __future__ import annotations

import asyncio
import functools
import json
import logging
import time
import warnings
from collections.abc import Callable
from contextlib import AsyncExitStack
from typing import Any

from fastmcp import FastMCP
from langchain_core.tools import BaseTool

from hcgraph.logsetup import log
from hcgraph.mcp_servers import azure_cosmos_graph, clinical_terminology, telemetry_store
from hcgraph.mcp_servers.azure_cosmos_graph import GraphService
from hcgraph.mcp_servers.context import ApiKeyVerifier, current_tenant
from hcgraph.reliability import tracing
from hcgraph.reliability.breaker import CircuitBreaker
from hcgraph.reliability.dependency import (
    Dependency,
    DependencyRegistry,
    DependencyUnavailableError,
    mcp_dependency,
)
from hcgraph.schemas import McpCall
from hcgraph.security import Principal
from hcgraph.storage.faults import FaultInjector, FaultKind
from hcgraph.storage.telemetry import LocalTelemetryStore
from hcgraph.terminology.gazetteer import Gazetteer

warnings.filterwarnings("ignore", message=".*langchain.mcp.*")
from langchain.mcp import MCPAdapter  # noqa: E402

logger = logging.getLogger(__name__)

TERMINOLOGY = clinical_terminology.SERVER_NAME
GRAPH = azure_cosmos_graph.SERVER_NAME
TELEMETRY = telemetry_store.SERVER_NAME

#: URL path segment of each server under /mcp/.
HTTP_PATHS = {TERMINOLOGY: "terminology", GRAPH: "graph", TELEMETRY: "telemetry"}

#: Tools the reasoning model may call itself (besides the three typed tools).
MODEL_TOOL_NAMES = {
    TERMINOLOGY: ("lookup_rxnorm", "lookup_icd10", "lookup_cpt"),
    GRAPH: ("find_paths", "get_entity"),
}


def payload(result: Any) -> dict[str, Any]:
    """LangChain tool output -> the dictionary the MCP tool returned."""
    if isinstance(result, dict):
        return result
    if isinstance(result, tuple) and result:
        return payload(result[0])
    if isinstance(result, str):
        try:
            loaded = json.loads(result)
        except json.JSONDecodeError:
            return {"error": "tool_error", "detail": result[:300]}
        return loaded if isinstance(loaded, dict) else {"result": loaded}
    if isinstance(result, list):
        for block in result:
            text = block.get("text") if isinstance(block, dict) else getattr(block, "text", None)
            if text:
                return payload(text)
    return {"error": "tool_error", "detail": f"unexpected tool output {type(result).__name__}"}


def _throttled(text: str) -> bool:
    """A graph-store 429 surfaced through the MCP layer."""
    return "TooManyRequests" in text or "429" in text


class McpToolError(RuntimeError):
    """The MCP tool answered with an error payload."""

    def __init__(self, result: dict[str, Any]) -> None:
        super().__init__(str(result.get("detail", result.get("error", "tool_error")))[:300])
        self.result = result


#: Worst status first: what an ``McpCall`` reports when several things happened.
_SEVERITY = {"timeout": 3, "throttled": 2, "error": 1, "ok": 0}


def _worst(current: str, new: str) -> str:
    return new if _SEVERITY.get(new, 0) > _SEVERITY.get(current, 0) else current


class McpHub:
    def __init__(
        self,
        *,
        gazetteer: Gazetteer,
        graph: GraphService,
        telemetry: LocalTelemetryStore,
        faults: FaultInjector | None = None,
        timeout_ms: int = 800,
        deps: DependencyRegistry | None = None,
    ) -> None:
        self.gazetteer = gazetteer
        self.graph = graph
        self.telemetry = telemetry
        self.faults = faults
        self.timeout_s = timeout_ms / 1000
        self.deps: dict[str, Dependency] = {}
        for server in (TERMINOLOGY, GRAPH, TELEMETRY):
            found = deps.get(mcp_dependency(server)) if deps is not None else None
            self.deps[server] = found or Dependency(
                mcp_dependency(server),
                breaker=CircuitBreaker(mcp_dependency(server)),
                timeout_s=self.timeout_s,
                max_concurrent=64,
            )
        self.retries_total = 0
        self.direct_total = 0
        self.bypassed_total = 0
        self.servers: dict[str, FastMCP] = {
            TERMINOLOGY: clinical_terminology.build_server(gazetteer),
            GRAPH: azure_cosmos_graph.build_server(graph),
            TELEMETRY: telemetry_store.build_server(telemetry),
        }
        self._stack: AsyncExitStack | None = None
        self._tools: dict[str, dict[str, BaseTool]] = {}
        self.calls_total = 0
        self.timeouts_total = 0

    # --- lifecycle --------------------------------------------------------------

    async def start(self) -> None:
        if self._stack is not None:
            return
        stack = AsyncExitStack()
        for name, server in self.servers.items():
            adapter = await stack.enter_async_context(MCPAdapter(server))
            self._tools[name] = {tool.name: tool for tool in await adapter.list_tools()}
        self._stack = stack

    async def close(self) -> None:
        if self._stack is not None:
            await self._stack.aclose()
            self._stack = None
            self._tools.clear()

    @property
    def started(self) -> bool:
        return self._stack is not None

    def tool_names(self) -> dict[str, list[str]]:
        return {server: sorted(tools) for server, tools in self._tools.items()}

    # --- fixed path -------------------------------------------------------------

    async def call(self, server: str, tool: str, args: dict[str, Any]) -> tuple[dict[str, Any], McpCall]:
        """``server.tool`` via MCP (one retry), then the service directly (at once if its breaker is open)."""
        started = time.perf_counter()
        status = "ok"
        result: dict[str, Any] | None = None
        self.calls_total += 1
        dependency = self.deps[server]
        mcp_tool = self._tools.get(server, {}).get(tool)
        with tracing.tool_span(tool, server) as span:
            for attempt in range(2):
                if mcp_tool is None:
                    status = "error"
                    break
                timeout = self.timeout_s if attempt == 0 else self.timeout_s / 2
                if attempt:
                    self.retries_total += 1
                try:
                    result = await dependency.call(
                        functools.partial(self._attempt, server, mcp_tool, args, timeout),
                        timeout_s=timeout,
                    )
                    break
                except DependencyUnavailableError:
                    self.bypassed_total += 1
                    status = "bypassed" if status == "ok" else status
                    break
                except TimeoutError:
                    self.timeouts_total += 1
                    status = _worst(status, "timeout")
                except Exception as exc:
                    status = _worst(status, "throttled" if _throttled(str(exc)) else "error")
                    log(
                        logger,
                        logging.WARNING,
                        "mcp call failed",
                        server=server,
                        tool=tool,
                        error=type(exc).__name__,
                    )
            if result is None:
                self.direct_total += 1
                dependency.fell_back()
                try:
                    result = await self._direct(server, tool, args)
                    if status == "ok":
                        status = "error"
                except Exception as exc:
                    result = {"error": "unavailable", "detail": type(exc).__name__}
            if status not in {"ok", "bypassed"}:
                tracing.record_error(span, status)
        duration = (time.perf_counter() - started) * 1000
        return result, McpCall(server=server, tool=tool, status=status, duration_ms=round(duration, 2))

    async def _attempt(
        self, server: str, mcp_tool: BaseTool, args: dict[str, Any], timeout_s: float
    ) -> dict[str, Any]:
        if self.faults is not None:
            if self.faults.hit(FaultKind.MCP_DOWN, server) is not None:
                raise ConnectionError(f"{server} is down (injected)")
            injected = self.faults.hit(FaultKind.MCP_TIMEOUT, server)
            if injected is not None:
                await asyncio.sleep((injected.latency_ms or int(timeout_s * 2000)) / 1000)
        result = payload(await mcp_tool.ainvoke(args))
        if "error" in result and result.get("error") != "query_rejected":
            raise McpToolError(result)
        return result

    def describe(self) -> dict[str, Any]:
        return {
            "calls": self.calls_total,
            "timeouts": self.timeouts_total,
            "retries": self.retries_total,
            "direct": self.direct_total,
            "bypassed": self.bypassed_total,
        }

    async def _direct(self, server: str, tool: str, args: dict[str, Any]) -> dict[str, Any]:
        """The same function the MCP tool wraps, called without MCP (the documented fallback)."""
        tenant = current_tenant()
        g = self.gazetteer
        if server == TERMINOLOGY:
            direct: dict[str, Callable[..., dict[str, Any]]] = {
                "lookup_rxnorm": lambda name: clinical_terminology.lookup_rxnorm(g, name),
                "lookup_icd10": lambda code_or_term: clinical_terminology.lookup_icd10(g, code_or_term),
                "lookup_cpt": lambda code_or_term: clinical_terminology.lookup_cpt(g, code_or_term),
                "normalize_entity": lambda mention, type_hint=None: clinical_terminology.normalize_entity(
                    g, mention, type_hint
                ),
                "expand_synonyms": lambda term: clinical_terminology.expand_synonyms(g, term),
            }
            return direct[tool](**args)
        if server == GRAPH:
            # Straight from the in-memory snapshot: also the path when the store is throttling.
            from hcgraph.mcp_servers import graph_service

            snapshot = await self.graph.snapshots.get(tenant)
            if snapshot is None:
                return {"error": "no_graph"}
            if tool == "traverse_subgraph":
                return graph_service.traverse(
                    snapshot,
                    args["seed_entity_ids"],
                    args.get("max_hops", 2),
                    args.get("top_k_edges_per_node"),
                )
            if tool == "find_paths":
                return graph_service.find_paths(
                    snapshot, args["source_id"], args["target_id"], args.get("max_length", 4)
                )
            if tool == "get_entity":
                return graph_service.get_entity(snapshot, args["entity_id"])
            if tool in {"cypher_query", "gremlin_query"}:
                from hcgraph.mcp_servers import cypher, gremlin

                try:
                    if tool == "cypher_query":
                        return cypher.run(snapshot, args["query"])
                    return gremlin.run(snapshot, args["query"])
                except (cypher.CypherError, gremlin.GremlinError) as exc:
                    return {"error": "query_rejected", "detail": str(exc), "row_count": 0, "result_count": 0}
        if server == TELEMETRY:
            if tool == "query_metrics":
                return telemetry_store.query_metrics(
                    self.telemetry, tenant, args.get("window_s", 300), args.get("metrics")
                )
            if tool == "get_traces":
                return await telemetry_store.get_traces(
                    self.telemetry,
                    tenant,
                    args.get("minutes", 15),
                    args.get("answer_mode"),
                    args.get("errors_only", False),
                    args.get("limit", 20),
                )
            if tool == "list_incidents":
                return await telemetry_store.list_incidents(
                    self.telemetry, args.get("status"), args.get("limit", 10)
                )
            if tool == "get_incident":
                return await telemetry_store.get_incident(self.telemetry, args["incident_id"])
        raise LookupError(f"no direct fallback for {server}.{tool}")

    # --- model path ---------------------------------------------------------------

    def model_tools(self, servers: dict[str, tuple[str, ...]] | None = None) -> list[BaseTool]:
        """MCP-backed LangChain tools the reasoning model may call (the tenant still comes from context)."""
        chosen = servers or MODEL_TOOL_NAMES
        return [
            self._tools[s][t] for s, names in chosen.items() for t in names if t in self._tools.get(s, {})
        ]

    def server_of(self, tool_name: str) -> str | None:
        for server, tools in self._tools.items():
            if tool_name in tools:
                return server
        return None

    # --- HTTP -------------------------------------------------------------------------

    def http_apps(self, authenticate: Callable[[str | None], Principal | None]) -> dict[str, Any]:
        """Starlette apps to mount at ``/mcp/<path>/``: one FastMCP instance each, behind API-key auth."""
        auth = ApiKeyVerifier(authenticate)
        builders: dict[str, FastMCP] = {
            TERMINOLOGY: clinical_terminology.build_server(self.gazetteer, auth=auth),
            GRAPH: azure_cosmos_graph.build_server(self.graph, auth=auth),
            TELEMETRY: telemetry_store.build_server(self.telemetry, auth=auth),
        }
        return {HTTP_PATHS[name]: server.http_app(path="/") for name, server in builders.items()}
