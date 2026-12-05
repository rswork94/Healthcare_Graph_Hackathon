# latency_spike

**Fires when** the rolling P95 over `sre_window_s` (60 s) is above 2,500 ms with
at least 5 requests (SRE agent), `hcgraph_p95_ms_5m > 2500` for 2 minutes
(Prometheus), or the latency SLO (95% of requests within 2,500 ms) burns its
budget too fast.

**Users see** slow answers. When the ladder moves to elevated, answers come from
Sonnet 5.5 with one hop and a deadline; a request that misses the deadline gets
the extractive answer at once and the model's answer fills the cache later.

## Check

1. `GET /sre`: ladder state, the alert message, recent events (chaos faults,
   config changes, breaker transitions).
2. `GET /telemetry/summary?window_s=300`: `p95_by_stage_ms` names the slow stage
   (`llm_synthesis`, `graph_traversal`, `embedding`, `cache_lookup`).
3. `GET /dependencies`: an `llm` pool near `max_concurrent`, timeouts on
   `graph_store` or `mcp:*`, a breaker half-open.
4. `GET /telemetry/summary`: `answer_modes`. A drop in cache hits (a new graph
   version or a flushed cache) raises P95 on its own.
5. `GET /chaos`: an `llm_latency` fault left on.

## Mitigate

- Let the ladder work: elevated swaps to the fallback model and cuts hops.
- If the slow stage is the model and the ladder has not moved, approve the
  agent's `change_routing` proposal (fallback for 15 minutes), or propose one:
  `POST /remediations {"action":"change_routing","params":{"mode":"fallback","duration_s":900},"rationale":"..."}`.
  A second operator approves it.
- If traffic is above capacity: see [load_shedding.md](load_shedding.md).
- Clear a stray chaos fault: `DELETE /chaos`.

## Verify recovery

The SRE agent resolves the incident only when the P95 over the window is back
under target (or traffic is below the minimum), no relevant breaker is open and
the ladder is normal. `GET /incidents/<id>/lifecycle` shows the checks.

## Afterwards

Review the incident (`POST /incidents/<id>/transition {"to":"reviewed","note":...}`)
with the slow stage, the cause and what changes (pool size, deadline, cache warm-up questions).
