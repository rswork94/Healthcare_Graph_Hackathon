// k6 stress test of the hcgraph query API (milestone M6).
//
// Ramps 50 -> 500 -> 1,000 virtual users over the multi-hop question pool in queries.csv
// (golden 2-hop and 3-hop questions, a paraphrase of each, about 10% novel templated questions).
// Each VU asks a random question with the API key of the question's tenant (the tenant itself is
// never sent), then thinks for a jittered ~1 s. Most of that pool is answered from the caches after
// its first ask, so a second scenario, "misses", sends questions no cache can answer
// (queries_unique.csv: each names a set of drugs no other question names, so neither the exact nor
// the semantic cache can serve it) at a constant arrival rate, each question once, and reports
// their latency separately. A third, low-rate scenario polls the SRE agent and records whether the
// breaker opened and which ladder steps (normal, elevated, open) were seen.
//
// The answer mode, the server's latency and the degraded flag are read from the response headers
// (X-HCGraph-Answer-Mode, X-HCGraph-Latency-Ms, X-HCGraph-Degraded), so k6 does not parse 1,000
// bodies a second; VALIDATE_SHARE of the bodies are parsed and checked against those headers.
//
// Every setting comes from the environment (k6 run -e NAME=value, or exported variables):
//   BASE_URL          API origin, or several comma-separated       http://127.0.0.1:8100
//                     replicas: each VU sticks to one (VU id modulo the count), as an ingress would
//                     spread users; keys, the SRE watcher and the server's view cover every replica
//   STAGE_TARGETS     VU level of each step                        50,500,1000
//   STAGE_DURATIONS   ramp,hold per step, then the ramp-down       1m,2m,2m,3m,2m,5m,1m
//   THINK_TIME_S      mean think time; each pause is 0.5x to 1.5x   1
//   REQUEST_TIMEOUT   per-request timeout                          30s
//   KEY_HOSP_ALPHA    query key(s) of hosp_alpha, comma-separated  (fetched from /api/v1/demo/keys)
//   KEY_HOSP_BETA     query key(s) of hosp_beta, comma-separated   (fetched from /api/v1/demo/keys)
//   KEY_OPERATOR      key with telemetry:read, for the SRE poller  (fetched from /api/v1/demo/keys)
//   SRE_PATH          SRE state endpoint (GET)                     /api/v1/sre/state, else /api/v1/sre
//   SRE_POLL_S        seconds between SRE polls; 0 switches off    5
//   EXPECT_BREAKER    1 = fail the run unless the breaker opened   0
//   RESULTS_DIR       where handleSummary writes                   tests/load/results
//   SUMMARY_JSON, SUMMARY_TXT, SUMMARY_HTML  override single output paths
//   QUERIES_CSV       question pool, relative to this script       ./queries.csv
//   MISS_RATE         cache-miss questions per second; 0 = off     2
//   MISS_CSV          the cache-miss pool, each question sent once ./queries_unique.csv
//   MISS_P95_MS       P95 threshold of the cache-miss answers      4000 (2.5 s mock model + 1.5 s)
//   VALIDATE_SHARE    share of bodies parsed and checked           0.01
//
// Output paths are relative to the directory k6 is started from (run it from the repository root).

import http from 'k6/http';
import { check, sleep } from 'k6';
import { SharedArray } from 'k6/data';
import exec from 'k6/execution';
import { Counter, Gauge, Rate, Trend } from 'k6/metrics';

// --- configuration ------------------------------------------------------------------------------

const BASE_URLS = splitList(__ENV.BASE_URL || 'http://127.0.0.1:8100').map((u) => u.replace(/\/+$/, ''));
const BASE_URL = BASE_URLS.join(', ');
const QUERIES_CSV = __ENV.QUERIES_CSV || './queries.csv';
const THINK_TIME_S = Number(__ENV.THINK_TIME_S || 1);
const REQUEST_TIMEOUT = __ENV.REQUEST_TIMEOUT || '30s';
const STAGE_TARGETS = splitList(__ENV.STAGE_TARGETS || '50,500,1000').map(Number);
const STAGE_DURATIONS = splitList(__ENV.STAGE_DURATIONS || '1m,2m,2m,3m,2m,5m,1m');
const SRE_POLL_S = Number(__ENV.SRE_POLL_S === undefined ? 5 : __ENV.SRE_POLL_S);
const EXPECT_BREAKER = __ENV.EXPECT_BREAKER === '1';
const RESULTS_DIR = (__ENV.RESULTS_DIR || 'tests/load/results').replace(/\/+$/, '');
const SUMMARY_JSON = __ENV.SUMMARY_JSON || `${RESULTS_DIR}/k6_summary.json`;
const SUMMARY_TXT = __ENV.SUMMARY_TXT || `${RESULTS_DIR}/k6_summary.txt`;
const SUMMARY_HTML = __ENV.SUMMARY_HTML || `${RESULTS_DIR}/k6_report.html`;
const MISS_RATE = Number(__ENV.MISS_RATE === undefined ? 2 : __ENV.MISS_RATE);
const MISS_CSV = __ENV.MISS_CSV || './queries_unique.csv';
const MISS_P95_MS = Number(__ENV.MISS_P95_MS || 4000);
const VALIDATE_SHARE = Number(__ENV.VALIDATE_SHARE === undefined ? 0.01 : __ENV.VALIDATE_SHARE);

