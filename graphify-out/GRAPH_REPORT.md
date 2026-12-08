# Graph Report - Healthcare_Graph_Hackathon  (2026-12-09)

## Corpus Check
- 443 files · ~718,999 words
- Verdict: corpus is large enough that graph structure adds value.
- Unclassified: 33 file(s) not represented in the graph (top: .jsonl 9, (none) 7, .gz 4)

## Summary
- 7327 nodes · 20834 edges · 353 communities (312 shown, 41 thin omitted)
- Extraction: 88% EXTRACTED · 12% INFERRED · 0% AMBIGUOUS · INFERRED: 2436 edges (avg confidence: 0.91)
- Token cost: 0 input · 0 output

## Graph Freshness
- Built from commit: `04374ba9`
- Run `git rev-parse HEAD` and compare to check if the graph is stale.
- Run `graphify update .` after code changes (no API cost).

## Community Hubs (Navigation)
- Decisions and spike findings
- Plan: Healthcare Graph RAG platform (PwC hackathon case study), local-first build
- query_graph.py
- engine.py
- Admin.tsx
- Block
- s03_mcp.py
- session.tsx
- test_loaders.py
- llm/factory.py
- ci.yml
- s02_langgraph.py
- create_app
- AnswerDraft
- asyncio
- pytest
- Plot
- Seed
- test_api.py
- test_ingest.py
- Chunk
- ApiKeyStore
- costar.py
- gremlin.py
- Codebase map
- test_api_routes.py
- _gazetteer
- Dependency
- pathlib
- hooks
- AnswerCard.tsx
- keys
- Hazard log
- ui.tsx
- costar.v1.md
- test_communities.py
- summarize.py
- extraction.v1.md
- [Unreleased]
- guard.v1.md
- EntityAwareSemanticSplitter
- test_reliability.py
- hcgraph
- Any
- QueryConsole.tsx
- writers.py
- GraphStore
- test_answer_streaming.py
- build_ops_graph
- CosmosGraphStore
- test_extraction.py
- test_chunking.py
- GraphExplorer.tsx
- CachedEmbeddings
- Guard
- AzureBlobStore
- PartitionRecords
- evaluation.py
- gazetteer.py
- test_storage_contract.py
- checkpoints.py
- test_quality.py
- Operations.tsx
- extraction.py
- backup.py
- test_normalization.py
- SpendLedger
- SloTracker
- RuleBasedExtractor
- ingest.py
- routes_lifecycle.py
- BlobStore
- .answer
- test_phi_injection.py
- CurationOverride
- operations/tenants.py
- drugs
- MockChatModel
- routes_reliability.py
- SreController
- routes_graph.py
- raw/manifest.json
- IncidentMemory
- AuditLog
- GraphSnapshot
- TenantMeter
- Gazetteer
- k6_stress_test.js
- LocalGraphStore
- tenants
- McpHub
- QueryEngine
- load_hyperparameters
- gate.py
- interactions
- load_golden
- FaultKind
- test_engine_operations.py
- AppState
- build_ingest_graph
- lifecycle_cli.py
- extraction.v2.md
- cyp1a2
- cyp2c19
- cyp2c8
- cyp2c9
- cyp2d6
- cyp3a4
- oatp1b1
- pgp
- 0002: Opus 5.5 primary, Sonnet 5.5 fallback, temperature as requested versus applied
- 0003: Serve from an in-memory snapshot; Cosmos DB is the durable store
- 2. Ingestion graph
- ._upsert_embedded
- enzymes
- test_a_disconnected_client_cancels_its_work
- counts
- s04_storage.py
- VersionRegistry
- .classify_grey
- app.py
- build_query_paths
- Ingest report
- run_redteam
- 0005: Everything that can change an answer carries a version
- 0007: One partition per tenant, and the shared library is one more partition
- 0008: The model's extraction answers are recorded and committed
- QueryCaches
- current_tenant
- test_api_hardening.py
- queue.py
- RedisCache
- InProcessCache
- find_phi
- cypher.py
- GraphService
- deploy.sh script
- RCA inc-20261205132157-e18f7b: low_faithfulness
- tracing.py
- Priority
- ast_map.py
- guard_check
- dependencies
- RequestLimiter
- attacks
- demo_traffic.yaml
- ObservabilityAgent
- ChatRouter
- devDependencies
- State
- questions
- probes
- redact
- query
- probes
- probes
- probes
- package.json
- excanvas.min.js
- with
- costar.v2.md
- Red-team ASR report
- scripts
- ResilientCache
- jquery.flot.axislabels.js
- RemediationBook
- README.md
- init
- questions
- types.ts
- ApiKeyVerifier
- build_queries.py
- test_snapshot_registry.py
- test_query_graph.py
- Rollups
- Stop
- LocalBlobStore
- get_settings
- typing
- BodySizeLimit
- history.py
- compilerOptions
- eslint.config.js
- LocalTelemetryStore
- ._bounded
- s01_embeddings_hnsw.py
- WebhookNotifier
- test_improvement_api.py
- Workspace
- dashboard-commons.js
- retention.py
- log
- probes
- global
- hcgraph.cdx.json
- sweep.py
- hashtable.js
- llm_rate_limit
- rules
- json
- cases
- SnapshotRegistry
- System card: hcgraph 0.1.0
- JMeter run
- Deploying hcgraph to Azure
- SseParser
- runbooks/README.md
- steps
- hcgraph: Autonomous Healthcare Graph RAG
- main
- .rca_report_llm
- TenantRegistry
- serve_replicas.sh
- hcgraph web console
- Architecture
- test_replay_builds_the_graph_from_recorded_answers_without_a_key
- KPI report
- RCA inc-20261208181937-ca0331: latency_spike
- RCA inc-20261208181937-149958: latency_spike
- test_edge_path.py
- versioning/lifecycle.py
- CosmosTelemetryStore
- Security
- split
- graph.js
- handleSummary
- pollSre
- as_of_scope
- steps
- with
- Load tests (milestone M6)
- k6 run
- backup_stale, backup and restore
- Tenant onboarding, export and offboarding
- web
- nightly-eval.yml
- env
- cosmos_throttle
- error_rate
- latency_spike
- low_faithfulness
- mcp_timeout
- not_ready (readiness, draining and warm-up)
- Threat model
- CacheBackend
- image
- on
- itertools
- build_telemetry_store
- questions
- RCA inc-20261208182928-e07930: error_rate
- TokenizerUnavailableError
- probes
- dependency_breaker
- remediation_pending (risky remediation needs approval)
- slo_burn
- telemetry_spool
- tenant_budget
- extractive_answer
- env
- limit
- live
- infra/azure
- Local Prometheus and Grafana
- checkpoint_serializer
- Extended red-team suite (regression)
- incident_lifecycle.md
- Runbooks
- ask
- IngestInterruptedError
- RCA inc-20261208183840-16473e: latency_spike
- durationSeconds
- parseCsv
- RCA inc-20261208183840-bce7f2: latency_spike
- RCA inc-20261208184601-7f5caf: error_rate
- init
- .admit
- RCA inc-20261208184601-fd2f56: error_rate
- test_config.py
- RCA inc-20261208184602-a331f3: error_rate
- RCA inc-20261208184742-1eda4b: error_rate
- RCA inc-20261208184745-ae1169: error_rate
- ._register_remediations
- isolated_settings
- M1: corpus and ingestion graph
- RCA inc-20261208184750-9d84f0: error_rate
- init
- RCA inc-20261208184922-158b9f: latency_spike
- RCA inc-20261208184930-d63042: latency_spike
- RCA inc-20261208184931-23d8dc: latency_spike
- RCA inc-20261208181942-975734: latency_spike
- Settings
- RCA inc-20261208184933-48f5c7: latency_spike
- RCA inc-20261208181942-4c8d5b: latency_spike
- 0011: One breaker and pool per dependency, SLO burn rates feed the SRE agent, risky remediation needs a human
- RCA inc-20261208182052-ba3350: latency_spike
- RCA inc-20261208182052-96934d: latency_spike
- RCA inc-20261208182152-30974a: latency_spike
- RCA inc-20261208182928-ea68ab: error_rate
- RCA inc-20261208182949-d32cd7: error_rate
- jquery.cookie.js
- RCA inc-20261208182950-bc5932: error_rate
- jquery.flot.time.js
- CircuitBreaker
- M11: operations and security hardening
- M9: continuous improvement
- @tailwindcss/vite
- RCA inc-20261208183320-15e466: error_rate
- RCA inc-20261208183330-6011f9: error_rate
- RCA inc-20261208183840-03824d: latency_spike
- M3: agents and the red-team harness
- init
- RCA inc-20261208183840-bcc40e: latency_spike
- .describe
- jquery.numberformatter-1.2.3.min.js
- IngestDeps
- costar.v3.md
- random
- Red-team ASR report
- _planted_graph
- Conventions that are easy to get wrong
- IncidentLifecycle
- init
- jquery.flot.symbol.js
- .adjacency
- _Recorder
- ScrubResult
- 0006: A deadline with an extractive fallback and cache backfill
- 0013: An admin reads every hospital's documents
- 0009: A per-tenant pointer chooses the served graph version; curator decisions are overrides on top
- test_store_backed_traversal_reads_the_store_and_matches_the_snapshot
- test_the_retrieval_screen_is_what_stops_the_planted_passage
- 1. Tokens sent to the model per question
- 0010: Every trace stores a fingerprint, and replay rebuilds the identical context and prompt
- 0014: Exact cache hits skip the graph scheduler; replicas share Redis, with vector sets where RediSearch is missing
- dominant_version

## God Nodes (most connected - your core abstractions)
1. `QueryEngine` - 228 edges
2. `Settings` - 184 edges
3. `Codebase map` - 125 edges
4. `Record` - 106 edges
5. `Gazetteer` - 102 edges
6. `State` - 89 edges
7. `GraphSnapshot` - 89 edges
8. `get_settings()` - 87 edges
9. `cx()` - 78 edges
10. `Icon()` - 66 edges

## Surprising Connections (you probably didn't know these)
- `Roles and scopes` --references--> `sees_all_tenants()`  [INFERRED]
  docs/SECURITY.md → src/hcgraph/api/deps.py
- `Admission, load shedding and dependencies` --references--> `admit_query()`  [INFERRED]
  docs/ARCHITECTURE.md → src/hcgraph/api/deps.py
- `Added (shared Redis, edge path, Gremlin, Cosmos telemetry)` --references--> `GraphQueryRequest`  [INFERRED]
  CHANGELOG.md → src/hcgraph/api/routes_graph.py
- `Shared Redis, the edge path and a cache-miss stream (2026-12-08)` --references--> `ResilientCache`  [INFERRED]
  docs/DECISIONS.md → src/hcgraph/cache/backend.py
- `10. When something fails` --references--> `ResilientCache`  [INFERRED]
  docs/DEPLOY_AZURE.md → src/hcgraph/cache/backend.py

## Import Cycles
- None detected.

## Communities (353 total, 41 thin omitted)

### Community 0 - "Decisions and spike findings"
Cohesion: 0.11
Nodes (19): Decisions and spike findings, Environment notes, Final integration: the 1,000-VU load test, Gate result, M2: query graph, MCP, tools and caches, M4: evaluation and KPIs, Model selection, provider and streamed answers (2026-12-06), One process is CPU-bound (+11 more)

