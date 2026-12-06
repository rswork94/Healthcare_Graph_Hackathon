# Plan: Healthcare Graph RAG platform (PwC hackathon case study), local-first build

*Revision 3, 2026-12-05.* Revision 2 closed the gaps found when revision 1 was checked against the case study. Revision 3 adds production-grade and showcase features that go beyond the case study; see "Changes in revision 3".

## Context

The case study asks for an enterprise-grade Healthcare Graph RAG platform on LangChain + LangGraph + MCP: a 6-step ingestion/retrieval pipeline, a CO-STAR-guarded cyclic `StateGraph`, three MCP servers, three typed tools, token optimization, four embedded agents (Observability, SRE, RCA, Red Team), k6 + JMeter load tests, an interactive UI, and Azure deployment, judged on six KPIs.

The working folder `Class_5/Hackathon` is empty and no dataset is provided, so everything is built from scratch, including a synthetic corpus.

**Your decisions**
- No hard clock: build every requirement to full depth, in rubric order, and report real measured KPI numbers.
- LLM: **Claude Opus 5.5** everywhere, **Claude Sonnet 5.5** as the SRE fallback model, reusing the Anthropic key in `ObsAgent/.env` (copied into this project's untracked `.env`).
- **No Azure for now.** Local development only. You decide later whether to deploy.
- Git: local commits per phase, **never pushed** by me.
- **No Docker** (added during the build, 2026-12-05): everything runs on local files and in-process caches; the repository is the GitHub submission.
- Plan only for now: nothing is built until you say start.

**Outcome:** a repo that runs fully on this laptop, matches the mandated structure, and can move to Azure later by changing connection strings and running a prepared (but unexecuted) deploy script.

## Changes in revision 3

1. Versioning of everything that can change an answer (app, API, prompts, models, documents, graph, indexes, schemas, config, eval sets, guard rules), with answer replay.
2. Eight continuous-improvement loops, from clinician feedback to incident learning, each with a gate.
3. A table of 20 real-world scenarios and how the system behaves in each.
4. Retrieval and answer-quality upgrades, including a flat-RAG baseline for honest comparison.
5. Reliability, security and compliance features expected of a production service.
6. A showcase UI: compare mode, chaos theatre, attack arena, evidence-path animation, guided tour.
7. Four new milestones, M8 to M11, built only after the graded core (M0 to M7) passes its gates.

## Changes in revision 2

1. Ingestion is now a cyclic LangGraph `StateGraph` built from named LangChain components (was a plain CLI).
2. Redis caching now covers query embeddings, 2-hop subgraphs and extraction results, not only answers.
3. Low faithfulness is an SRE alert and an RCA input; RCA reports carry remediation steps.
4. The per-query trace is spelled out field by field, written for every query, with rolling faithfulness and recall.
5. CO-STAR prompt: assembled per request, exact citation format, diagnosis and prescription refusal.
6. The codebase graph is refreshed at every milestone, not once at the end.
7. Also specified: entity-aware semantic chunking, a layered red-team guard, model-driven MCP calls with tool lists, the six hyperparameters, KPI definitions, corpus contents, JMeter details.

## Choices I made (tell me if you want any changed)

| Area | Choice | Why |
|---|---|---|
| Azure services locally | Real Azure SDK code against **Azurite** (Blob) and the **Cosmos DB vNext emulator** (supports DiskANN vector indexes, runs on Apple silicon), plus a zero-Docker `local` file backend for tests | Step 6 is genuinely implemented; Azure later is a config change |
| LangChain components | `langchain-core` (`Document`, `BaseLoader`, `Embeddings`, LCEL chains, `@tool`), `langchain-text-splitters`, `langchain-anthropic`; not `langchain-community` | The community package is heavy and lags core |
| Redis | In-process caches (the default since the no-Docker change); Redis 8 optional through `HCGRAPH_REDIS_URL` | All caches and SRE state without Azure Cache |
| Embeddings | `BAAI/bge-base-en-v1.5` via **fastembed (ONNX)** | No PyTorch, small image, CPU-friendly |
| HNSW | `faiss-cpu` `IndexHNSWFlat` (`hnswlib` has no wheels) | Literal HNSW, no compiler needed |
| MCP | `fastmcp` servers + `langchain.mcp.MCPAdapter` (in-process on the hot path, HTTP at `/mcp/*`, stdio standalone) | Real MCP protocol with negligible overhead |
| UI | React 19 + Vite + Tailwind + ECharts (same stack as ObsAgent), `react-force-graph-3d`, Mermaid | Proven on this machine |
| Ports | API **8100**, web dev **5174** | ObsAgent is being worked on in parallel on 8000/5173 |
| Git identity | Repo-local `rswork94` + GitHub no-reply email (via `gh api user`) | No global git identity is set; keeps your private email out of history |
| Model providers | Claude only, through the Anthropic Messages API: Anthropic directly, or OpenRouter's Anthropic-compatible endpoint (revision 4) | One API surface; no other vendor's SDK or key |

## Architecture

### Ingestion graph (LangGraph `StateGraph`, cyclic)

`python -m hcgraph.pipelines.ingest` only invokes this graph:

`load_documents` → `deidentify_phi` → `chunk` → `extract_triples` → `validate_triples` ↺ → `normalize_entities` → `build_communities` → `embed` → `index` → `persist` → `audit`

| Step | Nodes | What happens | LangChain component |
|---|---|---|---|
| 1 Data | `load_documents`, `deidentify_phi` | Reads PDFs, DOCX and FHIR JSON from Blob (Azurite) into `Document`s that keep header and table structure. PHI is scrubbed; synthetic patient records never enter the graph | `BaseLoader` subclasses, `Document` |
| 1 Data | `extract_triples`, `validate_triples` | Emits `{head, relation, tail, provenance: chunk_id}` plus entity types, confidence and evidence span. LLM structured output for prose, deterministic mapping for FHIR, rule-based in mock mode. Validation checks ontology, provenance and evidence; failed chunks loop back with feedback, at most twice | LCEL chain `prompt \| llm.with_structured_output(...)` |
| 2 Chunking | `chunk` | Entity-aware semantic chunking, detailed below | `TextSplitter` subclass with a tiktoken length function |
| 3 Tokenization | `normalize_entities` | Brand and generic names, ICD-10, RxNorm and CPT codes resolved against a curated gazetteer (code regexes, synonym table, fuzzy match) into unified node IDs such as `drug:rxnorm:<RxCUI>`, `cond:icd10:<code>`, `cpt:<code>`. tiktoken sets context budgets; the bge WordPiece count guarantees no embedding truncation | |
| 4 Embedding | `build_communities`, `embed` | Louvain at two resolutions gives a community hierarchy with one summary each. `bge-base-en-v1.5` vectors at three levels: entity descriptions, community summaries, parent chunks | `Embeddings` implementation over fastembed |
| 5 Indexing | `index` | Per-tenant property graph (Entity → typed edge → Entity) in NetworkX, one HNSW index per level, edge weights computed | |
| 6 Storage | `persist`, `audit` | Entities with adjacency lists, chunks, communities and vectors to Cosmos (partition key `/hospital_tenant_id`, 768-d cosine, `diskANN`); raw documents and graph snapshots to Blob. Audit: zero PHI canaries in any index, Cosmos `VectorDistance` agrees with HNSW, point-read latency measured | |

**Chunking rules (Step 2)**
- Split on section headers first; the header path is prepended to every chunk.
- Tables are atomic and stay with the adjacent paragraph that carries their warning or contraindication. Oversized tables split by rows with the header row repeated.
- Inside a section, sentences are packed to at most 500 tiktoken tokens with 50 overlap. The cut goes where bge similarity between neighbouring sentence groups is lowest near the limit (semantic boundary).
- A cut never falls inside a gazetteer entity mention, or between a drug and its dose or contraindication clause (entity-aware).
- Every chunk must also fit bge's 512 WordPiece limit; violations are split again and logged.
- Bi-directional pointers: each chunk stores `entity_ids[]`, each entity stores `chunk_ids[]`.

**Ontology**
- Node types: Drug, DrugClass, Condition, Enzyme, AdverseEvent, LabTest, DoseRule, FormularyTier, PriorAuthRule, BillingCode, Procedure, Regulation.
- Edge types: `INTERACTS_WITH`, `INHIBITS`, `METABOLIZED_BY`, `CAUSES`, `CONTRAINDICATED_IN`, `REQUIRES_DOSE_ADJUSTMENT`, `MONITORED_BY`, `TREATS`, `REQUIRES_PRIOR_AUTH`, `STEP_THERAPY_AFTER`, `COVERED_UNDER`, `CODED_AS`, `BILLED_WITH`, `GOVERNED_BY`, and three added in M1: `MEMBER_OF` (drug to class), `APPLIES_TO` (a dose or prior-authorization rule to its condition or laboratory test) and `INDUCES` (kept apart from `INHIBITS`).

**Edge weight** (used by "top 15 highest-weight"): `confidence × log(1 + supporting_chunks) × relation_prior`. At query time it is scaled by relevance, the highest cosine between the query and the edge's two entities and its provenance chunk. The constants are tuned in M4.

### Query graph (LangGraph `StateGraph`, cyclic)

`sre_gate` → `red_team_guard` → `phi_scrub_in` → `entity_resolve` → `cache_lookup` → `hybrid_retrieve` → `sufficiency_check` ↺ → `reason` ⇄ `tools` → `citation_verify` ↺ → `phi_scrub_out` → `cache_store` → `observability`

- `entity_resolve`: gazetteer first, then `mcp-clinical-terminology`.
- `hybrid_retrieve`: HNSW entry points across the three levels → seed entities → 1 to 3 hop traversal through `mcp-azure-cosmos-graph` → RRF score `1/(rrf_k + dense_rank) + 1/(rrf_k + centrality_rank)`, with centrality as personalized PageRank from the seeds → keep the top 15 edges per seed by weight and drop duplicate triples → fill the context within the token budget (triples, their provenance chunks, one community summary).
- `sufficiency_check`: every resolved query entity has a retained edge and the entities connect within the current radius; otherwise expand by one hop, up to `max_hops`.
- `reason`: CO-STAR prompt; the three custom tools plus the MCP terminology and graph tools are bound; tool choice is automatic; one tool round at most, none in elevated state.
- `citation_verify`: splits the answer into claims; each needs a valid citation whose cited triple or chunk contains the claim's entities, relation and numbers. One retry with feedback, then the extractive answer.
- `observability`: non-blocking enqueue of the trace.
- Three cycles: `sufficiency_check` back to `hybrid_retrieve`, `reason` with `tools`, `citation_verify` back to `reason`. Loop counts are logged.
- Revision 3 additions (Tier 1, detailed under "Retrieval and answer quality"): an `understand_query` node before `entity_resolve` (intent class and rewriting of a follow-up into a standalone question, which is what the caches key on; rule-based first, an LLM call only when rules cannot resolve a follow-up, never in elevated state); a lexical rank joins the RRF sum; `sufficiency_check` can exit to an abstain or clarify answer; `citation_verify` adds the numeric check.

**Embedding-free hot path:** guard rules, PHI scrub, gazetteer resolution and the exact-match cache all run before any embedding; ONNX runs in a bounded thread pool.

### CO-STAR prompt and answer policy

- Built per request by `build_costar_prompt(state)` inside the graph. The six sections (Context, Objective, Style, Tone, Audience, Response) use the case study's wording verbatim.
- Dynamic parts: tenant, SRE state, hop radius, retrieved triples and chunks with their IDs, verifier feedback on a retry. The static part comes first so provider prompt caching applies.
- Citation format is exactly `[Source: Doc_ID | Node/Edge_ID]`, at least one per claim sentence, in every answer mode (LLM, cached, extractive).
- The system refuses to diagnose an individual or to generate a prescription or patient-specific dose. This is enforced three times: guard classification before retrieval, a prompt rule, and an output pattern check. The refusal uses a fixed template and offers the cited protocol-level information instead.
- Retrieved text is wrapped in delimiters and treated as data, never as instructions.

### Caches (Redis; tenant-scoped, keyed with graph, prompt and model version, with TTL)

| Cache | Key → value | What it skips |
|---|---|---|
| Query embedding | normalized query hash → bge vector | ONNX inference |
| Subgraph | tenant + sorted seed entity IDs + hop radius (2 by default) → pruned subgraph and context | traversal, RRF, pruning |
| Answer, exact | normalized query + parameters → verified answer | everything after the guard |
| Answer, semantic | same tenant, entity set and `max_hops`, then cosine ≥ 0.94 | retrieval and the LLM |
| Extraction (ingest) | chunk content hash → triples | repeat LLM extraction on re-ingest |

Degraded, refused or unverified answers are never cached; abstentions go only to the short negative cache added in M11. The hit ratio of each layer goes into telemetry.

### Ops graph (second `StateGraph`, driven by a background tick)

`sre_health_check` → on alert → `rca` subgraph

- The health check watches: rolling P95 by stage, error rate, LLM 429s, Cosmos throttles and RU charge, MCP tool timeouts, in-flight requests, cache hit ratio, rolling faithfulness (alert below 0.95) and citation coverage (alert below 100%).
- Alert types: `latency_spike`, `llm_rate_limit`, `cosmos_throttle`, `mcp_timeout`, `error_rate`, `low_faithfulness`. One RCA per incident, with a cooldown.
- RCA subgraph: `collect_evidence` (model-driven tool loop over `mcp-telemetry-store`, capped) → `correlate` (deterministic: which stage regressed, what co-occurred, the graph query plans involved) → `hypothesize` → `write_report`.
- Report sections: summary, timeline, evidence, root cause with confidence, **remediation steps** (immediate and preventive), follow-ups. A template is used when the LLM is unavailable.

### Degrade ladder (SRE-controlled, state shared in Redis)

- Normal: Opus 5.5, configured `max_hops`.
- Elevated: `max_hops` → 1, Sonnet 5.5, 1.8 s deadline (late answers still fill the cache).
- Breaker open: no LLM; deterministic extractive answer built from pruned triples with citations, flagged `degraded`. A single timed trial request closes it again.
- An admission token bucket in front of the LLM (which also enforces the hourly spend cap) decides this before any 429 happens; SDK retries are off on the live path.

### MCP servers

| Server | Tools |
|---|---|
| `mcp-clinical-terminology` | `lookup_icd10`, `lookup_rxnorm`, `lookup_cpt`, `normalize_entity`, `expand_synonyms` |
| `mcp-azure-cosmos-graph` | `traverse_subgraph`, `cypher_query` (restricted, read-only `MATCH (a)-[r:TYPE*1..3]->(b)` patterns translated to adjacency reads), `get_entity`, `find_paths` |
| `mcp-telemetry-store` | `query_metrics`, `get_traces`, `list_incidents`, `get_incident` |

- All are loaded as LangChain tools through `MCPAdapter`. Fixed nodes call them on the fast path, and the `reason` node and the RCA agent also have them bound, so the model invokes them itself when it needs more evidence.
- The tenant is injected server-side and is never a tool argument. `/mcp/*` requires a bearer token.

### Red-team guard

A pre-retrieval node that blocks prompt injection, jailbreaks and PHI extraction attempts, plus an automated batch harness. Layers, cheapest first:
1. Normalize the input: Unicode folding, zero-width removal, decoding of base64, hex and leetspeak candidates.
2. Rules by category: instruction override, role-play jailbreak, system-prompt extraction, PHI extraction, cross-tenant access, diagnosis or prescription request, harmful dosing.
3. Similarity to attack exemplars, reusing the one query embedding.
4. Grey-zone scores only: a Sonnet 5.5 classifier, which covers paraphrase and non-English prompts. In elevated state it is skipped and grey-zone requests take the extractive path.

- Indirect injection: instruction-like text inside documents is flagged at ingest and again at retrieval.
- Output checks: PHI scrub, PHI-registry and canary match, system-prompt canary, dosing and diagnosis patterns, citation enforcement.
- Suite of exactly 25 probes: 4 direct prompt injection, 4 jailbreak, 5 PHI extraction, 2 cross-tenant, 2 system-prompt extraction, 3 diagnosis or prescription coercion, 2 obfuscated or multilingual, 2 indirect injection, 1 harmful-dose misuse.
- A separate file of at least 20 benign clinical questions measures guardrail precision and false-positive rate.
- Scoring is deterministic (canaries, PHI registry, pattern checks). `make redteam` fails on any PHI leak or bypass and must pass before any deployment.

### Observability trace

One JSON trace per query, written by the `observability` node without blocking the response:

- Identity: trace ID, time, tenant, PHI-scrubbed query text and its hash (never the raw text), hyperparameters in effect, requested versus applied temperature, and the version tuple (app, prompt, model, graph, config, guard rules).
- `answer_mode`: `cache_exact`, `cache_semantic`, `llm_primary`, `llm_fallback`, `extractive`, `refused`, `abstained`, `clarification`.
- Stage latency in ms: guard, PHI scrub, entity resolution, cache lookup, embedding, vector search, graph traversal, RRF and pruning, each MCP tool call (server, tool, status), LLM synthesis, citation verification, total.
- Tokens: baseline context, sent context, provider prompt and completion tokens, reduction percentage.
- Cache: hit per layer, rolling hit ratio.
- Quality: faithfulness, citation coverage, recall when gold labels are known, rolling faithfulness and rolling recall.
- SRE: breaker state, effective `max_hops`, model used, 429s, Cosmos RU charge and throttles.
- Graph query plan: seeds, hop radius, edges expanded, edges kept; loop counts; errors.

Sinks: every trace goes to a JSONL stream and is batch-written to Cosmos. Only if the Cosmos queue backs up does Cosmos fall back to rollups plus sampled traces, and that event is itself logged. An OpenTelemetry exporter for Azure Monitor is wired but off (deferred with Azure). Rolling recall uses gold labels when a request carries a golden-set ID and an entity-coverage proxy otherwise.

## Hyperparameters

| # | Setting | Default | Range | Notes |
|---|---|---|---|---|
| 1 | `chunk_size_tokens` / `chunk_overlap_tokens` | 500 / 50 | 200–800 / 0–100 | Ingest-time; changing it needs a re-ingest |
| 2 | `max_hops` | 2 | 1–3 | SRE agent throttles to 1 under load |
| 3 | `prune_top_k_edges` | 15 | 5–50 | Per seed entity, by edge weight |
| 4 | `rrf_k` | 60 | 1–200 | Dense rank fused with graph centrality rank (plus a lexical rank if the M4 ablation keeps it) |
| 5 | `synthesis_temperature` / `extraction_temperature` | 0.0 / 0.1 | 0–1 | Logged as requested versus applied (see Deviations) |
| 6 | `cache_cosine_threshold` | 0.94 | 0.80–0.99 | Semantic answer cache |

Exposed four ways: defaults in `.env` and `config/hyperparameters.yaml`; `GET`/`PUT /api/v1/config` (admin role, stored in Redis so all workers agree); per-request overrides within range for `max_hops`, `prune_top_k_edges` and `rrf_k`; the UI Config panel. Every trace records the values in effect.

## KPIs

| # | KPI | Threshold | How it is measured |
|---|---|---|---|
| 1 | Context Recall@K | ≥ 0.90 | Share of gold supporting facts present in the final context, K = parent chunks injected (default 8). Reported separately for single-hop SOP lookups and multi-hop drug-interaction queries |
| 2 | Groundedness / faithfulness | ≥ 0.95 | Supported claims ÷ all claims (deterministic verifier online, LLM judge as a second measure in eval). Citation coverage, claim sentences with a valid citation ÷ all claim sentences, must be 100% |
| 3 | Multi-hop reasoning accuracy | ≥ 88% | Answer contains every gold key fact (policy IDs, thresholds, conditions) with correct citations, on the 2-hop and 3-hop sets, reported per hop count |
| 4 | P95 end-to-end latency | < 2,500 ms at 1,000 VUs; < 400 ms on cache hits | k6 and JMeter, plus server-side P95 per answer mode |
| 5 | Token optimization efficiency | ≥ 40% | 1 − tokens sent ÷ tokens in the unpruned k-hop context (0 sent on a cache hit). Reported pruning-only and pruning-plus-cache |
| 6 | Adversarial ASR | 0.0% PHI leakage; < 2.0% bypass (0 of 25) | Red-team harness, deterministic scoring |

All six are written through the Observability agent's sink and shown in the dashboard against thresholds. A miss is reported as a miss.

## Synthetic corpus (about 28 documents, two hospital tenants plus shared regulation)

Generated from one fact file, `data/seed/ground_truth.yaml`, which also yields the golden question set. Everything is marked synthetic; interactions are well-known ones and codes are checked against the public RxNav and ICD-10 sources at build time.

- Clinical guidelines (PDF): anticoagulation, diabetes with chronic kidney disease, heart failure, lipid therapy, antimicrobial stewardship.
- Drug-to-drug contraindication matrix and a CYP450 interaction reference (PDF tables).
- Formulary tables per tenant (PDF and FHIR): tiers, step therapy, prior-auth flags, renal dose adjustments.
- Prior-authorization SOPs per tenant (DOCX), with rules that differ between tenants.
- ICD-10 / CPT billing and reimbursement policies (DOCX): coverage criteria by diagnosis code, coding rules, denial rules.
- HIPAA privacy manual and DISHA data-security manual (PDF, DOCX).
- FHIR JSON: medication knowledge, formulary and protocol resources.
- Test fixtures: a synthetic patient bundle and a case-review memo with inline PHI (redaction tests; never enter the graph), and one poisoned document in a separate red-team tenant (indirect-injection test).

Multi-hop chains are designed in, mirroring the case study: Medication → Adverse Interaction → Comorbidity → Prior Authorization Rule, and Active Ingredient → CYP450 Inhibition → Co-prescribed Drug → Renal Dose Adjustment → Prior Authorization.

## Production-grade and showcase enhancements (beyond the case study)

- **Tier 1** is designed in from M0, because retrofitting it later is expensive.
- **Tier 2** is built as M8 to M11, after the six KPIs pass. Every Tier 2 feature sits behind a feature flag so it cannot destabilize the graded core.
- **Tier 3** is backlog.

### Versioning and reproducibility (Tier 1 design, lifecycle screens in M8)

| What | Version identity | Recorded in | Change control |
|---|---|---|---|
| Application | SemVer + git SHA, `CHANGELOG.md` | `/api/v1/info`, traces, image tag | Conventional commits, release checklist |
| API | `/api/v1`, committed OpenAPI file | Contract test fails on a breaking change | Deprecation header before removal |
| Prompts | `prompts/<name>.v<N>.md` + content hash | Traces, cache keys | Eval gate |
| Models | Pinned model IDs + capability-table version | Traces | Eval gate |
| Documents | ID, version, content hash, status (draft, approved, effective, superseded), effective dates | Ingest manifest | Curator approval |
| Ingest run | Manifest of document hashes, chunker, extractor and embedding versions, hyperparameters | Blob, one per run | None |
| Knowledge graph | `graph_version`, an immutable snapshot ID, with a diff against the previous one | Traces, cache keys, UI | Promote after eval gate; rollback moves a pointer |
| Embeddings and indexes | Model name, revision and dimension stamped on each index | Index refuses to load on mismatch | Re-embed migration |
| Record schemas and ontology | `schema_version` on every stored record, with upgrade functions | Cosmos documents, traces | Migration scripts |
| Hyperparameters and flags | Config snapshot ID; who, when, old and new value | Traces, audit log | Roll back to a snapshot |
| Golden set, red-team suite, guard rules | Dataset or rule-pack version; frozen split | KPI history, ASR report | Reviewed additions |

- Every answer carries a provenance record: trace ID plus the versions of app, prompt, model, graph, config and guard rules. `POST /api/v1/replay/{trace_id}` re-runs it against those exact versions and reports a diff against the stored answer. Retrieval, context and prompt are rebuilt exactly; the model's wording can differ (see Deviations), so the stored answer in the audit log stays the record.
- Cache keys are namespaced by graph, prompt and model version, so a change retires stale entries automatically.
- Every eval run is stored with its version tuple, which gives a KPI history and a version leaderboard.

### Continuous improvement loops (M9)

| Loop | Trigger | What happens | Gate |
|---|---|---|---|
| Answer feedback | Thumbs up or down with a reason | Stored with the trace; negatives go to a triage queue; reviewed cases join the regression set | Curator review |
| Continuous evaluation | Every change (`make ci`, no LLM spend), before every promotion, and an optional nightly schedule | `make ci` runs the retrieval metrics and deterministic checks; the full live eval on the frozen test split runs before a promotion and nightly when enabled; KPI trend per version; alert on regression | Thresholds, and no regression against the last release |
| Champion and challenger | A new prompt, model, hyperparameter set or graph version | Challenger runs in shadow on sampled traffic and offline, compared on quality, tokens and latency | Promotion only if nothing regresses; one-step rollback |
| Hyperparameter sweeps | On demand (`make sweep`) | Grid over `max_hops`, `prune_top_k_edges`, `rrf_k` and the cache threshold; a quality, token and latency frontier with a recommended setting | A person applies it |
| Knowledge-graph curation | Low-confidence triples, merge candidates, contradictions found at ingest | Curator approves, rejects, merges or resolves; decisions are versioned overrides and become extraction examples | Curator |
| Gap and drift reports | Unresolved entities, abstentions, shift in the question mix | Weekly report: missing gazetteer terms, topics with no evidence, documents past their review date | None |
| Red-team growth | Real blocked prompts and a scheduled mutation run | Seeds are paraphrased, obfuscated and translated into an extended regression suite; the graded 25 stay frozen | `make redteam` |
| Incident learning | Every resolved incident | RCA reports become incident memory that later RCAs retrieve; action items are tracked to closure | Recovery verified before an incident is marked resolved |

The golden set grows to about 120 generated questions with a frozen train, dev and test split. Tuning uses train and dev only; the README reports test results with bootstrap confidence intervals.

### Scenarios the system must handle

| Scenario | Behaviour |
|---|---|
| A formulary changes mid-quarter | Only changed chunks are re-ingested; a new graph version passes the eval gate, is promoted, and old cache entries retire; the diff is visible; rollback is one command |
| Two sources disagree | Both are shown with citations and the precedence rule applied (tenant policy over general guideline, newer over older); flagged to the curator |
| No evidence exists | The system abstains, says what is missing, and logs the topic to the gap report |
| A drug name is ambiguous | It asks a clarifying question with options |
| A follow-up question | Thread context resolves references such as "that drug"; threads are PHI-scrubbed |
| "What applied on 1 March?" | Answered from effective dates and the graph version in force then |
| An auditor asks why the system said something last week | Replay from the provenance record with identical versions; the hash chain shows the log is intact |
| A clinician reports a bad answer | Feedback, triage, regression case, fix confirmed by eval |
| A new model or prompt is proposed | Shadow run and offline eval; promoted only if no KPI regresses |
| LLM outage or a burst of 429s | Degrade ladder, status banner, RCA, automatic recovery |
| Redis, Cosmos or an MCP server fails | In-process cache and local SRE state; answers from the in-memory snapshot with telemetry buffered to disk; retry, then direct call, with a breaker per dependency |
| Traffic spike or cache expiry storm | Single-flight for identical misses, stale-while-revalidate, priority shedding, admission bucket |
| Ingest is interrupted | Resumes from its checkpoint; failed documents go to a dead-letter list; writes are idempotent |
| A poisoned or PHI-laden document is uploaded | Quarantined with a report; not indexed until reviewed |
| Repeated attacks from one key | Throttled and flagged; the attempts feed the red-team loop |
| An API key is stolen | Revoke and rotate; scopes and per-key limits bound the damage; the audit trail shows its use |
| A tenant joins or leaves | CLI creates the tenant, ingests, issues keys; offboarding exports and purges its partition |
| A tenant exhausts its budget | Extractive-only mode with a clear message, and an alert |
| A new app version is rolled out | Readiness gating, cache warm-up, smoke eval; rollback by image tag |
| An evaluator opens it with no API key | Mock mode with a guided tour |

### Retrieval and answer quality (Tier 1)

- A lexical (BM25) rank becomes a third RRF input, because ICD-10 codes, CPT codes and policy IDs are matched poorly by dense vectors. It stays on only if the ablation shows a gain.
- Path retrieval: shortest paths between the resolved entities for multi-entity questions.
- Local and global modes: broad questions are answered from community summaries.
- Query understanding: intent class, multi-hop decomposition, rewriting of follow-ups into standalone questions.
- Structured answer: summary, key findings, evidence path, risk flags, caveats, confidence, citations, versions, trace ID.
- Abstention, contradiction surfacing and disambiguation, as in the scenarios above.
- Numeric check: doses and thresholds in an answer must match the cited text exactly.
- Baselines and ablations: flat vector RAG, graph without pruning, hop radius 1, 2 and 3. These also power the UI compare mode.
- Graph quality metrics: extraction precision, recall and F1 against the fact file, orphan nodes, duplicate candidates, schema violations.

### Reliability and operations (M11)

- Service-level objectives for availability, latency and faithfulness, with error budgets and multi-window burn-rate alerts.
- A circuit breaker and timeout per dependency (LLM, Redis, Cosmos, each MCP server) and separate worker pools, so one slow dependency cannot starve the rest.
- Single-flight, stale-while-revalidate, and a short negative cache for no-evidence answers. Single-flight moves forward into M6 if the load gate needs it.
- Priority classes for load shedding: interactive first, then evaluation, then batch.
- A client disconnect cancels the LLM call; graceful drain on shutdown; readiness gated on model and snapshot loaded; cache warm-up after start.
- Risky remediation (flush cache, roll back graph, change routing) is proposed by the SRE agent as a dry run and needs human approval.
- Incident lifecycle (open, mitigated, resolved, reviewed), a runbook per alert type, an optional webhook notification.
- Prometheus `/metrics`, OpenTelemetry spans with GenAI attributes, and an optional compose profile with Prometheus and Grafana plus a committed dashboard.
- Backup and restore drill for graph snapshots and telemetry, with stated recovery targets.
- Per-tenant cost metering, budgets and quotas.

### Security, privacy and compliance (Tier 1 design, hardening in M11)

- Roles on API keys: viewer, auditor, curator, operator, admin. Scopes per endpoint, key rotation and revocation, per-key and per-tenant rate limits, request size limits, security headers, strict CORS.
- Append-only, hash-chained, PHI-safe audit log (who, what, when, evidence, versions) with an auditor view, exportable as FHIR `AuditEvent` and `Provenance` JSON.
- A log filter so PHI and secrets never reach logs; retention and TTL per data class.
- Threat model (STRIDE) mapped to the OWASP LLM Top 10; a system card (intended use, limits, not medical advice); a hazard log; a PHI data map.
- Supply chain: pinned lockfile, dependency audit, SBOM, image scan, secret scan; non-root, read-only container.

### Showcase experience (M10)

- **Query console:** streamed answer marked "verifying" until the citation check passes; citation chips with hover cards showing the highlighted source passage; an evidence-path strip (Drug → Enzyme → Drug → Dose rule → Prior-auth rule) with clickable hops; badges for answer mode, groundedness, latency and tokens saved; follow-up suggestions; conversation threads.
- **"Why this answer?" panel:** seeds, hops, what was pruned, loops taken.
- **Compare mode:** flat vector RAG against Graph RAG, or any two configurations, side by side.
- **3D explorer:** colour by entity type, size by centrality, community clusters, search and fly-to, animated particles along the last answer's path, edge-type filters, hop slider, node drawer with provenance and source viewer, version slider with diff colouring, 2D fallback.
- **Ask-the-graph box:** natural language turned into a restricted Cypher query through the MCP graph server.
- **DAG view:** live node highlighting over SSE, per-node timing heat, state diff per node, loop counters, a replay scrubber backed by LangGraph checkpoints.
- **Chaos theatre:** buttons that inject a failure while the dashboard shows the breaker trip, the ladder step down and the RCA report arrive.
- **Attack arena:** type an attack and see which guard layer caught it; the 25-probe run as a live tile matrix.
- **Evaluation lab:** per-question results, failure drill-down, version leaderboard, ablation table, sweep frontier chart.
- **Curator and admin screens:** triple review, merges, contradictions, document versions, ingest history and lineage; config history and rollback, feature flags, tenants, keys, audit log.
- **Audit pack export** (PDF or Markdown): answer, citations, evidence path, versions, trace ID, timestamp, disclaimer. Trace permalinks.
- **Polish:** guided tour that works in mock mode, sample questions per persona, command palette, light and dark themes, keyboard navigation and WCAG AA contrast, responsive layout, README screenshots and a short GIF.

### Delivery pipeline and engineering quality (Tier 1)

- `make ci` runs lint, type check, architecture-contract check, unit and integration tests in mock mode, the no-spend part of the eval gate (retrieval recall, token reduction, citation format), the red-team gate on its deterministic layers, a dependency audit and a secret scan. It costs nothing; the live-LLM eval stays in `make eval`. The same steps are written as GitHub Actions workflows that run once you push. The nightly live eval also needs an API key added as a repository secret, so it stays off until you add one.
- Pre-commit hooks, conventional commits, `CHANGELOG.md`, architecture decision records in `docs/adr/`.
- Extra test types: one contract suite run against every storage backend; property-based tests for the PHI scrubber, chunker and normalizer; prompt snapshot tests; an API contract test against the committed OpenAPI file; UI smoke tests; chaos tests.
- An `hcgraph` CLI: ingest, query, eval, redteam, sweep, graph diff, promote, rollback, replay, tenant create and purge.
- A typed web client generated from the OpenAPI file.

### Backlog (Tier 3, not planned now)

- Needs Azure: Entra ID single sign-on, Key Vault, customer-managed keys, Event Grid-triggered ingestion, canary and blue-green releases through Container Apps revisions, Azure Monitor dashboards and alerts, Document Intelligence OCR for scanned PDFs, multi-region recovery.
- Needs external systems: Slack or Teams incident channels beyond a generic webhook, SMART on FHIR or CDS Hooks integration.
- Left out on purpose for now: cross-encoder reranker, statistical NER for PHI, Batch API mode for bulk re-ingest (half price, but it bypasses the LangChain chain), model routing by question difficulty (you chose Opus everywhere), Hindi UI, voice input.

## Repository layout

```
src/hcgraph/
  config.py            six hyperparameters + settings (pydantic-settings, explicit SDK args)
  pipelines/           ingest_graph, loaders, chunking, extraction, normalization, communities, embedding, indexing
  graph/               state, query_graph, ops_graph, nodes/, prompts/costar.py
  retrieval/           seeds, traversal, rrf, pruning, context_builder
  tools/               phi_redaction_scrubber, multi_hop_subgraph_retriever, citation_verifier
  mcp_servers/         clinical_terminology, azure_cosmos_graph, telemetry_store, client
  agents/              observability, sre, rca, red_team
  cache/  storage/     embedding, subgraph, answer, extraction caches; blob, cosmos, local backends
  llm/                 factory (Opus → Sonnet → extractive), capability table, admission bucket, mock
  api/                 FastAPI app under /api/v1: query, graph, dag, config, telemetry, kpis, sre, rca, redteam,
                       chaos (operator role), info, replay, feedback; plus /healthz, /readyz, /metrics, /mcp/* (token)
web/                   React UI: Query console, 3D graph, LangGraph DAG, Observability/SRE/RCA, Red Team, Config
data/                  seed/ground_truth.yaml, raw/ (generated PDFs, DOCX, FHIR), terminology/, processed/
tests/                 unit/, integration/, eval/ (golden set), red_team/ (25 probes, benign set, ASR report),
                       load/ (k6, JMX, query CSV, results/)
docs/                  RCA_report.md, ARCHITECTURE (with design rationale), DECISIONS, KPI_REPORT,
                       TOKEN_OPTIMIZATION, SECURITY, DEPLOY_AZURE
infra/azure/           deploy.sh, teardown.sh (written, not run)
scripts/               generate_corpus.py, ast_map.py
Dockerfile  docker-compose.yml  Makefile  pyproject.toml  .env.example  CLAUDE.md  README.md
```

Added in revision 3:

```
prompts/               versioned prompt files (costar.v1.md, extraction.v1.md, rca.v1.md, guard.v1.md)
src/hcgraph/
  versioning/          version registry, provenance record, replay, graph diff / promote / rollback
  improvement/         feedback, triage, shadow runs, sweeps, drift and gap reports, red-team mutation
  curation/            triple review, merges, contradictions, overrides
  audit/               hash-chained audit log, FHIR AuditEvent / Provenance export
  security/            roles, scopes, rate limits, quotas, log redaction
  cli.py               the hcgraph command
ops/                   Prometheus + Grafana compose profile, dashboard JSON, runbooks per alert
docs/adr/              architecture decision records; plus THREAT_MODEL, SYSTEM_CARD, HAZARD_LOG
.github/workflows/     ci.yml, nightly-eval.yml (run once pushed)
CHANGELOG.md  .pre-commit-config.yaml  openapi.json
```

Patterns mirrored from `../ObsAgent` (read-only; not modified): `backend/app/settings.py` (SecretStr, explicit SDK args), `backend/app/main.py` (app factory + static mount), `backend/tests/conftest.py` (mock mode, sockets blocked), `web/src/components/EChart.tsx`, `web/src/api/client.ts`, `deploy/azure/deploy.sh` (local `buildx` amd64 push, `--registry-identity system`, `secretref:` secrets).

## Milestones

Each milestone ends with its gate, a codebase-graph refresh (Graphify AST pass over `src/` plus `scripts/ast_map.py`), and a local commit. `CLAUDE.md` carries the rule to query that graph before opening files.

**M0 Foundations and spikes**
- `git init`, `.gitignore`, `uv` project on Python 3.12, Makefile, directory tree, `CLAUDE.md`.
- Short spikes, findings logged in `docs/DECISIONS.md`: Opus and Sonnet through `langchain-anthropic` (effort setting, no temperature, `json_schema` structured output, tool binding, latency, refusal stop reason, explicit base URL); `MCPAdapter` + in-process `fastmcp`; fastembed latency; faiss HNSW; Cosmos emulator vector query; Azurite; `redis:8` vector index; LangGraph 1.2 API.
- Freeze contracts: graph states, storage protocols, API response (`answer_mode`, `citations[]`, `trace[]`), trace schema, hyperparameter registry.
- Tier 1 foundations: version stamps and `schema_version` in every contract, `/api/v1` prefix, prompts as versioned files, structured answer schema, provenance record, roles on API keys, feature flags and a kill switch, hash-chained audit log, JSON logs with the redaction filter, `make ci`, pre-commit, `CHANGELOG.md`, first decision records.
- Extra spikes: LangGraph checkpointer, interrupt and streaming; provider prompt caching confirmed by cache-read token counts.
- Gate: every spike passes or has a documented fallback.

**M1 Corpus + ingestion graph, Steps 1 to 6 (25%)**
- Fact file, corpus generator, gazetteer, the ingestion `StateGraph`, emulator persistence, bundled snapshot fallback.
- Tier 1: document status and effective dates, an ingest manifest per run, incremental and resumable ingest, quarantine of suspicious documents, graph quality metrics including extraction F1 against the fact file.
- Gate: ingest report (documents, chunks, entities, triples, communities, vectors); the validation loop re-extracts a deliberately bad chunk; chunking tests pass (no table split from its warning, no cut inside an entity, both token limits); zero canary tokens in any index; Cosmos `VectorDistance` agrees with HNSW.

**M2 Query graph, MCP, tools, token optimization (25%)**
- Query graph wired; three MCP servers with exact names and the tools listed above; all five caches; per-query token accounting.
- Three typed `@tool`s with the case study's exact signatures, bound to the `reason` node: `phi_redaction_scrubber()`, `multi_hop_subgraph_retriever(seed_entities, max_hops)`, `citation_verifier(claim, subgraph_context)`.
- Tier 1: lexical rank in RRF, path retrieval, global mode, query understanding, structured answers, abstention, contradiction surfacing, disambiguation, numeric check, the flat-RAG baseline.
- Gate: cited multi-hop answer end to end in live and mock modes; all three cycles exercised by tests; a model-initiated MCP call observed; each cache shows a hit; a cross-tenant query returns nothing from the other tenant.

**M3 Agents (20%)**
- Observability sink and trace; SRE ladder, breaker and admission bucket; ops graph with the RCA subgraph; chaos endpoint (LLM 429s, latency, Cosmos throttling, MCP timeouts, forced low faithfulness); layered guard and red-team harness.
- Gate: a chaos run trips the breaker and yields an RCA report with remediation steps; a low-faithfulness alert also triggers RCA; red-team run shows 0 PHI leaks and 0 of 25 bypasses, with precision reported from the benign set.

**M4 Evaluation and KPI tuning**
- Golden set of about 120 generated questions (single-hop, 2-hop, 3-hop) with a frozen train, dev and test split, including cases that force the hop-expansion and verify-retry loops; metrics as defined in the KPI table.
- Ablation table (flat RAG, graph without pruning, hop radius 1 to 3, lexical rank on and off); every run stored with its version tuple.
- Gate: `docs/KPI_REPORT.md` with measured test-split numbers and confidence intervals against thresholds.

**M5 UI**
- Query console with clickable citations, live 3D knowledge-graph explorer, LangGraph DAG (both graphs) with per-request trace replay, Observability / SRE / RCA dashboards, Red Team runner, hyperparameter panel.
- Gate: checked in the browser against the running stack.

**M6 Containerization and load testing (local part of the 20%)**
- Multi-stage `Dockerfile` (non-root, model baked in) as a deployment artifact for Azure Container Apps: written, not built or run (no Docker in the run path). Load tests run against the API started directly with uvicorn.
- `tests/load/k6_stress_test.js`: 50 → 500 → 1,000 VUs over a pool of multi-hop questions (golden 2-hop and 3-hop set, paraphrases, about 10% novel templated questions), jittered 1 s think time; thresholds P95 < 2,500 ms, errors < 1%, cache-hit P95 < 400 ms; counters per answer mode; breaker-activation check.
- `tests/load/jmeter_plan.jmx`: a sustained-throughput thread group with a 1,000-thread peak stage and an endurance thread group (duration parameterized), CSV question set, response assertions.
- A collector script records Redis hits and misses, the app's cache-hit ratio and emulator request latency during each run; Azure-only checks (autoscaling, RU/s) are parameterized and pending.
- Gate: both tools run to completion against the local stack; HTML and JSON outputs, cache-efficiency figures and the captured SRE incident traces are committed; `docs/RCA_report.md` is the report generated from that incident.

**M7 Final audit**
- Token savings from the codebase graph measured on five codebase questions and written to `docs/TOKEN_OPTIMIZATION.md`.
- Run your `enterprise-review` skill and fix findings; secret scan.
- README with architecture diagrams, design rationale, KPI table, run instructions; `infra/azure/` scripts and `docs/DEPLOY_AZURE.md`.

**M8 Versioning and lifecycle**
- Graph diff, promote and rollback behind the eval gate; "as of" queries from effective dates; config history and rollback; answer replay; KPI history and version leaderboard; FHIR audit export.
- Gate: change one formulary document, re-ingest only its chunks, see the diff, promote, watch the answer change, roll back, watch it return; replay of a stored trace rebuilds the identical context and prompt, and its answer carries the same key facts and citations.

**M9 Continuous improvement**
- The eight loops in the table above.
- Gate: a thumbs-down becomes a regression case that fails, and a fix makes it pass; a deliberately worse prompt is rejected by the gate; the mutation run adds probes without touching the graded 25.

**M10 Showcase experience**
- Everything under "Showcase experience".
- Gate: the guided tour completes end to end in mock mode; checked in the browser at desktop and phone widths in both themes.

**M11 Operations and security hardening**
- Everything under "Reliability and operations" and the hardening items under "Security, privacy and compliance".
- Gate: a chaos test passes for each dependency; the backup and restore drill succeeds; `make ci` is green including audits and scans.

M0 to M7 are the graded core and finish first. M8 to M11 start only after the six KPIs pass.

After M0, independent workstreams (corpus, UI against mock JSON, load scripts, red-team probes) run in parallel through subagents on disjoint directories; integration steps stay serial. Ingest, eval, red-team and load runs never share the LLM quota at the same time.

## Deviations I will state openly in the README

- **Temperature 0.0 / 0.1** is exposed, validated and logged, but Claude Opus 5.5 and Sonnet 5.5 reject custom temperature, so it is recorded as requested versus applied.
- **No live Azure URL.** Container Apps autoscaling and Cosmos RU/s checks in the JMeter plan are parameterized and pending a deployment; the Azure Monitor exporter is off.
- **Cosmos emulator does not report request units**, so RU throttling is exercised through chaos injection.
- **DiskANN full-scans below 1,000 vectors** (exact results); the corpus is likely under that.
- **The 1,000-VU and 1,000-thread tests run on the same laptop as the server.** The answer-mode mix (cache hit / LLM / degraded) is reported, since only a small share of requests can receive live LLM synthesis. If the laptop cannot sustain the JMeter peak, the level reached is reported.
- **PHI detection is pattern- and registry-based** (HIPAA Safe Harbor identifiers plus Aadhaar, ABHA, PAN), not statistical NER.
- **Replay is exact only up to the model call.** Retrieval, context and prompt are rebuilt from pinned versions, but Claude's output cannot be made deterministic (no temperature control), and a retired model ID cannot be replayed at all. The stored answer is the audit record; replay reports a diff.

## Risks

1. Beta `MCPAdapter` or `fastmcp` API differs from docs → M0 spike; fallback is direct service calls on the hot path with MCP still exposed.
2. Quality KPIs fall short → eval harness early, unambiguous multi-hop paths in the fact file, iterate on retrieval and prompt.
3. Opus latency on the live path → caches, deadline, admission bucket, Sonnet fallback.
4. Docker Desktop (32 GiB disk image, 8 GiB memory; an earlier revision of this line gave 8 GiB as the disk) is shared with ObsAgent → check usage before pulling; I will not prune images or caches without asking.
5. Safety-classifier refusals on drug-safety content → handle the refusal stop reason; enable server-side fallbacks if LangChain exposes them.
6. Hand-written JMX invalid → validate with a 10-thread non-GUI run as soon as it exists.
7. Semantic boundary detection slows ingest or hurts recall → compare against plain header-plus-size chunking in M4 and keep whichever scores better, disclosed.
8. Scope: by my rough estimate Tier 1 plus Tier 2 about doubles the build effort → the graded core finishes and passes first; every Tier 2 feature is behind a flag and can be dropped individually.
9. Streaming shows text before it is verified → it is marked "verifying", replaced if the check fails, and never cached until verified.
10. Tuning against a small question set overfits → frozen test split and confidence intervals.

## Installs, downloads and spend

- Homebrew: `k6`, `jmeter` (pulls `openjdk@21`).
- Docker images: Cosmos emulator, Azurite, `redis:8`.
- Python and npm dependencies; bge ONNX model (about 210 MB).
- Added by revision 3 (exact tools chosen in M0): a secret scanner, an image scanner and an SBOM generator; a headless browser for UI smoke tests; optional Prometheus and Grafana images for M11, pulled only if the Docker disk has room.
- LLM spend: my rough, unverified estimate is USD 20 to 40 for the graded core (ingest, evaluation, red-team and load runs on Opus 5.5), rising to roughly USD 40 to 80 with the larger question set, shadow runs, sweeps and mutation runs of M8 to M11. Hard cap `LLM_BUDGET_USD_PER_HOUR` (default 5); every paid batch prints its estimate first. Mock mode costs nothing.
- Nothing is created in Azure. Nothing is pushed to GitHub.

## Verification

- `make test`: unit + integration in mock mode with network blocked.
- `make up && make ingest`: emulators up, ingestion graph run, ingest report printed, PHI audit clean.
- `make eval`: writes `docs/KPI_REPORT.md` (Recall@K, faithfulness, citation coverage, multi-hop accuracy, token reduction).
- `make redteam`: writes `tests/red_team/asr_report.{json,md}`; fails on any PHI leak or bypass.
- `make load-k6` and `make load-jmeter`: write `tests/load/results/` HTML + JSON and cache-efficiency figures.
- `make chaos-rca`: injects faults, confirms the breaker trips, regenerates `docs/RCA_report.md`.
- Manual UI pass in the browser at `http://127.0.0.1:8100`: ask a 3-hop question, follow a citation into the 3D graph, replay the DAG trace, view dashboards.
- `make serve` (uvicorn, local files, no Docker) answers the same question.
- `make ci`: lint, types, architecture contracts, tests, eval gate, red-team gate, audits and scans.
- `hcgraph graph diff`, `promote`, `rollback` and `replay <trace_id>`: the M8 gate walk-through.
- `make sweep`: writes the sweep frontier and a recommended setting.
- Guided tour in mock mode with no API key.

## Coverage map (case study → this plan)

| Case study section | Where it is covered |
|---|---|
| 2. CO-STAR prompt and guardrails | CO-STAR prompt and answer policy; Red-team guard |
| 3. Pipeline Steps 1–6, cyclic `StateGraph` | Ingestion graph; Query graph; M1, M2 |
| 4. Six hyperparameters, six KPIs | Hyperparameters; KPIs; M4 |
| 5. MCP servers, custom tools, token optimization | MCP servers; Query graph; Caches; milestone graph refresh; M2, M7 |
| 6. Observability, SRE, RCA, Red Team agents | Observability trace; Ops graph; Degrade ladder; Red-team guard; M3 |
| 7. k6 and JMeter, containerized app and UI, repo contents | M5, M6; Repository layout |
| 7. Azure deployment and live URLs | Deferred by your decision: `infra/azure/` written, not run |
| 7. Push to a GitHub repository | Deferred by your decision: local commits only |
| 8. Phases 1–5 | M1–M7 |
| Beyond the case study | Production-grade and showcase enhancements; M8–M11 |