//: Answer modes of hcgraph.schemas.AnswerMode; anything else is counted as "other".
const ANSWER_MODES = [
  'cache_exact',
  'cache_semantic',
  'llm_primary',
  'llm_fallback',
  'extractive',
  'refused',
  'abstained',
  'clarification',
  'other',
  'error',
];
const CACHE_MODES = ['cache_exact', 'cache_semantic'];
const LADDER = ['normal', 'elevated', 'open'];
const SRE_CANDIDATE_PATHS = ['/api/v1/sre/state', '/api/v1/sre'];

const STAGES = buildStages(STAGE_TARGETS, STAGE_DURATIONS);
const TOTAL_SECONDS = STAGE_DURATIONS.reduce((sum, d) => sum + durationSeconds(d), 0);
const PEAK_TARGET = Math.max(...STAGE_TARGETS);
const WATCH_SRE = SRE_POLL_S > 0;
const SEND_MISSES = MISS_RATE > 0;

// --- question pool --------------------------------------------------------------------------------

const QUESTIONS = new SharedArray('questions', () => {
  const rows = parseCsv(open(QUERIES_CSV));
  if (!rows.length) {
    throw new Error(`${QUERIES_CSV} holds no questions`);
  }
  return rows.map((r) => ({ tenant: r.tenant, kind: r.kind, hops: r.hops, query: r.query }));
});
const UNIQUE = new SharedArray('unique questions', () => {
  if (!SEND_MISSES) {
    return [];
  }
  return parseCsv(open(MISS_CSV)).map((r) => ({ tenant: r.tenant, kind: r.kind, hops: r.hops, query: r.query }));
});
const TENANTS = tenantsOf(QUESTIONS);

function tenantsOf(questions) {
  const seen = {};
  for (let i = 0; i < questions.length; i++) {
    seen[questions[i].tenant] = true;
  }
  return Object.keys(seen).sort();
}

// --- metrics ------------------------------------------------------------------------------------------

//: Client-side latency of every query, tagged by answer_mode and cache_hit.
const answerLatency = new Trend('answer_latency_ms', true);
//: The server's own latency (metrics.latency_ms in the response), tagged the same way.
const serverLatency = new Trend('server_latency_ms', true);
//: One count per answer, tagged by answer_mode.
const answers = new Counter('answers');
const queryErrors = new Rate('query_errors');
const degradedAnswers = new Counter('degraded_answers');
const rateLimited = new Counter('http_429_responses');
const serverErrors = new Counter('http_5xx_responses');
const missingKey = new Counter('missing_api_key');
//: The cache-miss scenario's own metrics, so its answers never mix with the main pool's.
const missLatency = new Trend('miss_latency_ms', true);
const missServerLatency = new Trend('miss_server_latency_ms', true);
const missAnswers = new Counter('miss_answers');
const missPoolExhausted = new Counter('miss_pool_exhausted');
//: Sampled bodies whose answer mode differs from the header (should never happen).
const bodyMismatch = new Rate('body_header_mismatch');

const srePolls = new Counter('sre_polls');
const srePollErrors = new Counter('sre_poll_errors');
const breakerLevel = new Gauge('sre_breaker_level');
const effectiveHops = new Gauge('sre_effective_max_hops');
const breakerOpened = new Counter('sre_breaker_opened');
const ladderSteps = {};
for (const step of LADDER) {
  ladderSteps[step] = new Counter(`sre_step_${step}`);
}

const serverP95 = new Gauge('server_p95_ms');
const serverCacheHitP95 = new Gauge('server_cache_hit_p95_ms');
const serverCacheHitRatio = new Gauge('server_cache_hit_ratio');
const serverRequests = new Gauge('server_requests');
const serverErrorRate = new Gauge('server_error_rate');

// --- options ------------------------------------------------------------------------------------------