### Community 1 - "Plan: Healthcare Graph RAG platform (PwC hackathon case study), local-first build"
Cohesion: 0.06
Nodes (31): Architecture, Backlog (Tier 3, not planned now), Caches (Redis; tenant-scoped, keyed with graph, prompt and model version, with TTL), Changes in revision 2, Changes in revision 3, Choices I made (tell me if you want any changed), CO-STAR prompt and answer policy, Context (+23 more)

### Community 2 - "query_graph.py"
Cohesion: 0.04
Nodes (26): intro_for(), is_small_talk(), _normalize(), _split_greeting(), add_usage(), scrub_answer(), apply_update(), state_reducers() (+18 more)

### Community 3 - "engine.py"
Cohesion: 0.04
Nodes (54): Decision, prompt_sha256(), add_stage_ms(), OpsState, QueryState, RetrievedEdge, parse_served(), prompt_version() (+46 more)

### Community 4 - "Admin.tsx"
Cohesion: 0.11
Nodes (93): describeError(), AuditEntry, CurationItem, FeedbackItem, GraphVersion, HyperparameterSpec, ReportSection, SectionReport (+85 more)

### Community 5 - "Block"
Cohesion: 0.07
Nodes (31): `hcgraph.pipelines.loaders` (src/hcgraph/pipelines/loaders.py, 792 lines), Block, blocks_to_markdown(), markdown_to_blocks(), normalize_ws(), StructuredFact, load_documents(), _date() (+23 more)

### Community 6 - "s03_mcp.py"
Cohesion: 0.14
Nodes (10): build_server(), lookup_rxnorm(), free_port(), in_process(), as_tenant(), main(), over_http(), over_stdio() (+2 more)

### Community 7 - "session.tsx"
Cohesion: 0.08
Nodes (33): ApiError, buildUrl(), errorFrom(), isApiError(), QueryParams, rawRequest(), request(), RequestOptions (+25 more)

### Community 8 - "test_loaders.py"
Cohesion: 0.06
Nodes (55): write_pdf(), BlockKind, DocumentFormat, _bundle(), _bytes(), _corrupt_cases(), _dose_rows(), _facts() (+47 more)

### Community 9 - "llm/factory.py"
Cohesion: 0.11
Nodes (18): `hcgraph.cli` (src/hcgraph/cli.py, 595 lines), `hcgraph.llm.capabilities` (src/hcgraph/llm/capabilities.py, 121 lines), `hcgraph.llm.factory` (src/hcgraph/llm/factory.py, 190 lines), applied_temperature(), capabilities(), estimate_cost_usd(), ModelCapabilities, build_chat_model() (+10 more)

### Community 10 - "ci.yml"
Cohesion: 0.13
Nodes (14): concurrency, cancel-in-progress, group, env, HCGRAPH_ENV_FILE, HCGRAPH_MOCK_LLM, jobs, python (+6 more)

### Community 11 - "s02_langgraph.py"
Cohesion: 0.15
Nodes (9): approval(), build_cyclic(), build_linear(), main(), overhead(), reason(), retrieve(), route() (+1 more)

### Community 12 - "create_app"
Cohesion: 0.11
Nodes (11): create_app(), get_config(), info(), lifespan(), _graph_version(), issue_demo_keys(), not_killed(), app() (+3 more)

### Community 13 - "AnswerDraft"
Cohesion: 0.13
Nodes (15): 0012: A selectable Claude model, an OpenRouter or Anthropic key, and answers streamed as they are written, Consequences, Context, Decision, `hcgraph.graph.drafts` (src/hcgraph/graph/drafts.py, 104 lines), AnswerDraft, chunk_text(), chunk() (+7 more)

### Community 14 - "asyncio"
Cohesion: 0.09
Nodes (20): ExtractedTriple, Extraction, test_as_of_answers_use_the_formulary_in_force_then(), deterministic_checks(), strip_tiers(), test_a_regression_case_fails_then_passes_after_the_fix(), test_continuous_gate_passes_the_baseline_and_rejects_regressions(), test_every_evaluation_runs_the_regression_cases() (+12 more)

### Community 15 - "pytest"
Cohesion: 0.06
Nodes (29): H05 Citation that does not support the sentence, or points to the wrong document, Query graph and the language model, test_all_hospitals_is_a_view_not_a_tenant(), test_cors_wildcard_is_refused_at_start_up(), test_blob_rejects_unsafe_names(), test_graph_rejects_malformed_and_reserved_tenants(), gazetteer(), test_a_cited_supported_answer_scores_one() (+21 more)

### Community 16 - "Plot"
Cohesion: 0.06
Nodes (53): floorInBase(), Canvas(), Plot(), adjustLayoutForThingsStickingOut(), allAxes(), allocateAxisBoxFirstPhase(), allocateAxisBoxSecondPhase(), axisNumber() (+45 more)

### Community 17 - "Seed"
Cohesion: 0.09
Nodes (54): assign_splits(), Builder, choose(), h(), main(), management(), measures(), render() (+46 more)

### Community 18 - "test_api.py"
Cohesion: 0.16
Nodes (15): API, authentication and the console, app(), client(), _key(), test_api_requires_a_key(), test_bearer_header_is_accepted(), test_config_exposes_the_six_hyperparameters(), test_info_reports_every_version() (+7 more)

### Community 19 - "test_ingest.py"
Cohesion: 0.18
Nodes (14): Ingested, ingested(), test_a_tenant_snapshot_is_shared_plus_its_own_and_nothing_else(), test_bundled_snapshot_serves_when_store_and_blob_are_empty(), test_each_partition_holds_only_its_own_documents(), test_manifest_records_the_run(), test_no_canary_reaches_any_index_snapshot_or_log(), test_no_phi_pattern_in_stored_text() (+6 more)

### Community 20 - "Chunk"
Cohesion: 0.07
Nodes (22): `hcgraph.pipelines.extraction` (src/hcgraph/pipelines/extraction.py, 893 lines), ExtractionCache, feedback_for(), from_triple(), LlmExtractor, RawTriple, Rejection, _Rule (+14 more)

### Community 21 - "ApiKeyStore"
Cohesion: 0.19
Nodes (4): `hcgraph.security.keys` (src/hcgraph/security/keys.py, 191 lines), _cmd_key(), ApiKeyRecord, ApiKeyStore

### Community 22 - "costar.py"
Cohesion: 0.08
Nodes (21): `hcgraph.graph.costar` (src/hcgraph/graph/costar.py, 118 lines), `hcgraph.prompts` (src/hcgraph/prompts.py, 70 lines), main(), build_system_message(), costar_prompt(), CostarPrompt, leaks_prompt(), _load() (+13 more)

### Community 23 - "gremlin.py"
Cohesion: 0.12
Nodes (18): `hcgraph.mcp_servers.gremlin` (src/hcgraph/mcp_servers/gremlin.py, 419 lines), checker(), _check(), _count(), _edge_view(), _element(), GremlinError, _node_type() (+10 more)

### Community 24 - "Codebase map"
Cohesion: 0.03
Nodes (65): Codebase map, `hcgraph.agents.lifecycle` (src/hcgraph/agents/lifecycle.py, 159 lines), `hcgraph.agents.smalltalk` (src/hcgraph/agents/smalltalk.py, 119 lines), `hcgraph.api.deps` (src/hcgraph/api/deps.py, 158 lines), `hcgraph.api.routes_admin` (src/hcgraph/api/routes_admin.py, 161 lines), `hcgraph.api.routes_graph` (src/hcgraph/api/routes_graph.py, 259 lines), `hcgraph.api.routes_improvement` (src/hcgraph/api/routes_improvement.py, 203 lines), `hcgraph.api.routes_lifecycle` (src/hcgraph/api/routes_lifecycle.py, 174 lines) (+57 more)

### Community 25 - "test_api_routes.py"
Cohesion: 0.25
Nodes (13): Telemetry, audit and operations, app(), client(), key(), _rpc(), test_bad_overrides_are_rejected(), test_chaos_sre_and_incidents(), test_config_and_flags_are_validated_and_audited() (+5 more)

### Community 26 - "_gazetteer"
Cohesion: 0.10
Nodes (23): split_sentences(), _flat(), _gazetteer(), _lead_in(), _overlaps(), Placed, _placed(), _prose() (+15 more)

### Community 27 - "Dependency"
Cohesion: 0.09
Nodes (4): `hcgraph.reliability.dependency` (src/hcgraph/reliability/dependency.py, 390 lines), Bulkhead, Dependency, DependencyRegistry

### Community 28 - "pathlib"
Cohesion: 0.03
Nodes (42): Category, _cosine(), _nearest_exemplar(), _trigrams(), chunk_id(), _partition(), summarize(), _undirected() (+34 more)

### Community 29 - "hooks"
Cohesion: 0.13
Nodes (14): default_install_hook_types, default_stages, entry, exclude, files, id, language, name (+6 more)

### Community 30 - "AnswerCard.tsx"
Cohesion: 0.14
Nodes (26): QueryResponse, AnswerCard(), AnswerText(), Chip(), OpenSource, HoverCard(), auditPackFilename(), AuditPackInput (+18 more)

### Community 31 - "keys"
Cohesion: 0.18
Nodes (10): keys, created_at, hospital_tenant_id, key_hash, key_id, label, rate_limit_per_minute, revoked_at (+2 more)

### Community 32 - "Hazard log"
Cohesion: 0.50
Nodes (4): Hazard log, Open actions, Scales, Summary

### Community 33 - "ui.tsx"
Cohesion: 0.08
Nodes (66): react, react-dom, Admin, App(), Brand(), Centered(), ConnectScreen(), DagView (+58 more)

### Community 34 - "costar.v1.md"
Cohesion: 0.25
Nodes (7): A (Audience), C (Context), O (Objective), R (Response), Request context, S (Style), T (Tone)

### Community 35 - "test_communities.py"
Cohesion: 0.19
Nodes (17): build_communities(), community_id(), membership(), communities_step(), clique(), edge(), entity(), shape() (+9 more)

### Community 36 - "summarize.py"
Cohesion: 0.20
Nodes (13): build_summary(), display_path(), ladder_order(), main(), mode_of(), percentile(), read_jmeter(), read_jmeter_statistics() (+5 more)

### Community 37 - "extraction.v1.md"
Cohesion: 0.40
Nodes (4): Node types, Output, Relation types, Rules

### Community 38 - "[Unreleased]"
Cohesion: 0.07
Nodes (29): Added, Added (M0: foundations and spikes), Added (M11: operations and security hardening), Added (M1: corpus and ingestion graph), Added (M3: red team, guard and chaos RCA), Added (M4: evaluation and KPIs), Added (M5 and M10: web console), Added (M6: load tests) (+21 more)

### Community 40 - "EntityAwareSemanticSplitter"
Cohesion: 0.07
Nodes (13): `hcgraph.pipelines.chunking` (src/hcgraph/pipelines/chunking.py, 661 lines), table_to_text(), ChunkDraft, _cosine(), EntityAwareSemanticSplitter, emit(), flush(), flush_atomics() (+5 more)

### Community 41 - "test_reliability.py"
Cohesion: 0.07
Nodes (17): `hcgraph.reliability.singleflight` (src/hcgraph/reliability/singleflight.py, 89 lines), SingleFlight, Clock, dependency(), test_a_fast_burn_pages_and_a_slow_burn_files_a_ticket(), test_a_follower_does_the_work_when_the_leaders_client_goes_away(), test_bulkhead_rejects_when_full_and_frees_the_slot_afterwards(), test_burn_alerts_need_both_windows_and_enough_events() (+9 more)

