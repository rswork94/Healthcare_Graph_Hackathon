# not_ready (readiness, draining and warm-up)

`/readyz` is 503 (with `Retry-After: 5`) until every check passes:

| Check | Meaning |
|---|---|
| `app_started` | the lifespan finished start-up |
| `engine_started` | MCP sessions, the trace writer and the SRE loop are up |
| `graph_snapshot_loaded` | the warm tenants' graph snapshots are in memory |
| `embedding_model_loaded` | the embedding model answered a warm-up call |
| `llm_ready` | mock mode, or the model client can be built (no call is made) |
| `not_draining` | no drain is in progress |

`cache_warmup` reports the cache warm-up, which runs after start
(`config/warmup_questions.yaml`, retrieval only, no model call, no cost); it does
not gate readiness. `/healthz` is liveness only.

## Check

`curl -s http://127.0.0.1:8100/readyz | jq` names the failing check. Logs at
start-up: `embedding model did not load`, `graph store unavailable; serving the
bundled snapshot`.

## Mitigate

- `embedding_model_loaded` false: the model files are missing offline; run
  `make warmup` once with network, or point `HCGRAPH_EMBEDDING_CACHE_DIR` at them.
- `graph_snapshot_loaded` false: no graph for a warm tenant; run
  `make ingest-replay` (no cost) or restore a backup.
- `not_draining` false after a maintenance: `POST /ops/resume`.

## Graceful drain

Before a restart: `POST /ops/drain {"timeout_s": 20}` turns `/readyz` to 503 so
the load balancer stops sending traffic, refuses new queries with 503, and waits
for in-flight queries. `hcgraph serve` also drains on SIGTERM: uvicorn stops
accepting connections and gives in-flight requests `HCGRAPH_DRAIN_TIMEOUT_S`,
then the lifespan drains background work and closes the engine (SLO counters and
the tenant meter are written to disk).