const thresholds = {
  'http_req_duration{scenario:queries}': ['p(95)<2500'],
  'http_req_failed{scenario:queries}': ['rate<0.01'],
  query_errors: ['rate<0.01'],
  'answer_latency_ms{cache_hit:true}': ['p(95)<400'],
};
// Always-true thresholds only make k6 keep a sub-metric per answer mode for the summary.
for (const mode of ANSWER_MODES) {
  thresholds[`answers{answer_mode:${mode}}`] = ['count>=0'];
  thresholds[`answer_latency_ms{answer_mode:${mode}}`] = ['max>=0'];
}
thresholds['server_latency_ms{cache_hit:true}'] = ['max>=0'];
if (SEND_MISSES) {
  thresholds.miss_latency_ms = [`p(95)<${MISS_P95_MS}`];
  for (const mode of ANSWER_MODES) {
    thresholds[`miss_answers{answer_mode:${mode}}`] = ['count>=0'];
    thresholds[`miss_latency_ms{answer_mode:${mode}}`] = ['max>=0'];
  }
}
if (VALIDATE_SHARE > 0) {
  thresholds.body_header_mismatch = ['rate==0'];
}
if (EXPECT_BREAKER) {
  thresholds.sre_breaker_opened = ['count>0'];
}

const scenarios = {
  queries: {
    executor: 'ramping-vus',
    exec: 'askQuestion',
    startVUs: 0,
    stages: STAGES,
    gracefulRampDown: '30s',
    gracefulStop: '30s',
  },
};
if (SEND_MISSES) {
  scenarios.misses = {
    executor: 'constant-arrival-rate',
    exec: 'askUnique',
    rate: MISS_RATE,
    timeUnit: '1s',
    duration: `${Math.ceil(TOTAL_SECONDS)}s`,
    preAllocatedVUs: Math.max(10, Math.ceil(MISS_RATE * 8)),
    maxVUs: Math.max(50, Math.ceil(MISS_RATE * 40)),
    gracefulStop: '30s',
  };
}
if (WATCH_SRE) {
  scenarios.sre_watch = {
    executor: 'constant-vus',
    exec: 'watchSre',
    vus: 1,
    duration: `${Math.ceil(TOTAL_SECONDS)}s`,
    gracefulStop: '15s',
  };
}

export const options = {
  scenarios,
  thresholds,
  summaryTrendStats: ['avg', 'min', 'med', 'max', 'p(90)', 'p(95)', 'p(99)', 'count'],
  setupTimeout: '60s',
  teardownTimeout: '60s',
  userAgent: 'hcgraph-load/1.0 (k6)',
};

// --- setup: keys and the SRE endpoint ---------------------------------------------------------------

export function setup() {
  const replicas = BASE_URLS.map((url) => {
    const health = http.get(`${url}/healthz`, { tags: { name: 'GET /healthz' } });
    if (health.status !== 200) {
      throw new Error(`${url}/healthz answered ${health.status}; start the API first`);
    }
    const keys = resolveKeys(url);
    const srePath = WATCH_SRE && keys.operator ? resolveSrePath(url, keys.operator) : '';
    if (WATCH_SRE && !srePath) {
      console.warn(`${url}: no readable SRE endpoint: breaker activation will not be recorded there`);
    }
    return { url, queryKeys: keys.query, operatorKey: keys.operator, srePath };
  });
  return { startedAt: new Date().toISOString(), replicas, srePath: replicas[0].srePath };
}

function replicaOf(data) {
  return data.replicas[exec.vu.idInTest % data.replicas.length];
}

// Keys from the environment are used on every replica; otherwise each replica's demo keys.
function resolveKeys(baseUrl) {
  const query = {};
  for (const tenant of TENANTS) {
    const fromEnv = splitList(__ENV[`KEY_${tenant.toUpperCase()}`] || '');
    if (fromEnv.length) {
      query[tenant] = fromEnv;
    }
  }
  let operator = __ENV.KEY_OPERATOR || '';
  const missing = TENANTS.filter((t) => !query[t]);
  if (missing.length || (WATCH_SRE && !operator)) {
    const res = http.get(`${baseUrl}/api/v1/demo/keys`, {
      tags: { name: 'GET /api/v1/demo/keys' },
      responseCallback: http.expectedStatuses(200, 403, 404),
    });
    const issued = res.status === 200 ? res.json('keys') || {} : {};
    const labels = Object.keys(issued).sort();
    for (const tenant of missing) {
      const prefix = `${tenant.replace(/^hosp_/, '')}_`;
      const own = labels.filter((l) => l.startsWith(prefix));
      const viewers = own.filter((l) => l.includes('viewer'));
      const chosen = (viewers.length ? viewers : own).map((l) => issued[l]);
      if (chosen.length) {
        query[tenant] = chosen;
      }
    }
    if (!operator) {
      const operators = labels.filter((l) => l.includes('operator'));
      const admins = labels.filter((l) => l.includes('admin'));
      const ranked = operators.concat(admins);
      operator = ranked.length ? issued[ranked[0]] : '';
    }
  }
  const stillMissing = TENANTS.filter((t) => !query[t]);
  if (stillMissing.length) {
    const names = stillMissing.map((t) => `KEY_${t.toUpperCase()}`).join(', ');
    throw new Error(
      `no API key for ${stillMissing.join(', ')}: set ${names} or start the API with HCGRAPH_DEMO_MODE=true`,
    );
  }
  return { query, operator };
}