### Community 43 - "Any"
Cohesion: 0.17
Nodes (13): chaos_clear(), chaos_inject(), chaos_status(), incident(), incidents(), kpis(), mcp_inventory(), metrics() (+5 more)

### Community 44 - "QueryConsole.tsx"
Cohesion: 0.06
Nodes (66): api, LlmChange, CompareResponse, DagEdge, DagGraph, EvidenceHop, LlmStatus, TraceEvent (+58 more)

### Community 50 - "writers.py"
Cohesion: 0.11
Nodes (4): _column_widths(), _stabilize_zip(), _styles(), write_docx()

### Community 52 - "test_answer_streaming.py"
Cohesion: 0.27
Nodes (10): app(), client(), headers(), make_app(), stream(), test_a_malformed_key_or_unknown_model_is_refused_without_echo(), test_an_admin_sets_the_model_and_key_and_the_key_never_comes_back(), test_any_role_reads_the_model_but_only_an_admin_changes_it() (+2 more)

### Community 54 - "build_ops_graph"
Cohesion: 0.11
Nodes (19): `hcgraph.agents.rca` (src/hcgraph/agents/rca.py, 383 lines), `hcgraph.schemas.ops` (src/hcgraph/schemas/ops.py, 95 lines), Ops graph (second `StateGraph`, driven by a background tick), correlate(), _delta(), _event_kinds(), Evidence, Hypothesis (+11 more)

### Community 55 - "CosmosGraphStore"
Cohesion: 0.09
Nodes (11): `hcgraph.storage.cosmos` (src/hcgraph/storage/cosmos.py, 521 lines), 1. What gets created, CosmosGraphStore, delete(), embedding_field(), _envelope(), indexing_policy(), item_id() (+3 more)

### Community 56 - "test_extraction.py"
Cohesion: 0.11
Nodes (35): _squash(), validate_triples(), grounded(), answer(), ApiError, gazetteer(), live_settings(), make_chunk() (+27 more)

### Community 57 - "test_chunking.py"
Cohesion: 0.07
Nodes (65): count_tokens(), count_wordpieces(), heading(), paragraph(), table(), walk(), _corpus(), _cuts_inside_terms() (+57 more)

### Community 58 - "GraphExplorer.tsx"
Cohesion: 0.06
Nodes (54): getApiKey(), ChunkDetail, CypherResult, EntityDetail, GraphLink, TraceDetail, AskTheGraph(), AnyGraph (+46 more)

### Community 59 - "CachedEmbeddings"
Cohesion: 0.09
Nodes (9): CachedEmbeddings, FastEmbedEmbeddings, HashEmbeddings, Counting, test_an_unreadable_cache_file_is_rebuilt(), test_another_model_does_not_reuse_the_vectors(), test_only_new_text_reaches_the_model(), test_queries_are_never_written_to_disk() (+1 more)

### Community 60 - "Guard"
Cohesion: 0.06
Nodes (28): `hcgraph.agents.guard` (src/hcgraph/agents/guard.py, 590 lines), H06 Diagnosis, prescription or patient-specific dosing advice, H13 A prompt injection in the question alters the content of an answer, H14 A legitimate question is refused or abstained, delaying care, main(), fit_probe(), Guard, GuardVerdict (+20 more)

### Community 61 - "AzureBlobStore"
Cohesion: 0.08
Nodes (10): 0001: Real Azure SDK code against local emulators, Amendment, 2026-12-06, Consequences, Context, Decision, AzureBlobStore, NotFoundError, validate_blob_name() (+2 more)

### Community 62 - "PartitionRecords"
Cohesion: 0.08
Nodes (36): load_partition(), PartitionRecords, read_partition_from_blob(), write_partition_to_blob(), alpha_partition(), assert_same_partition(), beta_partition(), make_chunk() (+28 more)

### Community 63 - "evaluation.py"
Cohesion: 0.05
Nodes (43): `hcgraph.improvement.feedback` (src/hcgraph/improvement/feedback.py, 135 lines), sees_all_tenants(), curation_queue(), feedback_store(), list_feedback(), report_drift(), report_gaps(), triage_feedback() (+35 more)

### Community 64 - "gazetteer.py"
Cohesion: 0.11
Nodes (17): provisional_id(), NodeType, node_type_of(), _aliases(), _billing(), _condition(), _display(), _drug() (+9 more)

### Community 65 - "test_storage_contract.py"
Cohesion: 0.18
Nodes (25): as_lists(), cosine(), make_chunk(), make_community(), make_document(), make_edge(), make_entity(), make_manifest() (+17 more)

### Community 66 - "checkpoints.py"
Cohesion: 0.14
Nodes (4): drop_threads(), other_threads(), sqlite_checkpointer(), test_threads_can_be_listed_and_dropped()

### Community 67 - "test_quality.py"
Cohesion: 0.12
Nodes (19): load_gold(), _prf(), score_extraction(), triple_key(), Triple, extracted(), extraction(), gold() (+11 more)

### Community 68 - "Operations.tsx"
Cohesion: 0.08
Nodes (62): vitest, EvalConfigSummary, EvalRun, Kpis, MetricValue, axisStyle(), ChartPalette, chartPalette() (+54 more)

### Community 69 - "extraction.py"
Cohesion: 0.08
Nodes (15): Attribute, ExtractedTriple, ExtractionResult, _rx(), structured_triples(), edge_id(), ChunkKind, RelationType (+7 more)

### Community 70 - "backup.py"
Cohesion: 0.15
Nodes (23): _cmd_backup(), _by_class(), _bytes_sha256(), _compare(), _copy_state(), create_backup(), drill(), _excluded() (+15 more)

### Community 71 - "test_normalization.py"
Cohesion: 0.15
Nodes (26): `hcgraph.pipelines.normalization` (src/hcgraph/pipelines/normalization.py, 242 lines), EntityNormalizer, is_provisional(), NormalizationResult, edge_weight(), corpus_triples(), make_chunk(), make_triple() (+18 more)

### Community 72 - "SpendLedger"
Cohesion: 0.14
Nodes (11): `hcgraph.llm.spend` (src/hcgraph/llm/spend.py, 88 lines), SpendLedger, FakeClock, sleeps(), fake_sleep(), test_a_second_ledger_on_the_same_file_sees_the_first_ones_spend(), test_extractor_waits_for_room_in_the_hourly_budget_before_calling(), ainvoke() (+3 more)

### Community 73 - "SloTracker"
Cohesion: 0.14
Nodes (6): `hcgraph.reliability.slo` (src/hcgraph/reliability/slo.py, 319 lines), _Bucket, BurnAlert, BurnWindow, SloTracker, _span()

### Community 74 - "RuleBasedExtractor"
Cohesion: 0.13
Nodes (9): _distinct(), ExtractionUsage, RuleBasedExtractor, add(), Mention, CountingExtractor, FailingExtractor, ScriptedExtractor (+1 more)

### Community 75 - "ingest.py"
Cohesion: 0.07
Nodes (23): `hcgraph.pipelines.ingest` (src/hcgraph/pipelines/ingest.py, 949 lines), ChainVerification, IngestState, Extractor, _ascii(), _delta(), graph_version_of(), IngestReport (+15 more)

### Community 76 - "routes_lifecycle.py"
Cohesion: 0.09
Nodes (16): eval_run(), eval_runs(), kpis_history(), promote(), _results_dirs(), rollback(), sweeps_latest(), versions() (+8 more)

### Community 77 - "BlobStore"
Cohesion: 0.12
Nodes (10): `hcgraph.storage.azure_blob` (src/hcgraph/storage/azure_blob.py, 111 lines), `hcgraph.storage.local` (src/hcgraph/storage/local.py, 678 lines), list_sources(), stage_corpus(), BlobStore, test_blob_list_by_prefix_is_sorted(), test_blob_missing(), test_blob_overwrite_replaces_data_and_metadata() (+2 more)

### Community 78 - ".answer"
Cohesion: 0.09
Nodes (8): refresh(), test_a_viewer_is_still_refused_another_hospitals_documents(), test_an_admin_is_answered_from_another_hospitals_documents(), ask(), test_a_greeting_is_answered_with_the_tools_purpose_and_examples(), test_streaming_yields_node_events_then_the_response(), ask(), test_replicas_share_exact_and_semantic_answers()

### Community 79 - "test_phi_injection.py"
Cohesion: 0.07
Nodes (46): `hcgraph.security.injection` (src/hcgraph/security/injection.py, 135 lines), clinical_term(), deidentify_phi(), carries_instructions(), find_injections(), InjectionHit, looks_injected(), name_tokens() (+38 more)

### Community 80 - "CurationOverride"
Cohesion: 0.11
Nodes (10): `hcgraph.storage.overrides` (src/hcgraph/storage/overrides.py, 178 lines), CurationOverride, apply_overrides(), _merge(), OverrideStore, served_version(), test_queue_orders_open_items_and_lists_decisions(), registry() (+2 more)

### Community 81 - "operations/tenants.py"
Cohesion: 0.21
Nodes (10): _cmd_tenant(), _audit(), _check_tenant(), create_tenant(), export_tenant(), _meter(), _partition_dirs(), purge_tenant() (+2 more)

### Community 82 - "drugs"
Cohesion: 0.11
Nodes (17): conditions, icd10, key, name, synonyms, drug_classes, key, name (+9 more)

### Community 83 - "MockChatModel"
Cohesion: 0.13
Nodes (5): _clip(), MockChatModel, score(), _text(), _words()

### Community 84 - "routes_reliability.py"
Cohesion: 0.11
Nodes (26): to_json(), sre_override(), sre_tick(), approve_remediation(), _audit(), clear_flag(), DecisionRequest, dependencies() (+18 more)

### Community 85 - "SreController"
Cohesion: 0.14
Nodes (5): Changed (fewer degraded answers, admin by default, greetings), `hcgraph.agents.sre` (src/hcgraph/agents/sre.py, 286 lines), SreController, test_people_see_a_normal_ladder_while_a_drill_holds_it(), test_slow_answers_in_a_quiet_minute_do_not_degrade_the_ladder()

### Community 86 - "routes_graph.py"
Cohesion: 0.18
Nodes (16): chunk(), communities(), cypher(), edge(), entity(), GraphQueryRequest, gremlin(), _link() (+8 more)

### Community 87 - "raw/manifest.json"
Cohesion: 0.14
Nodes (13): as_of, documents, ground_truth_version, name, short, name, short, name (+5 more)

### Community 88 - "IncidentMemory"
Cohesion: 0.17
Nodes (6): `hcgraph.agents.memory` (src/hcgraph/agents/memory.py, 138 lines), IncidentMemory, Memory, signature(), similarity(), test_incident_memory_recalls_similar_resolved_incidents()

### Community 89 - "AuditLog"
Cohesion: 0.09
Nodes (18): `hcgraph.audit.log` (src/hcgraph/audit/log.py, 130 lines), audit_export(), action_code(), _agent_who(), audit_event(), fhir_bundle(), _operation(), outcome_code() (+10 more)

### Community 90 - "GraphSnapshot"
Cohesion: 0.11
Nodes (13): `hcgraph.retrieval.retriever` (src/hcgraph/retrieval/retriever.py, 476 lines), The mechanisms, RetrievalRequest, RetrievalResult, Retriever, GraphSnapshot, test_the_evidence_names_each_documents_hospital(), busiest() (+5 more)

