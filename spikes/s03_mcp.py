"""Spike 3: FastMCP servers consumed through langchain.mcp.MCPAdapter.

Questions:
- In-process transport: does it work, and what does one tool call cost?
- Tenant isolation: can the server learn the tenant WITHOUT a tool argument?
  In-process -> a contextvar set by the caller; HTTP -> claims of the bearer token.
  Is the contextvar safe under concurrency?
- HTTP transport mounted in FastAPI at /mcp/<name>, protected by a bearer token.
- stdio transport (standalone server script).
- MCP tools inside a LangGraph ToolNode (the model-driven path).
"""

from __future__ import annotations

import asyncio
import contextlib
import contextvars
import socket
import tempfile
import time
import warnings
from pathlib import Path
from typing import Any

import uvicorn
from _common import percentiles, write_result
from fastapi import FastAPI
from fastmcp import FastMCP
from fastmcp.client import Client
from fastmcp.server.auth import StaticTokenVerifier
from fastmcp.server.dependencies import get_access_token
from langchain_core.messages import AIMessage
from langgraph.graph import END, START, MessagesState, StateGraph
from langgraph.prebuilt import ToolNode

warnings.filterwarnings("ignore", message=".*langchain.mcp.*")
from langchain.mcp import MCPAdapter  # noqa: E402

TENANT: contextvars.ContextVar[str | None] = contextvars.ContextVar("hospital_tenant_id", default=None)

RXNORM = {"simvastatin": "36567", "clarithromycin": "21212", "apixaban": "1364430"}
TOKENS = {
    "tok-alpha": {"client_id": "key-alpha", "scopes": ["mcp:read"], "tenant": "hosp_alpha"},
    "tok-beta": {"client_id": "key-beta", "scopes": ["mcp:read"], "tenant": "hosp_beta"},
}


def resolve_tenant() -> str:
    """Server-side tenant: token claims over HTTP, contextvar in-process. Never a tool argument."""
    token = get_access_token()
    if token is not None:
        return str(token.claims["tenant"])
    tenant = TENANT.get()
    if tenant is None:
        raise PermissionError("no tenant in context")
    return tenant


def build_server(auth: Any = None) -> FastMCP:
    server = FastMCP("mcp-clinical-terminology", auth=auth)

    @server.tool
    def lookup_rxnorm(name: str) -> dict[str, str]:
        """Return the RxNorm concept ID (RxCUI) for a drug name."""
        return {"name": name, "rxcui": RXNORM.get(name.lower(), ""), "tenant_seen": resolve_tenant()}

    return server


def free_port() -> int:
    with socket.socket() as s:
        s.bind(("127.0.0.1", 0))
        return int(s.getsockname()[1])


def payload(result: Any) -> dict[str, Any]:
    """LangChain tool output -> the structured dict the MCP tool returned."""
    import json

    if isinstance(result, dict):
        return result
    if isinstance(result, str):
        return dict(json.loads(result))
    if isinstance(result, list):
        for block in result:
            text = block.get("text") if isinstance(block, dict) else getattr(block, "text", None)
            if text:
                return dict(json.loads(text))
    raise TypeError(f"unexpected tool output: {type(result)} {result!r}")