function resolveSrePath(baseUrl, operatorKey) {
  const candidates = __ENV.SRE_PATH ? [__ENV.SRE_PATH] : SRE_CANDIDATE_PATHS;
  for (const path of candidates) {
    const res = http.get(`${baseUrl}${path}`, {
      headers: { 'X-API-Key': operatorKey },
      tags: { name: 'GET sre (probe)' },
      responseCallback: http.expectedStatuses(200, 401, 403, 404, 405),
    });
    if (res.status === 200 && readSre(res) !== null) {
      return path;
    }
  }
  return '';
}

// --- scenario: questions -----------------------------------------------------------------------------

export function askQuestion(data) {
  const row = QUESTIONS[Math.floor(Math.random() * QUESTIONS.length)];
  const result = ask(replicaOf(data), row, exec.vu.idInTest);
  if (result) {
    answers.add(1, result.tags);
    answerLatency.add(result.duration, result.tags);
    if (result.serverMs !== null) {
      serverLatency.add(result.serverMs, result.tags);
    }
  }
  think();
}

// Each unique question once, in order across all of this scenario's VUs; replicas take turns.
export function askUnique(data) {
  const index = exec.scenario.iterationInTest;
  if (index >= UNIQUE.length) {
    missPoolExhausted.add(1);
    return;
  }
  const result = ask(data.replicas[index % data.replicas.length], UNIQUE[index], index);
  if (result) {
    missAnswers.add(1, result.tags);
    missLatency.add(result.duration, result.tags);
    if (result.serverMs !== null) {
      missServerLatency.add(result.serverMs, result.tags);
    }
  }
}

function header(res, name) {
  const wanted = name.toLowerCase();
  for (const key in res.headers) {
    if (key.toLowerCase() === wanted) {
      return res.headers[key];
    }
  }
  return undefined;
}

// One query; null when no key exists for the question's tenant (counted as an error).
function ask(replica, row, keyIndex) {
  const keys = replica.queryKeys[row.tenant] || [];
  if (!keys.length) {
    missingKey.add(1);
    queryErrors.add(true);
    return null;
  }
  const validate = VALIDATE_SHARE > 0 && Math.random() < VALIDATE_SHARE;
  const res = http.post(`${replica.url}/api/v1/query`, JSON.stringify({ query: row.query }), {
    headers: { 'Content-Type': 'application/json', 'X-API-Key': keys[keyIndex % keys.length] },
    tags: {
      name: 'POST /api/v1/query',
      endpoint: 'query',
      kind: row.kind,
      hops: row.hops,
      tenant: row.tenant,
    },
    timeout: REQUEST_TIMEOUT,
    responseType: validate ? 'text' : 'none',
  });

  let mode = 'error';
  let serverMs = null;
  if (res.status === 200) {
    const reported = header(res, 'X-HCGraph-Answer-Mode') || '';
    mode = !reported ? 'error' : ANSWER_MODES.includes(reported) ? reported : 'other';
    const latency = Number(header(res, 'X-HCGraph-Latency-Ms'));
    serverMs = isFinite(latency) ? latency : null;
    if (header(res, 'X-HCGraph-Degraded') === 'true') {
      degradedAnswers.add(1, { answer_mode: mode });
    }
    if (validate) {
      let body = null;
      try {
        body = res.json();
      } catch (e) {
        body = null;
      }
      bodyMismatch.add(
        !body || body.answer_mode !== reported || typeof body.answer !== 'string' || !body.answer.length,
      );
    }
  } else if (res.status === 429) {
    rateLimited.add(1);
  } else if (res.status >= 500 || res.status === 0) {
    serverErrors.add(1);
  }

  const ok = check(res, {
    'status is 200': (r) => r.status === 200,
    'answer_mode present': () => mode !== 'error',
  });
  queryErrors.add(!ok);
  return {
    duration: res.timings.duration,
    serverMs,
    tags: { answer_mode: mode, cache_hit: String(CACHE_MODES.includes(mode)) },
  };
}

function think() {
  sleep(THINK_TIME_S * (0.5 + Math.random()));
}

// --- scenario: SRE watcher ---------------------------------------------------------------------------

//: Transitions already counted by this VU (the watcher is a single VU, so this is per run).
const countedTransitions = {};

export function watchSre(data) {
  for (const replica of data.replicas) {
    if (replica.srePath && replica.operatorKey) {
      pollSre(data, replica);
    }
  }
  sleep(SRE_POLL_S);
}