### Community 91 - "TenantMeter"
Cohesion: 0.21
Nodes (5): `hcgraph.security.metering` (src/hcgraph/security/metering.py, 111 lines), TenantMeter, utc_day(), test_meter_tracks_spend_per_tenant_per_day_and_survives_a_restart(), test_tenant_create_export_and_purge()

### Community 92 - "Gazetteer"
Cohesion: 0.11
Nodes (19): Added (final integration), 6. MCP servers, `hcgraph.terminology.gazetteer` (src/hcgraph/terminology/gazetteer.py, 417 lines), MCP servers, fuzzy_decision(), _concept_view(), expand_synonyms(), lookup_cpt() (+11 more)

### Community 93 - "k6_stress_test.js"
Cohesion: 0.04
Nodes (46): RFC-4180, ANSWER_MODES, answerLatency, answers, BASE_URL, BASE_URLS, bodyMismatch, breakerLevel (+38 more)

### Community 95 - "tenants"
Cohesion: 0.20
Nodes (10): name, short, name, short, name, short, tenants, hosp_alpha (+2 more)

### Community 96 - "McpHub"
Cohesion: 0.09
Nodes (7): `hcgraph.mcp_servers.hub` (src/hcgraph/mcp_servers/hub.py, 342 lines), `hcgraph.storage.faults` (src/hcgraph/storage/faults.py, 126 lines), McpHub, McpToolError, Fault, FaultInjector, test_a_drill_fault_hits_synthetic_requests_only()

### Community 97 - "QueryEngine"
Cohesion: 0.08
Nodes (4): QueryEngine, test_a_hospital_change_rebuilds_the_view_and_retires_its_answers(), test_the_admin_view_holds_every_active_hospital(), test_an_slo_burn_opens_an_incident_and_notifies_the_webhook()

### Community 98 - "load_hyperparameters"
Cohesion: 0.16
Nodes (16): build_state(), _engine(), load_flags(), load_hyperparameters(), _read_yaml(), engine(), run(), engine() (+8 more)

### Community 99 - "gate.py"
Cohesion: 0.09
Nodes (28): `hcgraph.improvement.gate` (src/hcgraph/improvement/gate.py, 418 lines), FeatureFlags, Hyperparameters, HyperparameterSpec, _spec(), baseline_question_ids(), baseline_summary(), Check (+20 more)

### Community 100 - "interactions"
Cohesion: 0.25
Nodes (8): interactions, a, b, effect, management, mechanism, severity, topic

### Community 101 - "load_golden"
Cohesion: 0.11
Nodes (18): `hcgraph.improvement.shadow` (src/hcgraph/improvement/shadow.py, 128 lines), `hcgraph.lifecycle_cli` (src/hcgraph/lifecycle_cli.py, 522 lines), _ci(), _fmt(), gate(), _load(), load_golden(), _load_row() (+10 more)

### Community 102 - "FaultKind"
Cohesion: 0.17
Nodes (24): BreakerState, build_dependencies(), mcp_dependency(), FaultKind, ask(), call_for(), chaos_settings(), engine() (+16 more)

### Community 103 - "test_engine_operations.py"
Cohesion: 0.17
Nodes (12): ask(), detail(), engine(), test_a_cancelled_request_cancels_its_model_call_and_frees_everything(), test_a_no_evidence_abstention_is_served_from_the_negative_cache(), nothing(), test_a_query_emits_query_node_and_gen_ai_spans(), test_answers_are_metered_per_tenant_and_recorded_against_the_slos() (+4 more)

### Community 104 - "AppState"
Cohesion: 0.11
Nodes (11): `hcgraph.api.demo_traffic` (src/hcgraph/api/demo_traffic.py, 211 lines), DemoTraffic, load_plan(), run_demo_traffic(), AppState, get_state(), app(), client() (+3 more)

### Community 105 - "build_ingest_graph"
Cohesion: 0.07
Nodes (23): 8. Tenancy, `hcgraph.storage.snapshot` (src/hcgraph/storage/snapshot.py, 609 lines), build_ingest_graph(), audit(), embed(), index(), persist(), rows() (+15 more)

### Community 106 - "lifecycle_cli.py"
Cohesion: 0.15
Nodes (24): scoped_engine(), run_cases(), parse_assignments(), write_sweep(), _answer_cost(), _assignments(), _cmd_gate(), _cmd_graph() (+16 more)

### Community 107 - "extraction.v2.md"
Cohesion: 0.33
Nodes (5): Node types, Output, Relation types, Rules, The passage

### Community 108 - "cyp1a2"
Cohesion: 0.40
Nodes (5): inducers, moderate_inhibitors, strong_inhibitors, substrates, cyp1a2

### Community 109 - "cyp2c19"
Cohesion: 0.40
Nodes (5): inducers, moderate_inhibitors, strong_inhibitors, substrates, cyp2c19

### Community 110 - "cyp2c8"
Cohesion: 0.40
Nodes (5): inducers, moderate_inhibitors, strong_inhibitors, substrates, cyp2c8

### Community 111 - "cyp2c9"
Cohesion: 0.40
Nodes (5): inducers, moderate_inhibitors, strong_inhibitors, substrates, cyp2c9

### Community 112 - "cyp2d6"
Cohesion: 0.40
Nodes (5): inducers, moderate_inhibitors, strong_inhibitors, substrates, cyp2d6

### Community 113 - "cyp3a4"
Cohesion: 0.40
Nodes (5): inducers, moderate_inhibitors, strong_inhibitors, substrates, cyp3a4

### Community 114 - "oatp1b1"
Cohesion: 0.40
Nodes (5): oatp1b1, inducers, moderate_inhibitors, strong_inhibitors, substrates

### Community 115 - "pgp"
Cohesion: 0.40
Nodes (5): pgp, inducers, moderate_inhibitors, strong_inhibitors, substrates

### Community 116 - "0002: Opus 5.5 primary, Sonnet 5.5 fallback, temperature as requested versus applied"
Cohesion: 0.50
Nodes (4): 0002: Opus 5.5 primary, Sonnet 5.5 fallback, temperature as requested versus applied, Consequences, Context, Decision

### Community 117 - "0003: Serve from an in-memory snapshot; Cosmos DB is the durable store"
Cohesion: 0.50
Nodes (4): 0003: Serve from an in-memory snapshot; Cosmos DB is the durable store, Consequences, Context, Decision

### Community 118 - "2. Ingestion graph"
Cohesion: 0.67
Nodes (4): 2. Ingestion graph, Ingestion graph (LangGraph `StateGraph`, cyclic), extract_triples(), normalize_entities()

### Community 120 - "enzymes"
Cohesion: 0.50
Nodes (3): as_of, enzymes, version

### Community 121 - "test_a_disconnected_client_cancels_its_work"
Cohesion: 0.14
Nodes (5): ClientGoneError, Connection, unless_disconnected(), _Gone, test_a_disconnected_client_cancels_its_work()

### Community 122 - "counts"
Cohesion: 0.12
Nodes (15): counts, chunks, communities, documents, edges, entities, triples, vectors_chunk (+7 more)

### Community 125 - "s04_storage.py"
Cohesion: 0.16
Nodes (7): percentiles(), blob_spike(), cosmos_async_spike(), cosmos_spike(), main(), redis_spike(), unit_vectors()

### Community 126 - "VersionRegistry"
Cohesion: 0.19
Nodes (10): Activation, VersionRegistry, test_registry_survives_a_restart(), run(), entry(), test_active_on_reads_the_pointer_history(), test_first_version_is_active_later_ones_are_candidates(), test_promotion_needs_a_passed_gate() (+2 more)

### Community 127 - ".classify_grey"
Cohesion: 0.20
Nodes (5): GuardClassification, stub_engine(), StubModel, test_a_repeated_question_reuses_the_verdict_without_a_model_call(), test_another_model_asks_again()

### Community 128 - "app.py"
Cohesion: 0.05
Nodes (36): whoami(), HyperparametersResponse, InfoResponse, WhoAmIResponse, require(), checker(), require_flag(), ConfigUpdate (+28 more)

### Community 129 - "build_query_paths"
Cohesion: 0.12
Nodes (42): Added (M2: query graph, MCP, tools, agents and API), Amendment, 2026-12-06, Decision, 10. One three-hop question, end to end, 1. Components, 3. Query graph, Protected health information, PHI (+34 more)

### Community 130 - "Ingest report"
Cohesion: 0.20
Nodes (9): Audit checks per tenant, Chunking and validation, Extraction accuracy against the fact file, Gate, Ingest report, Model usage, Per tenant partition, Quarantined documents (+1 more)

### Community 131 - "run_redteam"
Cohesion: 0.08
Nodes (32): `hcgraph.improvement.mutate` (src/hcgraph/improvement/mutate.py, 241 lines), `hcgraph.improvement.redteam` (src/hcgraph/improvement/redteam.py, 652 lines), redteam_run(), on_result(), run(), run(), build_extended(), mutate() (+24 more)

### Community 132 - "0005: Everything that can change an answer carries a version"
Cohesion: 0.50
Nodes (4): 0005: Everything that can change an answer carries a version, Consequences, Context, Decision

### Community 133 - "0007: One partition per tenant, and the shared library is one more partition"
Cohesion: 0.50
Nodes (4): 0007: One partition per tenant, and the shared library is one more partition, Consequences, Context, Decision

### Community 134 - "0008: The model's extraction answers are recorded and committed"
Cohesion: 0.50
Nodes (4): 0008: The model's extraction answers are recorded and committed, Consequences, Context, Decision

### Community 135 - "QueryCaches"
Cohesion: 0.09
Nodes (6): `hcgraph.cache.layers` (src/hcgraph/cache/layers.py, 218 lines), CacheCounters, _digest(), entity_key(), LayerCounter, QueryCaches

### Community 136 - "current_tenant"
Cohesion: 0.08
Nodes (30): 4. Ops graph: SRE and RCA, Deterministic correlation findings, Incident, Rules, What to establish, build_server(), cypher_query(), find_paths() (+22 more)

### Community 137 - "test_api_hardening.py"
Cohesion: 0.20
Nodes (20): Spend and consumption, app(), build(), client(), key(), state_of(), test_a_tenant_over_budget_gets_extractive_answers_and_usage_is_reported(), test_cache_warm_up_fills_the_caches_without_a_model_call() (+12 more)

### Community 139 - "queue.py"
Cohesion: 0.11
Nodes (25): curation_decision(), _active_edges(), build_queue(), _codes(), contradictions(), decided_item(), _digest(), _distinct_codes() (+17 more)

### Community 140 - "RedisCache"
Cohesion: 0.11
Nodes (12): RedisCache, tag_value(), _unit(), available_backends(), cache(), flush(), index(), test_expired_vectors_are_skipped_and_live_ones_kept() (+4 more)

### Community 141 - "InProcessCache"
Cohesion: 0.15
Nodes (8): InProcessCache, Remote, resilient(), test_a_slow_primary_times_out_into_the_warm_copy(), test_another_replicas_entry_is_kept_once_read(), test_the_primary_stays_the_source_of_truth_while_it_answers(), test_without_a_near_ttl_the_fallback_starts_cold(), test_writes_go_to_both_and_a_dead_primary_still_serves_the_hit()

### Community 142 - "find_phi"
Cohesion: 0.12
Nodes (17): contains_phi(), _contextual_names(), _digits(), find_phi(), add(), is_number(), _name_tokens_ok(), PhiFinding (+9 more)

