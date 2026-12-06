# 0006: A deadline with an extractive fallback and cache backfill

Status: accepted, 2026-12-05; amended 2026-12-06

## Context
The KPI is P95 below 2,500 ms at 1,000 virtual users, and below 400 ms on cache hits. Measured synthesis takes 9 to 11 s on Opus 5.5 and 5 to 7 s on Sonnet 5.5, and the first streamed token arrives after 3.8 s (DECISIONS, spike 5). No live LLM answer can meet the target.

## Decision
Requests run in one of two modes.

- **Budgeted (the API default, and what the load tests use).** The request has a deadline. If a verified LLM answer is not ready by then, the response is the deterministic extractive answer built from the pruned triples, with citations, marked `extractive`. The LLM call continues in the background and, once verified, fills the answer cache, so the next identical or similar question is a cache hit.
- **Interactive (the UI default).** The answer is streamed, marked as verifying until the citation check passes. This mode accepts the multi-second wait.

An admission token bucket limits how many LLM calls are in flight and enforces the hourly spend cap, so under load most cache misses go straight to the extractive path instead of queueing.

## Consequences
- The P95 figure is a property of the cache and the extractive path. Reports therefore always give the share of requests by answer mode next to the latency numbers.
- The extractive answer must be good enough to stand alone: complete citations and a correct evidence path. It is scored by the same evaluation harness.
- Single-flight for identical in-flight questions prevents one popular cache miss from starting many LLM calls.

## Amendment, 2026-12-06
What the code does differs from the two modes above:

- **The deadline applies only while the SRE ladder is elevated.** `deadline_ms` comes from the SRE state: elevated sets `elevated_deadline_ms` (1,800 ms), normal and open set none (`sre_gate` and `reason` in `hcgraph.graph.query_graph`). In the normal state a live answer takes as long as the model takes; in the open state no model is called. There is no per-request choice of mode, and the load tests run against the same behaviour.
- When the deadline passes, the response is the extractive answer marked `extractive` and `degraded`; the model call continues and, if its answer verifies, fills the answer cache (`finish_late`).
- The streamed answer (`POST /api/v1/query/stream`) sends one event per finished graph node and then the response; it follows the same deadline rule. Since [0012](0012-selectable-model-openrouter-and-streamed-answers.md) it also sends `draft` events with the answer text as the model writes it, so the reader's wait is the time to the first sentence.
- **Single-flight is implemented** (M11, ADR [0011](0011-breakers-burn-rates-and-approved-remediation.md)): identical concurrent misses of one answer key wait for one leader, bounded by the request's deadline or `llm_timeout_s`, and then read its cached answer (`hcgraph.reliability.singleflight`, used in `cache_lookup`).
- Besides the admission bucket, at most `HCGRAPH_LLM_MAX_CONCURRENCY` (32) model calls run at once; a miss that finds the pool full gets the extractive answer at once instead of queueing.