async def in_process(result: dict[str, Any]) -> None:
    server = build_server()
    async with MCPAdapter(server) as adapter:
        tools = await adapter.list_tools()
        tool = tools[0]
        result["in_process"] = {
            "tools": [t.name for t in tools],
            "schema_properties": sorted(tool.args.keys()),
            "tenant_is_not_an_argument": "hospital_tenant_id" not in tool.args,
        }

        TENANT.set("hosp_alpha")
        raw = await tool.ainvoke({"name": "simvastatin"})
        result["in_process"]["raw_output_type"] = type(raw).__name__
        first = payload(raw)
        result["in_process"]["first_call"] = first

        samples = []
        for _ in range(220):
            start = time.perf_counter()
            await tool.ainvoke({"name": "apixaban"})
            samples.append((time.perf_counter() - start) * 1000)
        result["in_process"]["call_latency"] = percentiles(samples[20:])

        async def as_tenant(tenant: str) -> bool:
            TENANT.set(tenant)
            await asyncio.sleep(0)
            out = payload(await tool.ainvoke({"name": "clarithromycin"}))
            return bool(out["tenant_seen"] == tenant)

        checks = await asyncio.gather(*(as_tenant(f"hosp_{i % 7}") for i in range(200)))
        result["in_process"]["contextvar_isolated_under_concurrency"] = f"{sum(checks)}/200"

        # Without a tenant the server must refuse.
        async def no_tenant() -> str:
            TENANT.set(None)
            try:
                out = await tool.ainvoke({"name": "apixaban"})
            except Exception as exc:
                return f"refused by exception: {type(exc).__name__}"
            # The adapter turns a server-side error into tool output (so a model can read it)
            # instead of raising. Callers on the fixed path must check for it.
            text = str(out)
            if "tenant_seen" in text:
                return "ALLOWED (bad)"
            return f"refused as tool output (handle_tool_error={tool.handle_tool_error!r}): {text[:120]}"

        result["in_process"]["no_tenant"] = await asyncio.create_task(no_tenant())

        # Model-driven path: a ToolNode executes the tool call an LLM would emit.
        TENANT.set("hosp_beta")
        graph = StateGraph(MessagesState)
        graph.add_node("tools", ToolNode(tools))
        graph.add_edge(START, "tools")
        graph.add_edge("tools", END)
        message = AIMessage(
            content="",
            tool_calls=[{"name": "lookup_rxnorm", "args": {"name": "simvastatin"}, "id": "call_1"}],
        )
        out = await graph.compile().ainvoke({"messages": [message]})
        tool_message = out["messages"][-1]
        result["tool_node"] = {"type": type(tool_message).__name__, "content": payload(tool_message.content)}


async def over_http(result: dict[str, Any]) -> None:
    server = build_server(auth=StaticTokenVerifier(tokens=TOKENS, required_scopes=["mcp:read"]))
    mcp_app = server.http_app(path="/")
    app = FastAPI(lifespan=mcp_app.lifespan)
    app.mount("/mcp/terminology", mcp_app)
    port = free_port()
    uv_server = uvicorn.Server(uvicorn.Config(app, host="127.0.0.1", port=port, log_level="error"))
    task = asyncio.create_task(uv_server.serve())
    while not uv_server.started:
        await asyncio.sleep(0.05)
    url = f"http://127.0.0.1:{port}/mcp/terminology/"
    http: dict[str, Any] = {"url_shape": "/mcp/terminology/"}
    try:
        async with MCPAdapter(Client(url, auth="tok-beta")) as adapter:
            tool = (await adapter.list_tools())[0]
            http["tenant_from_token"] = payload(await tool.ainvoke({"name": "apixaban"}))["tenant_seen"]
            samples = []
            for _ in range(60):
                start = time.perf_counter()
                await tool.ainvoke({"name": "apixaban"})
                samples.append((time.perf_counter() - start) * 1000)
            http["call_latency"] = percentiles(samples[10:])
        for label, auth in (("no_token", None), ("bad_token", "tok-wrong")):
            try:
                async with MCPAdapter(Client(url, auth=auth)) as adapter:
                    await adapter.list_tools()
                http[label] = "ALLOWED (bad)"
            except Exception as exc:
                http[label] = f"rejected: {type(exc).__name__}"
    finally:
        uv_server.should_exit = True
        with contextlib.suppress(Exception):
            await task
    result["http"] = http


async def over_stdio(result: dict[str, Any]) -> None:
    script = '''
from fastmcp import FastMCP
server = FastMCP("mcp-clinical-terminology")

@server.tool
def lookup_icd10(code: str) -> dict[str, str]:
    """Describe an ICD-10 code."""
    return {"code": code, "description": {"N18.3": "Chronic kidney disease, stage 3"}.get(code, "")}

if __name__ == "__main__":
    server.run()
'''
    with tempfile.TemporaryDirectory() as tmp:
        path = Path(tmp) / "terminology_server.py"
        path.write_text(script, encoding="utf-8")
        start = time.perf_counter()
        async with MCPAdapter(path) as adapter:
            tools = await adapter.list_tools()
            out = payload(await tools[0].ainvoke({"code": "N18.3"}))
        result["stdio"] = {
            "tools": [t.name for t in tools],
            "output": out,
            "round_trip_s": round(time.perf_counter() - start, 2),
        }


async def main() -> None:
    import fastmcp

    result: dict[str, Any] = {"fastmcp_version": fastmcp.__version__}
    await in_process(result)
    await over_http(result)
    await over_stdio(result)
    write_result("s03_mcp", result)


if __name__ == "__main__":
    asyncio.run(main())