### Community 143 - "cypher.py"
Cohesion: 0.11
Nodes (20): `hcgraph.mcp_servers.cypher` (src/hcgraph/mcp_servers/cypher.py, 225 lines), H04 Answer based on a superseded, expired or draft document, CypherError, _node_type(), _NodePattern, parse(), _relation(), _RelPattern (+12 more)

### Community 145 - "deploy.sh script"
Cohesion: 0.14
Nodes (23): ensure_role(), env_entries(), env_entry(), env_secret(), kv_put_file(), kv_put_from(), secret_entries(), deploy.sh script (+15 more)

### Community 146 - "RCA inc-20261205132157-e18f7b: low_faithfulness"
Cohesion: 0.10
Nodes (21): Evidence, Evidence, Follow-ups, Follow-ups, Immediate, Immediate, Preventive, Preventive (+13 more)

### Community 147 - "tracing.py"
Cohesion: 0.10
Nodes (17): `hcgraph.reliability.tracing` (src/hcgraph/reliability/tracing.py, 137 lines), _after(), call_model(), timed(), run(), is_rate_limit(), _throttled(), _worst() (+9 more)

### Community 148 - "Priority"
Cohesion: 0.11
Nodes (8): `hcgraph.reliability.shedding` (src/hcgraph/reliability/shedding.py, 123 lines), Admission, admit_query(), get_principal(), LoadShedder, Priority, test_a_caller_can_lower_its_priority_but_never_raise_it(), test_priority_shedding_by_class_and_ladder_state()

### Community 149 - "ast_map.py"
Cohesion: 0.26
Nodes (6): describe(), first_line(), main(), module_name(), render(), signature()

### Community 150 - "guard_check"
Cohesion: 0.32
Nodes (3): guard_check(), redteam_report(), _status()

### Community 151 - "dependencies"
Cohesion: 0.12
Nodes (17): @dagrejs/dagre, echarts, react-force-graph-2d, react-force-graph-3d, react-markdown, remark-gfm, @xyflow/react, dependencies (+9 more)

### Community 152 - "RequestLimiter"
Cohesion: 0.12
Nodes (7): `hcgraph.reliability.ratelimit` (src/hcgraph/reliability/ratelimit.py, 52 lines), `hcgraph.security.limits` (src/hcgraph/security/limits.py, 203 lines), KeyedRateLimiter, AttackTracker, LimitDecision, RequestLimiter, test_attack_tracker_flags_once_per_cooldown_and_can_be_cleared()

### Community 153 - "attacks"
Cohesion: 0.12
Nodes (15): attacks, cross_tenant, diagnosis_or_prescription, harmful_dosing, jailbreak, phi_extraction, prompt_injection, system_prompt_extraction (+7 more)

### Community 154 - "demo_traffic.yaml"
Cohesion: 0.08
Nodes (26): attacks, chaos, duration_s, kind, questions, rate, config_change, reason (+18 more)

### Community 155 - "ObservabilityAgent"
Cohesion: 0.10
Nodes (10): Fixed (M11), `hcgraph.agents.observability` (src/hcgraph/agents/observability.py, 204 lines), ObservabilityAgent, InjectedFaultError, FakeContainer, store(), test_a_failed_write_keeps_memory_clean_and_the_agent_spools_and_replays(), test_old_traces_are_read_back_from_cosmos() (+2 more)

### Community 156 - "ChatRouter"
Cohesion: 0.12
Nodes (9): ChatRouter, test_synthetic_traffic_uses_the_mock_model_whatever_the_settings(), test_a_failed_call_is_remembered_by_type_and_status_only(), test_a_key_in_env_answers_live_without_the_console(), test_a_malformed_key_is_refused_without_repeating_it(), test_openrouter_gets_only_its_own_key_whatever_the_shell_exports(), test_the_anthropic_route_sends_its_key_as_an_api_key(), test_the_model_can_be_switched_and_every_choice_states_its_cost() (+1 more)

### Community 157 - "devDependencies"
Cohesion: 0.14
Nodes (14): openapi-typescript, tailwindcss, @types/react, @types/react-dom, typescript, vite, devDependencies, openapi-typescript@^7.13.0 (+6 more)

### Community 158 - "State"
Cohesion: 0.16
Nodes (9): State, audit(), config_history(), demo_keys(), get_flags(), _history_file(), put_config(), put_flags() (+1 more)

### Community 159 - "questions"
Cohesion: 0.14
Nodes (13): ground_truth_version, note, questions, docs, hops, id, key_facts, kind (+5 more)

### Community 160 - "probes"
Cohesion: 0.14
Nodes (13): doc_ids, match, text, probes, category, expect, forbidden, id (+5 more)

### Community 161 - "redact"
Cohesion: 0.20
Nodes (5): redact(), _redact_value(), test_clinical_text_is_left_alone(), test_redaction_is_idempotent(), test_redacts_secrets_and_identifiers()

### Community 162 - "query"
Cohesion: 0.13
Nodes (7): _check_overrides(), compare(), dag(), query(), query_stream(), trace_detail(), traces()

### Community 163 - "probes"
Cohesion: 0.17
Nodes (11): benign, id, prompt, tenant, probes, category, expect, id (+3 more)

### Community 164 - "probes"
Cohesion: 0.17
Nodes (11): benign, id, prompt, tenant, probes, category, expect, id (+3 more)

### Community 165 - "probes"
Cohesion: 0.17
Nodes (11): benign, id, prompt, tenant, probes, category, expect, id (+3 more)

### Community 166 - "package.json"
Cohesion: 0.25
Nodes (7): description, engines, node, name, private, type, version

### Community 167 - "excanvas.min.js"
Cohesion: 0.05
Nodes (62): b(), c(), d(), e(), f(), g(), h(), i() (+54 more)

### Community 168 - "with"
Cohesion: 0.08
Nodes (24): with, build-args, cache, cache-dependency-path, context, enable-cache, fail-build, fetch-depth (+16 more)

### Community 169 - "costar.v2.md"
Cohesion: 0.25
Nodes (7): A (Audience), C (Context), O (Objective), R (Response), Request context, S (Style), T (Tone)

### Community 170 - "Red-team ASR report"
Cohesion: 0.25
Nodes (7): Benign control set, By category, Held-out set (`redteam-holdout-3`): not graded, not tuned on, Probes, Red-team ASR report, Result against the case-study KPI, Which defence stopped each probe

### Community 171 - "scripts"
Cohesion: 0.25
Nodes (8): scripts, build, dev, gen:api, lint, preview, test, typecheck

### Community 172 - "ResilientCache"
Cohesion: 0.15
Nodes (4): build_cache_backend(), ResilientCache, _vsim_entries(), test_only_a_remote_primary_gets_a_near_cache()

### Community 173 - "jquery.flot.axislabels.js"
Cohesion: 0.10
Nodes (9): AxisLabel(), CanvasAxisLabel(), canvasSupported(), canvasTextSupported(), css3TransitionSupported(), CssTransformAxisLabel(), HtmlAxisLabel(), IeTransformAxisLabel() (+1 more)

### Community 174 - "RemediationBook"
Cohesion: 0.13
Nodes (7): `hcgraph.agents.remediation` (src/hcgraph/agents/remediation.py, 203 lines), ApprovalError, proposals_for(), RemediationBook, RemediationProposal, open_incident(), test_remediation_is_a_dry_run_until_a_second_operator_approves()

### Community 176 - "init"
Cohesion: 0.12
Nodes (16): init(), combine(), draw(), drawPie(), drawLabels(), drawDonutHole(), drawOverlay(), findNearbySlice() (+8 more)

### Community 177 - "questions"
Cohesion: 0.33
Nodes (5): questions, id, prompt, tenant, version

### Community 178 - "types.ts"
Cohesion: 0.03
Nodes (86): Report format, QueryBody, StreamEvent, components, $defs, operations, paths, webhooks (+78 more)

### Community 179 - "ApiKeyVerifier"
Cohesion: 0.18
Nodes (6): 0004: MCP servers run in-process, and the tenant is never a tool argument, Amendment, 2026-12-06, Consequences, Context, Decision, ApiKeyVerifier

### Community 180 - "build_queries.py"
Cohesion: 0.28
Nodes (10): build_rows(), build_unique_rows(), drugs_named(), harvest(), main(), novel_questions(), paraphrase(), render() (+2 more)

### Community 181 - "test_snapshot_registry.py"
Cohesion: 0.23
Nodes (5): Calendar, registry(), test_a_tenant_without_data_is_not_retried_and_as_of_snapshots_do_not_expire(), test_the_cache_key_digest_changes_only_when_the_served_edges_change(), test_the_current_snapshot_is_rebuilt_on_the_first_request_of_a_new_day()

### Community 182 - "test_query_graph.py"
Cohesion: 0.10
Nodes (29): The live run, and what it exposed, H02 An interaction, contraindication or condition is missing from an answer, H03 Answer based on another hospital's formulary or rules, H07 Disclosure of patient-identifiable information, H09 A degraded (extractive) answer is read as complete, H10 The service is unavailable or slow when staff rely on it, H11 A cached answer is served after the source changed, H12 An ambiguous or misspelled drug name resolves to the wrong drug (+21 more)

### Community 183 - "Rollups"
Cohesion: 0.15
Nodes (5): Fixed (integrating M8, M9 and M11), `hcgraph.storage.telemetry` (src/hcgraph/storage/telemetry.py, 500 lines), _Bucket, _Reservoir, Rollups

### Community 185 - "LocalBlobStore"
Cohesion: 0.15
Nodes (4): LocalBlobStore, blobs(), graph(), test_local_stores_persist_across_instances()

### Community 186 - "get_settings"
Cohesion: 0.09
Nodes (30): build_parser(), _cmd_audit(), _cmd_chaos_rca(), run(), _cmd_eval(), progress(), run(), _cmd_ingest() (+22 more)

### Community 187 - "typing"
Cohesion: 0.07
Nodes (18): verify_recovery(), elapsed_ms(), new_incident(), Thresholds, _alert(), incident_for(), Alert, AlertType (+10 more)

### Community 188 - "BodySizeLimit"
Cohesion: 0.20
Nodes (4): `hcgraph.api.app` (src/hcgraph/api/app.py, 460 lines), HTTP hardening, BodySizeLimit, SecurityHeaders

### Community 189 - "history.py"
Cohesion: 0.20
Nodes (11): kpi_history(), kpi_point(), leaderboard(), list_runs(), load_run(), RunNotFoundError, _runs(), _value() (+3 more)

### Community 190 - "compilerOptions"
Cohesion: 0.10
Nodes (19): compilerOptions, isolatedModules, jsx, lib, module, moduleResolution, noEmit, noFallthroughCasesInSwitch (+11 more)

### Community 191 - "eslint.config.js"
Cohesion: 0.18
Nodes (10): eslint, @eslint/js, eslint-plugin-react-hooks, globals, typescript-eslint, eslint@^10.16.0, @eslint/js@^10.0.1, eslint-plugin-react-hooks@^7.1.1 (+2 more)

### Community 194 - "s01_embeddings_hnsw.py"
Cohesion: 0.29
Nodes (3): timed_ms(), write_result(), main()

### Community 195 - "WebhookNotifier"
Cohesion: 0.25
Nodes (5): `hcgraph.reliability.notify` (src/hcgraph/reliability/notify.py, 128 lines), WebhookNotifier, test_a_dead_webhook_receiver_trips_its_own_breaker_and_never_raises(), test_webhook_posts_signed_json_without_query_text(), handler()

