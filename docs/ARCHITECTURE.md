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
    routes["/api/v1/* routes<br/>auth, scopes, kill switch,<br/>body limit, security headers"]
    mcp_http["/mcp/terminology/ /mcp/graph/ /mcp/telemetry/<br/>FastMCP over streamable HTTP"]
    static["/ static web/dist"]
    subgraph engine["QueryEngine (hcgraph.graph.engine)"]
      qg["Query graph<br/>hcgraph-query"]
      og["Ops graph<br/>hcgraph-ops, every sre_tick_s"]
      hub["McpHub: 3 FastMCP servers in process"]
      caches["QueryCaches L0 to L3"]
      router["ChatRouter: admission, spend ledger,<br/>Opus 5.5, fallback Sonnet 5.5"]
      snaps["SnapshotRegistry: per-tenant<br/>in-memory graph + HNSW"]
      guard["Guard: 4 layers"]
      obs["Observability agent<br/>rollups, traces"]
    end
  end

  subgraph cli["hcgraph CLI"]
    ingest["ingest: ingestion graph"]
    keys["key create, revoke, rotate"]
    evals["eval, redteam, chaos-rca, kpi-report"]
  end

  subgraph stores["Storage (HCGRAPH_STORAGE_BACKEND)"]
    graphstore[("Graph store<br/>local files or Cosmos DB")]
    blob[("Blob store<br/>local files or Azure Blob")]
    redis[("Redis with RediSearch<br/>optional")]
    bundled[("data/snapshot<br/>bundled with the repo")]
    var[("var/: audit log, telemetry,<br/>spend ledger, feedback")]
  end

  claude["Anthropic API<br/>live mode only"]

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
```

| Piece | Module | Notes |
|---|---|---|
| API | `hcgraph.api` | FastAPI; routes under `/api/v1`, probes `/healthz` and `/readyz`, OpenAPI at `/api/v1/openapi.json` (committed as `openapi.json`, checked by `make ci`). Serves the built console from `web/dist` when it exists. |
| Query engine | `hcgraph.graph.engine` | Owns everything a request needs; one per process. Starts the ops loop. |
| Query graph | `hcgraph.graph.query_graph` | 14 nodes, three bounded cycles (section 3). |
| Ops graph | `hcgraph.graph.ops_graph` | SRE health check, incidents, RCA (section 4). |
| Ingestion graph | `hcgraph.pipelines.ingest_graph`, driven by `hcgraph.pipelines.ingest` | 11 nodes, one validation cycle (section 2). Run from the CLI, never from the API. |
| Agents | `hcgraph.agents` | `guard` (Red Team guard), `sre` (degrade ladder), `rca`, `observability`. |
| MCP servers | `hcgraph.mcp_servers` | `mcp-clinical-terminology`, `mcp-azure-cosmos-graph`, `mcp-telemetry-store` (section 6). |
| Retrieval | `hcgraph.retrieval` | Seeds, traversal through MCP, dense + PageRank + BM25 ranking, RRF, pruning, context budget, injection screen. |
| Typed tools | `hcgraph.tools` | `phi_redaction_scrubber`, `multi_hop_subgraph_retriever`, `citation_verifier`. |
| Models | `hcgraph.llm` | Factory with explicit endpoint and key, capability table (no custom temperature on Claude), router, spend ledger, mock model, bge embeddings, token counting. |
| Storage | `hcgraph.storage` | Protocols with local-file and Azure implementations, the snapshot format, telemetry store, fault injector. |
| Security | `hcgraph.security`, `hcgraph.audit`, `hcgraph.logsetup` | Keys and roles, PHI scrubber, injection detector, hash-chained audit log, log redaction. See [SECURITY.md](SECURITY.md). |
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
| `sre_gate` | Reads the SRE ladder: normal keeps the configured `max_hops` and Claude Opus 5.5; elevated caps the hops at 1, switches to Claude Sonnet 5.5 and sets the `elevated_deadline_ms` (1,800 ms) deadline; open caps the hops at 1 and answers without a model. |
| `red_team_guard` | Four layers, cheapest first: normalize (Unicode, zero-width, spacing, leetspeak, base64), rules, exemplars (character trigrams and a logistic-regression probe on the bge embedding of the scrubbed question), then Claude Sonnet 5.5 for the grey zone in live mode only. Diagnosis or prescription requests are refused with a protocol-level alternative; attacks are blocked. Either way the raw text is cleared. |
| `phi_scrub_in` | Scrubs PHI from the question, records the types found and a hash, and drops the raw text: no later node can read it. |
| `understand_query` | Resolves a follow-up ("that drug") against the thread's memory, and picks local or global retrieval (global for overview questions when the `global_mode` flag is on). |
| `entity_resolve` | Gazetteer mentions, fuzzy suggestions, and `normalize_entity` through MCP when nothing resolves. Ambiguity with no resolved entity returns a clarification question. |
| `cache_lookup` | L1 exact key, then L2 semantic: the candidate must match tenant, cache namespace, entity set, hop budget and mode before the cosine (`cache_cosine_threshold`, 0.94) is even compared. Abstains when the tenant has no graph. |
| `hybrid_retrieve` | Seeds, `traverse_subgraph` through MCP to the current hop radius, ranking by dense similarity, personalized PageRank and BM25 (`lexical_rank` flag), RRF (`rrf_k` 60), pruning to `prune_top_k_edges` (15) per seed while keeping every edge on a path between seeds, then the context within `context_token_budget` (2,200 tokens). Passages that carry instructions to a model are screened out (`flagged_chunk_ids`). |
| `sufficiency_check` | Sufficient when every resolved entity is touched, the seeds are linked, and the question has no unnamed reference such as "that drug" (`BRIDGE_REFERENCE`). Otherwise expands the radius while it is below the effective `max_hops`. |
| `reason` | With the ladder open, an extractive answer (quoted triples with citations, no model). Otherwise the admission check (token bucket and hourly spend cap), then Claude with the CO-STAR prompt (`prompts/costar.v2.md`) and the bound tools. A 429 on the primary model is retried once on the fallback model. In the elevated state a late answer is served extractive and the model's answer, if it verifies, fills the cache in the background (`finish_late`). |
| `tools` | Runs the model's tool calls with the hop budget enforced: the three typed tools and five MCP tools (`lookup_rxnorm`, `lookup_icd10`, `lookup_cpt`, `find_paths`, `get_entity`). Facts a tool adds become citable evidence. |
| `citation_verify` | Splits the draft into claims, checks every claim against the cited edge's evidence, removes unsupported sentences and scores faithfulness and coverage. Below `faithfulness_target` (0.95): one retry with the verifier's feedback; after that, the extractive answer. |
| `phi_scrub_out` | Blocks an answer that leaks the system prompt and redacts PHI and canary tokens. |
| `cache_store` | Stores only verified LLM answers (`CACHEABLE_MODES`: `llm_primary`, `llm_fallback`, with at least one claim, faithfulness at target, not degraded, no output redaction). |
| `observability` | Builds the response (answer, citations, answer mode, trace ID, provenance) and hands the trace to the Observability agent. |

The three cycles, and their bounds:

1. **Retrieval sufficiency** (`sufficiency_check` to `hybrid_retrieve`): one more hop per pass, up to the effective `max_hops` (2 by default, 1 under load).
2. **Tool use** (`reason` to `tools` to `reason`): at most one tool round (`tool_rounds < 1`). The system prompt is frozen for the conversation so Claude's thinking signatures stay valid across the round (DECISIONS, M3).
3. **Citation verification** (`citation_verify` to `reason`): at most one retry (`verify_retries < 1`), then a deterministic extractive answer, marked `degraded`.

Answer modes (`hcgraph.schemas.AnswerMode`) tell the reader what they got: `llm_primary`, `llm_fallback`, `extractive`, `cache_exact`, `cache_semantic`, `refused`, `clarification`, `abstained`.

## 4. Ops graph: SRE and RCA

A background task runs the ops graph every `sre_tick_s` (5 s) over a `sre_window_s` (60 s) window of rollups.

```mermaid
flowchart LR
  S((tick)) --> H[sre_health_check<br/>sample, alerts, ladder move]
  H --> U[update_incidents<br/>mitigate after 3 quiet ticks,<br/>resolve after 6 and ladder normal]
  U -- "new alert type" --> O[open_incident]
  U -- none --> Z((end))
  O --> CE[collect_evidence<br/>MCP telemetry, system tenant]
  CE --> CO[correlate<br/>stage P95 moves, counters, events]
  CO --> HY[hypothesize<br/>rule per alert type]
  HY --> W[write_report<br/>Claude with telemetry tools,<br/>or the template]
  W --> Z
