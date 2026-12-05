# 0009: One breaker and pool per dependency, SLO burn rates feed the SRE agent, risky remediation needs a human

Status: accepted, 2026-12-05

## Context
Until M11 the SRE ladder (normal, elevated, open) was the only protection, and it is service-wide: it reacts to symptoms in the telemetry window (429s, P95, error rate), not to the dependency that causes them. A slow MCP server or a throttled graph store could hold a request's worker until its own timeout, and the threshold alerts fired on one bad window, with no notion of how much of the error budget was being spent. The SRE agent could also only propose remediation as text; nothing could be executed safely.

## Decision
- **One circuit breaker, one bounded pool and one timeout per dependency** (`hcgraph.reliability.dependency`): the LLM, the cache, the graph store, the embedding model, each MCP server, the telemetry sink and the alert webhook. Every dependency has a documented fallback that does not use it: an extractive cited answer, the in-process cache, the in-memory or bundled snapshot, the direct service call, a disk spool replayed on recovery. An open breaker serves the fallback at once; after `HCGRAPH_BREAKER_OPEN_S` one trial call is let through, and its success closes the breaker. A client that disconnects cancels its model call; a cancel is neither a success nor a failure.
- **Admission before work**: per-key and per-tenant token buckets, a daily request quota, a daily LLM budget per tenant (past it, extractive answers only), attack throttling for keys the guard keeps blocking, and priority load shedding (interactive, evaluation, batch) whose shares tighten as the ladder degrades. Shed requests get 503 with `Retry-After`; limited ones 429 with `Retry-After`.
- **SLOs with error budgets and multi-window burn-rate alerts** (availability, latency, faithfulness; the Google SRE workbook windows 1h/5m at 14.4x and 6h/30m at 6x page, 1d/2h at 3x and 3d/6h at 1x file a ticket). A burn is raised to the SRE agent as an alert of the existing types (a page moves the ladder, a ticket opens an incident only), so no schema changed. An open dependency breaker is raised the same way.
- **Incidents have a lifecycle** (open, mitigated, resolved, reviewed); resolve requires recovery verified against the alert's own signal, the dependency's breakers and the ladder, and review requires an operator's note.
- **Risky remediation is a dry run until a human approves it**: flush a tenant's caches (by bumping its cache epoch), roll back or reload the serving graph, or pin the ladder to the fallback model or extractive answers for a bounded time. The agent proposes; an operator approves; an operator's own proposal needs a second operator.

## Consequences
- A failing dependency costs its fallback's quality, not the request: the chaos suite (`tests/chaos/`) takes each one down in mock mode and checks that answers keep their citations and that the breaker closes after the fault clears.
- Thresholds now live in two places: the SRE agent's window thresholds (fast, per tick) and the burn-rate windows (budget-aware). `HCGRAPH_SLO_TIME_SCALE` compresses the burn windows for demos and tests only.
- The webhook and the spool keep the service independent of its observers: a dead receiver or sink never slows a request. The price is eventual delivery: traces written while the sink is down appear after the replay.
- Nothing destructive runs without an audit entry naming two keys (or the agent and an operator). An operator who needs to act faster uses the existing ladder override, which is audited too.
- Per-dependency pools cap concurrency per dependency, so `HCGRAPH_LLM_MAX_CONCURRENCY` and `HCGRAPH_MAX_IN_FLIGHT` become capacity settings to size for a load test (see `docs/runbooks/rate_limits_and_load_tests.md`).