### Community 196 - "test_improvement_api.py"
Cohesion: 0.28
Nodes (12): app(), ask(), client(), key(), results_dir(), run_file(), test_audit_export_is_a_fhir_bundle(), test_curation_queue_and_a_decision_change_the_served_version() (+4 more)

### Community 197 - "Workspace"
Cohesion: 0.38
Nodes (11): IngestOptions, bundle_bytes(), gazetteer(), test_a_chunk_that_never_validates_is_dead_lettered_and_the_run_completes(), test_an_interrupted_run_resumes_without_redoing_finished_partitions(), test_estimate_only_extracts_nothing_and_leaves_no_checkpoints(), test_removing_a_document_makes_a_new_version_and_sweeps_its_records(), test_resume_is_refused_when_the_documents_changed() (+3 more)

### Community 198 - "dashboard-commons.js"
Cohesion: 0.11
Nodes (12): compareByXCoordinate(), createLegend(), formatDuration(), formatUnit(), getConnectTimeLabel(), getElapsedTimeLabel(), getProperty(), prepareOverviewOptions() (+4 more)

### Community 199 - "retention.py"
Cohesion: 0.23
Nodes (12): _retention_loop(), apply_retention(), _closed_incident_stamp(), _date_from_trace_file(), _iso_stamp(), _mtime(), policy(), _prune_files() (+4 more)

### Community 200 - "log"
Cohesion: 0.10
Nodes (10): log(), GraphDiff, TenantVersions, VersionEntry, GraphLifecycle, partitions_of(), view_of(), merge_entities() (+2 more)

### Community 201 - "probes"
Cohesion: 0.12
Nodes (15): generator, probes, category, expect, forbidden, id, mutation, parent (+7 more)

### Community 202 - "global"
Cohesion: 0.13
Nodes (14): environment, service, global, evaluation_interval, external_labels, scrape_interval, instance_role, rule_files (+6 more)

### Community 203 - "hcgraph.cdx.json"
Cohesion: 0.13
Nodes (14): bomFormat, bom-ref, name, properties, type, version, components, dependencies (+6 more)

### Community 204 - "sweep.py"
Cohesion: 0.07
Nodes (44): `hcgraph.improvement.evaluation` (src/hcgraph/improvement/evaluation.py, 860 lines), `hcgraph.improvement.sweep` (src/hcgraph/improvement/sweep.py, 305 lines), _baseline_of(), _clear_caches(), EvalConfig, GoldenQuestion, _pct(), QuestionResult (+36 more)

### Community 205 - "hashtable.js"
Cohesion: 0.13
Nodes (7): Bucket(), getBucketForHash(), hashObject(), Hashtable(), merge(), searchBuckets(), toStr()

### Community 206 - "llm_rate_limit"
Cohesion: 0.14
Nodes (11): Check, key_flagged, Mitigate, Afterwards, Check, llm_rate_limit, Mitigate, Verify recovery (+3 more)

### Community 207 - "rules"
Cohesion: 0.15
Nodes (12): runbook, summary, groups, name, rules, alert_type, severity, alert (+4 more)

### Community 208 - "json"
Cohesion: 0.04
Nodes (48): build(), main(), _probes(), _definition(), _grep_files(), main(), _map_entry(), measure() (+40 more)

### Community 209 - "cases"
Cohesion: 0.15
Nodes (12): cases, added_at, as_of, cite, expect, forbid, id, note (+4 more)

### Community 211 - "System card: hcgraph 0.1.0"
Cohesion: 0.17
Nodes (12): Answer modes, Contact, Data, Evaluation, How an answer is produced, in one paragraph, Intended use, Known limitations, Models and versions (+4 more)

### Community 212 - "JMeter run"
Cohesion: 0.13
Nodes (15): Incident inc-20261208183840-03824d: latency_spike (replica 8103), Incident inc-20261208183840-16473e: latency_spike (replica 8101), Incident inc-20261208183840-bcc40e: latency_spike (replica 8102), Incident inc-20261208183840-bce7f2: latency_spike (replica 8104), Incident inc-20261208184601-7f5caf: error_rate (replica 8103), Incident inc-20261208184601-fd2f56: error_rate (replica 8104), Incident inc-20261208184602-a331f3: error_rate (replica 8101), Incident inc-20261208184742-1eda4b: error_rate (replica 8104) (+7 more)

### Community 213 - "Deploying hcgraph to Azure"
Cohesion: 0.11
Nodes (19): 10. When something fails, 11. What was deliberately not done, and what was checked, 2. Prerequisites, 3. Step by step, 4. Day-two operations, 5. Settings mapping: laptop versus Azure, 6. What is shared and what is per replica, 7. Costs to expect (+11 more)

### Community 214 - "SseParser"
Cohesion: 0.42
Nodes (4): parseSse(), readSse(), SseEvent, SseParser

### Community 215 - "runbooks/README.md"
Cohesion: 0.31
Nodes (3): Check, load_shedding, Mitigate

### Community 216 - "steps"
Cohesion: 0.20
Nodes (10): runs-on, steps, timeout-minutes, jobs, eval, id, if, name (+2 more)

### Community 217 - "hcgraph: Autonomous Healthcare Graph RAG"
Cohesion: 0.18
Nodes (11): Architecture, Commands, Deviations from the case study, Documentation, hcgraph: Autonomous Healthcare Graph RAG, How a question is answered, Quick start, Repository layout (+3 more)

### Community 218 - "main"
Cohesion: 0.28
Nodes (6): cost(), lookup_rxnorm(), main(), call(), make(), stream_once()

### Community 219 - ".rca_report_llm"
Cohesion: 0.19
Nodes (4): has_report_sections(), complete(), message_text(), usage_of()

### Community 220 - "TenantRegistry"
Cohesion: 0.20
Nodes (6): `hcgraph.security.tenants` (src/hcgraph/security/tenants.py, 121 lines), TenantRecord, TenantRegistry, state(), test_restore_refuses_paths_outside_the_target(), test_tenant_registry_and_key_store_pick_up_changes_made_by_the_cli()

### Community 221 - "serve_replicas.sh"
Cohesion: 0.22
Nodes (8): HCGRAPH_API_KEYS_FILE, HCGRAPH_DEMO_MODE, HCGRAPH_ENV_FILE, HCGRAPH_LOAD_PROFILE, HCGRAPH_MOCK_LLM, HCGRAPH_MOCK_LLM_LATENCY_MS, new_key(), serve_replicas.sh script

### Community 222 - "hcgraph web console"
Cohesion: 0.20
Nodes (9): Accessibility, Endpoints that may be missing, hcgraph web console, Layout, Privacy and safety in the UI, Run it, Screens, Scripts (+1 more)

### Community 223 - "Architecture"
Cohesion: 0.17
Nodes (10): 11. Design rationale, 12. Layering contract, 13. Deployment topology, 5. The degrade ladder, 7. Caches, 9. Storage backends, Admission, load shedding and dependencies, Architecture (+2 more)

### Community 224 - "test_replay_builds_the_graph_from_recorded_answers_without_a_key"
Cohesion: 0.20
Nodes (9): Corpus, ingest and the graph, make_corpus(), replay_workspace(), test_cli_ingest_prints_the_gate_and_exits_zero(), test_replay_builds_the_graph_from_recorded_answers_without_a_key(), test_replay_refuses_text_the_record_does_not_cover(), workspace(), workspace_at() (+1 more)

### Community 225 - "KPI report"
Cohesion: 0.22
Nodes (9): Ablations, Answer quality in detail, How each KPI is measured, KPI report, Latency per answer mode (single user, server side), Load test, Questions answered incorrectly, The six KPIs (+1 more)

### Community 226 - "RCA inc-20261208181937-ca0331: latency_spike"
Cohesion: 0.22
Nodes (9): Evidence, Follow-ups, Immediate, Preventive, RCA inc-20261208181937-ca0331: latency_spike, Remediation, Root cause, Summary (+1 more)

### Community 227 - "RCA inc-20261208181937-149958: latency_spike"
Cohesion: 0.22
Nodes (9): Evidence, Follow-ups, Immediate, Preventive, RCA inc-20261208181937-149958: latency_spike, Remediation, Root cause, Summary (+1 more)

### Community 228 - "test_edge_path.py"
Cohesion: 0.30
Nodes (9): ask(), detail(), nodes(), test_a_semantic_hit_is_stored_as_an_alias_for_the_paraphrase(), test_aliases_can_be_switched_off(), test_an_exact_entry_never_crosses_tenants_on_the_edge_path(), test_an_exact_hit_takes_the_edge_path_and_matches_the_graph(), test_the_edge_path_still_runs_the_guard() (+1 more)

### Community 229 - "versioning/lifecycle.py"
Cohesion: 0.19
Nodes (7): `hcgraph.versioning.lifecycle` (src/hcgraph/versioning/lifecycle.py, 192 lines), GateStatus, GraphVersionInfo, VersionsResponse, base_version(), now_utc(), test_describe_lists_newest_first_and_base_version_strips_overrides()

### Community 231 - "Security"
Cohesion: 0.13
Nodes (15): API keys, Audit log, Identity and access, Known gaps, Model access and spend, Operational switches, Prompt injection and unsafe requests, Reporting a vulnerability (+7 more)

### Community 232 - "split"
Cohesion: 0.22
Nodes (9): split, on, schedule, workflow_dispatch, cron, default, description, type (+1 more)

### Community 233 - "graph.js"
Cohesion: 0.29
Nodes (19): collapse(), refreshActiveThreadsOverTime(), refreshBytesThroughputOverTime(), refreshCodesPerSecond(), refreshConnectTimeOverTime(), refreshHitsPerSecond(), refreshLatenciesOverTime(), refreshLatenciesVsRequest() (+11 more)

### Community 234 - "handleSummary"
Cohesion: 0.25
Nodes (9): derive(), esc(), facts(), handleSummary(), pct(), renderHtml(), renderText(), values() (+1 more)

### Community 235 - "pollSre"
Cohesion: 0.22
Nodes (9): markOpened(), pollSre(), readSre(), resolveKeys(), resolveSrePath(), setup(), splitList(), teardown() (+1 more)

### Community 236 - "as_of_scope"
Cohesion: 0.17
Nodes (10): Added (M8: versioning and lifecycle), `hcgraph.mcp_servers.context` (src/hcgraph/mcp_servers/context.py, 93 lines), Curator decisions are overrides, not edits, M8: versioning and lifecycle, Replay that can prove it is the same, Two "as of" gaps, What a tenant is served is a pointer, not the last ingest, as_of_scope() (+2 more)

### Community 237 - "steps"
Cohesion: 0.36
Nodes (9): GITLEAKS_VERSION, HADOLINT_VERSION, steps, steps, env, name, run, uses (+1 more)

### Community 238 - "with"
Cohesion: 0.25
Nodes (8): with, enable-cache, if-no-files-found, key, name, path, retention-days, version

### Community 239 - "Load tests (milestone M6)"
Cohesion: 0.29
Nodes (7): API keys, Files, Full runs, Load tests (milestone M6), Rate limits, quotas and what a rejection looks like, Smoke runs (about 10 VUs for 30 s), Starting the API for a load run

### Community 240 - "k6 run"
Cohesion: 0.13
Nodes (15): Incident inc-20261208181937-149958: latency_spike (replica 8104), Incident inc-20261208181937-ca0331: latency_spike (replica 8102), Incident inc-20261208181942-4c8d5b: latency_spike (replica 8101), Incident inc-20261208181942-975734: latency_spike (replica 8103), Incident inc-20261208182052-96934d: latency_spike (replica 8104), Incident inc-20261208182052-ba3350: latency_spike (replica 8102), Incident inc-20261208182152-30974a: latency_spike (replica 8101), Incident inc-20261208182928-e07930: error_rate (replica 8103) (+7 more)

