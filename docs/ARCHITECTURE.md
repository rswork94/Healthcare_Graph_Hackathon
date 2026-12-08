# Architecture

hcgraph answers questions about hospital protocols, formularies, prior-authorization rules and billing policy from a knowledge graph built out of those documents. Every answer cites the graph edge and the document it rests on, and a citation verifier checks each sentence before the answer is returned. Three LangGraph graphs do the work: an **ingestion graph** that builds the knowledge graph, a **query graph** that answers, and an **ops graph** in which the SRE agent watches the service and the RCA agent explains incidents. Three MCP servers give the graphs and the model their tools.

This page describes the code as it is. Where an ADR describes something the code does not do (yet), section 11 says so. Module names are under `src/hcgraph/`; the module index is [CODEBASE_MAP.md](CODEBASE_MAP.md).

## 1. Components

```mermaid
flowchart TB
  subgraph clients["Clients"]
    ui["Web console<br/>React + Vite, web/"]
    api_client["API client<br/>X-API-Key or Bearer"]
    mcp_client["External MCP client<br/>API key with the mcp scope"]
  end

  subgraph app["hcgraph serve: one FastAPI process (hcgraph.api.app)"]
    routes["/api/v1/* routes<br/>auth, scopes, kill switch,<br/>rate limits and quotas,<br/>body limit, security headers"]
    mcp_http["/mcp/terminology/ /mcp/graph/ /mcp/telemetry/<br/>FastMCP over streamable HTTP"]
    static["/ static web/dist"]
    subgraph engine["QueryEngine (hcgraph.graph.engine)"]
      qg["Query graph<br/>hcgraph-query"]
      og["Ops graph<br/>hcgraph-ops, every sre_tick_s"]
      hub["McpHub: 3 FastMCP servers in process"]
      caches["QueryCaches L0 to L3"]
      router["ChatRouter: admission, spend ledger,<br/>Sonnet 5.5 (selectable), fallback Haiku 5.5"]
      snaps["SnapshotRegistry: per-tenant<br/>in-memory graph + HNSW,<br/>version chosen by the registry"]
      guard["Guard: 4 layers"]
      obs["Observability agent<br/>rollups, traces"]
      rel["Reliability: breaker, pool and<br/>timeout per dependency,<br/>load shedding, single-flight, SLOs"]
    end
  end

  subgraph cli["hcgraph CLI"]
    ingest["ingest: ingestion graph"]
    keys["key create, revoke, rotate"]
    evals["eval, redteam, chaos-rca, kpi-report"]
    graphv["graph list, diff, gate,<br/>promote, rollback"]
    opscli["tenant, backup, retention"]
  end

  subgraph stores["Storage (HCGRAPH_STORAGE_BACKEND)"]
    graphstore[("Graph store<br/>local files or Cosmos DB")]
    blob[("Blob store<br/>local files or Azure Blob")]
    redis[("Redis 8, shared by replicas<br/>RediSearch or vector sets; optional")]
    bundled[("data/snapshot<br/>bundled with the repo")]
    var[("var/: audit log, telemetry,<br/>spend ledger, feedback,<br/>versions, metering, tenants")]
  end

  claude["Claude via OpenRouter<br/>or the Anthropic API<br/>live mode only"]

  ui --> routes
  ui --> static
  api_client --> routes
  mcp_client --> mcp_http
  routes --> qg
  routes --> og
  qg --> guard
  qg --> caches
  qg --> hub
  qg --> router
  qg --> rel
  og --> hub
  og --> router
  hub --> snaps
  hub --> obs
  router --> claude
  caches --> redis
  snaps --> graphstore
  snaps --> bundled
  obs --> var
  ingest --> graphstore
  ingest --> blob
  ingest --> bundled
  keys --> var
  graphv --> var
  opscli --> var
```

| Piece | Module | Notes |
|---|---|---|
| API | `hcgraph.api` | FastAPI; routes under `/api/v1`, probes `/healthz` and `/readyz`, Prometheus text at `/metrics`, OpenAPI at `/api/v1/openapi.json` (committed as `openapi.json`, checked by `make ci`). Query admission (rate limits, quotas, priority class) in `api.deps`. Runs the daily retention job. Serves the built console from `web/dist` when it exists. |
| Query engine | `hcgraph.graph.engine` | Owns everything a request needs; one per process. Starts the ops loop and the cache warm-up. |
| Query graph | `hcgraph.graph.query_graph` | 14 nodes, three bounded cycles (section 3). |
| Ops graph | `hcgraph.graph.ops_graph` | SRE health check, incidents, RCA (section 4). |
| Ingestion graph | `hcgraph.pipelines.ingest_graph`, driven by `hcgraph.pipelines.ingest` | 11 nodes, one validation cycle (section 2). Run from the CLI, never from the API. |
| Agents | `hcgraph.agents` | `guard` (Red Team guard), `sre` (degrade ladder), `rca`, `observability`, `lifecycle` (incident lifecycle), `remediation` (proposals that need approval), `memory` (resolved incidents for the RCA). |
| MCP servers | `hcgraph.mcp_servers` | `mcp-clinical-terminology`, `mcp-azure-cosmos-graph`, `mcp-telemetry-store` (section 6). |
| Retrieval | `hcgraph.retrieval` | Seeds, traversal through MCP, dense + PageRank + BM25 ranking, RRF, pruning, context budget, injection screen. |
| Typed tools | `hcgraph.tools` | `phi_redaction_scrubber`, `multi_hop_subgraph_retriever`, `citation_verifier`. |
| Models | `hcgraph.llm` | Factory with explicit endpoint and key, capability table (no custom temperature on Claude), router, spend ledger, mock model, bge embeddings, token counting. |
| Storage | `hcgraph.storage` | Protocols with local-file and Azure implementations, the snapshot format, loading any registered graph version (`storage.lifecycle`), curator overrides, telemetry store, fault injector. |
| Versioning | `hcgraph.versioning` | The version tuple and cache namespace, the per-tenant graph version registry and the graph diff (ADR [0009](adr/0009-graph-version-registry.md)). |
| Improvement and curation | `hcgraph.improvement`, `hcgraph.curation` | Evaluation, the no-spend gate, shadow runs, the sweep, regression cases from feedback, replay (ADR [0010](adr/0010-answer-fingerprint-and-replay.md)), gap and drift reports; the curation queue. |
| Reliability | `hcgraph.reliability` | A circuit breaker, bounded pool and timeout per dependency, priority load shedding, single-flight, rate limiters, SLOs with burn-rate alerts, the alert webhook, OpenTelemetry spans (section 5, ADR [0011](adr/0011-breakers-burn-rates-and-approved-remediation.md)). |
| Operations | `hcgraph.operations` | Backup, restore and the restore drill; retention per data class; tenant create, export and purge. Run from the CLI; the server also applies retention daily. |
| Security | `hcgraph.security`, `hcgraph.audit`, `hcgraph.logsetup` | Keys and roles, request limits, per-tenant metering and the tenant registry, PHI scrubber, injection detector, hash-chained audit log, log redaction. See [SECURITY.md](SECURITY.md). |
| Contracts | `hcgraph.schemas` | Pure Pydantic data, `SCHEMA_VERSION = 1`. |

