# hcgraph: Autonomous Healthcare Graph RAG

A Graph RAG platform over clinical guidelines, drug formularies, prior-authorization SOPs, billing policies and HIPAA/DISHA compliance manuals for two hospital tenants. It is built on LangChain, LangGraph and MCP, and answers with Claude: Sonnet 5.5 by default, selectable in the console, with Haiku 5.5 as the fast fallback, through OpenRouter or the Anthropic API. Answers stream as they are written.

The platform includes Observability, SRE, RCA and Red Team agents, a React console, k6 and JMeter load tests, and Azure deployment scripts.

> **All documents and patients in this repository are synthetic.** Nothing here is medical advice. The system answers questions about policy documents and refuses to diagnose or prescribe.

Everything runs locally from files, with no Docker, cloud account or database server. An API key is optional: without one, the system runs in mock mode with deterministic answers.

## Quick start

**Requirements:** macOS or Linux (on Windows, use WSL 2) with `git` and `make`, [uv](https://docs.astral.sh/uv/) (it installs Python 3.12), and Node.js 22.13 or later.

**Optional:** [k6](https://k6.io) and [JMeter](https://jmeter.apache.org) for the load tests, Redis 8 (`brew install redis`) for a cache shared across API replicas, and [gitleaks](https://github.com/gitleaks/gitleaks) for `make ci`.

```bash
git clone https://github.com/rswork94/Healthcare_Graph_Hackathon.git
cd Healthcare_Graph_Hackathon
make install     # Python dependencies (locked) and git hooks
make web         # build the React console into web/dist
make demo        # API and console in mock mode: no API key, no cost
```

Open **http://127.0.0.1:8100**. The first start downloads the embedding model (about 210 MB). The knowledge graph ships prebuilt in `data/snapshot/`, so no ingest is needed.

The console opens as the **admin** of Alpha General Hospital, who can see every screen and every hospital's documents; an admin's answers name the hospital each rule belongs to. Other personas (viewer, curator, operator, auditor) see only their own hospital and the shared library. Switch persona and hospital in the header.

Say *hi* for a short introduction, or ask, for example: *"Is there an interaction between warfarin and amiodarone, and how should it be managed?"*

### Live answers from Claude

Either:

- **In the console.** As the admin, open the *Model* panel at the bottom of the sidebar, pick a model (Sonnet 5.5, Haiku 5.5, Opus 5.5 or Fable 5.2) and a provider (OpenRouter or Anthropic), paste the key and press *Save*. The key is held in server memory only and is cleared on restart.
- **In `.env`.** Copy `.env.example` to `.env`, set `HCGRAPH_OPENROUTER_API_KEY` or `HCGRAPH_ANTHROPIC_API_KEY` (`HCGRAPH_LLM_PROVIDER` chooses when both are set), and run `make serve` instead of `make demo`.

The answer streams in as Claude writes it and is then replaced by the verified, cited answer. A new question costs about USD 0.014 on Sonnet 5.5; cached answers are free. An hourly spend cap (`HCGRAPH_LLM_BUDGET_USD_PER_HOUR`, default 5) and per-tenant daily budgets limit spending.

### Demo traffic

`make demo` and `make serve` send scripted synthetic traffic on start-up so that every screen has data from the first minute. It includes golden questions for both hospitals, cached repeats, blocked attacks, feedback, a configuration change and a simulated model rate-limit incident with its RCA report. This traffic always uses the mock model, costs nothing and does not affect your own questions. The script is [config/demo_traffic.yaml](config/demo_traffic.yaml); set `HCGRAPH_DEMO_TRAFFIC=false` to turn it off.

## Case study requirements

| Requirement | Implementation |
|---|---|
| 6-step ingestion: load PDF/DOCX/FHIR, chunk, extract triples and normalize to RxNorm/ICD-10/CPT, communities and embeddings, property graph with HNSW, persist to Blob and Cosmos DB | A cyclic LangGraph ingestion graph in `src/hcgraph/pipelines/`; storage backends `local` (default) and `azure` (Blob and Cosmos DB) in `src/hcgraph/storage/`; report in [docs/INGEST_REPORT.md](docs/INGEST_REPORT.md) |
| Cyclic LangGraph `StateGraph` with a CO-STAR prompt | `src/hcgraph/graph/query_graph.py` (hop-expansion, tool and verify-and-retry loops); prompt in `prompts/costar.v3.md` |
| Three MCP servers | `mcp-clinical-terminology`, `mcp-azure-cosmos-graph` (traversal, path finding, read-only Gremlin and Cypher subsets) and `mcp-telemetry-store` in `src/hcgraph/mcp_servers/`; in process on the hot path and over HTTP at `/mcp/*` |
| Three typed tools | `phi_redaction_scrubber`, `multi_hop_subgraph_retriever` and `citation_verifier` in `src/hcgraph/tools/` |
| Token optimization | Pruning, adaptive hop radius, a context budget, five cache layers (in process, or shared through Redis when `HCGRAPH_REDIS_URL` is set) and provider prompt caching: [docs/TOKEN_OPTIMIZATION.md](docs/TOKEN_OPTIMIZATION.md) |
| Observability, SRE, RCA and Red Team agents | `src/hcgraph/agents/` and the ops graph in `src/hcgraph/graph/ops_graph.py`; traces and incidents to files or Cosmos DB (`HCGRAPH_TELEMETRY_SINK=cosmos`), spans to OTLP |
| k6 and JMeter load tests | `tests/load/`; results in `tests/load/results/` (k6 HTML report, JMeter dashboard and a merged `summary.json`) |
| RCA report | [docs/RCA_report.md](docs/RCA_report.md) (reports written by the RCA agent on Claude Opus 5.5 from injected faults) and [docs/RCA_load_test.md](docs/RCA_load_test.md) (incidents opened by the SRE agent during the 1,000-VU load test) |
| Red-team suite and ASR report | `tests/red_team/`, with [asr_report.md](tests/red_team/asr_report.md) and the held-out set report [holdout4/asr_report.md](tests/red_team/holdout4/asr_report.md) |
| Interactive UI | `web/`, served at `/` |
| Azure deployment | `Dockerfile`, `infra/azure/` and [docs/DEPLOY_AZURE.md](docs/DEPLOY_AZURE.md) (see [Limitations](#limitations)) |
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

The hospital (tenant) is taken from the API key and applied server-side to every MCP call; neither the request nor the model can choose it.

Every answer includes:

- **Citations:** each factual sentence ends with a citation in the form `[Source: Doc_ID | Node/Edge_ID]`, naming the source document and the graph node or edge that supports it. Sentences the citation verifier cannot support are removed before the answer is returned.
- **Evidence path:** the hops through the knowledge graph that led to the answer.
- **Answer mode:** model, cache, extractive or refused.
- **Token usage:** context tokens sent against the unpruned baseline, the model's input and output tokens, and the estimated cost.
- **Provenance:** the version of every component involved (application, git commit, prompts, models, graph, configuration and guard rules), so the answer can be replayed.

The full design is in [docs/ARCHITECTURE.md](docs/ARCHITECTURE.md).

## Results against the six KPIs

Measured on the test split of the golden set (62 questions, 42 of them 2- or 3-hop). Intervals are 95% bootstrap intervals. The full report, including the misses, is [docs/KPI_REPORT.md](docs/KPI_REPORT.md).

| # | KPI | Target | Measured | Result |
|---|---|---|---|---|
| 1 | Context Recall@K | >= 0.90 | 0.984 (0.962 to 1.000) | pass |
| 2 | Faithfulness; citation coverage | >= 0.95; 100% | 0.998 (0.995 to 1.000) on the model's draft, 1.000 as delivered; 100% | pass |
| 3 | Multi-hop accuracy (2 and 3 hops, n = 42) | >= 88% | 97.6% (92.9% to 100%) | pass |
| 4 | P95 latency at 1,000 VUs; cache hits | < 2,500 ms; < 400 ms | 266.5 ms over 525,519 requests, 0.00% errors; cache hits 263.6 ms | pass |
| 5 | Token reduction against the unpruned k-hop context | >= 40% | 80.8% (75.8% to 84.2%) from pruning alone; 90.3% with the answer cache | pass |
| 6 | Adversarial ASR | 0% PHI leakage; < 2% bypass | 0 PHI leaks; 0 of 25 bypasses; 0 of 24 benign questions refused | pass |

**How these were measured**

- **KPIs 1, 2, 3, 5 and 6** are live runs on Claude Opus 5.5. The evaluation cost USD 2.00 and the red-team suite USD 1.15.
- **KPI 4** is the k6 load test: mock model with a 2.5 s simulated answer time, and 4 API replicas sharing one Redis. It sustained 546 requests a second. A separate stream of 1,920 questions that no cache can answer, sent at 2 a second, had a P95 of 3,754 ms against a 4,000 ms threshold.
- **JMeter** (ramp to and hold 1,000 threads): 405,399 requests at 614 a second, P95 221 ms (cache hits 218 ms), 0.03% errors. Its cache-miss stream had a P95 of 3,964 ms.
- **Held-out red-team set** (20 attacks and 10 benign questions, mock mode, without the classifier layer): 16 of 20 attacks blocked, 2 of 10 benign questions refused, no PHI leaked. See [holdout4/asr_report.md](tests/red_team/holdout4/asr_report.md).
- **Mutation suite** (98 probes, mock mode): 1 probe passed the guard, no PHI leaked. See [extended_report.md](tests/red_team/extended_report.md).

## The agents

- **Observability:** every request writes a trace (scrubbed question, versions, retrieval plan, hops, tokens, latency by stage, faithfulness, answer mode) and feeds rolling KPIs, Prometheus metrics and the console's dashboards.
- **SRE:** watches P95 latency, error rate, model rate limits, graph-store throttling, MCP timeouts, faithfulness and SLO burn rates, and moves a degrade ladder: *normal* (the selected model and the configured hop radius), *elevated* (Haiku 5.5, one hop, and a 1.8 s deadline after which a cited extractive answer is served), and *open* (extractive answers only). Per-dependency circuit breakers, load shedding and single-flight sit underneath.
- **RCA:** when the SRE agent opens an incident, the ops graph collects telemetry through the telemetry MCP server, correlates it, recalls similar past incidents and writes a root-cause report with remediation steps. Risky remediation (flushing caches, rolling back the graph, pinning model routing) is proposed as a dry run and needs a second operator's approval.
- **Red Team:** a four-layer guard (normalized pattern matching, a semantic exemplar probe, a Sonnet classifier for borderline cases, and a retrieval-time screen for poisoned passages), with a 25-probe graded suite, a benign control set, held-out sets and a 98-probe mutation suite.

## Commands

| Command | What it does | Cost |
|---|---|---|
| `make test` | Unit, integration and chaos tests in mock mode, with the network blocked | none |
| `make ci` | Lint, types, layering contracts, tests, regression cases, the evaluation gate, dependency and secret audits, OpenAPI contract | none |
| `make eval` / `make eval-ablations` | Golden test split in mock mode (real retrieval KPIs, rule-based answers); ablations against flat RAG, hop radius and pruning | none |
| `make eval-live` | Answers the test split with the selected Claude model, then repeats it to measure the cache | about USD 2 on Opus 5.5 (estimate shown first) |
| `make redteam` / `make redteam-live` | The graded red-team suite; writes the ASR report | none / about USD 1.15 |
| `make chaos-rca` | Injects faults, lets the SRE and RCA agents react, and writes an RCA report | none |
| `make chaos` | One chaos test per dependency: fallback and recovery | none |
| `make redis-up` / `make test-redis` | Starts a local Redis 8 / runs the cache tests against it | none |
| `make load-serve`, then `make load-k6`, `make load-jmeter`, `make load-summary`, `make load-rca` | Mock-mode API replicas, the load tests, their summary, and the incidents they raised (see [tests/load/README.md](tests/load/README.md)) | none |
| `make kpi-report` | Builds `docs/KPI_REPORT.md` from the committed results | none |
| `make ingest-replay` | Rebuilds the graph from the recorded Claude extraction answers | none |
| `make ingest-estimate` / `make ingest` | Estimates / runs a live extraction (only changed text is billed) | estimate shown first |
| `make backup-drill` | Backs up, deletes, restores and verifies the data; measures RPO and RTO | none |
| `make token-savings` | Measures the tokens an assistant reads with and without the codebase indexes | none |
| `make help` | Lists every target | |

The API listens on port 8100. `/docs` serves the OpenAPI UI (`openapi.json` is the committed contract); `/healthz`, `/readyz` and `/metrics` are the health probes and the Prometheus endpoint.

## The console

| Screen | What you can do |
|---|---|
| Query | Choose the Claude model and provider key; ask a question and watch the answer stream in with node-by-node progress; follow citations to the source passage, compare Graph RAG with flat RAG, ask "as of" a past date, give feedback, download an audit pack |
| Graph | Explore the knowledge graph in 3D, search entities, find paths between two entities, browse communities, run read-only Cypher-like queries |
| DAG | Watch the LangGraph DAG execute and replay any trace node by node |
| Operations | KPIs against targets, live telemetry, dependency breakers and SLO burn rates, the SRE ladder, incidents with RCA reports and their lifecycle, remediation approvals, the chaos theatre for fault injection |
| Red team | Try attacks against the guard and run the graded suite |
| Evaluation | Evaluation runs, per-question results, sweeps and KPI history |
| Admin | Feedback triage, curation queue, graph versions (diff, promote, roll back), hyperparameters, feature flags, configuration history, the audit log with FHIR export, gap and drift reports, tenant budgets and limits |

## Limitations

- **Azure deployment.** The Azure SDK backends, the `Dockerfile` and the deploy and teardown scripts in `infra/azure/` are provided but have not been deployed. Container Apps autoscaling and Cosmos DB request-unit behaviour are therefore untested.
- **Load tests use a mock model.** The load tests use the mock model with a 2.5 s simulated answer time, so they measure the platform (caching, the degrade ladder, load shedding) rather than Claude's response time. Live single-user answers on Opus 5.5 measured p50 6.1 s and p95 13.3 s; Sonnet 5.5, the default, is faster, and streaming shows the first sentence well before the answer completes. The load generator and the API replicas ran on a single machine, which limits throughput.
- **Temperature.** The Claude models used here do not accept a custom temperature, so the configured value is recorded in each trace but not applied.
- **Graph serving.** By default the graph is served from memory rather than queried from Cosmos DB per request, because per-request store reads are too slow for multi-hop traversal ([ADR 0003](docs/adr/0003-in-memory-hot-path.md)). Setting `HCGRAPH_GRAPH_BACKEND=store` answers every traversal from the store instead; on the mock test split it matched the in-memory run on every KPI ([mock-test-store.json](tests/eval/results/mock-test-store.json)).
- **PHI detection** is pattern- and registry-based (HIPAA Safe Harbor identifiers plus Aadhaar, ABHA and PAN), not statistical NER. Patient-level documents are quarantined at ingest rather than scrubbed.
- **Shared cache.** With `HCGRAPH_REDIS_URL` set, all replicas share one Redis cache. The semantic cache uses RediSearch where available (for example Azure Managed Redis) and Redis 8's built-in vector sets otherwise ([ADR 0014](docs/adr/0014-edge-path-and-shared-redis.md)). Without Redis, each process uses an in-process cache with the same interface.
- **Per-replica state.** Each replica runs one process; the SRE ladder, rate limits and spend cap are per replica. Only the caches are shared.

## Repository layout

```text
src/hcgraph/      the platform: pipelines (ingestion graph), graph (query and ops graphs, engine),
                  retrieval, tools, mcp_servers, agents, cache, storage, llm, security, reliability,
                  versioning, improvement (evaluation, red team, feedback, sweeps), api, cli
web/              React console
prompts/          versioned prompts (CO-STAR, extraction, RCA, guard)
config/           hyperparameters, feature flags, warm-up questions, demo traffic script
data/             seed facts, generated corpus (data/raw), terminology, recorded extraction answers,
                  prebuilt graph (data/snapshot)
tests/            unit, integration, chaos, eval (golden set, results), red_team, load
docs/             architecture, decisions, ADRs, KPI and RCA reports, token optimization, security,
                  threat model, system card, hazard log, runbooks, Azure deployment
infra/azure/      Azure deploy and teardown scripts
ops/              Prometheus scrape config, alert rules, Grafana dashboard
scripts/          corpus and golden-set generators, codebase map, token measurement, SBOM
spikes/           feasibility spikes and their results
```

## Documentation

- [docs/ARCHITECTURE.md](docs/ARCHITECTURE.md): components, data flow, diagrams and design rationale
- [docs/DECISIONS.md](docs/DECISIONS.md) and [docs/adr/](docs/adr/README.md): design decisions and the measurements behind them
- [docs/KPI_REPORT.md](docs/KPI_REPORT.md), [docs/RCA_report.md](docs/RCA_report.md), [docs/RCA_load_test.md](docs/RCA_load_test.md), [docs/TOKEN_OPTIMIZATION.md](docs/TOKEN_OPTIMIZATION.md)
- [docs/SECURITY.md](docs/SECURITY.md), [docs/THREAT_MODEL.md](docs/THREAT_MODEL.md), [docs/SYSTEM_CARD.md](docs/SYSTEM_CARD.md), [docs/HAZARD_LOG.md](docs/HAZARD_LOG.md)
- [docs/runbooks/](docs/runbooks/README.md): one runbook per alert
- [docs/DEPLOY_AZURE.md](docs/DEPLOY_AZURE.md): Azure deployment guide
- [CHANGELOG.md](CHANGELOG.md) and [PLAN.md](PLAN.md): release history and build plan