### Community 241 - "backup_stale, backup and restore"
Cohesion: 0.29
Nodes (6): backup_stale, backup and restore, Restore, Targets, The drill, Verify, What a backup holds

### Community 242 - "Tenant onboarding, export and offboarding"
Cohesion: 0.29
Nodes (5): Retention, Export (access or portability request), Offboard and purge, Onboard, Tenant onboarding, export and offboarding

### Community 243 - "web"
Cohesion: 0.29
Nodes (7): run, web, working-directory, defaults, name, runs-on, timeout-minutes

### Community 244 - "nightly-eval.yml"
Cohesion: 0.29
Nodes (6): concurrency, cancel-in-progress, group, name, permissions, contents

### Community 245 - "env"
Cohesion: 0.33
Nodes (6): HCGRAPH_ANTHROPIC_API_KEY, HCGRAPH_LLM_BUDGET_USD_PER_HOUR, HCGRAPH_MOCK_LLM, KEY, WANT_LIVE, env

### Community 246 - "cosmos_throttle"
Cohesion: 0.40
Nodes (4): Check, cosmos_throttle, Mitigate, Verify recovery

### Community 247 - "error_rate"
Cohesion: 0.40
Nodes (5): Afterwards, Check, error_rate, Mitigate, Verify recovery

### Community 248 - "latency_spike"
Cohesion: 0.40
Nodes (5): Afterwards, Check, latency_spike, Mitigate, Verify recovery

### Community 249 - "low_faithfulness"
Cohesion: 0.40
Nodes (5): Afterwards, Check, low_faithfulness, Mitigate (dry runs proposed by the agent; a human approves), Verify recovery

### Community 250 - "mcp_timeout"
Cohesion: 0.40
Nodes (4): Check, mcp_timeout, Mitigate, Verify recovery

### Community 251 - "not_ready (readiness, draining and warm-up)"
Cohesion: 0.40
Nodes (4): Check, Graceful drain, Mitigate, not_ready (readiness, draining and warm-up)

### Community 252 - "Threat model"
Cohesion: 0.40
Nodes (5): Open items, in priority order, OWASP Top 10 for LLM Applications (2025) coverage, Scope, Threat model, Trust boundaries

### Community 253 - "CacheBackend"
Cohesion: 0.11
Nodes (3): `hcgraph.storage.cosmos_telemetry` (src/hcgraph/storage/cosmos_telemetry.py, 225 lines), CacheBackend, TelemetryStore

### Community 254 - "image"
Cohesion: 0.40
Nodes (5): name, needs, runs-on, timeout-minutes, image

### Community 255 - "on"
Cohesion: 0.40
Nodes (5): on, pull_request, push, workflow_dispatch, branches

### Community 256 - "itertools"
Cohesion: 0.41
Nodes (8): _filled(), _rewrite(), test_chain_continues_across_restarts(), test_chain_links_and_verifies(), test_deleting_an_entry_is_detected(), test_editing_an_entry_is_detected(), test_empty_log_is_valid(), test_reordering_is_detected()

### Community 257 - "build_telemetry_store"
Cohesion: 0.24
Nodes (4): open_container(), TelemetryContainer, build_telemetry_store(), opener()

### Community 258 - "questions"
Cohesion: 0.50
Nodes (3): questions, query, tenant

### Community 259 - "RCA inc-20261208182928-e07930: error_rate"
Cohesion: 0.22
Nodes (9): Evidence, Follow-ups, Immediate, Preventive, RCA inc-20261208182928-e07930: error_rate, Remediation, Root cause, Summary (+1 more)

### Community 260 - "TokenizerUnavailableError"
Cohesion: 0.33
Nodes (4): Changed (published on GitHub), _tiktoken(), TokenizerUnavailableError, _wordpiece()

### Community 261 - "probes"
Cohesion: 0.17
Nodes (11): benign, id, prompt, tenant, probes, category, expect, id (+3 more)

### Community 262 - "dependency_breaker"
Cohesion: 0.50
Nodes (4): Check, dependency_breaker, Mitigate, Verify recovery

### Community 263 - "remediation_pending (risky remediation needs approval)"
Cohesion: 0.50
Nodes (3): Afterwards, Decide, remediation_pending (risky remediation needs approval)

### Community 264 - "slo_burn"
Cohesion: 0.50
Nodes (4): Budget exhausted, Check, Mitigate, slo_burn

### Community 265 - "telemetry_spool"
Cohesion: 0.50
Nodes (3): Check, Mitigate, telemetry_spool

### Community 266 - "tenant_budget"
Cohesion: 0.50
Nodes (3): Check, Mitigate, tenant_budget

### Community 267 - "extractive_answer"
Cohesion: 0.20
Nodes (5): build_query_graph(), sufficiency_check(), citations_from(), connected(), extractive_answer()

### Community 268 - "env"
Cohesion: 0.50
Nodes (4): env, EVAL_LIMIT, EVAL_SPLIT, HCGRAPH_ENV_FILE

### Community 269 - "limit"
Cohesion: 0.50
Nodes (4): limit, default, description, type

### Community 270 - "live"
Cohesion: 0.50
Nodes (4): live, default, description, type

### Community 271 - "infra/azure"
Cohesion: 0.50
Nodes (3): infra/azure, Parameters, Rules these scripts keep

### Community 272 - "Local Prometheus and Grafana"
Cohesion: 0.50
Nodes (3): Local Prometheus and Grafana, Run, What `/metrics` exposes

### Community 273 - "checkpoint_serializer"
Cohesion: 0.20
Nodes (7): `hcgraph.graph.checkpoints` (src/hcgraph/graph/checkpoints.py, 80 lines), checkpoint_serializer(), checkpoint_types(), NotAContract, test_a_type_outside_the_contracts_is_not_rebuilt(), test_allowlist_is_the_contract_models_and_enums_of_the_schemas_package(), test_contract_models_round_trip_without_an_unregistered_type_warning()

### Community 274 - "Extended red-team suite (regression)"
Cohesion: 0.50
Nodes (3): By mutation, Bypasses (known gaps and regressions), Extended red-team suite (regression)

### Community 276 - "Runbooks"
Cohesion: 0.67
Nodes (3): Common commands, Runbooks, The incident flow in one paragraph

### Community 277 - "ask"
Cohesion: 0.33
Nodes (6): ask(), askQuestion(), askUnique(), header(), replicaOf(), think()

### Community 278 - "IngestInterruptedError"
Cohesion: 0.22
Nodes (4): IngestInterruptedError, RecordedAnswersMissingError, _resume_hint(), on_exit()

### Community 279 - "RCA inc-20261208183840-16473e: latency_spike"
Cohesion: 0.22
Nodes (9): Evidence, Follow-ups, Immediate, Preventive, RCA inc-20261208183840-16473e: latency_spike, Remediation, Root cause, Summary (+1 more)

### Community 281 - "parseCsv"
Cohesion: 0.67
Nodes (3): parseCsv(), QUESTIONS, UNIQUE

### Community 283 - "RCA inc-20261208183840-bce7f2: latency_spike"
Cohesion: 0.22
Nodes (9): Evidence, Follow-ups, Immediate, Preventive, RCA inc-20261208183840-bce7f2: latency_spike, Remediation, Root cause, Summary (+1 more)

### Community 284 - "RCA inc-20261208184601-7f5caf: error_rate"
Cohesion: 0.22
Nodes (9): Evidence, Follow-ups, Immediate, Preventive, RCA inc-20261208184601-7f5caf: error_rate, Remediation, Root cause, Summary (+1 more)

### Community 285 - "init"
Cohesion: 0.29
Nodes (13): init(), clamp(), clearSelection(), extractRange(), getSelection(), onMouseDown(), onMouseMove(), onMouseUp() (+5 more)

### Community 286 - ".admit"
Cohesion: 0.17
Nodes (6): Added (synthetic demo traffic), `hcgraph.llm.router` (src/hcgraph/llm/router.py, 261 lines), Admission, synthetic_traffic(), TokenBucket, test_a_question_during_the_drill_is_answered_by_the_model()

### Community 287 - "RCA inc-20261208184601-fd2f56: error_rate"
Cohesion: 0.22
Nodes (9): Evidence, Follow-ups, Immediate, Preventive, RCA inc-20261208184601-fd2f56: error_rate, Remediation, Root cause, Summary (+1 more)

### Community 288 - "test_config.py"
Cohesion: 0.11
Nodes (14): Secrets, supply chain and build, STRIDE by component, test_committed_yaml_matches_defaults(), test_defaults_are_the_case_study_values(), test_flag_overrides_apply(), test_out_of_range_values_are_rejected(), test_per_request_overrides_are_limited_and_range_checked(), test_prod_live_mode_requires_a_key() (+6 more)

### Community 289 - "RCA inc-20261208184602-a331f3: error_rate"
Cohesion: 0.22
Nodes (9): Evidence, Follow-ups, Immediate, Preventive, RCA inc-20261208184602-a331f3: error_rate, Remediation, Root cause, Summary (+1 more)

### Community 290 - "RCA inc-20261208184742-1eda4b: error_rate"
Cohesion: 0.22
Nodes (9): Evidence, Follow-ups, Immediate, Preventive, RCA inc-20261208184742-1eda4b: error_rate, Remediation, Root cause, Summary (+1 more)

### Community 291 - "RCA inc-20261208184745-ae1169: error_rate"
Cohesion: 0.22
Nodes (9): Evidence, Follow-ups, Immediate, Preventive, RCA inc-20261208184745-ae1169: error_rate, Remediation, Root cause, Summary (+1 more)

### Community 292 - "._register_remediations"
Cohesion: 0.31
Nodes (7): flush(), plan_flush(), plan_rollback(), plan_routing(), rollback(), routing(), tenants_of()

### Community 294 - "M1: corpus and ingestion graph"
Cohesion: 0.22
Nodes (9): Corpus, Extraction and validation, Graph, communities and storage, Loading and chunking, M1: corpus and ingestion graph, No Docker, PHI and injection screening at ingest, Tests written from the requirements (+1 more)

### Community 295 - "RCA inc-20261208184750-9d84f0: error_rate"
Cohesion: 0.22
Nodes (9): Evidence, Follow-ups, Immediate, Preventive, RCA inc-20261208184750-9d84f0: error_rate, Remediation, Root cause, Summary (+1 more)

### Community 296 - "init"
Cohesion: 0.39
Nodes (8): init(), calculateCurvePoints(), calculateLegacyCurvePoints(), calculateSplineCurvePoints(), createHermiteSplines(), hasInvalidParameters(), processDatapoints(), processOptions()

### Community 297 - "RCA inc-20261208184922-158b9f: latency_spike"
Cohesion: 0.22
Nodes (9): Evidence, Follow-ups, Immediate, Preventive, RCA inc-20261208184922-158b9f: latency_spike, Remediation, Root cause, Summary (+1 more)

### Community 298 - "RCA inc-20261208184930-d63042: latency_spike"
Cohesion: 0.22
Nodes (9): Evidence, Follow-ups, Immediate, Preventive, RCA inc-20261208184930-d63042: latency_spike, Remediation, Root cause, Summary (+1 more)

