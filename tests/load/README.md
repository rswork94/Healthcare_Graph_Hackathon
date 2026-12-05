# Load tests (milestone M6)

k6 and JMeter drive `POST /api/v1/query` with multi-hop questions while a collector records what the
API itself sees: latency, cache hits and the SRE agent's degrade ladder (normal, then elevated:
Sonnet fallback, hop radius 1 and a 1.8 s deadline, then open: extractive answers). A summary step
merges everything into `results/summary.json`, which `GET /api/v1/kpis` and `docs/KPI_REPORT.md` read.

The tests run against the API started directly (`hcgraph serve`), on the local storage backend, with
no Docker.

## Files

| File | What it does |
|---|---|
| `build_queries.py` | Builds `queries.csv` from `tests/eval/golden_set.yaml`: deterministic, no network, no model. `--check` fails when the CSV is stale. |
| `queries.csv` | 184 questions, columns `id, tenant, kind, hops, question_type, source_id, query`. `kind` is `golden` (the 83 golden 2-hop and 3-hop questions), `paraphrase` (a reworded copy of each, for the semantic cache) or `novel` (18 templated questions, about 10%). |
| `k6_stress_test.js` | Ramps 50 → 500 → 1,000 VUs, jittered ~1 s think time, the API key picked by the question's tenant. Thresholds: P95 < 2,500 ms, errors < 1%, cache-hit P95 < 400 ms. Counts answers per `answer_mode`; a second scenario polls the SRE state and records whether the breaker opened and which ladder steps were seen. Writes JSON, text and HTML summaries. |
| `jmeter_plan.jmx` | setUp group (demo keys), a sustained-throughput group (linear ramp to the 1,000-thread peak, then a hold) and an endurance group (`-Jendurance_seconds`), run one after the other. CSV Data Set on `queries.csv`; assertions on HTTP 200 and an `answer_mode` in the JSON; each sample is labelled `query [<answer_mode>]`, so the dashboard shows latency per answer mode. |
| `collector.py` | Polls `/api/v1/telemetry/summary` and the SRE state every few seconds into a JSONL timeline: requests, P95, cache-hit P95 and ratio, error rate, answer modes, breaker state, hop radius, model, deadline, transitions, cache hit and miss counters, trace-writer drops. |
| `summarize.py` | Reads the k6 summary, the JMeter JTL (or the dashboard's `statistics.json`) and the collector timeline, and writes `summary.json`. Works with any subset; at least one of k6 and JMeter. |
| `results/` | The committed outputs of the full run. Smoke runs write elsewhere. |

None of the Python files is collected by pytest. Rebuild the question pool after a change to the golden
set with `uv run python tests/load/build_queries.py`.

## API keys

The tenant is never sent: it is implied by the key, so each question is sent with a key of its tenant.

- **Demo mode** (`HCGRAPH_DEMO_MODE=true`, local only): every tool fetches `GET /api/v1/demo/keys` at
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
ulimit -n 10240     # 1,000 VUs hold 1,000 keep-alive connections, in the server and in the load tool
mkdir -p /tmp/hcgraph-load
HCGRAPH_ENV_FILE= HCGRAPH_MOCK_LLM=true HCGRAPH_MOCK_LLM_LATENCY_MS=2500 \
HCGRAPH_DEMO_MODE=true HCGRAPH_API_KEYS_FILE=/tmp/hcgraph-load/api_keys.yaml \
HCGRAPH_VAR_DIR=/tmp/hcgraph-load/var \
  uv run hcgraph serve --port 8100
```

| Setting | Why |
|---|---|
| `HCGRAPH_ENV_FILE=` and `HCGRAPH_MOCK_LLM=true` | No `.env`, no live key: the deterministic mock model answers, so a 1,000-VU run costs nothing. A live run at this scale is not planned (spend). |
| `HCGRAPH_MOCK_LLM_LATENCY_MS` | Simulated model time. Without it a mock answer takes about 100 ms and the SRE ladder has nothing to react to; 2,000 to 3,000 ms imitates a live Claude Opus 5.5 answer. Record the value in `summarize.py --note`. |
| `HCGRAPH_DEMO_MODE=true` | Issues the demo keys the tools fetch. |
| `HCGRAPH_API_KEYS_FILE` (scratch path) | Issuing demo keys revokes the earlier demo keys in the key file; a scratch file keeps `config/api_keys.yaml`, and a server already running on it, untouched. |
| `HCGRAPH_VAR_DIR` (scratch path) | Traces, audit log and spend ledger of the run stay out of the repository's `var/`. |
| `--workers 1` (the default) | The SRE ladder, caches, rollups and demo keys live in one process; several workers would each keep their own (and revoke each other's demo keys). |

Optional knobs: `HCGRAPH_SRE_TICK_S` (5), `HCGRAPH_SRE_WINDOW_S` (60), `HCGRAPH_P95_TARGET_MS` (2500),
`HCGRAPH_ELEVATED_DEADLINE_MS` (1800); `HCGRAPH_TRACE_FULL_BELOW_RPS` (20) and
`HCGRAPH_TRACE_SAMPLE_RATE` (0.1) thin out stored cache-hit traces at high rates (the rollups still count
every request).

### Rate limits, quotas and what a rejection looks like

- **No HTTP rate limiter or tenant quota is enforced today.** `ApiKeyRecord.rate_limit_per_minute`
  (`src/hcgraph/security/keys.py`) is stored but not read anywhere, and `hcgraph key create` has no
  option for it, so a handful of demo keys can carry 1,000 VUs. If a limiter is added, raise it for the
  run or spread the VUs over more keys (comma-separated key lists above).
- **LLM admission** (`HCGRAPH_LLM_ADMISSION_RATE_PER_S` 2.0, `HCGRAPH_LLM_ADMISSION_BURST` 6,
  `HCGRAPH_LLM_BUDGET_USD_PER_HOUR` 5.0) applies to live model calls only; mock calls are always
  admitted. A refusal is served as an extractive answer, never as an HTTP 429.
- **A rejection** (a future rate limiter, the kill switch, an oversized body) is an HTTP error status
  with `{"detail": "..."}`: 429, 503 or 413. k6 counts it in `query_errors`, `http_req_failed` and, for
  429, `http_429_responses`; JMeter labels it `query [http_429]` and fails the assertion.
- **A degraded answer** is a success: HTTP 200 with `answer_mode` `llm_fallback` (elevated),
  `extractive` (open, a passed deadline or a refused admission; `degraded: true`) or `cache_*`. k6
  counts `degraded_answers`; provider 429s inside the API appear only as `llm_429s` in the telemetry.

## Smoke runs (about 10 VUs for 30 s)

Start the API as above (any free port; `BASE_URL`, `-Jport` and `--base-url` follow it), then from the
repository root:

```bash
SMOKE=/tmp/hcgraph-load/smoke && mkdir -p "$SMOKE"

uv run python tests/load/collector.py --base-url http://127.0.0.1:8100 --interval 2 --duration 90 \
  --quiet --out "$SMOKE/collector_timeline.jsonl" &

k6 run -e BASE_URL=http://127.0.0.1:8100 -e STAGE_TARGETS=2,5,10 \
  -e STAGE_DURATIONS=3s,3s,3s,3s,4s,12s,2s -e SRE_POLL_S=2 -e RESULTS_DIR="$SMOKE" \
  tests/load/k6_stress_test.js

jmeter -n -f -t tests/load/jmeter_plan.jmx -Jport=8100 -Jpeak_threads=10 -Jramp_seconds=5 \
  -Jpeak_hold_seconds=20 -Jendurance_threads=5 -Jendurance_ramp_seconds=2 -Jendurance_seconds=10 \
  -l "$SMOKE/jmeter.jtl" -e -o "$SMOKE/jmeter_html" -j "$SMOKE/jmeter.log"

wait   # the collector stops after --duration
uv run python tests/load/summarize.py --k6 "$SMOKE/k6_summary.json" --jmeter "$SMOKE/jmeter.jtl" \
  --timeline "$SMOKE/collector_timeline.jsonl" --out "$SMOKE/summary.json"
```

Always pass `-j` to JMeter: without it, it writes `jmeter.log` into the current directory.

## Full runs

Run the two tools one after the other, each with its own collector, and restart the API between them:
the answer caches and the SRE ladder live in the process, so a second run on a warm server would
measure cache hits only (the 184 questions are all cached after the first minutes of a run). From the
repository root:

```bash
# k6: 50 -> 500 -> 1,000 VUs, 16 minutes with the default stages
uv run python tests/load/collector.py --base-url http://127.0.0.1:8100 --duration 1020 \
  --quiet --out tests/load/results/collector_timeline_k6.jsonl &
k6 run -e BASE_URL=http://127.0.0.1:8100 tests/load/k6_stress_test.js
wait

# restart the API (same command), then JMeter: ramp to 1,000 threads over 300 s, hold 300 s,
# then 200 threads for 1,800 s of endurance (-f replaces an earlier JTL and dashboard)
uv run python tests/load/collector.py --base-url http://127.0.0.1:8100 --duration 2460 \
  --quiet --out tests/load/results/collector_timeline_jmeter.jsonl &
jmeter -n -f -t tests/load/jmeter_plan.jmx -Jport=8100 -Jendurance_seconds=1800 \
  -l tests/load/results/jmeter.jtl -e -o tests/load/results/jmeter_html -j /tmp/hcgraph-load/jmeter.log
wait

uv run python tests/load/summarize.py --k6 tests/load/results/k6_summary.json \
  --jmeter tests/load/results/jmeter.jtl \
  --timeline tests/load/results/collector_timeline_k6.jsonl tests/load/results/collector_timeline_jmeter.jsonl \
  --out tests/load/results/summary.json --note "mock model, HCGRAPH_MOCK_LLM_LATENCY_MS=2500"
```

From `tests/load` the JMeter command is the short form
`jmeter -n -f -t jmeter_plan.jmx -l results/jmeter.jtl -e -o results/jmeter_html -j <log>`.

k6 settings (environment, `-e NAME=value`): `BASE_URL`, `STAGE_TARGETS` (`50,500,1000`),
`STAGE_DURATIONS` (ramp and hold per step, then the ramp-down: `1m,2m,2m,3m,2m,5m,1m`), `THINK_TIME_S`
(1), `REQUEST_TIMEOUT` (`30s`), `SRE_POLL_S` (5; 0 switches the watcher off), `SRE_PATH` (auto:
`/api/v1/sre/state`, else `/api/v1/sre`), `EXPECT_BREAKER=1` (fail unless the breaker opened),
`RESULTS_DIR` (`tests/load/results`, relative to where k6 runs) or `SUMMARY_JSON`, `SUMMARY_TXT`,
`SUMMARY_HTML`.

JMeter properties (`-Jname=value`): `host` (127.0.0.1), `port` (8100), `protocol` (http), `peak_threads`
(1000; 0 skips the group), `ramp_seconds` (300), `peak_hold_seconds` (300), `endurance_threads` (200; 0
skips), `endurance_ramp_seconds` (60), `endurance_seconds` (1800), `think_base_ms` (500) and
`think_jitter_ms` (1000), `response_timeout_ms` (30000), `queries_csv` (relative to the plan),
`key_hosp_alpha`, `key_hosp_beta`. Relative `-l` and `-o` paths are relative to the current directory.
Without `-f`, JMeter appends to an existing JTL and refuses a non-empty `-o` directory.

On macOS `kern.ipc.somaxconn` (128 by default) caps the listen backlog; keep-alive connections are opened
once per VU, so it only matters while VUs ramp up. Connection resets during a ramp point there.

## Results

| File | Written by |
|---|---|
| `results/k6_summary.json`, `k6_summary.txt`, `k6_report.html` | k6 `handleSummary` (the JSON has the raw k6 metrics plus an `hcgraph` block) |
| `results/jmeter.jtl`, `results/jmeter_html/` | JMeter results and its HTML dashboard |
| `results/collector_timeline*.jsonl` | `collector.py`, one line per poll |
| `results/summary.json` | `summarize.py` |

`summary.json` holds, from the primary tool (k6 when present): `tool`, `peak_vus`, `requests`,
`throughput_rps`, `p50_ms`, `p95_ms`, `p99_ms`, `cache_hit_p95_ms`, `cache_hit_ratio`, `error_rate`,
`answer_modes`, the targets and whether they were met; `breaker_opened` and `ladder_steps_seen` combine the
k6 watcher and the collector timelines; `k6`, `jmeter` (with per-thread-group figures) and `collector`
(one entry per timeline) hold each source's details, `mock_llm` comes from the API itself, and `note`
records the run conditions.

A full JMeter run writes roughly 200 bytes per request to the JTL, so a 1,000-thread run plus the
endurance group produces a file well above GitHub's 100 MB limit: commit the dashboard and the summaries,
and compress or leave out `jmeter.jtl`.

Azure-only checks (Container Apps autoscaling, Cosmos DB RU/s) are pending the Azure deployment; the
collector already records `cosmos_ru_charge` and `cosmos_throttles`, which stay at zero on the local
backend.