function pollSre(data, replica) {
  const res = http.get(`${replica.url}${replica.srePath}`, {
    headers: { 'X-API-Key': replica.operatorKey },
    tags: { name: 'GET sre', endpoint: 'sre' },
    timeout: '10s',
  });
  const sre = res.status === 200 ? readSre(res) : null;
  if (sre === null) {
    srePollErrors.add(1);
    return;
  }
  srePolls.add(1);
  if (sre.level in ladderSteps) {
    ladderSteps[sre.level].add(1);
    breakerLevel.add(LADDER.indexOf(sre.level));
    if (sre.level === 'open') {
      markOpened(`poll:${replica.url}:${sre.since}`);
    }
  }
  if (typeof sre.hops === 'number') {
    effectiveHops.add(sre.hops);
  }
  const since = data.startedAt.slice(0, 19);
  for (const t of sre.transitions) {
    const at = String(t.at || '');
    const key = `${replica.url}|${at}|${t.from}|${t.to}`;
    if (at.slice(0, 19) < since || countedTransitions[key]) {
      continue;
    }
    countedTransitions[key] = true;
    if (t.to in ladderSteps) {
      ladderSteps[t.to].add(1);
      breakerLevel.add(LADDER.indexOf(t.to));
    }
    if (t.to === 'open') {
      markOpened(`transition:${replica.url}:${at}`);
    }
  }
}

function markOpened(key) {
  if (!countedTransitions[key]) {
    countedTransitions[key] = true;
    breakerOpened.add(1);
  }
}

// GET /api/v1/sre answers {state: {state, effective_max_hops, model, deadline_ms, since}, transitions};
// a bare SreState ({state: "normal", ...}) is accepted too.
function readSre(res) {
  let body;
  try {
    body = res.json();
  } catch (e) {
    return null;
  }
  if (!body || typeof body !== 'object') {
    return null;
  }
  const state = body.state && typeof body.state === 'object' ? body.state : body;
  if (typeof state.state !== 'string') {
    return null;
  }
  return {
    level: state.state,
    hops: state.effective_max_hops,
    since: state.since || '',
    transitions: Array.isArray(body.transitions) ? body.transitions : [],
  };
}

// --- teardown: a last SRE look and the server's own view of the run ---------------------------------

// With several replicas the server's view is combined: requests summed, ratios weighted by
// requests, and P95 the highest replica's P95 (percentiles of separate replicas cannot be merged).
export function teardown(data) {
  // The rollups use 10 s buckets: the run plus a little slack, so earlier traffic stays out.
  const window = Math.min(21600, Math.max(10, Math.ceil(TOTAL_SECONDS) + 15));
  const views = [];
  for (const replica of data.replicas) {
    if (!replica.operatorKey) {
      continue;
    }
    if (replica.srePath) {
      pollSre(data, replica);
    }
    const res = http.get(`${replica.url}/api/v1/telemetry/summary?window_s=${window}`, {
      headers: { 'X-API-Key': replica.operatorKey },
      tags: { name: 'GET /api/v1/telemetry/summary' },
      responseCallback: http.expectedStatuses(200, 403, 404),
    });
    if (res.status === 200) {
      views.push(res.json());
    }
  }
  if (!views.length) {
    return;
  }
  const num = (v) => (typeof v === 'number' ? v : null);
  const requests = views.reduce((sum, s) => sum + (num(s.requests) || 0), 0);
  const weighted = (field) => {
    const parts = views.filter((s) => num(s[field]) !== null && num(s.requests));
    const n = parts.reduce((sum, s) => sum + s.requests, 0);
    return n ? parts.reduce((sum, s) => sum + s[field] * s.requests, 0) / n : null;
  };
  const highest = (field) => {
    const found = views.map((s) => num(s[field])).filter((v) => v !== null);
    return found.length ? Math.max(...found) : null;
  };
  const put = (gauge, value) => {
    if (typeof value === 'number') {
      gauge.add(value);
    }
  };
  put(serverP95, highest('p95_ms'));
  put(serverCacheHitP95, highest('cache_hit_p95_ms'));
  put(serverCacheHitRatio, weighted('cache_hit_ratio'));
  put(serverRequests, requests);
  put(serverErrorRate, weighted('error_rate'));
}

// --- summary -----------------------------------------------------------------------------------------

export function handleSummary(data) {
  const report = derive(data);
  const clean = {};
  for (const key of Object.keys(data)) {
    if (key !== 'setup_data') {
      clean[key] = data[key]; // setup_data holds the API keys: never written out
    }
  }
  clean.hcgraph = report;
  const text = renderText(report);
  const out = { stdout: text };
  out[SUMMARY_JSON] = JSON.stringify(clean, null, 2);
  out[SUMMARY_TXT] = text;
  out[SUMMARY_HTML] = renderHtml(report);
  return out;
}

function values(data, name) {
  const metric = data.metrics[name];
  return metric ? metric.values || {} : null;
}

