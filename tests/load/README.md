# Load tests (milestone M6)

k6 and JMeter drive `POST /api/v1/query` with multi-hop questions while a collector records what the
API itself sees: latency, cache hits and the SRE agent's degrade ladder (normal, then elevated:
Sonnet fallback, hop radius 1 and a 1.8 s deadline, then open: extractive answers). A summary step
merges everything into `results/summary.json`, which `GET /api/v1/kpis` and `docs/KPI_REPORT.md` read.

The tests run against the API started directly (`hcgraph serve`), on the local storage backend, with
no Docker. The full runs use several API replicas on one machine, the way Azure Container Apps runs
replicas behind its ingress: `make load-serve` starts them on one shared Redis (`make redis-up`), and
k6 and JMeter spread their users over them. Besides the cached question pool, both tools send a steady
stream of questions no cache can answer, and report those separately.

## Files

| File | What it does |
|---|---|
| `build_queries.py` | Builds `queries.csv` from `tests/eval/golden_set.yaml`, and `queries_unique.csv` from the drug names in it: deterministic, no network, no model. `--check` fails when either CSV is stale. |
| `queries.csv` | 184 questions, columns `id, tenant, kind, hops, question_type, source_id, query`. `kind` is `golden` (the 83 golden 2-hop and 3-hop questions), `paraphrase` (a reworded copy of each, for the semantic cache) or `novel` (18 templated questions, about 10%). |
| `queries_unique.csv` | 3,600 cache-miss questions, same columns: each names a pair or a triple of drugs that no other question in either file names together, so neither the exact nor the semantic cache can serve it. Each is sent once. |
| `k6_stress_test.js` | Ramps 50 → 500 → 1,000 VUs, jittered ~1 s think time, the API key picked by the question's tenant. A second scenario, `misses`, sends `queries_unique.csv` at a constant arrival rate (`MISS_RATE`, 2 a second) for the whole run. Thresholds: P95 < 2,500 ms, errors < 1%, cache-hit P95 < 400 ms, cache-miss P95 < `MISS_P95_MS` (4,000: the 2.5 s mock model plus 1.5 s). Reads the answer mode and server latency from the `X-HCGraph-*` response headers and parses 1% of bodies to check them. Counts answers per `answer_mode`; a third scenario polls the SRE state and records whether the breaker opened and which ladder steps were seen. Writes JSON, text and HTML summaries. |
| `jmeter_plan.jmx` | setUp group (demo keys), a sustained-throughput group (linear ramp to the 1,000-thread peak, then a hold), an endurance group that starts when the hold ends (`-Jendurance_seconds`), and a cache-miss stream (`queries_unique.csv` at `miss_per_minute`) alongside both. Assertions on HTTP 200 and an `X-HCGraph-Answer-Mode` header; each sample is labelled `query [<answer_mode>]` or `miss [<answer_mode>]`, so the dashboard shows latency per answer mode. |
| `prune_jmeter_html.py` | Deletes the theme files JMeter copies into its dashboard that no page loads (READMEs, LESS and SCSS sources, package manifests); `make load-jmeter` runs it. |
| `serve_replicas.sh` | Starts N mock-mode replicas of the API (`make load-serve`), each with its own `var/` directory, sharing one key file and, when `HCGRAPH_REDIS_URL` is set, one Redis database, which it flushes first. Creates three test keys and writes them, mode 0600, to `<scratch>/keys.env` and `<scratch>/keys.properties`; stopping it deletes them. |
| `collector.py` | Polls `/api/v1/telemetry/summary` and the SRE state of one replica every few seconds into a JSONL timeline: requests, P95, cache-hit P95 and ratio, error rate, answer modes, breaker state, hop radius, model, deadline, transitions, cache hit and miss counters, trace-writer drops. The Make targets run one per replica. |
| `summarize.py` | Reads the k6 summary, the JMeter JTL (or the dashboard's `statistics.json`) and the collector timelines, and writes `summary.json`, with the cache-miss stream in its own `misses` block. Works with any subset; at least one of k6 and JMeter. |
| `incident_report.py` | Saves the incidents each replica's SRE agent opened during a run, with the RCA agent's reports (`--save`, run by `load-k6` and `load-jmeter` before they return), and renders the saved runs into `docs/RCA_load_test.md` (`--from`, `make load-rca`). |
| `results/` | The committed outputs of the full run. Smoke runs write elsewhere. |

None of the Python files is collected by pytest. Rebuild the question pool after a change to the golden
set with `uv run python tests/load/build_queries.py`.

## API keys

The tenant is never sent: it is implied by the key, so each question is sent with a key of its tenant.

- **`make load-serve`** creates a viewer key per tenant and an operator key with `hcgraph key create`, and
  the Make targets pass them on: k6 and the collectors read `KEY_HOSP_ALPHA`, `KEY_HOSP_BETA` and
  `KEY_OPERATOR` from `keys.env`, JMeter reads `keys.properties` (`-q`). The replicas run with demo mode
  off, so no demo key exists.
- **Demo mode** (`HCGRAPH_DEMO_MODE=true`, local only, a single server): every tool fetches `GET /api/v1/demo/keys` at
  start. Queries use the `alpha_*` and `beta_*` viewer keys; the SRE poller and the collector use the
  operator key (they need the `telemetry:read` scope). The keys are re-issued at each server start.
- **Explicit keys**: k6 `-e KEY_HOSP_ALPHA=... -e KEY_HOSP_BETA=... -e KEY_OPERATOR=...`; JMeter
  `-Jkey_hosp_alpha=... -Jkey_hosp_beta=...`; collector `--key ...` or `KEY_OPERATOR`. A
  comma-separated list spreads the VUs over several keys of one tenant. Create keys with
  `uv run hcgraph key create --tenant hosp_alpha --role viewer --label load-1`.

Keys never reach the result files: the k6 summary drops its setup data and the collector does not record
headers.

## Starting the API for a load run

```bash
make redis-up      # a local Redis 8 on 6390 (Homebrew's redis; no Docker, no persistence)
make load-serve    # 4 replicas on 8101..8104; LOAD_REPLICAS, LOAD_FIRST_PORT, LOAD_LATENCY_MS, LOAD_SCRATCH
```

Leave it running in its own terminal; Ctrl-C stops the replicas and deletes the test keys. It raises
`ulimit -n` (1,000 VUs hold 1,000 keep-alive connections) and runs `tests/load/serve_replicas.sh`, which
starts each replica with these settings:

| Setting | Why |
|---|---|
| `HCGRAPH_ENV_FILE=` and `HCGRAPH_MOCK_LLM=true` | No `.env`, no live key: the deterministic mock model answers, so a 1,000-VU run costs nothing. A live run at this scale is not planned (spend). |
| `HCGRAPH_MOCK_LLM_LATENCY_MS` (`LOAD_LATENCY_MS`, 2500) | Simulated model time. Without it a mock answer takes about 100 ms and the SRE ladder has nothing to react to; 2,000 to 3,000 ms imitates a live Claude Opus 5.5 answer. `LOAD_NOTE` records it in the summary. |
| `HCGRAPH_LOAD_PROFILE=load_test` | Lifts the per-key and per-tenant rate limits and the daily request quotas, so three keys can carry 1,000 VUs and the run measures the SRE ladder and load shedding, not the limiter (next section). Refused when `HCGRAPH_ENV=prod`. |
| `HCGRAPH_DEMO_MODE=false` and a scratch `HCGRAPH_API_KEYS_FILE` | The test keys are created in a key file all replicas share; `config/api_keys.yaml`, and a server already running on it, stay untouched. |
| `HCGRAPH_REDIS_URL` (`LOAD_REDIS_URL`, `redis://127.0.0.1:6390/1`) | One cache for every replica, as behind one ingress: an answer one replica computed is a hit on the others. The database is flushed when the replicas start. Each replica also keeps what it wrote or read in its in-process cache for `HCGRAPH_CACHE_NEAR_TTL_S` (120 s), so a Redis call that times out under load still finds the hit. Set `LOAD_REDIS_URL=` to give each replica its own in-process cache instead. |
| `HCGRAPH_VAR_DIR` per replica (scratch path) | Traces, incidents, audit log, spend ledger and the rest of a replica's state stay out of the repository's `var/`, one directory per replica as in a deployment. |
| `--workers 1` per replica (the default) | The SRE ladder, rollups, breakers, the load shedder and single-flight live in one process, so a replica is one process; scaling out means more replicas, each with its own ladder, sharing the Redis cache. |

Why replicas: one Python process serves a cache hit in about 2 ms of CPU through the whole stack (guard,
PHI scrub, entity resolution, cache lookup, output scrub, telemetry; the edge path of
[ADR 0014](../../docs/adr/0014-edge-path-and-shared-redis.md)). At 1,000 VUs with a 1 s think time
the users ask for up to about 900 requests a second, more than one process serves; the first full run on
one process (then about 11.5 ms a hit) saturated near 90 requests a second and queued the rest (see
`docs/DECISIONS.md`, "Final integration"). On one laptop the replicas share its 8 cores with k6 or
JMeter, which is the remaining limit.

For a single server, pass `LOAD_REPLICAS=1` to `load-serve` and to the run targets. The tools also run by
hand against any API, for example `make demo` on port 8100, with demo or explicit keys (next section).

Optional knobs: `HCGRAPH_SRE_TICK_S` (5), `HCGRAPH_SRE_WINDOW_S` (60), `HCGRAPH_P95_TARGET_MS` (2500),
`HCGRAPH_ELEVATED_DEADLINE_MS` (1800); `HCGRAPH_TRACE_FULL_BELOW_RPS` (20) and
`HCGRAPH_TRACE_SAMPLE_RATE` (0.1) thin out stored cache-hit traces at high rates (the rollups still count
every request); `HCGRAPH_MAX_IN_FLIGHT` (1024) and `HCGRAPH_LLM_MAX_CONCURRENCY` (32), see below;
`HCGRAPH_CACHE_WARMUP` (true: after start, `config/warmup_questions.yaml` fills the embedding and
subgraph caches through retrieval only, never the answer cache).

### Rate limits, quotas and what a rejection looks like

- **Rate limits and quotas are enforced** on `/query`, `/query/stream` and `/query/compare`
  (`src/hcgraph/security/limits.py`, checked in `src/hcgraph/api/deps.py`): 120 requests a minute per
  key, 600 a minute per tenant and 50,000 a day per tenant by default. A few demo keys at 1,000 VUs pass
  the per-key limit within seconds, so the load runs set `HCGRAPH_LOAD_PROFILE=load_test`, which skips
  those three checks. It does not skip the attack throttle (a key the guard blocked 5 times within 10
  minutes is held to 6 requests a minute; the question pool holds no attacks), the tenants' daily LLM
  budgets (mock calls cost nothing, so they never run out) or load shedding. `GET /api/v1/tenants/usage`
  reports the `load_profile`, and `GET /api/v1/security/limits` (operator key) the refusals by scope,
  which should stay at zero. To exercise the limiter itself, leave the profile at `standard` or spread
  the VUs over more keys (comma-separated key lists above); `hcgraph key create --rate-limit N` sets one
  key's limit.
- **Load shedding** stays on: each query holds an in-flight ticket out of `HCGRAPH_MAX_IN_FLIGHT`
  (1,024). Demo keys are interactive, the class shed last, and 1,000 VUs hold at most 1,000 requests at
  once, so they are not shed at the default. Evaluation and batch keys (`hcgraph key create --priority`)
  are shed earlier, and earlier still while the ladder is elevated or open.
- **The model pool**: at most `HCGRAPH_LLM_MAX_CONCURRENCY` (32) model calls, mock ones included, run at
  once. A cache miss that finds the pool full within 50 ms gets a cited extractive answer at once
  (`degraded: true`, HTTP 200). With a 2,500 ms mock latency that is the usual path for misses at high
  VU counts; raise the setting (for example to 256) only to push every miss through the mock model.
- **LLM admission** (`HCGRAPH_LLM_ADMISSION_RATE_PER_S` 2.0, `HCGRAPH_LLM_ADMISSION_BURST` 6,
  `HCGRAPH_LLM_BUDGET_USD_PER_HOUR` 5.0) applies to live model calls only; mock calls are always
  admitted. A refusal is served as an extractive answer, never as an HTTP 429.
- **A rejection** is an HTTP error status with `{"detail": "..."}`:
  - 429 with `Retry-After`: a per-key or per-tenant rate limit, the daily quota or the attack throttle.
  - 503 with `Retry-After`: load shedding (the body also names the `priority`) or a drain
    (`POST /api/v1/ops/drain`, or the server shutting down). 503 without `Retry-After`: the kill switch,
    or the engine still starting.
  - 413: a body over `HCGRAPH_MAX_REQUEST_BYTES` (64,000 bytes), declared or chunked.

  k6 counts every non-200 in `query_errors` and `http_req_failed`, a 429 also in `http_429_responses`
  and a 5xx in `http_5xx_responses`; JMeter labels it `query [http_<status>]` and fails the assertion.
- **A degraded answer** is a success: HTTP 200 with `answer_mode` `llm_fallback` (elevated),
  `extractive` (open, a passed deadline, a full model pool, an open LLM breaker or a refused admission;
  `degraded: true`) or `cache_*`. k6 counts `degraded_answers`; provider 429s inside the API appear only
  as `llm_429s` in the telemetry.

## Smoke runs (about 10 VUs for 30 s)

With the replicas running, `make load-smoke` runs k6 and JMeter at about 10 VUs for 30 s each, with a
collector per replica, and summarizes into `$(LOAD_SCRATCH)/smoke`. Always pass `-j` to JMeter by hand
too: without it, it writes `jmeter.log` into the current directory.

## Full runs

Run the two tools one after the other and restart the replicas between them: the restart flushes the
shared Redis and resets each SRE ladder, so the second run does not start with every answer cached.

```bash
make redis-up                         # once
make load-serve                       # terminal 1: start the replicas
make load-k6                          # terminal 2: 50 -> 500 -> 1,000 VUs, 16 minutes; saves its incidents
# Ctrl-C in terminal 1, then make load-serve again
make load-jmeter                      # ramp to 1,000 threads over 300 s, hold 300 s, then 200 threads for
                                      # ENDURANCE_SECONDS (1,800), misses throughout; saves its incidents
make load-summary load-rca kpi-report # summary.json, docs/RCA_load_test.md, docs/KPI_REPORT.md
```

The full plan takes 41 minutes with the 30-minute endurance group. The committed JMeter results cover its
first 11 minutes, the ramp to 1,000 threads and the hold, with the miss stream throughout; the run was
then stopped (`shutdown.sh`, which still writes the dashboard), so the endurance group barely started.
For a quick look, shorten it, for example
`make load-jmeter ENDURANCE_SECONDS=300 JMETER_ARGS="-Jramp_seconds=120 -Jpeak_hold_seconds=60"`.

Each run target starts one collector per replica (`collector_timeline_<run>_<port>.jsonl`), runs the tool
against all replicas, and before returning saves the incidents the replicas' SRE agents opened during
the run (`incidents_<run>.json`), since a restart loses them. k6 assigns each VU to a replica by its VU
number and JMeter each thread by its thread number (`-Jreplicas`), so the replicas get an even share, as
behind a round-robin ingress.

From `tests/load` the JMeter command for a single server is the short form
`jmeter -n -f -t jmeter_plan.jmx -l results/jmeter.jtl -e -o results/jmeter_html -j <log>`.

k6 settings (environment, `-e NAME=value`): `BASE_URL` (one origin, or several comma-separated for
replicas), `STAGE_TARGETS` (`50,500,1000`),
`STAGE_DURATIONS` (ramp and hold per step, then the ramp-down: `1m,2m,2m,3m,2m,5m,1m`), `THINK_TIME_S`
(1), `REQUEST_TIMEOUT` (`30s`), `SRE_POLL_S` (5; 0 switches the watcher off), `SRE_PATH` (auto:
`/api/v1/sre/state`, else `/api/v1/sre`), `EXPECT_BREAKER=1` (fail unless the breaker opened),
`RESULTS_DIR` (`tests/load/results`, relative to where k6 runs) or `SUMMARY_JSON`, `SUMMARY_TXT`,
`SUMMARY_HTML`, `MISS_RATE` (2 a second; 0 switches the cache-miss scenario off), `MISS_CSV`,
`MISS_P95_MS` (4000), `VALIDATE_SHARE` (0.01).

JMeter properties (`-Jname=value`): `host` (127.0.0.1), `port` (8100; the first replica's port),
`replicas` (1; thread N goes to `port + N mod replicas`), `protocol` (http), `peak_threads`
(1000; 0 skips the group), `ramp_seconds` (300), `peak_hold_seconds` (300), `endurance_threads` (200; 0
skips), `endurance_ramp_seconds` (60), `endurance_seconds` (1800), `think_base_ms` (500) and
`think_jitter_ms` (1000), `response_timeout_ms` (30000), `queries_csv` (relative to the plan),
`miss_csv` (`queries_unique.csv`), `miss_threads` (10; 0 skips the cache-miss stream), `miss_per_minute`
(60), `key_hosp_alpha`, `key_hosp_beta`. Relative `-l` and `-o` paths are relative to the current directory.
Without `-f`, JMeter appends to an existing JTL and refuses a non-empty `-o` directory.

On macOS `kern.ipc.somaxconn` (128 by default) caps the listen backlog; keep-alive connections are opened
once per VU, so it only matters while VUs ramp up. Connection resets during a ramp point there.

## Results

| File | Written by |
|---|---|
| `results/k6_summary.json`, `k6_summary.txt`, `k6_report.html` | k6 `handleSummary` (the JSON has the raw k6 metrics plus an `hcgraph` block) |
| `results/jmeter.jtl`, `results/jmeter_html/` | JMeter results (the JTL is not committed) and its HTML dashboard, with `statistics.json`, pruned to the files it loads |
| `results/collector_timeline_<run>_<port>.jsonl` | `collector.py`, one line per poll, one file per replica |
| `results/incidents_<run>.json` | `incident_report.py --save`: the incidents opened during the run, with their RCA reports |
| `results/summary.json` | `summarize.py` |
| `docs/RCA_load_test.md` | `incident_report.py --from` (`make load-rca`) |

`summary.json` holds, from the primary tool (k6 when present): `tool`, `peak_vus`, `requests`,
`throughput_rps`, `p50_ms`, `p95_ms`, `p99_ms`, `cache_hit_p95_ms`, `cache_hit_ratio`, `error_rate`,
`answer_modes`, the targets and whether they were met; `misses` the cache-miss stream's count, latency
percentiles and answer modes; `breaker_opened` and `ladder_steps_seen` combine the
k6 watcher and the collector timelines; `k6`, `jmeter` (with per-thread-group figures) and `collector`
(one entry per timeline) hold each source's details, `mock_llm` comes from the API itself, and `note`
records the run conditions.

A full JMeter run writes roughly 200 bytes per request to the JTL, so a 1,000-thread run plus the
endurance group produces a file well above GitHub's 100 MB limit: commit the dashboard and the summaries,
and compress or leave out `jmeter.jtl`.

Azure-only checks (Container Apps autoscaling, Cosmos DB RU/s) are pending the Azure deployment; the
collector already records `cosmos_ru_charge` and `cosmos_throttles`, which stay at zero on the local
backend.