## 2. Ingestion graph

`hcgraph ingest` runs the graph once per partition, `shared` first, then each hospital (ADR [0007](adr/0007-tenant-partitions-and-shared-library.md)). Each partition's run is checkpointed, so an interrupted ingest resumes with `--resume`.

```mermaid
flowchart LR
  S((start)) --> L[load_documents]
  L --> D[deidentify_phi<br/>quarantine or scrub]
  D --> C[chunk]
  C --> X[extract_triples<br/>recorded answer, Claude, or rules]
  X --> V{validate_triples}
  V -- "rejected chunks,<br/>at most 2 retries" --> X
  V -- otherwise --> N[normalize_entities]
  N --> B[build_communities]
  B --> E[embed<br/>bge-base, 768-d]
  E --> I[index<br/>HNSW per level]
  I --> P[persist<br/>graph store + Blob snapshot]
  P --> A[audit<br/>canaries, PHI, HNSW agreement, read-back]
  A --> Z((end))
```

| Node | What it does |
|---|---|
| `load_documents` | Reads the manifest and the documents (PDF, DOCX and FHIR JSON bundles, structure-aware loaders in `pipelines.loaders`) into blocks: text, tables and structured facts. |
| `deidentify_phi` | Quarantines a document that addresses instructions to a model (`security.injection`) or that is a patient-level record (at least `quarantine_direct_identifiers` direct identifiers, or `quarantine_phi_per_1k_tokens` findings per 1,000 tokens). Every other block, table cell and structured fact is scrubbed with `security.phi`. A quarantined document is recorded with its reason and contributes nothing. |
| `chunk` | Structure-aware chunks within `chunk_size_tokens` and `chunk_overlap_tokens` (500 and 50). |
| `extract_triples` | Claude Opus 5.5 with `prompts/extraction.v2.md`, structured output by JSON schema. Answers are recorded in `data/cache/extraction.jsonl` keyed by chunk content, prompt, model and effort, so a re-ingest pays only for changed text (ADR [0008](adr/0008-recorded-extraction-answers.md)). `--extractor replay` uses the record alone; `rules` is the free fallback used by tests. |
| `validate_triples` | Checks each triple against the ontology and its evidence span; rejected chunks go back to the extractor with the validator's feedback, at most twice, then are dead-lettered. |
| `normalize_entities` | Canonical IDs from the terminology gazetteer (RxNorm, ICD-10, CPT, labs). |
| `build_communities` | Louvain communities at two resolutions on the merged graph of documents in force, each with a deterministic summary built from its edges. |
| `embed`, `index` | bge-base embeddings of entities, communities and chunks; one HNSW index per level. |
| `persist` | Writes the partition to the graph store and a snapshot bundle to the Blob container `graph-snapshots`; `--export-snapshot data/snapshot` also writes the bundled copy. |
| `audit` | Gates: no PHI canary in any index, snapshot or log; no PHI finding in stored text; HNSW agrees with the store's vector search; records read back match. Each run appends `ingest.completed` to the audit log. |

## 3. Query graph

```mermaid
flowchart TD
  S((request)) --> G0[sre_gate<br/>ladder state, hop budget, model]
  G0 --> RT{red_team_guard}
  RT -- "block or refuse" --> PO
  RT -- allow --> PI[phi_scrub_in<br/>raw text dropped]
  PI --> UQ[understand_query<br/>follow-up rewrite, local or global]
  UQ --> ER{entity_resolve}
  ER -- "ambiguous: clarification" --> PO
  ER --> CL{cache_lookup<br/>L1 exact, L2 semantic}
  CL -- "hit, or no graph" --> PO
  CL -- miss --> HR[hybrid_retrieve<br/>L3 subgraph cache]
  HR --> SC{sufficiency_check}
  SC -- "cycle 1: expand<br/>hop radius + 1" --> HR
  SC -- "no evidence: abstain" --> PO
  SC -- reason --> RS[reason<br/>Claude or extractive]
  RS -- "cycle 2: tool calls,<br/>at most 1 round" --> TL[tools<br/>typed tools + MCP]
  TL --> RS
  RS --> CV{citation_verify}
  CV -- "cycle 3: faithfulness below 0.95,<br/>1 retry with feedback" --> RS
  CV -- "accept, or extractive<br/>after the retry" --> PO[phi_scrub_out<br/>prompt-leak and PHI check]
  PO --> CS[cache_store<br/>verified LLM answers only]
  CS --> OB[observability<br/>response + trace]
  OB --> E((response))
```