function derive(data) {
  const duration =
    values(data, 'http_req_duration{scenario:queries}') || values(data, 'http_req_duration') || {};
  const cacheHit = values(data, 'answer_latency_ms{cache_hit:true}') || {};
  const answerModes = {};
  const latencyByMode = {};
  for (const mode of ANSWER_MODES) {
    const count = (values(data, `answers{answer_mode:${mode}}`) || {}).count || 0;
    if (count > 0) {
      answerModes[mode] = count;
      const t = values(data, `answer_latency_ms{answer_mode:${mode}}`) || {};
      latencyByMode[mode] = { p50_ms: round(t.med), p95_ms: round(t['p(95)']), max_ms: round(t.max), count };
    }
  }
  const totalAnswers = Object.values(answerModes).reduce((a, b) => a + b, 0);
  const cacheHits = CACHE_MODES.reduce((sum, m) => sum + (answerModes[m] || 0), 0);
  const refused = answerModes.refused || 0;
  const vus = values(data, 'vus') || {};
  const level = values(data, 'sre_breaker_level');
  const hops = values(data, 'sre_effective_max_hops');
  const polls = (values(data, 'sre_polls') || {}).count || 0;
  const ladder = LADDER.filter((s) => ((values(data, `sre_step_${s}`) || {}).count || 0) > 0);
  const thresholdResults = {};
  for (const name of Object.keys(data.metrics)) {
    const th = data.metrics[name].thresholds;
    if (!th) {
      continue;
    }
    for (const expr of Object.keys(th)) {
      if (expr === 'count>=0' || expr === 'max>=0') {
        continue; // the always-true sub-metric keepers
      }
      thresholdResults[`${name}: ${expr}`] = th[expr].ok;
    }
  }
  const gauge = (name) => {
    const v = values(data, name);
    return v ? round(v.value, 4) : null;
  };
  const setup = data.setup_data || {};
  const missModes = {};
  const missByMode = {};
  for (const mode of ANSWER_MODES) {
    const count = (values(data, `miss_answers{answer_mode:${mode}}`) || {}).count || 0;
    if (count > 0) {
      missModes[mode] = count;
      const t = values(data, `miss_latency_ms{answer_mode:${mode}}`) || {};
      missByMode[mode] = { p50_ms: round(t.med), p95_ms: round(t['p(95)']), max_ms: round(t.max), count };
    }
  }
  const mismatch = values(data, 'body_header_mismatch') || {};
  const missTotal = Object.values(missModes).reduce((a, b) => a + b, 0);
  const missT = values(data, 'miss_latency_ms') || {};
  const missServer = values(data, 'miss_server_latency_ms') || {};
  const misses = SEND_MISSES
    ? {
        rate_per_s: MISS_RATE,
        pool: UNIQUE.length,
        requests: missTotal,
        pool_exhausted: (values(data, 'miss_pool_exhausted') || {}).count || 0,
        p50_ms: round(missT.med),
        p95_ms: round(missT['p(95)']),
        p99_ms: round(missT['p(99)']),
        max_ms: round(missT.max),
        server_p95_ms: round(missServer['p(95)']),
        cache_hits: CACHE_MODES.reduce((sum, m) => sum + (missModes[m] || 0), 0),
        answer_modes: missModes,
        latency_by_mode: missByMode,
      }
    : null;
  return {
    tool: 'k6',
    base_url: BASE_URL,
    replicas: BASE_URLS.length,
    started_at: setup.startedAt || null,
    test_duration_s: round(((data.state || {}).testRunDurationMs || 0) / 1000),
    stages: STAGES,
    configured_peak_vus: PEAK_TARGET,
    peak_vus: Math.max(0, (vus.max || 0) - (WATCH_SRE ? 1 : 0)),
    requests: duration.count || totalAnswers,
    throughput_rps: round((values(data, 'answers') || {}).rate),
    p50_ms: round(duration.med),
    p90_ms: round(duration['p(90)']),
    p95_ms: round(duration['p(95)']),
    p99_ms: round(duration['p(99)']),
    max_ms: round(duration.max),
    cache_hit_p95_ms: cacheHit.count ? round(cacheHit['p(95)']) : null,
    cache_hit_p50_ms: cacheHit.count ? round(cacheHit.med) : null,
    cache_hit_requests: cacheHit.count || 0,
    cache_hit_ratio: totalAnswers - refused > 0 ? round(cacheHits / (totalAnswers - refused), 4) : null,
    error_rate: round((values(data, 'query_errors') || {}).rate || 0, 4),
    http_failed_rate: round((values(data, 'http_req_failed{scenario:queries}') || {}).rate || 0, 4),
    http_429: (values(data, 'http_429_responses') || {}).count || 0,
    http_5xx: (values(data, 'http_5xx_responses') || {}).count || 0,
    degraded_answers: (values(data, 'degraded_answers') || {}).count || 0,
    answer_modes: answerModes,
    latency_by_mode: latencyByMode,
    misses,
    // A Rate counts its true values (here, mismatches) as passes.
    validated_bodies: (mismatch.passes || 0) + (mismatch.fails || 0),
    body_header_mismatches: mismatch.passes || 0,
    sre: {
      watched: WATCH_SRE && Boolean(setup.srePath),
      endpoint: setup.srePath || null,
      polls,
      poll_errors: (values(data, 'sre_poll_errors') || {}).count || 0,
      max_breaker_level: level ? LADDER[level.max] || null : null,
      min_effective_max_hops: hops ? hops.min : null,
    },
    breaker_opened: ((values(data, 'sre_breaker_opened') || {}).count || 0) > 0,
    ladder_steps_seen: ladder,
    server: {
      p95_ms: gauge('server_p95_ms'),
      cache_hit_p95_ms: gauge('server_cache_hit_p95_ms'),
      cache_hit_ratio: gauge('server_cache_hit_ratio'),
      requests: gauge('server_requests'),
      error_rate: gauge('server_error_rate'),
    },
    thresholds: thresholdResults,
    thresholds_passed: Object.values(thresholdResults).every(Boolean),
  };
}