```

- **Alerts** (`hcgraph.agents.sre`): P95 above `p95_target_ms` (2,500 ms), LLM 429s, graph-store throttling, MCP timeouts, error rate, and rolling faithfulness below 0.95. Handled degradations (a 429 answered by the fallback, a draft replaced by an extractive answer, a screened passage, a redacted output) are recorded but do not count as errors.
- **Incidents**: at most one new incident per tick, the most severe new alert type; an alert type that already has an open incident does not open another.
- **RCA** (`hcgraph.agents.rca`): `collect_evidence` makes three fixed MCP calls (`query_metrics`, `get_traces`, `list_incidents`) under the `system` tenant and adds the rollups of this window and the previous one, the operator events of the last 30 minutes (chaos injections, configuration changes) and the recent ladder transitions. `correlate` and `hypothesize` are deterministic. `write_report` gives Claude Opus 5.5 the RCA prompt (`prompts/rca.v1.md`), the findings and the four telemetry tools for up to four rounds; in mock mode, over budget, or if the model fails, a template report is written from the same evidence, so every incident has a report.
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
  note right of normal: Claude Opus 5.5, configured max_hops, no deadline
  note right of elevated: Claude Sonnet 5.5, max_hops 1, 1800 ms deadline, late answer fills the cache
  note right of open: no model call, extractive answer with citations
```

