# error_rate

**Fires when** more than 5% of requests in the window failed (SRE agent), 25% is
critical and opens the ladder; `hcgraph_error_rate_5m > 0.05` for 2 minutes or
the ladder at open (Prometheus); the availability SLO (99.5%) burns too fast; or
the embedding, cache or telemetry-sink breaker is open.

Handled degradations are not errors: an answer from the fallback model after a
429, an extractive answer, a passage screened out, a redacted output, a budget
or breaker fallback. An error is a request that could not be answered at all
(`internal: <Exception>` in the trace).

**Users see** "The request could not be completed" for some requests. At the
open level every answer is extractive, with citations, and marked degraded.

## Check

1. `GET /traces?errors_only=true&minutes=15`: the `errors` field of each trace.
2. `GET /dependencies`: which breaker is open and its `last_error`.
3. Server logs (JSON, no query text): `query failed` with `error=<type>`.
4. `GET /sre`: events just before the rise (deploy, config change, graph promotion, chaos).

## Mitigate

- A dependency down: its breaker serves the fallback; see
  [dependency_breaker_open.md](dependency_breaker_open.md).
- A bad configuration: roll it back with `PUT /config` (history at `GET /config/history`).
- A bad graph version: approve a `rollback_graph` proposal.
- If errors continue at the open level: drain and restart
  (`POST /ops/drain`, restart, `POST /ops/resume` is not needed after a restart).

## Verify recovery

Resolution needs the error rate over the window at or below 0.05, no open
breaker on `llm`, `graph_store` or `mcp:*`, and the ladder normal.

## Afterwards

Review the incident with the failing component and the test that now covers it.