function facts(r) {
  const yes = (flag) => (flag ? 'yes' : 'no');
  const modes = Object.entries(r.answer_modes).map(([k, v]) => `${k} ${v}`);
  const ladder = r.sre.watched
    ? `steps seen: ${r.ladder_steps_seen.join(' -> ') || 'none'}; ` +
      `breaker opened: ${yes(r.breaker_opened)}; lowest hop radius ${r.sre.min_effective_max_hops} ` +
      `(${r.sre.polls} polls of ${r.sre.endpoint})`
    : 'not watched';
  const s = r.server;
  return [
    ['Target', `${r.base_url} (${r.replicas} replica${r.replicas === 1 ? '' : 's'})`],
    ['Started', r.started_at],
    ['Duration', `${r.test_duration_s} s, peak ${r.peak_vus} VUs (configured ${r.configured_peak_vus})`],
    ['Requests', `${r.requests} (${r.throughput_rps} req/s)`],
    ['Latency', `P50 ${r.p50_ms} ms, P90 ${r.p90_ms} ms, P95 ${r.p95_ms} ms, P99 ${r.p99_ms} ms, ` +
      `max ${r.max_ms} ms`],
    ['Cache hits', `${r.cache_hit_requests} (ratio ${r.cache_hit_ratio}), P50 ${r.cache_hit_p50_ms} ms, ` +
      `P95 ${r.cache_hit_p95_ms} ms`],
    ['Cache misses', r.misses
      ? `${r.misses.requests} unique questions at ${r.misses.rate_per_s}/s: P50 ${r.misses.p50_ms} ms, ` +
        `P95 ${r.misses.p95_ms} ms, P99 ${r.misses.p99_ms} ms; served from a cache: ${r.misses.cache_hits}; ` +
        `modes ${Object.entries(r.misses.answer_modes).map(([k, v]) => `${k} ${v}`).join(', ') || 'none'}`
      : 'not sent'],
    ['Errors', `${pct(r.error_rate)} (HTTP 429: ${r.http_429}, 5xx or no answer: ${r.http_5xx})`],
    ['Degraded answers', r.degraded_answers],
    ['Answer modes', modes.join(', ') || 'none'],
    ['SRE ladder', ladder],
    ['Server view', `P95 ${s.p95_ms} ms, cache-hit P95 ${s.cache_hit_p95_ms} ms, ` +
      `cache-hit ratio ${s.cache_hit_ratio}, ${s.requests} requests, error rate ${s.error_rate}`],
  ];
}

function renderText(r) {
  const lines = ['hcgraph load test (k6)'];
  for (const [label, value] of facts(r)) {
    lines.push(`  ${(label + ' '.repeat(18)).slice(0, 18)}${value === null ? 'n/a' : value}`);
  }
  lines.push('  Thresholds');
  for (const [name, ok] of Object.entries(r.thresholds)) {
    lines.push(`    ${ok ? 'PASS' : 'FAIL'}  ${name}`);
  }
  const result = r.thresholds_passed ? 'all thresholds passed' : 'THRESHOLDS FAILED';
  lines.push(`  Result            ${result}`, '');
  return lines.join('\n');
}

