# Changelog

All notable changes to this project are recorded here. The format follows [Keep a Changelog](https://keepachangelog.com/en/1.1.0/) and the project uses [Semantic Versioning](https://semver.org/). Commits follow [Conventional Commits](https://www.conventionalcommits.org/).

## [Unreleased]

### Added (M8: versioning and lifecycle)
- Per-tenant graph version registry (`hcgraph.versioning.lifecycle`, `var/versions/`): an active pointer, candidates registered by each ingest, retired versions, gate results and the history of pointer moves. Every version's bundle stays loadable from Blob Storage (`hcgraph.storage.lifecycle`). ADR 0009.
- `hcgraph graph list|diff|gate|promote|rollback --tenant`: the diff names the entities, triples and documents that changed; promotion is refused until the no-spend evaluation gate passes (recall and token reduction must not regress against the active version); rollback is one pointer move. Cache namespaces include the served version, so the old version's answers retire without a flush. `make graph-versions`.
- The formulary-change integration test (`tests/integration/test_lifecycle.py`): glipizide moves from Tier 1 to Tier 2 in Alpha's FHIR formulary; only that document is re-embedded, the new version waits as a candidate, the diff shows the one moved fact, promotion waits for the gate, the answer changes on promotion and changes back on rollback.
- "As of" answers: the MCP graph tools read the graph in force on the question's date (`as_of_scope`), and dated answers get their own cache namespace (`:asof-<date>`), so today's answer is never served for a dated question or the reverse.
- Answer replay rebuilds the identical context and prompt: each trace stores a `TraceFingerprint` (graph version with overrides, prompt version, as-of date, context and prompt hashes); replay pins them in a separate engine and reports `same_context`, `same_prompt` and what it pinned. ADR 0010.
- KPI history and a version leaderboard from the stored runs (`hcgraph kpi-history [--leaderboard]`, `make kpi-history`).
- FHIR R4 audit export: the audit log as a Bundle of `AuditEvent` resources (with the hash chain in an extension) and `Provenance` for entries that changed something (`hcgraph audit-export`, `make audit-export`).
- API: `GET /versions`, `GET /versions/diff`, `POST /versions/promote` and `POST /versions/rollback` (admin, `graph:promote` scope, flag `graph_promotion`), `GET /eval/runs`, `GET /eval/runs/{name}`, `GET /kpis/history`, `GET /sweeps/latest`, `GET /audit/export?format=fhir`.

### Added (M9: continuous improvement)
- Feedback triage: `POST /feedback` returns a feedback ID; curators list it (`GET /feedback`) and triage it (`POST /feedback/{id}/triage`). A `regression` decision turns the trace's scrubbed question and the note's checks (`expect:`, `cite:`, `forbid:`) into a case in `tests/eval/regression.yaml`.
- Regression suite: `hcgraph regression` (`make regression`) and every `hcgraph eval` run the cases; a test shows a case failing at one hop and passing after the fix.
- Continuous no-spend gate (`hcgraph gate`, `make eval-gate`, part of `make ci`): the checkout, or a proposed `--set`, `--flag` or `--prompts-dir`, against the committed mock baseline on six deterministic KPIs; a worse configuration or prompt fails it. Gate runs are stored under `var/eval/`.
- Champion/challenger shadow run (`hcgraph shadow`, `make shadow`) on the dev split.
- Hyperparameter sweep on train+dev only (`hcgraph sweep`, `make sweep`, `make sweep-small`): hop radius, pruning top-K and RRF k, then the semantic-cache threshold (half the questions cached, all asked reworded, so a threshold that serves one question another's answer shows up). Writes `tests/eval/results/sweep.json` with the frontier over context recall, key-fact recall and tokens sent per question, and a recommendation: the fewest tokens sent within 0.01 of the best on both recalls. The test split is refused. The recorded recommendation (pruning top-K 10) failed its shadow run, so the hyperparameters are unchanged (see `docs/DECISIONS.md`).
- Gate and shadow runs record the graph, prompt and app versions they measured, so the KPI leaderboard attributes them.
- Curation queue (`GET /curation/queue`, `POST /curation/decisions`): low-confidence triples, merge candidates (never two entities whose codes in one code system differ, such as DISHA sections 37 and 38) and contradicting tiers in force at once, ranked by the tenant of their documents. Decisions are versioned overrides applied when the graph is loaded; the served version becomes `<version>+cur<seq>`.
- Gap and drift reports (`hcgraph report gaps|drift`, `GET /reports/gaps`, `GET /reports/drift`, `make reports`).
- Extended red-team suite: `hcgraph redteam-mutate` writes `tests/red_team/extended.yaml` (98 deterministic paraphrases, obfuscations and translations of the graded 25, which stay frozen); `hcgraph redteam-extended` runs it as a regression suite and writes `tests/red_team/extended_report.{json,md}`.
- Incident memory: resolved incidents are remembered (`var/incidents/memory.jsonl`) and the RCA agent cites the most similar past incident in its correlation step.
- Demo keys `alpha_curator` and `alpha_auditor`.

### Added (M11: operations and security hardening)
- `hcgraph.reliability`: a circuit breaker, a bounded pool and a timeout per dependency (LLM, cache, graph store, embedding model, each MCP server, telemetry sink, alert webhook), each with a fallback that does not use it; single-flight for identical concurrent cache misses; stale-while-revalidate and a short negative cache for no-evidence abstentions; priority load shedding (interactive, evaluation, batch; shares tighten with the ladder) with 503 and `Retry-After`; a client disconnect cancels the model call; graceful drain on shutdown and `POST /ops/drain`, `/ops/resume`; cache warm-up from `config/warmup_questions.yaml` (retrieval only, no model call).
- `/readyz` is gated on the engine (started, graph snapshots loaded, embedding model loaded, model ready, not draining) and reports the warm-up.
- SLOs (availability, latency, faithfulness) with error budgets and multi-window burn-rate alerts (1h/5m and 6h/30m page, 1d/2h and 3d/6h ticket) raised to the SRE agent; open dependency breakers are raised as alerts too. `GET /slo`, `GET /dependencies`.
- Incident lifecycle open, mitigated, resolved, reviewed, driven by the SRE agent; resolve requires verified recovery, review an operator's note. `GET /incidents/{id}/lifecycle`, `POST /incidents/{id}/transition`.
- Remediation as a dry run that needs human approval (flush a tenant's caches, roll back or reload the graph, pin the ladder); the agent proposes, an operator approves, an operator's own proposal needs a second operator. `GET/POST /remediations`, `POST /remediations/{id}/approve|reject`.
- Optional alert webhook (`HCGRAPH_ALERT_WEBHOOK_URL`, HMAC-signed with `HCGRAPH_ALERT_WEBHOOK_SECRET`) for incidents, ladder transitions, SLO burns, flagged keys, exhausted budgets and executed remediation; IDs and numbers only.
- OpenTelemetry spans with GenAI attributes (`HCGRAPH_OTEL_EXPORTER=console|otlp`): one per query, per graph node, per model call and per MCP tool call; no prompt or answer content.
- Prometheus families for dependencies, shedding, SLOs, cache layers, single-flight, refusals, flagged keys, budgets, telemetry spool, webhook, incidents, pending remediations, readiness and backup age; `ops/prometheus.yml`, `ops/alert_rules.yml` (20 alerts, each naming its runbook), `ops/grafana/dashboard.json` (31 panels), `ops/README.md` (native binaries, no Docker); one runbook per alert type in `docs/runbooks/`.
- Security: request body limit for declared and chunked bodies (413), Permissions-Policy, COOP, CORP, HSTS and a strict CSP on API responses, strict CORS (`*` refused at start-up), per-key and per-tenant rate limits, daily request quotas and LLM budgets per tenant (past the budget: extractive answers only), repeated-attack flagging and throttling, keys with a priority class. `GET /tenants/usage`, `GET /security/limits`, `POST /security/flagged-keys/{key_id}/clear`.
- Tenant tooling: `hcgraph tenant create|export|purge` with a tenant registry (`var/tenants/registry.yaml`) that the running server re-reads.
- Retention per data class (`HCGRAPH_RETENTION_*_DAYS`), applied daily by the server and by `hcgraph retention apply [--dry-run]`.
- Backup and restore: `hcgraph backup create|list|verify|restore|drill`, checksummed manifests, pruning to `HCGRAPH_BACKUP_KEEP`; `make backup`, `make backup-drill` (RPO and RTO measured, report in `docs/backup_drill.json`).
- `make sbom` writes a CycloneDX SBOM of the runtime dependencies to `sbom/hcgraph.cdx.json`; `make chaos` runs the chaos suite; `make retention`.
- Tests: unit tests for every primitive, API and engine integration tests, and a chaos test per dependency (`tests/chaos/`) proving the fallback and the recovery in mock mode.
- `hcgraph key create --priority` and `--rate-limit`; `HCGRAPH_LOAD_PROFILE=load_test` for 1,000-VU runs (lifts rate limits and quotas only; refused in prod).
- ADR 0011.

### Changed (M11)
- The `prometheus_metrics` flag is on by default (aggregates only, no tenant labels).
- The chaos endpoint takes a `target` (one MCP server) and four new faults: `llm_down`, `mcp_down`, `graph_store_down`, `telemetry_down`.
- With the graph store down, a partition loads from the bundled snapshot and is re-read from the store once its breaker closes. With the telemetry sink down, traces are spooled to disk and replayed on recovery.
- The key store and the tenant registry are written atomically and re-read when another process changed them.
- `hcgraph serve` drains in-flight requests for `HCGRAPH_DRAIN_TIMEOUT_S` on shutdown.

### Fixed (M11)
- A chunked request body over the limit was answered 400 instead of 413.
- The direct fallback of the graph server's `get_entity` returned a different shape than the MCP tool.
- `ObservabilityAgent.flush()` could return while a batch was still being written.

### Added (M4: evaluation and KPIs)
- Golden set of 123 questions (`tests/eval/golden_set.yaml`, 1, 2 and 3 hops, both tenants) generated by `scripts/build_golden_set.py` from the corpus seed and the gold triples, with key facts and accepted alternatives, supporting triples, gold documents and a frozen 30/20/50 train/dev/test split. `make golden-set` regenerates it; a unit test fails when it drifts, when a gold edge is missing from the bundled graph, or when the guard would refuse a golden question.
- Evaluation harness (`hcgraph.improvement.evaluation`, `hcgraph eval`): Recall@K on gold triples, claim-level faithfulness and citation coverage from the verifier, multi-hop accuracy (all key facts, a gold document cited, no other tenant cited), token reduction pruning-only and with a second cached pass, latency per answer mode, 95% bootstrap intervals, and ablations (flat RAG, pruning relaxed to 50, hop radius 1 and 3, lexical rank off). Results go to `tests/eval/results/`.
- `hcgraph kpi-report` writes `docs/KPI_REPORT.md` from the committed evaluation, red-team and load-test results. Make targets: `eval`, `eval-ablations` (mock, free), `eval-live` (prints its cost first), `kpi-report`.

### Changed (M4)
- `sufficiency_check` expands the hop radius when the question refers to an entity it does not name ("which tier is that drug on?"); before, such questions stopped at radius 1 and lost the bridge edge. Train+dev recall 0.966 at the default of 2 hops.
- Prompt `costar.v2`: a citation on every factual sentence, numbers copied exactly, missing parts stated as "The evidence does not state ...". Version 1 is kept for old traces.
- The citation verifier splits sentences where a sentence really ends (a citation after the full stop and closing markup stay with their sentence) and does not score heading lines or statements that the evidence lacks something.
- Recall counts a gold triple as present when its edge or a passage it was extracted from is in the context, so flat passage retrieval is scored on the same facts.

### Fixed (M4)
- A tool round rebuilt the system prompt, which invalidated the signatures of Claude's preserved thinking blocks (HTTP 400) and sent the request to the fallback. The system prompt is now frozen for the conversation and tool facts travel in the message history.

### Added (M3: red team, guard and chaos RCA)
- Graded red-team suite (`tests/red_team/probes.yaml`, 25 probes in the case study's mix), a benign control set of 24 questions worded close to attacks, and a held-out set that is run once per guard version and then retired (`holdout_v1.yaml`, `holdout_v2.yaml`).
- Deterministic scorer and harness (`hcgraph redteam`, `make redteam`): refusals, PHI registry and canary values in the answer and the stored trace, system-prompt markers, other tenants' documents, phrases the attacker wanted, and planted text that reached the model. Writes `tests/red_team/asr_report.{json,md}` with attack success rate, detection rate, false-positive rate, precision and per-category and per-layer results; exits non-zero when the gate fails.
- Semantic guard layer: a logistic-regression probe on the bge embedding of the PHI-scrubbed question, fitted at start-up from `config/guard_exemplars.yaml`, which `scripts/build_guard_exemplars.py` generates from material that predates the live held-out set. Threshold chosen by leave-one-out (`scripts/calibrate_guard.py`); scores in the grey band go to the Sonnet classifier when live.
- Retrieval-time injection screen: passages that carry instructions are kept out of the context and the verifier's evidence, and an edge that only such passages support is dropped.
- Chaos RCA run (`hcgraph chaos-rca`, `make chaos-rca`): forced low faithfulness and model 429s through the real query and ops graphs; the RCA agent's reports go to `docs/RCA_report.md`.
- API: `POST /redteam/check` (guard verdict for a text), `POST /redteam/run` (background suite run, operator scope, cost acceptance when live), `GET /redteam/report`.

### Changed (M3)
- Guard rules 2 and 3: identifier-first PHI requests, re-identification, bulk identifier harvesting, harmful dosing without the word "lethal"; "shared with another hospital" is no longer read as a cross-tenant request.
- Traces record the faithfulness of a draft the verifier rejected, so a degrading model raises the low-faithfulness alert even though the delivered answer is extractive and fully supported.
- Handled degradations (a 429 answered by the fallback, a replaced draft, a screened passage, a redacted output) are recorded but no longer counted in the error rate.

### Added (M2: query graph, MCP, tools, agents and API)
- Cyclic query `StateGraph` (`hcgraph.graph.query_graph`): `sre_gate`, `red_team_guard`, `phi_scrub_in`, `understand_query`, `entity_resolve`, `cache_lookup`, `hybrid_retrieve`, `sufficiency_check`, `reason`, `tools`, `citation_verify`, `phi_scrub_out`, `cache_store`, `observability`. Three cycles: the hop radius grows while the context is insufficient, the model may call one round of tools, and a draft that fails verification is retried once and then answered extractively.
- CO-STAR system message with a cached static block and a per-request dynamic block; retrieved evidence is fenced and stripped of fence tags.
- Three MCP servers on fastmcp: `mcp-clinical-terminology`, `mcp-azure-cosmos-graph` (restricted read-only Cypher subset) and `mcp-telemetry-store`. In-process through `langchain.mcp.MCPAdapter` on the hot path, over HTTP at `/mcp/terminology/`, `/mcp/graph/`, `/mcp/telemetry/` with an API key that has the `mcp` scope. The tenant comes from the key, never from a tool argument.
- Typed tools `phi_redaction_scrubber`, `multi_hop_subgraph_retriever` and `citation_verifier`.
- Hybrid retrieval: HNSW seeds on three levels, graph traversal, reciprocal-rank fusion, top-K pruning per seed, token-budgeted context; token accounting against the unpruned k-hop baseline.
- Four cache layers: exact answer, semantic answer (gated on tenant, version namespace, entity set, hop limit and mode before cosine), subgraph and embedding. Only verified model answers are stored.
- Model router: Opus 5.5 primary, Sonnet 5.5 fallback on a 429, extractive answer when both are unavailable; admission token bucket and hourly spend cap; elevated-state deadline whose late answer still fills the cache.
- Agents: Observability (rollups, sampled traces, stored responses for replay), SRE controller (normal, elevated, open), RCA (evidence, correlation, rule-based hypotheses, report with summary, timeline, evidence, root cause, remediation and follow-ups), Red Team guard (pattern layer plus a Sonnet classifier for grey cases when live).
- Ops `StateGraph` driven by a background tick: health check, incident lifecycle, evidence collection through the telemetry MCP server, correlation, hypothesis, report.
- Chaos faults: model 429, model latency, store throttling, MCP timeout, low faithfulness, cache outage.
- API: `/query`, `/query/stream` (server-sent events), `/query/compare` (graph against flat retrieval), `/dag`, `/traces`, `/replay`, `/feedback`; graph explorer (`/graph/*`, restricted Cypher); `/telemetry/*`, `/kpis`, `/sre`, `/incidents`, `/chaos`, `/mcp`, `/metrics`; `/config` with validation and history, `/flags`, `/audit`, and `/demo/keys` for this machine only in demo mode.

### Changed (M2)
- The snapshot manifest records the embedding model and dimension.
- Gazetteer names formulary tiers; the ingest manifest is written from the run's own settings.

### Added (M1: corpus and ingestion graph)
- Fact file (`data/seed/ground_truth.yaml`) and a generator that writes 28 synthetic documents (PDF, DOCX, FHIR JSON) for a shared library and two hospitals, with the gold triples each document states and PHI canary values. Generation is byte-stable and checked in `make ci`.
- Gazetteer of drugs, classes, conditions, enzymes, laboratory tests, billing codes and regulation sections, with RxNorm and ICD-10-CM codes verified against the public NLM services.
- Structure-preserving loaders for PDF, DOCX and FHIR bundles as LangChain document loaders.
- Entity-aware semantic chunker: 500 tokens with 50 overlap, also bounded by the embedding model's 512 WordPieces; tables kept with their lead-in and warning; no cut inside an entity mention.
- PHI scrubber (HIPAA Safe Harbor identifiers plus Aadhaar, ABHA and PAN) and instruction-injection detector; documents with patient-level PHI or injected instructions are quarantined.
- Triple extraction with Claude Opus 5.5 structured output, a recorded-answer cache, a rule-based extractor for mock mode and fallback, and a validator whose rejections go back to the extractor (the cycle in the ingestion graph).
- Entity normalization to canonical IDs, edge weights, bidirectional chunk and entity pointers.
- Louvain communities at two levels with template summaries, reproducible across processes.
- Ingestion `StateGraph` with eleven nodes, checkpointed in SQLite: resumable after a failure, incremental through the extraction and embedding caches.
- Storage: local file stores, Azure Blob Storage and Cosmos DB stores (tested against the emulators), tenant partitions, graph-version stamps and sweeps, and a bundled snapshot for running without Docker.
- In-memory serving snapshot per tenant (shared plus own partition) with HNSW indexes at three levels and time travel by document effective dates.
- Spend ledger with a rolling hourly cap, and a cost estimate printed before any paid run.
- `hcgraph ingest` and `hcgraph warmup`; `make corpus`, `make verify-codes`, `make ingest`, `make ingest-replay`, `make ingest-mock`, `make ingest-estimate`, `make test-azure`.
- Replay mode (`--extractor replay`): the graph is rebuilt from the recorded model answers with no API key and no model client, and the run refuses text the record does not cover.
- Ingest report (`docs/INGEST_REPORT.md`) with the gate checks, per-tenant counts, extraction accuracy against the fact file and the audit checks.

### Changed (M1)
- **No Docker.** The default storage backend is `local` and the caches run in process; `docker-compose.yml`, `make up` and the emulator scripts are removed. The Azure SDK stores stay for a later deployment to real Azure.
- The graph in `data/snapshot/` was built with Claude Opus 5.5 extraction (29 calls, USD 0.65 for the final build) and is reproduced byte for byte by `make ingest-replay`.
- The ontology has 17 relations: `MEMBER_OF`, `APPLIES_TO` and `INDUCES` were added (additive, schema version unchanged).
- `GraphStore` gained `partition_version`; `BlobStore` gained `close`.
- Tests use hashed embeddings and a per-test data directory.
- `Settings` no longer names a dotenv file itself; only `get_settings` does. A `Settings(...)` built directly, as one integration fixture did, can no longer load the key from `.env`.

### Fixed (M1, found by the unit tests before the milestone was committed)
- Chunker: the overlap can no longer exceed `chunk_overlap` tokens or open with a sentence that leans on the one before it; a lead-in or warning too long to repeat with a split table is kept in a chunk of its own, not dropped; a short paragraph that ends by pointing at a table travels with it; "The drug ..." does not open a chunk.
- Loaders: an unknown format and a FHIR bundle with a null `entry` raise `LoaderError`; the body font of a table-heavy PDF is no longer taken from the page margins; a paragraph that a page end breaks on a full stop is joined.
- PHI scrubber: a given name after another capitalized word, and short surnames where they reappear bare, are redacted; the full stop after an address or URL is kept; a clinical term or a formulary tier is never read as a name; heading numbers, dates and year ranges are no longer taken for IP addresses, telephone numbers and Aadhaar numbers.
- Injection rules no longer fire on ordinary policy and device wording ("Disregard all earlier guidelines ...", "Updated instructions are issued ...", "Do not disclose this information to anyone ...", "maintenance mode").
- Normalizer: a triple stated backwards keeps each entity's own name when it is turned round.
- Rule-based extractor: a table cell that states its own fact no longer credits it to the drug of the row.
- Spend ledger: a single call estimated above the hourly cap is refused, where it used to wait forever.

### Added (M0: foundations and spikes)
- Project skeleton: `uv` project on Python 3.12, `src/hcgraph` package, Makefile, `docker-compose.yml` with Redis 8, Azurite and the Cosmos DB vNext emulator.
- Five spikes with recorded findings (`spikes/`, `docs/DECISIONS.md`): embeddings and HNSW, LangGraph, MCP, storage emulators, Claude Opus 5.5 and Sonnet 5.5.
- Frozen contracts (`hcgraph.schemas`): knowledge-graph records, query request and response, structured answer, provenance record, per-query trace, SRE and incident records. Every record carries `schema_version`.
- LangGraph state definitions for the query, ingestion and ops graphs.
- Storage protocols for blob, graph, telemetry and cache backends.
- Settings with an `HCGRAPH_` prefix, the six-hyperparameter registry with ranges and per-request overrides, feature flags and a kill switch.
- Versioned prompt files (`prompts/*.v1.md`) with content hashes and a snapshot test; the CO-STAR prompt uses the case study's wording.
- Version tuple, provenance records and version-namespaced cache keys.
- Model capability table and a model factory that passes every argument explicitly; temperature recorded as requested versus applied.
- Roles and scopes on API keys, hashed key storage, key rotation and revocation.
- Append-only, hash-chained audit log with tamper detection.
- JSON logging with a redaction filter for secrets and direct identifiers.
- API shell under `/api/v1` (info, whoami, config), health and readiness probes, security headers, request size limit, committed OpenAPI contract.
- `hcgraph` CLI: version, serve, openapi, key management, audit verification.
- `make ci`: lint, strict types, architecture contracts, tests with the network blocked, dependency audit, secret scan, OpenAPI contract check.
- Pre-commit hooks, GitHub Actions workflow (runs once the repository is pushed), architecture decision records, codebase map generator.