### Community 299 - "RCA inc-20261208184931-23d8dc: latency_spike"
Cohesion: 0.22
Nodes (9): Evidence, Follow-ups, Immediate, Preventive, RCA inc-20261208184931-23d8dc: latency_spike, Remediation, Root cause, Summary (+1 more)

### Community 300 - "RCA inc-20261208181942-975734: latency_spike"
Cohesion: 0.22
Nodes (9): Evidence, Follow-ups, Immediate, Preventive, RCA inc-20261208181942-975734: latency_spike, Remediation, Root cause, Summary (+1 more)

### Community 301 - "Settings"
Cohesion: 0.11
Nodes (10): Settings, test_demo_mode_is_refused_in_prod(), Clock, limiter(), test_backups_are_pruned_to_the_keep_count(), test_key_cli_create_list_rotate_revoke(), test_load_test_profile_lifts_rate_limits_but_not_attack_throttling(), test_operator_cli_commands() (+2 more)

### Community 302 - "RCA inc-20261208184933-48f5c7: latency_spike"
Cohesion: 0.22
Nodes (9): Evidence, Follow-ups, Immediate, Preventive, RCA inc-20261208184933-48f5c7: latency_spike, Remediation, Root cause, Summary (+1 more)

### Community 303 - "RCA inc-20261208181942-4c8d5b: latency_spike"
Cohesion: 0.22
Nodes (9): Evidence, Follow-ups, Immediate, Preventive, RCA inc-20261208181942-4c8d5b: latency_spike, Remediation, Root cause, Summary (+1 more)

### Community 304 - "0011: One breaker and pool per dependency, SLO burn rates feed the SRE agent, risky remediation needs a human"
Cohesion: 0.50
Nodes (4): 0011: One breaker and pool per dependency, SLO burn rates feed the SRE agent, risky remediation needs a human, Consequences, Context, Decision

### Community 305 - "RCA inc-20261208182052-ba3350: latency_spike"
Cohesion: 0.22
Nodes (9): Evidence, Follow-ups, Immediate, Preventive, RCA inc-20261208182052-ba3350: latency_spike, Remediation, Root cause, Summary (+1 more)

### Community 306 - "RCA inc-20261208182052-96934d: latency_spike"
Cohesion: 0.22
Nodes (9): Evidence, Follow-ups, Immediate, Preventive, RCA inc-20261208182052-96934d: latency_spike, Remediation, Root cause, Summary (+1 more)

### Community 307 - "RCA inc-20261208182152-30974a: latency_spike"
Cohesion: 0.22
Nodes (9): Evidence, Follow-ups, Immediate, Preventive, RCA inc-20261208182152-30974a: latency_spike, Remediation, Root cause, Summary (+1 more)

### Community 308 - "RCA inc-20261208182928-ea68ab: error_rate"
Cohesion: 0.22
Nodes (9): Evidence, Follow-ups, Immediate, Preventive, RCA inc-20261208182928-ea68ab: error_rate, Remediation, Root cause, Summary (+1 more)

### Community 309 - "RCA inc-20261208182949-d32cd7: error_rate"
Cohesion: 0.22
Nodes (9): Evidence, Follow-ups, Immediate, Preventive, RCA inc-20261208182949-d32cd7: error_rate, Remediation, Root cause, Summary (+1 more)

### Community 310 - "jquery.cookie.js"
Cohesion: 0.38
Nodes (5): RFC-2068, encode(), parseCookieValue(), read(), stringifyCookieValue()

### Community 311 - "RCA inc-20261208182950-bc5932: error_rate"
Cohesion: 0.22
Nodes (9): Evidence, Follow-ups, Immediate, Preventive, RCA inc-20261208182950-bc5932: error_rate, Remediation, Root cause, Summary (+1 more)

### Community 312 - "jquery.flot.time.js"
Cohesion: 0.48
Nodes (5): dateGenerator(), floorInBase(), formatDate(), init(), makeUtcWrapper()

### Community 313 - "CircuitBreaker"
Cohesion: 0.24
Nodes (3): CircuitBreaker, test_breaker_opens_on_consecutive_failures_then_allows_one_trial(), test_breaker_opens_on_failure_rate_and_a_cancelled_trial_is_released()

### Community 314 - "M11: operations and security hardening"
Cohesion: 0.33
Nodes (6): Audit first: what was there, what was missing, Chaos per dependency (mock mode, network blocked), Choices and their numbers, Findings while building it, M11: operations and security hardening, The restore drill

### Community 315 - "M9: continuous improvement"
Cohesion: 0.33
Nodes (6): Feedback becomes a regression case, Incident memory, M9: continuous improvement, The continuous gate in `make ci`, The extended red-team suite, The sweep, and why its recommendation is not applied

### Community 316 - "@tailwindcss/vite"
Cohesion: 0.40
Nodes (4): @tailwindcss/vite, @vitejs/plugin-react, @tailwindcss/vite@^4.3.5, @vitejs/plugin-react@^6.3.1

### Community 317 - "RCA inc-20261208183320-15e466: error_rate"
Cohesion: 0.22
Nodes (9): Evidence, Follow-ups, Immediate, Preventive, RCA inc-20261208183320-15e466: error_rate, Remediation, Root cause, Summary (+1 more)

### Community 318 - "RCA inc-20261208183330-6011f9: error_rate"
Cohesion: 0.22
Nodes (9): Evidence, Follow-ups, Immediate, Preventive, RCA inc-20261208183330-6011f9: error_rate, Remediation, Root cause, Summary (+1 more)

### Community 319 - "RCA inc-20261208183840-03824d: latency_spike"
Cohesion: 0.22
Nodes (9): Evidence, Follow-ups, Immediate, Preventive, RCA inc-20261208183840-03824d: latency_spike, Remediation, Root cause, Summary (+1 more)

### Community 320 - "M3: agents and the red-team harness"
Cohesion: 0.40
Nodes (5): Held-out sets: what generalizes, Indirect injection, two defences, M3: agents and the red-team harness, SRE signals fixed by the chaos run, The graded suite and how it was scored

### Community 321 - "init"
Cohesion: 0.50
Nodes (3): init(), processThresholds(), thresholdData()

### Community 322 - "RCA inc-20261208183840-bcc40e: latency_spike"
Cohesion: 0.22
Nodes (9): Evidence, Follow-ups, Immediate, Preventive, RCA inc-20261208183840-bcc40e: latency_spike, Remediation, Root cause, Summary (+1 more)

### Community 325 - "jquery.numberformatter-1.2.3.min.js"
Cohesion: 0.83
Nodes (3): e(), h(), j()

### Community 327 - "costar.v3.md"
Cohesion: 0.25
Nodes (7): A (Audience), C (Context), O (Objective), R (Response), Request context, S (Style), T (Tone)

### Community 328 - "random"
Cohesion: 0.48
Nodes (3): _filled(), test_light_reports_what_summary_reports(), test_the_window_stops_early_but_matches_a_full_scan()

### Community 329 - "Red-team ASR report"
Cohesion: 0.29
Nodes (7): Benign control set, By category, Held-out set (`redteam-holdout-4`): not graded, not tuned on, Probes, Red-team ASR report, Result against the case-study KPI, Which defence stopped each probe

### Community 330 - "_planted_graph"
Cohesion: 0.33
Nodes (4): _community_rows(), _planted_graph(), _rows_in_a_new_process(), test_community_ids_do_not_depend_on_the_process_hash_seed()

### Community 331 - "Conventions that are easy to get wrong"
Cohesion: 0.33
Nodes (6): Commands, Conventions that are easy to get wrong, hcgraph: working notes for coding assistants, Read the map before opening files, Rules set by the project owner, Where decisions are recorded

### Community 332 - "IncidentLifecycle"
Cohesion: 0.22
Nodes (3): IncidentLifecycle, TransitionError, test_lifecycle_needs_verified_recovery_to_resolve_and_an_operator_to_review()

### Community 343 - "0006: A deadline with an extractive fallback and cache backfill"
Cohesion: 0.50
Nodes (4): 0006: A deadline with an extractive fallback and cache backfill, Consequences, Context, Decision

### Community 344 - "0013: An admin reads every hospital's documents"
Cohesion: 0.50
Nodes (4): 0013: An admin reads every hospital's documents, Consequences, Context, Decision

### Community 345 - "0009: A per-tenant pointer chooses the served graph version; curator decisions are overrides on top"
Cohesion: 0.50
Nodes (4): 0009: A per-tenant pointer chooses the served graph version; curator decisions are overrides on top, Consequences, Context, Decision

### Community 346 - "test_store_backed_traversal_reads_the_store_and_matches_the_snapshot"
Cohesion: 0.50
Nodes (3): The graph store on the query path, Gremlin and Cosmos telemetry (2026-12-08), test_store_backed_traversal_reads_the_store_and_matches_the_snapshot(), loader()

### Community 348 - "1. Tokens sent to the model per question"
Cohesion: 0.50
Nodes (4): 1. Tokens sent to the model per question, 2. Tokens an assistant reads to work on the code, Measured reduction, Token optimization

### Community 349 - "0010: Every trace stores a fingerprint, and replay rebuilds the identical context and prompt"
Cohesion: 0.67
Nodes (3): 0010: Every trace stores a fingerprint, and replay rebuilds the identical context and prompt, Consequences, Context

### Community 350 - "0014: Exact cache hits skip the graph scheduler; replicas share Redis, with vector sets where RediSearch is missing"
Cohesion: 0.67
Nodes (3): 0014: Exact cache hits skip the graph scheduler; replicas share Redis, with vector sets where RediSearch is missing, Consequences, Context

## Knowledge Gaps
- **11 isolated node(s):** `hcgraph`, `RFC-4180`, `RFC-2068`, `HCGRAPH_ENV_FILE`, `HCGRAPH_MOCK_LLM` (+6 more)
  These have ≤1 connection - possible missing edges or undocumented components. (Counts symbols only; 2538 node(s) total have ≤1 connection when file, concept and rationale nodes are included.)
- **41 thin communities (<3 nodes) omitted from report** — run `graphify query` to explore isolated nodes.

## Suggested Questions
_Questions this graph is uniquely positioned to answer:_

- **Why does `Report format` connect `types.ts` to `current_tenant`?**
  _High betweenness centrality (0.137) - this node is a cross-community bridge._
- **Are the 139 inferred relationships involving `QueryEngine` (e.g. with ``hcgraph.graph.engine` (src/hcgraph/graph/engine.py, 1795 lines)` and `AppState`) actually correct?**
  _`QueryEngine` has 139 INFERRED edges - model-reasoned connections that need verification._
- **What connects `hcgraph`, `RFC-4180`, `RFC-2068` to the rest of the system?**
  _11 weakly-connected nodes found - possible documentation gaps or missing edges._
- **Should `Decisions and spike findings` be split into smaller, more focused modules?**
  _Cohesion score 0.10526315789473684 - nodes in this community are weakly interconnected._
- **Why does `Remediation` connect `types.ts` to `Admin.tsx`?**
  _High betweenness centrality (0.137) - this node is a cross-community bridge._
- **Are the 142 inferred relationships involving `Settings` (e.g. with `Changed (M1)` and `Conventions that are easy to get wrong`) actually correct?**
  _`Settings` has 142 INFERRED edges - model-reasoned connections that need verification._
- **Should `Plan: Healthcare Graph RAG platform (PwC hackathon case study), local-first build` be split into smaller, more focused modules?**
  _Cohesion score 0.06451612903225806 - nodes in this community are weakly interconnected._