function renderHtml(r) {
  const cells = (tag, items) => `<tr>${items.map((v) => `<${tag}>${esc(v)}</${tag}>`).join('')}</tr>`;
  const run = facts(r)
    .map(([label, value]) => `<tr><th>${esc(label)}</th><td>${esc(value)}</td></tr>`)
    .join('\n');
  const modes = Object.entries(r.latency_by_mode)
    .map(([mode, t]) => cells('td', [mode, t.count, t.p50_ms, t.p95_ms, t.max_ms]))
    .join('\n');
  const thresholds = Object.entries(r.thresholds)
    .map(([name, ok]) => {
      const verdict = ok ? 'PASS' : 'FAIL';
      return `<tr><td class="${verdict.toLowerCase()}">${verdict}</td><td>${esc(name)}</td></tr>`;
    })
    .join('\n');
  const verdict = r.thresholds_passed ? 'All thresholds passed.' : 'One or more thresholds failed.';
  return `<!DOCTYPE html>
<html lang="en"><head><meta charset="utf-8"><title>hcgraph load test (k6)</title>
<style>
body{font:14px/1.45 system-ui,sans-serif;margin:2rem auto;max-width:960px;color:#1d2430;padding:0 1rem}
h1{font-size:1.4rem}h2{font-size:1.1rem;margin-top:1.6rem}table{border-collapse:collapse;width:100%}
th,td{border-bottom:1px solid #dde2ea;padding:.35rem .6rem;text-align:left;vertical-align:top}
th{font-weight:600}.pass{color:#0a7a3e;font-weight:700}.fail{color:#b3261e;font-weight:700}
.verdict{padding:.6rem .8rem;border-radius:6px;background:${r.thresholds_passed ? '#e7f6ee' : '#fdecea'}}
</style></head><body>
<h1>hcgraph load test (k6)</h1>
<p class="verdict">${verdict}</p>
<h2>Run</h2>
<table>
${run}
</table>
<h2>Latency by answer mode (client side)</h2>
<table>
${cells('th', ['Answer mode', 'Answers', 'P50 ms', 'P95 ms', 'Max ms'])}
${modes}
</table>
<h2>Thresholds</h2>
<table>
${thresholds}
</table>
</body></html>
`;
}

// --- helpers -----------------------------------------------------------------------------------------

function splitList(text) {
  return String(text)
    .split(',')
    .map((s) => s.trim())
    .filter((s) => s.length > 0);
}

function buildStages(targets, durations) {
  if (!targets.length || targets.some((t) => !(t >= 0))) {
    throw new Error(`STAGE_TARGETS must be non-negative numbers, got ${targets}`);
  }
  if (durations.length !== 2 * targets.length + 1) {
    throw new Error(
      `STAGE_DURATIONS needs ${2 * targets.length + 1} entries (ramp,hold per step, then the ramp-down)`,
    );
  }
  const stages = [];
  targets.forEach((target, i) => {
    stages.push({ duration: durations[2 * i], target });
    stages.push({ duration: durations[2 * i + 1], target });
  });
  stages.push({ duration: durations[durations.length - 1], target: 0 });
  return stages;
}

function durationSeconds(text) {
  const unit = { ms: 0.001, s: 1, m: 60, h: 3600 };
  const re = /(\d+(?:\.\d+)?)(ms|s|m|h)/g;
  let total = 0;
  let consumed = '';
  let m = re.exec(text);
  while (m !== null) {
    total += Number(m[1]) * unit[m[2]];
    consumed += m[0];
    m = re.exec(text);
  }
  if (consumed !== text) {
    throw new Error(`cannot read the duration ${text} (use forms like 30s, 2m, 1m30s)`);
  }
  return total;
}

// RFC 4180 reader: quoted fields, doubled quotes, commas and newlines inside quotes.
function parseCsv(text) {
  const records = [];
  let record = [];
  let field = '';
  let quoted = false;
  for (let i = 0; i < text.length; i++) {
    const c = text[i];
    if (quoted) {
      if (c === '"' && text[i + 1] === '"') {
        field += '"';
        i++;
      } else if (c === '"') {
        quoted = false;
      } else {
        field += c;
      }
    } else if (c === '"') {
      quoted = true;
    } else if (c === ',') {
      record.push(field);
      field = '';
    } else if (c === '\n' || c === '\r') {
      if (c === '\r' && text[i + 1] === '\n') {
        i++;
      }
      record.push(field);
      records.push(record);
      record = [];
      field = '';
    } else {
      field += c;
    }
  }
  if (field.length || record.length) {
    record.push(field);
    records.push(record);
  }
  const header = records.shift() || [];
  const rows = [];
  for (const r of records) {
    if (r.length !== header.length) {
      continue;
    }
    const row = {};
    header.forEach((name, i) => {
      row[name] = r[i];
    });
    rows.push(row);
  }
  return rows;
}

function round(value, digits = 1) {
  if (typeof value !== 'number' || !isFinite(value)) {
    return null;
  }
  const f = Math.pow(10, digits);
  return Math.round(value * f) / f;
}

function pct(rate) {
  return typeof rate === 'number' ? `${(100 * rate).toFixed(2)}%` : 'n/a';
}

function esc(value) {
  return String(value === null || value === undefined ? 'n/a' : value)
    .replace(/&/g, '&amp;')
    .replace(/</g, '&lt;')
    .replace(/>/g, '&gt;')
    .replace(/"/g, '&quot;');
}
