# mcp_timeout

**Fires when** 3 or more MCP tool calls time out in the window
(`HCGRAPH_MCP_TIMEOUT_MS`, 800 ms), or a server's breaker (`mcp:terminology`,
`mcp:graph`, `mcp:telemetry`) opens. A breaker-open alert is `info`: it opens an
incident but does not move the ladder, because the fallback keeps answers whole.

**Users see** a little latency. A failed MCP call is retried once with half the
timeout, then the same service function is called directly. With the server's
breaker open the direct call is made at once (status `bypassed` in the trace).

## Check

1. `GET /dependencies`: `mcp` counters (`retries`, `direct`, `bypassed`) and each
   `mcp:<server>` breaker.
2. `GET /traces?minutes=10`: `mcp_calls` with `timeout`, `error` or `bypassed`.
3. `GET /chaos`: an `mcp_timeout` or `mcp_down` fault, perhaps with a `target`.

## Mitigate

- Clear a chaos fault: `DELETE /chaos?kind=mcp_timeout`.
- If one server is slow under load, raise `HCGRAPH_MCP_MAX_CONCURRENCY` or the
  timeout; the hot path does not depend on MCP being fast, only on it failing fast.

## Verify recovery

Zero MCP timeouts over the window and every `mcp:*` breaker closed.