Critical means P95 above twice the target, at least 10 LLM 429s, at least 10 MCP timeouts, or an error rate above 25%. A low-faithfulness alert opens an incident and an RCA but does not move the ladder, because fewer hops would not fix it. An operator can set the state by hand (`POST /api/v1/sre/state`, audited as `sre.override`). Independently of the ladder, every live call passes the admission check (`llm_admission_rate_per_s` 2, burst 6, and `llm_budget_usd_per_hour`); a refused call is answered extractively.

The ladder, its incidents and its telemetry are per process. With several replicas each one degrades on its own traffic ([DEPLOY_AZURE.md](DEPLOY_AZURE.md#6-what-is-shared-and-what-is-per-replica)).

## 6. MCP servers

| Server | HTTP path | Tools | Backed by |
|---|---|---|---|
| `mcp-clinical-terminology` | `/mcp/terminology/` | `lookup_rxnorm`, `lookup_icd10`, `lookup_cpt`, `normalize_entity`, `expand_synonyms` | the terminology gazetteer (`data/terminology`) |
| `mcp-azure-cosmos-graph` | `/mcp/graph/` | `traverse_subgraph`, `cypher_query` (a read-only subset: one `MATCH`, optional `WHERE`, `RETURN`, `LIMIT` capped at 200), `get_entity`, `find_paths` | the tenant's serving snapshot, or point reads from the graph store with `HCGRAPH_GRAPH_BACKEND=store` |
| `mcp-telemetry-store` | `/mcp/telemetry/` | `query_metrics`, `get_traces`, `list_incidents`, `get_incident` | the telemetry store; the `system` tenant sees all tenants |

```mermaid
flowchart LR
  subgraph proc["In the API process"]
    nodes["Query and ops graph nodes<br/>(fixed calls)"]
    model["Claude tool calls<br/>(model-initiated)"]
    hub["McpHub.call<br/>timeout mcp_timeout_ms 800"]
    servers["3 FastMCP servers<br/>through langchain MCPAdapter"]
    direct["Direct service call<br/>(fallback)"]
    ctx[("tenant contextvar<br/>set from the API key")]
  end
  ext["External client"] -- "Bearer API key with mcp scope" --> http["/mcp/* FastMCP HTTP apps<br/>ApiKeyVerifier"]
  nodes --> hub
  model --> servers
  hub --> servers
  hub -- "timeout or error" --> direct
  servers -. reads .-> ctx
  direct -. reads .-> ctx
  http --> servers2["same server code,<br/>tenant from token claims"]
```

The tenant is never a tool argument (ADR [0004](adr/0004-mcp-tenant-from-context.md)). In process it comes from a context variable the engine sets from the caller's API key (`tenant_scope`); over HTTP it comes from the claims of the bearer token, which must be an API key with the `mcp` scope. A call with neither is refused (`NoTenantError`). A model talked into "asking for the other hospital" has no parameter to set.

On the fixed path `McpHub.call` gives up after `mcp_timeout_ms` (800 ms) or on an error and calls the same function directly, so a slow MCP layer costs latency, not answers; the trace records the call's status (`ok`, `timeout`, `throttled`, `error`).

## 7. Caches

| Layer | Key | Holds | TTL |
|---|---|---|---|
| L0 query embedding | model + hash of the scrubbed query | the query vector | 24 h |
| L1 answer, exact | namespace + normalized standalone query + hops, `prune_top_k_edges`, `rrf_k`, mode, `as_of`, retrieval flags | a verified answer | `answer_cache_ttl_s` (6 h) |
| L2 answer, semantic | filters: tenant, namespace, entity set, hops, mode; then cosine at least 0.94 | a pointer to an L1 entry | same |
| L3 subgraph | namespace + query + hop radius + pruning settings + mode + flags | the retrieved, pruned context | 15 min |
| Extraction (ingest) | chunk content + prompt + model + effort + validator feedback | the model's triples | permanent, committed |

The namespace is `hcg:<tenant>:<graph version>:<primary model>:<prompt versions>` (`hcgraph.versioning.cache_namespace`), so a new graph, model or prompt retires old entries, and one tenant's key can never address another tenant's entry. Only scrubbed text reaches a key or a value.

Backend (`hcgraph.cache.backend`): with `HCGRAPH_REDIS_URL` set, `ResilientCache` uses Redis first (the semantic layer needs RediSearch: `FT.CREATE`, `FT.SEARCH`) and falls back to the in-process cache for 5 s after a Redis error. Without it, every process keeps its own in-process cache.

## 8. Tenancy

```mermaid
flowchart LR
  key["API key hcg_...<br/>hash in the key registry"] --> principal["Principal<br/>key_id, hospital_tenant_id, role"]
  principal --> scope["require(scope)<br/>403 + access.denied audit"]
  principal --> ctx["tenant contextvar<br/>for MCP tools"]
  principal --> snap["Serving snapshot<br/>shared + own partition"]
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
```

- The tenant comes only from the API key. No request body field, query parameter or tool argument names a tenant.
- Every record carries `hospital_tenant_id`, which is also the Cosmos DB partition key. A hospital's serving snapshot is the `shared` partition merged with its own, built on the server (ADR [0007](adr/0007-tenant-partitions-and-shared-library.md)). Communities are computed on that merged graph and stored in the hospital's partition.
- Tenant IDs must match `^[a-z0-9][a-z0-9_-]{1,62}$`; `system` is reserved for manifests.
- Tests: `tests/integration/test_query_graph.py::test_tenants_only_see_their_own_documents`, `tests/unit/test_snapshot.py::test_load_snapshot_never_reads_another_tenants_partition`, `tests/integration/test_storage_contract.py::test_graph_tenants_are_isolated`, `tests/integration/test_api_routes.py::test_mcp_servers_over_http_need_an_mcp_key`.

## 9. Storage backends

| Store | `local` (the run path) | `azure` (for a later deployment) |
|---|---|---|
| Graph | `LocalGraphStore`: JSON files under `data/processed/graph` | `CosmosGraphStore`: Cosmos DB for NoSQL, container `kg`, partition key `/hospital_tenant_id`, three 768-d cosine DiskANN vector indexes |
| Blob | `LocalBlobStore`: files under `data/processed/blob` | `AzureBlobStore`: containers `raw-docs` and `graph-snapshots` |
| Caches | in process | Redis with RediSearch (Azure Managed Redis), in-process fallback |
| Audit, telemetry, spend ledger, feedback | files under `var/` | the same files on the replica's volume (not shared; see [DEPLOY_AZURE.md](DEPLOY_AZURE.md)) |

`hcgraph.storage.factory` picks the backend from `HCGRAPH_STORAGE_BACKEND`; the Azure SDKs are imported only when `azure` is selected. Both backends pass the same contract tests (`tests/integration/test_storage_contract.py`).

**Serving** (ADR [0003](adr/0003-in-memory-hot-path.md)): queries are answered from an immutable in-memory snapshot per tenant, a NetworkX graph plus one faiss HNSW index per embedding level (`hnsw_ef_search` 256). The engine loads each partition from the graph store and, if the store has none, from the bundled `data/snapshot` (`load_partition`). The snapshot loader can also read Blob, but the engine does not pass it a Blob store, so the serving path never reads Blob. A fresh clone or a fresh deployment therefore answers from the bundled snapshot until an ingest fills the store.

## 10. One three-hop question, end to end

Golden question **G3-009** (`tests/eval/golden_set.yaml`): *"On our formulary, which drug must be tried before dapagliflozin, what renal dose adjustment applies to that drug, and which lab value decides it?"*, asked with a `hosp_alpha` key.

Its gold chain is three edges: dapagliflozin (`drug:rxnorm:1488564`) `STEP_THERAPY_AFTER` empagliflozin (`drug:rxnorm:1545653`); empagliflozin `REQUIRES_DOSE_ADJUSTMENT` dose rule `doserule:RD-07`; `RD-07` `APPLIES_TO` eGFR (`lab:egfr`). The supporting documents are `FHIR-FORM-ALPHA-013`, `FORM-ALPHA-2026Q2`, `GL-DIABETES-CKD-002` and `REF-RENAL-DOSING-008`.

The numbers below come from one run on 2026-12-05 in **mock mode on local files** (rule-based answer, real retrieval, the graph loaded from the local store). Timings are from the development laptop and are illustrative only; measured KPIs are in the KPI report.

| Step | What happened |
|---|---|
| `sre_gate` | normal; `max_hops` 2; model `mock-claude` (Claude Opus 5.5 in live mode) |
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
| Real Azure SDK code behind storage protocols, with a plain-file backend for the run path | Moving to Azure is a change of settings, not of code; tests and a fresh clone need nothing installed. The ADR's emulator setup is history: the owner later removed Docker from the run path, so local work uses the file backend. | [ADR 0001](adr/0001-local-first-with-emulators.md) |
| Claude Opus 5.5 primary, Sonnet 5.5 fallback; temperature recorded as requested versus applied | Both models reject a custom temperature; the capability table makes that explicit and every trace records it. | [ADR 0002](adr/0002-claude-models-and-temperature.md) |
| Serve from an in-memory snapshot; the graph store is the durable copy | Store point reads and vector queries are too slow for a multi-hop hot path. | [ADR 0003](adr/0003-in-memory-hot-path.md) |
| MCP servers in process; tenant never a tool argument | No network hop per tool call; isolation does not depend on the model's arguments. | [ADR 0004](adr/0004-mcp-tenant-from-context.md) |
| Version everything that changes an answer | An auditor can reconstruct any answer: app, git SHA, prompts, models, graph, configuration snapshot, guard rules (`GET /api/v1/info`, provenance on each response). | [ADR 0005](adr/0005-version-everything.md) |
| Deadline with an extractive fallback and cache backfill | A live Opus answer takes seconds; the P95 target needs a deterministic answer path. | [ADR 0006](adr/0006-latency-budget.md) |
| One partition per tenant, `shared` as one more | Shared guidelines once; each hospital's rules invisible to the other. | [ADR 0007](adr/0007-tenant-partitions-and-shared-library.md) |
| Recorded extraction answers, committed | The graph is reproducible without a key or spend; only changed text is paid for. | [ADR 0008](adr/0008-recorded-extraction-answers.md) |

### Where the code differs from an ADR

- **ADR 0006** describes a "budgeted" request mode with a deadline on every API request by default. In the code the deadline applies only while the ladder is **elevated** (`deadline_ms` comes from the SRE state). In the normal state a live answer takes as long as the model takes.
- **ADR 0006** mentions single-flight (one model call per identical in-flight question). It is **not implemented**; identical concurrent questions each call the model until the first answer reaches the cache.
- **ADR 0004** mentions running each MCP server standalone over stdio. The servers are built as FastMCP objects, but there is no CLI command that starts one over stdio; they are used in process and over HTTP.
- **ADR 0001**'s Docker-based emulators are no longer part of the run path (see above).

### Known gaps

- Per-process state: ladder, incidents, telemetry, audit log, spend ledger and thread memory are not shared between processes or replicas, and `hcgraph serve` runs one worker.
- The audit log is a local file with a single writer; there is no durable or shared audit sink yet.
- Per-key rate limits (`rate_limit_per_minute` on each key record) are stored but not enforced; only the LLM admission bucket limits model calls.
- `HCGRAPH_MCP_BEARER_TOKEN` exists in `Settings` but is not used; MCP over HTTP authenticates with API keys.
- No OpenTelemetry export; traces live in the telemetry store and logs go to stdout.

## 12. Layering contract

`make arch` (import-linter, configured in `pyproject.toml`) enforces that a package imports only from layers below it. Packages on one line are independent of each other.

```text
hcgraph.cli
hcgraph.api
hcgraph.improvement | hcgraph.curation
hcgraph.graph | hcgraph.pipelines
hcgraph.agents
hcgraph.retrieval | hcgraph.tools
hcgraph.mcp_servers
hcgraph.cache | hcgraph.storage | hcgraph.llm | hcgraph.audit | hcgraph.security | hcgraph.terminology
hcgraph.versioning
hcgraph.config | hcgraph.logsetup | hcgraph.prompts
hcgraph.schemas
```

A second contract keeps `hcgraph.schemas` pure data: it may not import `api`, `graph`, `storage`, `llm`, `cache` or `agents`.

## 13. Deployment topology

Locally: one `hcgraph serve` process on port 8100 (API, MCP over HTTP and the built console), the Vite dev server on 5174 during UI work, files under `data/processed` and `var/`, no Docker. For Azure, the same image runs on Container Apps with Cosmos DB, Blob Storage, Azure Managed Redis and Key Vault; the scripts are written but have not been run. See [DEPLOY_AZURE.md](DEPLOY_AZURE.md).
