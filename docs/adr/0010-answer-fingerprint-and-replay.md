# 0010: Every trace stores a fingerprint, and replay rebuilds the identical context and prompt

Status: accepted, 2026-12-05

## Context
ADR 0005 recorded the versions behind each answer, but a replay before M8 re-ran the question against whatever the tenant was served now. After a promotion, a curator decision or a prompt change, the replayed context differed and nothing said whether it should have. An auditor asking "why did the system say Tier 1 last week" needs the same evidence and the same prompt again, and proof that they are the same.

## Decision
- Each `QueryTrace` carries a `TraceFingerprint`: the served graph version (with its override sequence), the CO-STAR prompt version, the "as of" date, the SHA-256 of the context text and of the rendered prompt, and the prompt's non-evidence arguments (tenant, SRE state, hop radius, date). The field is optional and additive, so `SCHEMA_VERSION` is unchanged and older traces still load.
- Replay (`hcgraph.improvement.replay`, `POST /replay/{trace_id}`) builds a separate engine pinned to the fingerprint's graph version, override sequence and prompt version, answers without the cache, rebuilds the prompt from the original arguments and the new context, and reports `same_context` and `same_prompt` with the hashes compared, plus notes when something could not be pinned (an answer served from the cache, a thread follow-up, a prompt edited in place).

## Consequences
- Identical context and prompt are checked, not assumed; the model's wording can still differ (ADR 0002).
- Replay costs one model call in live mode and none in mock mode; it never reads or writes the served caches.
- The hashes are of scrubbed text only; the fingerprint holds no query text or PHI.
