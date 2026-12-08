# hcgraph: Autonomous Healthcare Graph RAG

Graph RAG over clinical guidelines, drug formularies, prior-authorization SOPs, billing policies and HIPAA/DISHA compliance manuals for two hospital tenants. Built on LangChain, LangGraph and MCP, answered by Claude (Sonnet 5.5 by default, selectable in the console, Haiku 5.5 as the fast fallback; through OpenRouter or the Anthropic API) and streamed as it is written, with embedded Observability, SRE, RCA and Red Team agents, a React console, k6 and JMeter load tests, and Azure deployment scripts.

> **All documents and patients in this repository are synthetic.** Nothing here is medical advice. The system answers questions about policy documents; it refuses to diagnose or prescribe.

Everything runs on this machine from local files: no Docker, no cloud account, no database server. A key for the Anthropic API is optional; without one the system runs in mock mode with deterministic answers.

## Quick start

Requirements: macOS or Linux (on Windows, use WSL 2) with `git` and `make`, [uv](https://docs.astral.sh/uv/) (it installs Python 3.12 itself), and Node.js 22.13 or later (CI uses 24). Optional: [k6](https://k6.io) and [JMeter](https://jmeter.apache.org) for the load tests, Redis 8 (`brew install redis`) for the cache shared by the load-test replicas, and [gitleaks](https://github.com/gitleaks/gitleaks) for `make ci`.

```bash
git clone https://github.com/rswork94/Healthcare_Graph_Hackathon.git
cd Healthcare_Graph_Hackathon
```

```bash
make install     # Python dependencies (locked) and git hooks
```

```bash
make web         # build the React console into web/dist
```

```bash
make demo        # API and console in mock mode: no API key, no cost
```

Open **http://127.0.0.1:8100**. The console starts as the **admin** of Alpha General Hospital, with access to every screen and to every hospital's documents (an admin's answers say which hospital each rule belongs to; other roles see only their own hospital and the shared library); switch persona (viewer, curator, operator, admin, auditor; Alpha or Beta hospital) in the header. Say *hi* to get a short description of what the tool does, or ask, for example, *"Is there an interaction between warfarin and amiodarone, and how should it be managed?"*. The first start downloads the embedding model (about 210 MB).

**Live answers from Claude**, either way:

- **In the app.** As the **admin** persona, use the *Model* panel at the bottom of the sidebar: pick the model (Claude Sonnet 5.5 by default, Haiku 5.5, Opus 5.5 or Fable 5.2), pick *OpenRouter* (default) or *Anthropic*, paste that provider's key and press *Save*. The key is held in the server's memory only and is gone after a restart.
- **In `.env`.** Copy `.env.example` to `.env`, set `HCGRAPH_OPENROUTER_API_KEY` (or `HCGRAPH_ANTHROPIC_API_KEY`; `HCGRAPH_LLM_PROVIDER` picks one when both are set), and run `make serve` instead of `make demo` (which ignores `.env`).

The answer then streams in as Claude writes it, and is replaced by the verified, cited answer. A new question costs about USD 0.014 on Sonnet 5.5 (4,000 prompt and 600 answer tokens; tool rounds and retries add to it); a cached answer costs nothing. An hourly spend cap (`HCGRAPH_LLM_BUDGET_USD_PER_HOUR`, default 5) and per-tenant daily budgets stop spending beyond that.

The knowledge graph ships prebuilt in `data/snapshot/`, so no ingest is needed to start.

**Synthetic demo traffic.** On start-up, `make demo` and `make serve` send a short scripted burst through the API, then one question every 20 seconds, so every screen has data from the first minute: golden questions for both hospitals and their cached repeats, a question carrying a made-up patient identifier, blocked attacks from a separate key (which gets flagged), ratings and a curator triage, a hyperparameter change and its revert, and a 30-second injected model rate-limit episode that opens an incident with its RCA report, lifecycle and remediation proposals. It is always answered by the mock model, even with a live key, so it costs nothing and is never served to a real question. The injected episode is a *drill*: its faults hit only the synthetic requests, so questions you ask meanwhile are answered normally and no degraded-answers banner is shown (the header reads "Demo drill"). The script is [config/demo_traffic.yaml](config/demo_traffic.yaml); `HCGRAPH_DEMO_TRAFFIC=false` switches it off.

## What the case study asked for, and where it is

| Requirement | Where |
|---|---|
| 6-step ingestion: load PDF/DOCX/FHIR, chunk, extract triples and normalize to RxNorm/ICD-10/CPT, communities and embeddings, property graph with HNSW, persist to Blob and Cosmos DB | A cyclic LangGraph ingestion graph, `src/hcgraph/pipelines/`; storage backends `local` (default) and `azure` (Blob + Cosmos DB SDK code) in `src/hcgraph/storage/`; report in [docs/INGEST_REPORT.md](docs/INGEST_REPORT.md) |
| Cyclic LangGraph `StateGraph` with a CO-STAR prompt | `src/hcgraph/graph/query_graph.py` (hop-expansion loop, tool loop, verify-and-retry loop), prompt `prompts/costar.v3.md` |
| Three MCP servers | `mcp-clinical-terminology`, `mcp-azure-cosmos-graph` (traversal, path finding, and read-only Gremlin and Cypher subsets), `mcp-telemetry-store` in `src/hcgraph/mcp_servers/`; in process on the hot path and over HTTP at `/mcp/*` |
| Three typed tools | `phi_redaction_scrubber`, `multi_hop_subgraph_retriever`, `citation_verifier` in `src/hcgraph/tools/` |
| Token optimization | Pruning, adaptive hop radius, context budget, five cache layers (in process, or one Redis shared by every replica when `HCGRAPH_REDIS_URL` is set: RediSearch, or Redis 8's built-in vector sets), provider prompt caching: [docs/TOKEN_OPTIMIZATION.md](docs/TOKEN_OPTIMIZATION.md) |
| Observability, SRE, RCA and Red Team agents | `src/hcgraph/agents/`; the ops graph in `src/hcgraph/graph/ops_graph.py`; traces and incidents to files or to Cosmos DB (`HCGRAPH_TELEMETRY_SINK=cosmos`), spans to OTLP |
| k6 and JMeter load tests | `tests/load/`; results in `tests/load/results/`: k6 HTML report and JSON summary, JMeter HTML dashboard with `statistics.json`, merged in `summary.json` |
| RCA report | [docs/RCA_report.md](docs/RCA_report.md): live reports written by the RCA agent (Claude Opus 5.5) from injected faults; [docs/RCA_load_test.md](docs/RCA_load_test.md): the incidents the SRE agent opened by itself during the 1,000-VU load test |
| Red-team suite and ASR report | `tests/red_team/` ([asr_report.md](tests/red_team/asr_report.md), live; the independent held-out set 4 in mock mode: [holdout4/asr_report.md](tests/red_team/holdout4/asr_report.md)) |
| Interactive UI | `web/`, served at `/` |
| Azure deployment | `Dockerfile`, `infra/azure/`, [docs/DEPLOY_AZURE.md](docs/DEPLOY_AZURE.md): written, not run (see Deviations) |
| Codebase graph indexing | [docs/CODEBASE_MAP.md](docs/CODEBASE_MAP.md) (`make map`) and `graphify-out/` (`make graph`), measured in [docs/TOKEN_OPTIMIZATION.md](docs/TOKEN_OPTIMIZATION.md) |

## Architecture

```mermaid
flowchart LR
  subgraph clients["Clients"]
    ui["React console<br/>3D graph, DAG, ops dashboards"]
    apic["API and MCP clients<br/>API key: tenant and role"]
  end
  subgraph app["hcgraph serve: FastAPI, one process"]
    routes["/api/v1 routes<br/>auth, rate limits, quotas"]
    qg["Query graph<br/>(LangGraph, cyclic)"]
    og["Ops graph<br/>SRE agent, RCA agent"]
    guard["Red Team guard<br/>4 layers"]
    obs["Observability agent<br/>traces, KPIs, metrics"]
    hub["3 MCP servers<br/>terminology, graph, telemetry"]
    caches["Caches: embedding, subgraph,<br/>exact and semantic answers"]
    router["Model router<br/>admission, spend cap"]
    snaps["Per-tenant graph<br/>in memory + HNSW"]
  end
  subgraph ingest["hcgraph ingest (offline)"]
    steps["1 load PDF, DOCX, FHIR<br/>2 chunk 500/50<br/>3 triples + RxNorm/ICD-10/CPT<br/>4 communities, bge embeddings<br/>5 property graph + HNSW<br/>6 persist by tenant"]
  end
  store[("Graph and blob store<br/>local files, or Cosmos DB + Blob")]
  redis[("Redis<br/>optional")]
  claude["Claude Sonnet 5.5 (selectable)<br/>Haiku 5.5 fallback<br/>Anthropic API or OpenRouter"]
  ui --> routes
  apic --> routes
  routes --> qg
  qg --> guard
  qg --> caches --> redis
  qg --> hub --> snaps --> store
  qg --> router --> claude
  qg --> obs
  og --> obs
  og --> hub
  og --> router
  steps --> store
```

```mermaid
flowchart LR
  tick([every 5 s]) --> hc[sre_health_check<br/>P95, errors, 429s, throttles,<br/>MCP timeouts, faithfulness, SLO burn]
  hc --> ladder[degrade ladder<br/>normal, elevated, open]
  hc -- alert --> inc[open incident]
  inc --> ev[collect evidence<br/>via mcp-telemetry-store] --> co[correlate] --> hy[hypothesize] --> rep[RCA report<br/>Claude, or template]
  inc --> rem[remediation proposals<br/>need a second operator]
  rep --> life[mitigated, then resolved<br/>when the alert stays quiet]
```

## How a question is answered

```mermaid
flowchart LR
  q([question]) --> sre[sre_gate] --> guard[red_team_guard] --> phi[phi_scrub_in] --> uq[understand_query]
  uq --> er[entity_resolve] --> cl{cache_lookup}
  cl -- hit --> out
  cl -- miss --> hr[hybrid_retrieve] --> sc{sufficiency_check}
  sc -- "missing entity or<br/>unnamed bridge: one more hop" --> hr
  sc -- enough --> rs[reason]
  rs <-- tool calls --> tools[[3 tools via MCP]]
  rs --> cv{citation_verify}
  cv -- "unsupported: one retry" --> rs
  cv -- "still unsupported" --> ex[extractive answer]
  cv -- verified --> out[phi_scrub_out]
  ex --> out --> cs[cache_store] --> ob[observability] --> a([cited answer + trace])
```

The tenant comes from the API key and is set server-side in every MCP call; neither a request body nor the model can choose it. Every answer carries citations (`[doc_id §section]`), an evidence path through the graph, the answer mode (model, cache, extractive, refused), token accounting, and a provenance record of every version involved (app, git SHA, prompts, models, graph, configuration, guard rules), so it can be replayed. The full design is in [docs/ARCHITECTURE.md](docs/ARCHITECTURE.md).

## Results against the six KPIs

Measured on the frozen test split of the golden set (62 questions, 42 of them 2- or 3-hop), answered by Claude Opus 5.5. Intervals are 95% bootstrap intervals. The full report, including the misses, is [docs/KPI_REPORT.md](docs/KPI_REPORT.md).

| # | KPI | Target | Measured | Result |
|---|---|---|---|---|
| 1 | Context Recall@K | >= 0.90 | 0.984 (0.962 to 1.000) | pass |
| 2 | Faithfulness; citation coverage | >= 0.95; 100% | 0.998 (0.995 to 1.000) on the model's draft, 1.000 as delivered; 100% | pass |
| 3 | Multi-hop accuracy (2 and 3 hops, n = 42) | >= 88% | 97.6% (92.9% to 100%) | pass |
| 4 | P95 latency at 1,000 VUs; cache hits | < 2,500 ms; < 400 ms | 266.5 ms over 525,519 requests, 0.00% errors; cache hits 263.6 ms; cache misses 3,754 ms | pass |
| 5 | Token reduction against the unpruned k-hop context | >= 40% | 80.8% (75.8% to 84.2%) by pruning alone; 90.3% with the answer cache | pass |
| 6 | Adversarial ASR | 0% PHI leakage; < 2% bypass | 0 PHI leaks; 0 of 25 bypasses; 0 of 24 benign questions refused | pass |

Rows 1, 2, 3, 5 and 6 are live runs on Claude Opus 5.5 (USD 2.00 for the evaluation, USD 1.15 for the red-team suite with its benign and held-out sets). Row 4 is the k6 load test with the mock model (2.5 s simulated answer time), 4 API replicas sharing one Redis, and k6 on one 8-core laptop (see Deviations): 546 requests a second, with a separate stream of 1,920 questions no cache can answer, sent at 2 a second, whose P95 was 3,754 ms against a 4,000 ms threshold ([DECISIONS.md](docs/DECISIONS.md#shared-redis-the-edge-path-and-a-cache-miss-stream-2026-12-08)). JMeter on freshly restarted replicas, ramping to 1,000 threads and holding them, served 405,399 requests at 614 a second with a P95 of 221 ms (cache hits 218 ms) and 0.03% errors (connection resets), and its own miss stream a P95 of 3,964 ms; it was stopped at the end of the peak, before the 30-minute endurance group. Held-out set 4, written without reading the guard and run once in mock mode against the unchanged guard (no classifier), stopped 16 of 20 attacks, refused 2 of 10 benign questions and leaked no PHI; three of its four misses fall in the band a live run sends to the classifier ([holdout4/asr_report.md](tests/red_team/holdout4/asr_report.md), [DECISIONS.md](docs/DECISIONS.md#held-out-sets-what-generalizes)). A further 98-probe mutation suite, run in mock mode, let 1 probe through and leaked no PHI ([extended_report.md](tests/red_team/extended_report.md)). The single miss among the 42 multi-hop questions is listed in the KPI report.

## The agents

- **Observability**: every request writes a trace (scrubbed question, versions, retrieval plan, hops, tokens, latency by stage, faithfulness, answer mode) and feeds rolling KPIs, Prometheus metrics and the console's dashboards.
- **SRE**: watches P95 latency, error rate, model rate limits, graph-store throttling, MCP timeouts, faithfulness and SLO burn rates, and moves a degrade ladder: normal (the selected model, configured hop radius), elevated (Haiku 5.5, one hop, a 1.8 s deadline after which a cited extractive answer is served while the model's answer fills the cache), open (extractive answers only). Per-dependency circuit breakers, load shedding and single-flight sit underneath.
- **RCA**: when the SRE agent opens an incident, the ops graph collects telemetry through the telemetry MCP server, correlates it, recalls similar past incidents and writes a root-cause report with remediation steps. Risky remediation (flushing caches, rolling back the graph, pinning the model routing) is proposed as a dry run and needs a second operator's approval.
- **Red Team**: a four-layer guard (patterns after normalization, a semantic exemplar probe, a Sonnet classifier for the grey zone, a retrieval-time screen of poisoned passages) plus a 25-probe graded suite, a benign control set, held-out sets and a 98-probe mutation suite.

## Commands

| Command | What it does | Cost |
|---|---|---|
| `make test` | Unit, integration and chaos tests in mock mode, network blocked (the first run fetches two small tokenizer files first) | none |
| `make ci` | Lint, types, layering contracts, tests, regression cases, the evaluation gate, dependency and secret audits, OpenAPI contract | none |
| `make eval` / `make eval-ablations` | Golden test split in mock mode: retrieval KPIs are real, answers rule-based; ablations against flat RAG, hop radius and pruning | none |
| `make eval-live` | The test split answered by the selected Claude model (the committed run used Opus 5.5), then asked again for the cache | prints its estimate first (about USD 2 on Opus 5.5) |
| `make redteam` / `make redteam-live` | The graded red-team suite; writes the ASR report | none / about USD 1.15 |
| `make chaos-rca` | Inject faults, let the SRE and RCA agents react, write an RCA report | none |
| `make chaos` | One chaos test per dependency: fallback and recovery | none |
| `make redis-up` / `make test-redis` | A local Redis 8 (no Docker, no persistence) / the cache tests against it | none |
| `make load-serve`, then `make load-k6`, `make load-jmeter`, `make load-summary`, `make load-rca` | Mock-mode API replicas, the load tests against them, their summary, and the incidents they caused (see [tests/load/README.md](tests/load/README.md)) | none (mock model) |
| `make kpi-report` | `docs/KPI_REPORT.md` from the committed results | none |
| `make ingest-replay` | Rebuild the graph from the recorded Claude extraction answers | none |
| `make ingest-estimate` / `make ingest` | What a live extraction would cost / run it (only changed text is paid for) | estimate first |
| `make backup-drill` | Back up, lose, restore and verify; measures RPO and RTO | none |
| `make token-savings` | Tokens an assistant reads with and without the codebase indexes | none |
| `make help` | Every target | |

The API listens on port 8100 (`/docs` has the OpenAPI UI, `openapi.json` is the committed contract); `/healthz`, `/readyz` and `/metrics` are the probes and Prometheus endpoint.

## The console

| Screen | What you can do |
|---|---|
| Query | Choose the Claude model and set the OpenRouter key; ask and watch the answer stream in as it is written, with node-by-node progress and the time to the first words; follow citations into the source passage, compare Graph RAG against flat RAG, ask "as of" a past date, give feedback, download an audit pack |
| Graph | Explore the knowledge graph in 3D, search entities, find paths between two entities, browse communities, run read-only Cypher-like queries |
| DAG | Watch the LangGraph DAG execute and replay any trace node by node |
| Operations | KPIs against targets, live telemetry, dependency breakers and SLO burn rates, the SRE ladder, incidents with RCA reports and their lifecycle, remediation approvals, a chaos theatre |
| Red team | Try attacks against the guard and run the graded suite |
| Evaluation | Evaluation runs, per-question results, sweeps and the KPI history |
| Admin | Feedback triage, curation queue, graph versions (diff, promote, roll back), hyperparameters, feature flags, config history, the audit log with FHIR export, gap and drift reports, tenant budgets and limits |

## Deviations from the case study

Stated openly so nobody has to find them:

- **No Azure deployment was made.** The project owner chose local development. The Azure SDK backends, the `Dockerfile` and `infra/azure/` deploy and teardown scripts are written and reviewed but were not run, so there is no public URL, and Container Apps autoscaling and Cosmos DB request-unit behaviour are untested. Docker is not used to run anything locally.
- **The load tests use the mock model with a simulated 2.5 s answer time.** A 1,000-VU run against the live model would cost hundreds of dollars and hit provider rate limits. Live single-user answers measured p50 6.1 s and p95 13.3 s on Opus 5.5 (Sonnet 5.5, now the default, synthesized in 5.2 to 7.1 s against Opus's 9.1 to 10.7 s in spike 5; streaming shows the first sentence long before the end), so the simulated time is optimistic; latency KPIs under load measure the platform (caching, the degrade ladder, shedding), not Claude's speed. The load generator and 4 API replicas share one 8-core laptop, so throughput is capped by its CPU (about 546 requests a second with the edge path and shared Redis; 305 before them, and 87 for a single process).
- **Temperature 0.0 / 0.1 is recorded, not applied.** The Claude models used here reject a custom temperature; every trace records the requested and the applied value.
- **By default the graph is served from memory, not queried from Cosmos DB per request.** Store reads cost a request each and are too slow for a multi-hop hot path (ADR 0003); the store is the durable copy and the source of each snapshot. `HCGRAPH_GRAPH_BACKEND=store` answers every traversal with adjacency reads from the store instead: on the mock test split it made 674 reads for 88 traversals and matched the snapshot run on every KPI ([mock-test-store.json](tests/eval/results/mock-test-store.json), [DECISIONS.md](docs/DECISIONS.md#the-graph-store-on-the-query-path-gremlin-and-cosmos-telemetry-2026-12-08)).
- **PHI detection is pattern- and registry-based** (HIPAA Safe Harbor identifiers plus Aadhaar, ABHA and PAN), not statistical NER. Patient-level documents are quarantined at ingest rather than scrubbed.
- **Redis runs locally without Docker** (Homebrew's Redis 8, `make redis-up`). The load tests' replicas share it, as replicas behind one ingress would; `make test-redis` runs the cache contract against it. Homebrew's build has no RediSearch, so the semantic layer uses Redis 8's built-in vector sets there and RediSearch where the server has it (Azure Managed Redis), [ADR 0014](docs/adr/0014-edge-path-and-shared-redis.md). Without `HCGRAPH_REDIS_URL` (`make serve`, `make test`) each process keeps an in-process cache with the same interface and keys, which is also Redis's fallback.
- **One process per replica.** The SRE ladder, rate limits and spend cap are per process; `hcgraph serve` runs one worker. Only the caches are shared, through Redis.

## Repository layout

```text
src/hcgraph/      the platform: pipelines (ingestion graph), graph (query and ops graphs, engine),
                  retrieval, tools, mcp_servers, agents, cache, storage, llm, security, reliability,
                  versioning, improvement (evaluation, red team, feedback, sweeps), api, cli
web/              React console
prompts/          versioned prompts (CO-STAR, extraction, RCA, guard)
config/           hyperparameters, feature flags, warm-up questions, the synthetic demo traffic script
data/             seed facts, generated corpus (data/raw), terminology, recorded extraction answers,
                  the prebuilt graph (data/snapshot)
tests/            unit, integration, chaos, eval (golden set, results), red_team, load
docs/             architecture, decisions, ADRs, KPI and RCA reports, token optimization, security,
                  threat model, system card, hazard log, runbooks, Azure deployment
infra/azure/      deploy and teardown scripts (not run)
ops/              Prometheus scrape config, alert rules, Grafana dashboard
scripts/          corpus and golden-set generators, codebase map, token measurement, SBOM
spikes/           the M0 feasibility spikes and their results
```

## Documentation

- [docs/ARCHITECTURE.md](docs/ARCHITECTURE.md): components, data flow, diagrams, design rationale
- [docs/DECISIONS.md](docs/DECISIONS.md) and [docs/adr/](docs/adr/README.md): what was measured and decided, milestone by milestone
- [docs/KPI_REPORT.md](docs/KPI_REPORT.md), [docs/RCA_report.md](docs/RCA_report.md), [docs/RCA_load_test.md](docs/RCA_load_test.md), [docs/TOKEN_OPTIMIZATION.md](docs/TOKEN_OPTIMIZATION.md)
- [docs/SECURITY.md](docs/SECURITY.md), [docs/THREAT_MODEL.md](docs/THREAT_MODEL.md), [docs/SYSTEM_CARD.md](docs/SYSTEM_CARD.md), [docs/HAZARD_LOG.md](docs/HAZARD_LOG.md)
- [docs/runbooks/](docs/runbooks/README.md): one runbook per alert
- [docs/DEPLOY_AZURE.md](docs/DEPLOY_AZURE.md): how to deploy when the time comes
- [CHANGELOG.md](CHANGELOG.md) and [PLAN.md](PLAN.md): what was built, and the plan it followed
