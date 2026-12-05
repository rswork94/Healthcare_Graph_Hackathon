# 0004: MCP servers run in-process, and the tenant is never a tool argument

Status: accepted, 2026-12-05

## Context
The case study requires three MCP servers that the LangGraph agent invokes. A network hop per tool call would be wasteful when the server lives in the same process, and a tenant passed as a tool argument could be chosen by the model.

## Decision
The servers are FastMCP servers consumed through `langchain.mcp.MCPAdapter`. The same server object is used three ways: in-process on the hot path (about 1 ms per call), over HTTP at `/mcp/<name>/` behind a bearer token, and standalone over stdio. The server resolves the tenant itself: from the token's claims over HTTP, from a context variable set by the request handler in-process. With no tenant it refuses.

## Consequences
- Tenant isolation does not depend on prompt wording or on the model's arguments.
- The adapter reports server errors as tool output, so fixed-path callers must check for them.
- `langchain.mcp` is beta. If it breaks, the hot path calls the underlying service functions directly and the servers stay exposed.
