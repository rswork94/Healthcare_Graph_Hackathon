# dependency_breaker

Every dependency has its own circuit breaker, timeout and bounded worker pool,
so a slow one cannot take the others' threads. A breaker opens after
`HCGRAPH_BREAKER_FAILURE_THRESHOLD` (5) consecutive failures or when half of
the last 20 calls failed; it refuses calls for `HCGRAPH_BREAKER_OPEN_S` (10 s),
then lets one trial call through (half-open). Success closes it.

| Dependency | Timeout | Pool | Fallback while open | Alert |
|---|---|---|---|---|
| `llm` | `HCGRAPH_LLM_TIMEOUT_S` | `HCGRAPH_LLM_MAX_CONCURRENCY` (32) | Sonnet, then the extractive answer | `llm_rate_limit` (warning) |
| `cache` (Redis) | `HCGRAPH_CACHE_TIMEOUT_MS` (150) | 512 | the in-process cache | `error_rate` (info) |
| `graph_store` | `HCGRAPH_GRAPH_STORE_TIMEOUT_MS` (2,000) | 16, 2 threads | the in-memory snapshot, then the bundled partition | `cosmos_throttle` (warning) |
| `embedding` | none (CPU) | `HCGRAPH_EMBEDDING_THREADS` | none: retrieval runs without the vector seeds | `error_rate` (warning) |
| `mcp:<server>` | `HCGRAPH_MCP_TIMEOUT_MS` (800) | `HCGRAPH_MCP_MAX_CONCURRENCY` (64) | one retry, then the direct service call | `mcp_timeout` (info) |
| `telemetry_sink` | 10 s | 2 | traces spooled to `var/telemetry/spool/` | `error_rate` (info) |
| `webhook` | `HCGRAPH_ALERT_WEBHOOK_TIMEOUT_S` | 4 | the event stays in the UI and logs | none |

`info` opens an incident but does not move the SRE ladder: the fallback already
keeps answers flowing.

## Check

`GET /dependencies`: per dependency `breaker.state`, `last_error`,
`opened_total`, `short_circuits`, `pool.in_use`, `pool.rejected`, `timeouts`,
`fallbacks`. `GET /sre` events list each transition (`breaker` kind).

## Mitigate

Fix the dependency; the breaker closes on its own after a successful trial.
Locally, an open breaker usually means a chaos fault: `GET /chaos`, `DELETE /chaos`.

## Verify recovery

The incident resolves when the breaker is closed and the alert's own signal is
clean (`GET /incidents/<id>/lifecycle`).