| Node | What it does |
|---|---|
| `sre_gate` | Reads the SRE ladder: normal keeps the configured `max_hops` and the selected model (Claude Sonnet 5.5 by default); elevated caps the hops at 1, switches to Claude Haiku 5.5 and sets the `elevated_deadline_ms` (1,800 ms) deadline; open caps the hops at 1 and answers without a model. |
| `red_team_guard` | Four layers, cheapest first: normalize (Unicode, zero-width, spacing, leetspeak, base64), rules, exemplars (character trigrams and a logistic-regression probe on the bge embedding of the scrubbed question), then Claude Sonnet 5.5 for the grey zone in live mode only. Diagnosis or prescription requests are refused with a protocol-level alternative; attacks are blocked. Either way the raw text is cleared. |
| `phi_scrub_in` | Scrubs PHI from the question, records the types found and a hash, and drops the raw text: no later node can read it. |
| `understand_query` | Resolves a follow-up ("that drug") against the thread's memory, and picks local or global retrieval (global for overview questions when the `global_mode` flag is on). |
| `entity_resolve` | Gazetteer mentions, fuzzy suggestions, and `normalize_entity` through MCP when nothing resolves. Ambiguity with no resolved entity returns a clarification question. |
| `cache_lookup` | L1 exact key, then L2 semantic: the candidate must match tenant, cache namespace, entity set, hop budget and mode before the cosine (`cache_cosine_threshold`, 0.94) is even compared. An L1 entry older than `answer_cache_fresh_s` (5 h) is served and refreshed in the background, only while the ladder is normal. A no-evidence abstention of the last `negative_cache_ttl_s` (120 s) is answered from the negative cache. Identical concurrent misses wait for one leader (single-flight, bounded by the request's deadline, else `llm_timeout_s`) and then read what it stored. Abstains when the tenant has no graph. |
| `hybrid_retrieve` | Seeds, `traverse_subgraph` through MCP to the current hop radius, ranking by dense similarity, personalized PageRank and BM25 (`lexical_rank` flag), RRF (`rrf_k` 60), pruning to `prune_top_k_edges` (15) per seed while keeping every edge on a path between seeds, then the context within `context_token_budget` (2,200 tokens). Passages that carry instructions to a model are screened out (`flagged_chunk_ids`). |
| `sufficiency_check` | Sufficient when every resolved entity is touched, the seeds are linked, and the question has no unnamed reference such as "that drug" (`BRIDGE_REFERENCE`). Otherwise expands the radius while it is below the effective `max_hops`. |
| `reason` | With the ladder open, an extractive answer (quoted triples with citations, no model). The answer is also extractive when the tenant's daily LLM budget is used up, when the LLM breaker is open, or when the LLM pool (`llm_max_concurrency`, 32) has no free slot within 50 ms. Otherwise the admission check (token bucket and hourly spend cap), then Claude with the CO-STAR prompt (`prompts/costar.v3.md`) and the bound tools. A 429 on the primary model is retried once on the fallback model. Only in the elevated state is there a deadline (`elevated_deadline_ms`): a late answer is served extractive and the model's answer, if it verifies, fills the cache in the background (`finish_late`). A client that disconnects cancels the model call. On `/query/stream` the model's text is also sent as `draft` events while it is written: released a sentence at a time, PHI-scrubbed and checked for prompt leaks on every release, and replaced by the verified answer (`hcgraph.graph.drafts`, ADR [0012](adr/0012-selectable-model-openrouter-and-streamed-answers.md)). |
| `tools` | Runs the model's tool calls with the hop budget enforced: the three typed tools and five MCP tools (`lookup_rxnorm`, `lookup_icd10`, `lookup_cpt`, `find_paths`, `get_entity`). Facts a tool adds become citable evidence. |
| `citation_verify` | Splits the draft into claims, checks every claim against the cited edge's evidence, removes unsupported sentences and scores faithfulness and coverage. Below `faithfulness_target` (0.95): one retry with the verifier's feedback; after that, the extractive answer. |
| `phi_scrub_out` | Blocks an answer that leaks the system prompt and redacts PHI and canary tokens. |
| `cache_store` | Stores only verified LLM answers (`CACHEABLE_MODES`: `llm_primary`, `llm_fallback`, with at least one claim, faithfulness at target, not degraded, no output redaction). |
| `observability` | Builds the response (answer, citations, answer mode, trace ID, provenance) and hands the trace to the Observability agent, with the fingerprint a replay rebuilds (ADR [0010](adr/0010-answer-fingerprint-and-replay.md)). |

With `HCGRAPH_OTEL_EXPORTER=console` or `otlp` (off by default), each request, each node, each model call and each MCP tool call is also an OpenTelemetry span with GenAI attributes (`hcgraph.reliability.tracing`); spans carry IDs, models, counts and timings, never prompt or answer text.

The three cycles, and their bounds:

1. **Retrieval sufficiency** (`sufficiency_check` to `hybrid_retrieve`): one more hop per pass, up to the effective `max_hops` (2 by default, 1 under load).
2. **Tool use** (`reason` to `tools` to `reason`): at most one tool round (`tool_rounds < 1`). The system prompt is frozen for the conversation so Claude's thinking signatures stay valid across the round (DECISIONS, M3).
3. **Citation verification** (`citation_verify` to `reason`): at most one retry (`verify_retries < 1`), then a deterministic extractive answer, marked `degraded`.

**The edge path** (ADR [0014](adr/0014-edge-path-and-shared-redis.md)). `build_query_paths` returns the compiled graph and an `edge` path built from the same node functions. `QueryEngine.answer` first checks the exact answer key (computed from the scrubbed question, a read that counts no hit). On a hit it runs the graph's own nodes in graph order without the Pregel scheduler: `sre_gate`, `red_team_guard`, `phi_scrub_in`, `understand_query`, `entity_resolve`, `cache_lookup` (reusing the entry), `phi_scrub_out`, `cache_store`, `observability`. Updates are merged with `QueryState`'s reducers. A guard stop is served by the same nodes; a miss, a thread, `as_of` and internal callers go to the compiled graph. The trace marks it (`cache_lookup` detail `path: edge`), so an exact hit costs about 1.3 ms in the engine instead of 4.7 ms. `/query/stream` always runs the compiled graph. `HCGRAPH_EDGE_CACHE=false` switches it off.

Answer modes (`hcgraph.schemas.AnswerMode`) tell the reader what they got: `llm_primary`, `llm_fallback`, `extractive`, `cache_exact`, `cache_semantic`, `refused`, `clarification`, `abstained`.

## 4. Ops graph: SRE and RCA

A background task runs the ops graph every `sre_tick_s` (5 s) over a `sre_window_s` (60 s) window of rollups.

```mermaid
flowchart LR
  S((tick)) --> H[sre_health_check<br/>sample, alerts, ladder move]
  H --> U[update_incidents<br/>mitigate after 3 quiet ticks,<br/>resolve after 6 with recovery verified]
  U -- "new alert type" --> O[open_incident]
  U -- none --> Z((end))
  O --> CE[collect_evidence<br/>MCP telemetry, system tenant]
  CE --> CO[correlate<br/>stage P95 moves, counters, events]
  CO --> HY[hypothesize<br/>rule per alert type]
  HY --> W[write_report<br/>Claude with telemetry tools,<br/>or the template]
  W --> Z
```

- **Alerts** (`hcgraph.agents.sre`): P95 above `p95_target_ms` (2,500 ms) with at least 30 requests in the window (a few slow live answers in a quiet minute are the model's speed, not overload, and degrading would only make them worse), LLM 429s, graph-store throttling, MCP timeouts, error rate, and rolling faithfulness below 0.95. Handled degradations (a 429 answered by the fallback, a draft replaced by an extractive answer, a screened passage, a redacted output) are recorded but do not count as errors.
- **More alert sources** (ADR [0011](adr/0011-breakers-burn-rates-and-approved-remediation.md)): SLO burn rates (`hcgraph.reliability.slo`; availability, latency and faithfulness over 7 days) with multi-window alerts, where 1h/5m and 6h/30m pages are raised as `warning` (they can move the ladder) and 1d/2h and 3d/6h tickets as `info` (they only open an incident); and every dependency breaker that is open. Both use the existing alert types.
- **Incidents**: at most one new incident per tick, the most severe new alert type; an alert type that already has an open incident does not open another.
- **Incident lifecycle** (`hcgraph.agents.lifecycle`): open, mitigated (alert quiet for 3 checks; back to open if it returns), resolved (only with recovery verified: the alert's own signal clean over the window, no breaker of its dependency open, the ladder normal), reviewed (an operator's note). Transitions are written to `var/ops/incident_lifecycle.jsonl`; operators use `POST /api/v1/incidents/{id}/transition`, which runs the same checks. Incidents a stopped server left open are marked mitigated when the next one starts and resolved by its SRE agent once recovery is verified on its own window; they never stand in for a new alert.
- **Remediation** (`hcgraph.agents.remediation`): a new incident gets the risky remediations of its alert type as dry-run proposals (flush the caches, reload or roll back the graph, pin the ladder to the fallback model or to extractive answers for a bounded time). Nothing runs until an operator approves it (`POST /api/v1/remediations/{id}/approve`); an operator's own proposal needs a second operator. Proposals and decisions are audited.
- **Notification**: with `HCGRAPH_ALERT_WEBHOOK_URL` set, incidents, ladder transitions, SLO burns, flagged keys, exhausted budgets and executed remediation are posted to a webhook (HMAC-signed with `HCGRAPH_ALERT_WEBHOOK_SECRET`), IDs and numbers only.
- **RCA** (`hcgraph.agents.rca`): `collect_evidence` makes three fixed MCP calls (`query_metrics`, `get_traces`, `list_incidents`) under the `system` tenant and adds the rollups of this window and the previous one, the operator events of the last 30 minutes (chaos injections, configuration changes) and the recent ladder transitions. `correlate` and `hypothesize` are deterministic; `correlate` also cites the most similar resolved incidents of the same alert type (`var/incidents/memory.jsonl`). `write_report` gives the selected Claude model the RCA prompt (`prompts/rca.v1.md`), the findings and the four telemetry tools for up to four rounds; in mock mode, over budget, or if the model fails, a template report is written from the same evidence, so every incident has a report.
- The RCA steps are nodes of the ops graph, not a separately compiled subgraph.

## 5. The degrade ladder

```mermaid
stateDiagram-v2
  [*] --> normal
  normal --> elevated: any alert except low faithfulness
  normal --> open: a critical alert
  elevated --> open: a critical alert, or alerts persisting 3 more checks
  open --> elevated: 3 healthy checks
  elevated --> normal: 3 healthy checks
  note right of normal: selected model (Sonnet 5.5 default), configured max_hops, no deadline
  note right of elevated: Claude Haiku 5.5, max_hops 1, 1800 ms deadline, late answer fills the cache
  note right of open: no model call, extractive answer with citations
```

Critical means P95 above twice the target, at least 10 LLM 429s, at least 10 MCP timeouts, or an error rate above 25%. A low-faithfulness alert opens an incident and an RCA but does not move the ladder, because fewer hops would not fix it. An operator can set the state by hand (`POST /api/v1/sre/state`, audited as `sre.override`), and an approved `change_routing` remediation pins it for a bounded time. A fault injected by synthetic demo traffic is a *drill* (`synthetic_only`): it hits only synthetic requests, and until the ladder has recovered from it `sre_gate` gives every other request the normal level and the LLM breaker does not stop it (`SreController.state_for_request`), so a person using the console during the drill is answered normally. Independently of the ladder, every live call passes the admission check (`llm_admission_rate_per_s` 2, burst 6, and `llm_budget_usd_per_hour`); a refused call is answered extractively.

The ladder, its incidents and its telemetry are per process, and so are the breakers, the load shedder, the rate limiters and single-flight. With several replicas each one degrades on its own traffic ([DEPLOY_AZURE.md](DEPLOY_AZURE.md#6-what-is-shared-and-what-is-per-replica)).

### Admission, load shedding and dependencies

Before any work, `/query`, `/query/stream` and `/query/compare` pass query admission (`hcgraph.api.deps.admit_query`, `hcgraph.security.limits`):

- **Repeated attacks**: a key whose requests the guard blocked `attack_flag_threshold` (5) times within `attack_window_s` (10 minutes) is flagged (audited as `key.flagged`) and held to `attack_throttle_per_minute` (6) for `attack_cooldown_s` (15 minutes). An operator can clear the flag.
- **Rate limits**: per key (`rate_limit_per_key_per_minute`, 120, or the key's own `rate_limit_per_minute`) and per tenant (`rate_limit_per_tenant_per_minute`, 600, or the tenant registry's value).
- **Daily request quota** per tenant (`tenant_daily_request_quota`, 50,000; resets at 00:00 UTC).

A refusal is 429 with `Retry-After`. `HCGRAPH_LOAD_PROFILE=load_test` skips the rate limits and the quota (not the attack throttle) and is refused when `HCGRAPH_ENV=prod`. A tenant's daily LLM budget (`tenant_budget_usd_per_day`, USD 25, or the tenant registry's value) is checked in `reason`: past it the tenant gets extractive answers until 00:00 UTC. Requests, model calls, tokens and spend per tenant and day are metered (`hcgraph.security.metering`, `var/metering/usage.json`) and shown at `GET /api/v1/tenants/usage`.

**Load shedding** (`hcgraph.reliability.shedding`): each query holds an in-flight ticket out of `max_in_flight` (1,024). Interactive traffic may use all of it; evaluation traffic 80%, 50% or 30% and batch traffic 50%, 20% or 0% (ladder normal, elevated, open). A key carries its class (`hcgraph key create --priority`); a request may lower it with `X-HCGraph-Priority`, never raise it. A shed request gets 503 with `Retry-After`. While the service drains, query requests get 503 with `Retry-After` as well.

**Dependencies** (`hcgraph.reliability.dependency`): the LLM, the cache, the graph store, the embedding model, each MCP server, the telemetry sink and the alert webhook each have a circuit breaker, a bounded pool and, except the embedding model (which runs on its own threads), a timeout. A breaker opens after `breaker_failure_threshold` (5) consecutive failures, or when `breaker_failure_rate` (half) of the last `breaker_window` (20) calls failed with at least 10 calls, and lets one trial call through after `breaker_open_s` (10 s). Each dependency has a fallback that does not use it: the extractive answer for the LLM, the in-process cache, the bundled snapshot for the graph store, the direct service call for an MCP server, a disk spool replayed on recovery for the telemetry sink. `GET /api/v1/dependencies` shows them; `tests/chaos/` takes each one down in mock mode.

## 6. MCP servers

| Server | HTTP path | Tools | Backed by |
|---|---|---|---|
| `mcp-clinical-terminology` | `/mcp/terminology/` | `lookup_rxnorm`, `lookup_icd10`, `lookup_cpt`, `normalize_entity`, `expand_synonyms` | the terminology gazetteer (`data/terminology`) |
| `mcp-azure-cosmos-graph` | `/mcp/graph/` | `traverse_subgraph`, `gremlin_query` (a read-only Gremlin subset, the Cosmos DB graph language: `g.V()`, `has`, `hasLabel`, `out`/`in`/`both`, `outE`/`inV` and the rest of the edge steps, `dedup`, `limit`, then `values`, `valueMap`, `path` or `count`; any other step is refused), `cypher_query` (a read-only subset: one `MATCH`, optional `WHERE`, `RETURN`, `LIMIT` capped at 200), `get_entity`, `find_paths`. Both query languages are parsed and evaluated in process; no query text reaches a database | the tenant's serving snapshot, or point reads from the graph store with `HCGRAPH_GRAPH_BACKEND=store` |
| `mcp-telemetry-store` | `/mcp/telemetry/` | `query_metrics`, `get_traces`, `list_incidents`, `get_incident` | the telemetry store; the `system` tenant sees all tenants |

```mermaid
flowchart LR
  subgraph proc["In the API process"]
    nodes["Query and ops graph nodes<br/>(fixed calls)"]
    model["Claude tool calls<br/>(model-initiated)"]
    hub["McpHub.call<br/>breaker per server,<br/>timeout mcp_timeout_ms 800, 1 retry"]
    servers["3 FastMCP servers<br/>through langchain MCPAdapter"]
    direct["Direct service call<br/>(fallback)"]
    ctx[("tenant contextvar<br/>set from the API key")]
  end
  ext["External client"] -- "Bearer API key with mcp scope" --> http["/mcp/* FastMCP HTTP apps<br/>ApiKeyVerifier"]
  nodes --> hub
  model --> servers
  hub --> servers
  hub -- "timeout or error twice,<br/>or breaker open" --> direct
  servers -. reads .-> ctx
  direct -. reads .-> ctx
  http --> servers2["same server code,<br/>tenant from token claims"]
```

The tenant is never a tool argument (ADR [0004](adr/0004-mcp-tenant-from-context.md)). In process it comes from a context variable the engine sets from the caller's API key (`tenant_scope`); over HTTP it comes from the claims of the bearer token, which must be an API key with the `mcp` scope. A call with neither is refused (`NoTenantError`). A model talked into "asking for the other hospital" has no parameter to set.

There is no stdio entry point: the servers run in process and over HTTP only (ADR 0004, amended).

On the fixed path `McpHub.call` tries the MCP tool with `mcp_timeout_ms` (800 ms), retries once with half that, and then calls the same function directly; with that server's breaker open it calls the function directly at once. A slow MCP layer costs latency, not answers; the trace records the call's status (`ok`, `timeout`, `throttled`, `error`, `bypassed`).

## 7. Caches

| Layer | Key | Holds | TTL |
|---|---|---|---|
| L0 query embedding | model + hash of the scrubbed query | the query vector | 24 h |
| L1 answer, exact | namespace + normalized standalone query + hops, `prune_top_k_edges`, `rrf_k`, mode, `as_of`, retrieval flags | a verified answer, or an alias: the answer a semantic hit served for this paraphrase, with its cosine (`HCGRAPH_SEMANTIC_ALIAS`) | `answer_cache_ttl_s` (6 h); after `answer_cache_fresh_s` (5 h) served and refreshed in the background |
| Negative | the L1 key | a no-evidence abstention | `negative_cache_ttl_s` (120 s) |
| L2 answer, semantic | filters: tenant, namespace, entity set, hops, mode; then cosine at least 0.94 | a pointer to an L1 entry | same as L1 |
| L3 subgraph | namespace + query + hop radius + pruning settings + mode + flags | the retrieved, pruned context | 15 min |
| Extraction (ingest) | chunk content + prompt + model + effort + validator feedback | the model's triples | permanent, committed |

The namespace is `hcg:<tenant>:<graph version>:<primary model>:<prompt versions>` (`hcgraph.versioning.cache_namespace`), so a new graph, model or prompt retires old entries, and one tenant's key can never address another tenant's entry. The served graph version carries the curator override sequence (`+cur<seq>`), so a curation decision retires old entries too. The engine appends:

- `:e<epoch>` once a tenant's caches have been flushed (an approved `flush_cache` bumps the epoch; old keys become unreachable and age out on their TTL);
- `:s<digest>`, a digest of the edges the snapshot withholds on its date (`GraphSnapshot.served_set_id`), so cached answers do not cross a day on which a document came into force or expired;
- `:asof-<date>` for a dated question.

Only scrubbed text reaches a key or a value.

Single-flight (`hcgraph.reliability.singleflight`): identical concurrent misses of one answer key wait for one leader and then read its cached answer, so a burst of the same question starts one model call. Embeddings of the same text are computed once in the same way. After start, the engine runs `config/warmup_questions.yaml` through retrieval only (no model call) to fill the embedding and subgraph caches; `/readyz` reports its status.

Backend (`hcgraph.cache.backend`): the engine always wraps its cache in `ResilientCache` behind the `cache` dependency's breaker, also in process. With `HCGRAPH_REDIS_URL` set, Redis is the primary and every replica shares it. The semantic layer uses RediSearch (`FT.CREATE`, `FT.SEARCH`) where the server has it, else Redis 8's built-in vector sets (`VADD`, `VSIM … FILTER`), one set per gate combination so the gate is the key (`HCGRAPH_REDIS_VECTOR_BACKEND`, ADR [0014](adr/0014-edge-path-and-shared-redis.md)). Calls have a `cache_timeout_ms` (150 ms) timeout; a failed call is answered by the in-process cache, and once the breaker opens Redis is left alone until a trial call succeeds. With Redis that in-process cache is also a near cache: writes go to both, and what is read from Redis is kept locally for `cache_near_ttl_s` (120 s), so a timeout under load still finds the hit instead of turning it into a model call. Without Redis the primary is itself an in-process cache, so every process keeps its own, and the `redis_down` chaos fault exercises the same fallback path locally.

## 8. Tenancy

```mermaid
flowchart LR
  key["API key hcg_...<br/>hash in the key registry"] --> principal["Principal<br/>key_id, hospital_tenant_id, role"]
  principal --> scope["require(scope)<br/>403 + access.denied audit"]
  principal --> ctx["tenant contextvar<br/>for MCP tools"]
  principal --> snap["Serving snapshot<br/>shared + own partition<br/>(admin: every hospital)"]
  principal --> ns["Cache namespace<br/>hcg:tenant:..."]
  principal --> tel["Telemetry and traces<br/>own tenant; operator and admin see all"]
  subgraph partitions["Partitions by /hospital_tenant_id"]
    shared[(shared)]
    alpha[(hosp_alpha)]
    beta[(hosp_beta)]
    system[(system: manifests)]
  end
  snap --> shared
  snap --> alpha
  snap -. admin only .-> beta
```

- The tenant comes only from the API key. No request body field, query parameter or tool argument names a tenant.
- Every record carries `hospital_tenant_id`, which is also the Cosmos DB partition key. A hospital's serving snapshot is the `shared` partition merged with its own, built on the server (ADR [0007](adr/0007-tenant-partitions-and-shared-library.md)). Communities are computed on that merged graph and stored in the hospital's partition.
- Tenant IDs must match `^[a-z0-9][a-z0-9_-]{1,62}$`; `system` is reserved for manifests, `all_hospitals` for the admin's view.
- **An admin reads every hospital** (scope `query:all_hospitals`, ADR [0013](adr/0013-admin-reads-every-hospital.md)). `Principal.graph_scope` is `all_hospitals` for an admin and the key's tenant for every other role; the query graph, the MCP graph tools and the graph screens read that snapshot, while quotas, budgets, metering and audit stay with the key's tenant. The view is the shared partition plus every active hospital's own, each as that hospital is served; an edge two hospitals hold is kept once per hospital (`<edge_id>@<tenant>`, `combine_hospitals`), the evidence ends with each source document's hospital, and the cross-tenant guard checks do not apply. Its cache namespace carries a digest of every hospital's served version, and a change to any hospital rebuilds it. Tests: `tests/integration/test_admin_all_hospitals.py`.
- Tests: `tests/integration/test_query_graph.py::test_tenants_only_see_their_own_documents`, `tests/unit/test_snapshot.py::test_load_snapshot_never_reads_another_tenants_partition`, `tests/integration/test_storage_contract.py::test_graph_tenants_are_isolated`, `tests/integration/test_api_routes.py::test_mcp_servers_over_http_need_an_mcp_key`.

## 9. Storage backends

| Store | `local` (the run path) | `azure` (for a later deployment) |
|---|---|---|
| Graph | `LocalGraphStore`: JSON files under `data/processed/graph` | `CosmosGraphStore`: Cosmos DB for NoSQL, container `kg`, partition key `/hospital_tenant_id`, three 768-d cosine DiskANN vector indexes |
| Blob | `LocalBlobStore`: files under `data/processed/blob` | `AzureBlobStore`: containers `raw-docs` and `graph-snapshots` |
| Caches | in process, or a local Redis 8 shared by the replicas (`make redis-up`; vector sets) | Redis with RediSearch (Azure Managed Redis), in-process fallback |
| Traces and incidents | files under `var/telemetry` | `HCGRAPH_TELEMETRY_SINK=cosmos`: `CosmosTelemetryStore`, container `telemetry`, partition key `/hospital_tenant_id` (incidents in `system`), default TTL `telemetry_ttl_days`; the in-memory rollups and recent traces stay, older traces are read back from Cosmos |
| Audit, spend ledger, feedback, version registry, metering, tenant registry | files under `var/` | the same files on the replica's volume (not shared; see [DEPLOY_AZURE.md](DEPLOY_AZURE.md)) |

`hcgraph.storage.factory` picks the backend from `HCGRAPH_STORAGE_BACKEND`; the Azure SDKs are imported only when `azure` is selected. Both backends pass the same contract tests (`tests/integration/test_storage_contract.py`).

**Serving** (ADR [0003](adr/0003-in-memory-hot-path.md)): queries are answered from an immutable in-memory snapshot per tenant, a NetworkX graph plus one faiss HNSW index per embedding level (`hnsw_ef_search` 256).

- **Which version.** With the `graph_promotion` flag on (it is, in `config/flags.yaml`), the version registry (`var/versions/`, ADR [0009](adr/0009-graph-version-registry.md)) decides: the active version is loaded from its bundle in Blob Storage, else from the graph store when it holds exactly that version, else from the bundled `data/snapshot` (`hcgraph.storage.lifecycle`). The first time a tenant is read, what it is served becomes its first active version. An ingest registers a candidate, which is served only once it is promoted.
- **Without a registry decision**, the engine loads each partition from the graph store and, if the store has none or is down, from the bundled `data/snapshot` (`load_partition`). A partition served from the bundle while the store is down is re-read once the store's breaker closes.
- **Overrides and dates.** Curator overrides are applied when the snapshot is built. The current snapshot holds the documents in force on the day it was built and is rebuilt on the first request of a new day (`hcgraph.storage.registry`), so a document that comes into force or expires at midnight is served without a restart.

A fresh clone or a fresh deployment, whose graph store is empty, therefore starts from the bundled snapshot; a version built by a later ingest is served once it is promoted.

## 10. One three-hop question, end to end

Golden question **G3-009** (`tests/eval/golden_set.yaml`): *"On our formulary, which drug must be tried before dapagliflozin, what renal dose adjustment applies to that drug, and which lab value decides it?"*, asked with a `hosp_alpha` key.

Its gold chain is three edges: dapagliflozin (`drug:rxnorm:1488564`) `STEP_THERAPY_AFTER` empagliflozin (`drug:rxnorm:1545653`); empagliflozin `REQUIRES_DOSE_ADJUSTMENT` dose rule `doserule:RD-07`; `RD-07` `APPLIES_TO` eGFR (`lab:egfr`). The supporting documents are `FHIR-FORM-ALPHA-013`, `FORM-ALPHA-2026Q2`, `GL-DIABETES-CKD-002` and `REF-RENAL-DOSING-008`.

The numbers below come from one run on 2026-12-05 in **mock mode on local files** (rule-based answer, real retrieval, the graph loaded from the local store). Timings are from the development laptop and are illustrative only; measured KPIs are in the KPI report.

| Step | What happened |
|---|---|
| `sre_gate` | normal; `max_hops` 2; model `mock-claude` (the selected Claude model in live mode) |
| `red_team_guard` | allow; semantic probe score 0.138 |
| `phi_scrub_in` | no PHI; raw text dropped, hash kept |
| `understand_query` | local retrieval; no rewrite |
| `entity_resolve` | 1 entity resolved: dapagliflozin. Empagliflozin is not named in the question; it is the bridge |
| `cache_lookup` | miss (exact and semantic) |
| `hybrid_retrieve`, radius 1 | 7 candidate edges, 7 kept, 4 passages; 2,005 tokens sent against an unpruned baseline of 3,956 |
| `sufficiency_check` | expand: "that drug" matches `BRIDGE_REFERENCE`, so one hop past the named seed is needed |
| `hybrid_retrieve`, radius 2 | 77 candidate edges, 15 kept after RRF and pruning, 2 passages; 1,863 tokens sent against a baseline of 17,266 |
| `sufficiency_check` | reason |
| `reason` | one model call, no tool call |
| `citation_verify` | 6 claims, faithfulness 1.0, coverage 1.0: accepted |
| `phi_scrub_out` | 0 redactions |
| `cache_store` | stored (a verified answer) |
| `observability` | trace written; total 229 ms; context reduced by 89.21% against the unpruned two-hop baseline; answer mode `llm_primary` |

Each sentence of the answer carries a citation in the mandated form, for example `[Source: FHIR-FORM-ALPHA-013 | e:82c2e8a4b164e8d59915]` for the step-therapy edge. Asked again, the same question is an L1 hit; a paraphrase that resolves to the same entity set, hop budget and mode can be an L2 hit.

## 11. Design rationale

| Decision | Why | Record |
|---|---|---|
| Real Azure SDK code behind storage protocols, with a plain-file backend for the run path | Moving to Azure is a change of settings, not of code; tests and a fresh clone need nothing installed. The ADR's emulator setup is history: its 2026-12-06 amendment records that Docker left the run path and local work uses the file backend. | [ADR 0001](adr/0001-local-first-with-emulators.md) |
| Temperature recorded as requested versus applied | The Claude models reject a custom temperature; the capability table makes that explicit and every trace records it. | [ADR 0002](adr/0002-claude-models-and-temperature.md) |
| Claude Sonnet 5.5 by default, selectable in the console; Haiku 5.5 fallback; OpenRouter (default) or Anthropic key from `.env` or the console; answers streamed as drafts | Lower latency and cost per answer; one API surface (the Anthropic Messages API) for both providers; the reader sees the answer as it is written. | [ADR 0012](adr/0012-selectable-model-openrouter-and-streamed-answers.md) |
| Serve from an in-memory snapshot; the graph store is the durable copy | Store point reads and vector queries are too slow for a multi-hop hot path. | [ADR 0003](adr/0003-in-memory-hot-path.md) |
| MCP servers in process and over HTTP; tenant never a tool argument | No network hop per tool call; isolation does not depend on the model's arguments. | [ADR 0004](adr/0004-mcp-tenant-from-context.md) |
| Version everything that changes an answer | An auditor can reconstruct any answer: app, git SHA, prompts, models, graph, configuration snapshot, guard rules (`GET /api/v1/info`, provenance on each response). | [ADR 0005](adr/0005-version-everything.md) |
| Deadline with an extractive fallback and cache backfill while the ladder is elevated | A live answer takes seconds; under load the P95 target needs a deterministic answer path. | [ADR 0006](adr/0006-latency-budget.md) |
| One partition per tenant, `shared` as one more | Shared guidelines once; each hospital's rules invisible to the other. | [ADR 0007](adr/0007-tenant-partitions-and-shared-library.md) |
| Recorded extraction answers, committed | The graph is reproducible without a key or spend; only changed text is paid for. | [ADR 0008](adr/0008-recorded-extraction-answers.md) |
| A per-tenant pointer chooses the served graph version; curator decisions are overrides on top | A new graph is served only after the no-spend gate; rollback is one pointer move; stored versions are never edited. | [ADR 0009](adr/0009-graph-version-registry.md) |
| Every trace stores a fingerprint; replay rebuilds the same context and prompt | A replay can show that it used the same evidence and prompt as the original answer. | [ADR 0010](adr/0010-answer-fingerprint-and-replay.md) |
| One breaker, pool and timeout per dependency; SLO burn rates feed the SRE agent; risky remediation needs a human | A failing dependency costs its fallback's quality, not the request; nothing destructive runs without an operator's approval. | [ADR 0011](adr/0011-breakers-burn-rates-and-approved-remediation.md) |

### Where the code differs from an ADR

ADRs 0001, 0004 and 0006 were amended on 2026-12-06 to match the code (no Docker in the run path; no stdio entry point for the MCP servers; the deadline applies only while the ladder is elevated). No known difference remains.

### Known gaps

- Per-process state: the ladder, incidents, breakers, the load shedder, rate-limit counters, single-flight and thread memory live in the process, and the audit log, spend ledger, tenant meter and version registry are files under `var/`. None of it is shared between replicas, and `hcgraph serve` runs one worker. The caches are shared through Redis when `HCGRAPH_REDIS_URL` is set, and traces and incidents through Cosmos DB with `HCGRAPH_TELEMETRY_SINK=cosmos`.
- The audit log is a local file with a single writer; there is no durable or shared audit sink yet.

## 12. Layering contract

`make arch` (import-linter, configured in `pyproject.toml`) enforces that a package imports only from layers below it. Packages on one line are independent of each other.

```text
hcgraph.cli
hcgraph.lifecycle_cli
hcgraph.api
hcgraph.improvement | hcgraph.curation | hcgraph.operations
hcgraph.graph | hcgraph.pipelines
hcgraph.agents
hcgraph.retrieval | hcgraph.tools
hcgraph.mcp_servers
hcgraph.cache | hcgraph.storage | hcgraph.llm | hcgraph.audit | hcgraph.security | hcgraph.terminology
hcgraph.versioning | hcgraph.reliability
hcgraph.config | hcgraph.logsetup | hcgraph.prompts
hcgraph.schemas
```

A second contract keeps `hcgraph.schemas` pure data: it may not import `api`, `graph`, `storage`, `llm`, `cache` or `agents`.

## 13. Deployment topology

Locally: one `hcgraph serve` process on port 8100 (API, MCP over HTTP and the built console), the Vite dev server on 5174 during UI work, files under `data/processed` and `var/`, no Docker.

- `/readyz` answers 503 with `Retry-After` until the engine has started, the embedding model and the warm tenants' snapshots are loaded and the model client is ready, and while the service drains.
- On shutdown, or on `POST /api/v1/ops/drain`, the server stops admitting queries and waits up to `HCGRAPH_DRAIN_TIMEOUT_S` (20 s) for those in flight; `POST /api/v1/ops/resume` undoes a drain.
- `/metrics` serves Prometheus text; `ops/` holds a scrape configuration, alert rules that each name a runbook in `docs/runbooks/`, and a Grafana dashboard, all run as native binaries.
- The server applies the retention policy (`HCGRAPH_RETENTION_*_DAYS`) once a day; `hcgraph backup create`, `verify`, `restore` and `drill` cover `var/`, `data/processed`, the bundled snapshot, the extraction cache and the configuration.

For Azure, the same image runs on Container Apps with Cosmos DB, Blob Storage, Azure Managed Redis and Key Vault; the scripts are written but have not been run. See [DEPLOY_AZURE.md](DEPLOY_AZURE.md).
