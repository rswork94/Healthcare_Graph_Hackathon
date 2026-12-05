# rate_limited, and running a 1,000-VU load test

## Limits

Checked once per query request, after authentication and before any work. A
refusal is **429 with `Retry-After`** and costs nothing.

| Limit | Default | Override |
|---|---|---|
| per key | 120 requests/minute (`HCGRAPH_RATE_LIMIT_PER_KEY_PER_MINUTE`) | `hcgraph key create --rate-limit N` |
| per tenant | 600 requests/minute (`HCGRAPH_RATE_LIMIT_PER_TENANT_PER_MINUTE`) | `hcgraph tenant create --rate-limit N` |
| daily quota per tenant | 50,000 requests (`HCGRAPH_TENANT_DAILY_REQUEST_QUOTA`) | `--quota N`; resets 00:00 UTC |
| repeated attacks | see [key_flagged.md](key_flagged.md) | always on |

`GET /security/limits` shows refusals by scope; `GET /tenants/usage` the
day's requests per tenant.

## Running a 1,000-VU load test

A load test drives 1,000 virtual users from a few demo keys, far over the
per-key and per-tenant limits. To measure the SRE ladder and load shedding
rather than the limiter, start the server with the load-test profile:

```bash
HCGRAPH_ENV_FILE= HCGRAPH_MOCK_LLM=true HCGRAPH_LOAD_PROFILE=load_test \
HCGRAPH_DEMO_MODE=true uv run hcgraph serve --port 8100
```

- `HCGRAPH_LOAD_PROFILE=load_test` lifts the per-key and per-tenant rate limits
  and the daily quotas. Load shedding, breakers, budgets and the attack throttle
  stay on. The setting is refused when `HCGRAPH_ENV=prod`.
- `HCGRAPH_MOCK_LLM=true` and an empty `HCGRAPH_ENV_FILE`: no model is called,
  no cost. Never load-test the live model.
- The demo keys come from `GET /api/v1/demo/keys` on this machine (demo mode).
- Leave `HCGRAPH_MAX_IN_FLIGHT` at 1,024 so 1,000 interactive VUs are admitted;
  give evaluation or batch keys their class so the shedding order is visible.
- `HCGRAPH_LLM_MAX_CONCURRENCY` (32) caps concurrent model calls; a cache miss
  beyond it gets a cited extractive answer at once (`llm: pool full`). That is
  the intended behaviour under overload; raise it (for example to 256) only if
  the run should push every miss through the (mock) model path.
- Run one worker (the default): breakers, caches, single-flight and the shedder
  are per process. Uvicorn's default listen backlog (2,048) covers 1,000 VUs.
- Watch `/metrics` (or Grafana): `hcgraph_shed_total`, `hcgraph_requests_refused_total`
  (should stay 0), `hcgraph_breaker_level`, P95 by answer mode.

Without the profile, a test that is meant to exercise the limiter should
expect 429s from the second minute on with the defaults above.
