# 0006: A deadline with an extractive fallback and cache backfill

Status: accepted, 2026-12-05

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
