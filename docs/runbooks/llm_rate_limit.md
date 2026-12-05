# llm_rate_limit

**Fires when** 3 or more model 429s happen in the window (10 is critical), or
the `llm` dependency's circuit breaker opens (5 consecutive failures, or half of
the last 20 calls).

**Users see** little at first: a 429 on Opus 5.5 is retried on Sonnet 5.5, and
when both fail the answer is extractive with citations. With the breaker open no
model is called until a trial call succeeds (`breaker_open_s`, 10 s).

## Check

1. `GET /sre`: count of 429s, ladder state.
2. `GET /dependencies`: `llm` breaker state, `failures`, `short_circuits`, `last_error`.
3. `GET /sre` `spend`: the hourly spend cap and `admission_rejected`; the
   admission bucket refusing calls is not a provider 429.
4. Is a load test or an evaluation run hitting the live model? Those should use
   mock mode or the `evaluation`/`batch` priority.

## Mitigate

- Approve the agent's `change_routing` proposal (fallback model, one hop, 15
  minutes) to stay under the provider's limit while it recovers.
- Lower `HCGRAPH_LLM_MAX_CONCURRENCY` (the model's worker pool) and restart.
- Pause batch work: give batch keys `--priority batch`; they are shed first.

## Verify recovery

Zero 429s over the recovery window, the `llm` breaker closed and the ladder
normal. The pin set by `change_routing` expires by itself.

## Afterwards

Record the provider's limit that was hit and whether the hourly cap or the pool
size should change. A 429 storm during a load test means the test was not in
mock mode: see [rate_limits_and_load_tests.md](rate_limits_and_load_tests.md).
