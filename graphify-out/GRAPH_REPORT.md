# Graph Report - Hackathon  (2026-12-06)

## Corpus Check
- 456 files · ~691,391 words
- Verdict: corpus is large enough that graph structure adds value.
- Unclassified: 65 file(s) not represented in the graph (top: .less 17, .scss 14, .jsonl 9)

## Summary
- 7193 nodes · 19776 edges · 337 communities (293 shown, 44 thin omitted)
- Extraction: 89% EXTRACTED · 11% INFERRED · 0% AMBIGUOUS · INFERRED: 2162 edges (avg confidence: 0.91)
- Token cost: 0 input · 0 output

## Graph Freshness
- Built from commit: `7cddafa5`
- Run `git rev-parse HEAD` and compare to check if the graph is stale.
- Run `graphify update .` after code changes (no API cost).

## Community Hubs (Navigation)
- Decisions and spike findings
- Plan: Healthcare Graph RAG platform (PwC hackathon case study), local-first build
- engine.py
- schemas/__init__.py
- Operations.tsx
- GraphStore
- s03_mcp.py
- RedTeam.tsx
- ingest_graph.py
- Settings
- ci.yml
- s02_langgraph.py
- load_hyperparameters
- security/__init__.py
- Hyperparameters
- pytest
- Plot
- json
- test_api.py
- test_ingest.py
- Chunk
- get_settings
- prompts.py
- Plot
- Codebase map
- BlockKind
- excanvas.js
- _dosing_section
- isolated_settings
- hooks
- typed_tools.py
- keys
- _Recorder
- Icon
- costar.v1.md
- test_communities.py
- routes_admin.py
- extraction.v1.md
- Changelog
- guard.v1.md
- Block
- test_reliability.py
- hcgraph
- State
- DagView.tsx
- GraphService
- yaml
- test_redteam.py
- rca.py
- CosmosGraphStore
- LlmExtractor
- _gazetteer
- sources.tsx
- CachedEmbeddings
- SemanticLayer
- local.py
- test_snapshot.py
- sees_all_tenants
- Concept
- test_storage_contract.py
- ingest.py
- test_quality.py
- format.ts
- extraction.py
- Settings
- test_normalization.py
- SpendLedger
- SloTracker
- RuleBasedExtractor
- CacheBackend
- routes_lifecycle.py
- BlobStore
- Query graph and the language model
- test_phi_injection.py
- HnswIndex
- blobs
- drugs
- mock.py
- routes_reliability.py
- ._upsert_embedded
- routes_graph.py
- manifest.json
- re
- AuditLog
- Retriever
- TenantMeter
- load_gazetteer
- k6_stress_test.js
- LocalGraphStore
- tenants
- JMeter run
- QueryEngine
- test_chunking.py
- gate.py
- interactions
- NEWS.md
- FaultKind
- ._dir
- DemoTraffic
- operations/tenants.py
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
- snapshot.py
- 0006: A deadline with an extractive fallback and cache backfill
- enzymes
- LocalBlobStore
- counts
- .__init__
- VersionRegistry
- test_guard_classifier_cache.py
- app.py
- build_query_graph
- Ingest report
- regression.py
- 0005: Everything that can change an answer carries a version
- 0007: One partition per tenant, and the shared library is one more partition
- 0008: The model's extraction answers are recorded and committed
- QueryCaches
- current_tenant
- test_api_hardening.py
- queue.py
- ResilientCache
- sbadmin2-1.0.7/bower.json
- Flot Reference
- edge_view
- Dependency
- deploy.sh script
- RCA inc-20261205132157-e18f7b: low_faithfulness
- tracing.py
- Priority
- ast_map.py
- routes_redteam.py
- dependencies
- RequestLimiter
- attacks
- demo_traffic.yaml
- ObservabilityAgent
- .rca_report_llm
- devDependencies
- yaml
- questions
- probes
- log
- routes_query.py
- probes
- probes
- probes
- package.json
- flot/excanvas.min.js
- with
- costar.v2.md
- Red-team ASR report
- scripts
- jquery/.bower.json
- jquery.flot.axislabels.js
- RemediationBook
- README.md
- init
- questions
- types.ts
- 0004: MCP servers run in-process, and the tenant is never a tool argument
- storage/lifecycle.py
- test_snapshot_registry.py
- Any
- GraphExplorer.tsx
- argparse
- main
- mutate.py
- Identity and access
- ._bounded
- compilerOptions
- eslint.config.js
- test_query_state_cycles_and_appends_trace
- test_engine_operations.py
- test_improvement_api.py
- WebhookNotifier
- dashboard-commons.js
- retention.py
- storage/lifecycle.py
- probes
- global
- hcgraph.cdx.json
- sweep.py
- hashtable.js
- llm_rate_limit
- rules
- extractive_answer
- cases
- js/excanvas.min.js
- System card: hcgraph 0.1.0
- _run_one
- Deploying hcgraph to Azure
- SseParser
- runbooks/README.md
- steps
- hcgraph: Autonomous Healthcare Graph RAG
- RCA inc-20261206041904-9c5db5: latency_spike
- metisMenu/.bower.json
- TenantRegistry
- serve_replicas.sh
- hcgraph web console
- Architecture
- KPI report
- RCA inc-20261205193735-08d149: latency_spike
- RCA inc-20261205193840-319eb7: latency_spike
- RCA inc-20261205193855-f5b221: latency_spike
- RCA inc-20261205193910-b0b8a2: latency_spike
- RCA inc-20261205193910-cc99ba: latency_spike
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
- 1. Tokens sent to the model per question
- image
- on
- RCA inc-20261206041905-d2a502: latency_spike
- questions
- RCA inc-20261206041905-c1d4e3: latency_spike
- Hazard log
- dependency_breaker
- remediation_pending (risky remediation needs approval)
- slo_burn
- telemetry_spool
- tenant_budget
- bootstrap/.bower.json
- env
- limit
- live
- infra/azure
- Local Prometheus and Grafana
- font-awesome/.bower.json
- Extended red-team suite (regression)
- incident_lifecycle.md
- Runbooks
- askQuestion
- flot.jquery.json
- flot/.bower.json
- durationSeconds
- parseCsv
- jquery.tablesorter.min.js
- jquery/bower.json
- init
- [Bootstrap](http://getbootstrap.com)
- jquery-ui.min.js
- font-awesome/bower.json
- metisMenu [![Build Status](https://secure.travis-ci.org/onokumus/metisMenu.png?branch=master)](https://travis-ci.org/onokumus/metisMenu)
- ._register_remediations
- M1: corpus and ingestion graph
- flot/package.json
- init
- init
- jquery.flot.categories.js
- Clock
- costar_prompt
- normalize
- IngestInterruptedError
- Contributing to Flot
- Frequently asked questions
- jquery.flot.errorbars.js
- init
- jquery.cookie.js
- component.json
- jquery.flot.time.js
- CircuitBreaker
- M11: operations and security hardening
- M9: continuous improvement
- @tailwindcss/vite
- jquery.flot.navigate.js
- [Start Bootstrap](http://startbootstrap.com/) - [SB Admin 2](http://startbootstrap.com/template-overviews/sb-admin-2/)
- M8: versioning and lifecycle
- M3: agents and the red-team harness
- init
- flot.tooltip/bower.json
- M4: evaluation and KPIs
- jquery.numberformatter-1.2.3.min.js
- init
- init
- jquery.flot.image.js
- init
- IncidentLifecycle
- init
- jquery.flot.symbol.js
- .travis.yml
- 0009: A per-tenant pointer chooses the served graph version; curator decisions are overrides on top
- 0010: Every trace stores a fingerprint, and replay rebuilds the identical context and prompt

## God Nodes (most connected - your core abstractions)
1. `QueryEngine` - 161 edges
2. `Settings` - 157 edges
3. `Codebase map` - 120 edges
4. `Gazetteer` - 102 edges
5. `Record` - 101 edges
6. `State` - 85 edges
7. `get_settings()` - 85 edges
8. `cx()` - 75 edges
9. `GraphSnapshot` - 69 edges
10. `Icon()` - 64 edges

## Surprising Connections (you probably didn't know these)
- `Added (final integration)` --references--> `fuzzy_decision()`  [INFERRED]
  CHANGELOG.md → src/hcgraph/graph/query_graph.py
- `Fixed (M1, found by the unit tests before the milestone was committed)` --references--> `LoaderError`  [INFERRED]
  CHANGELOG.md → src/hcgraph/pipelines/loaders.py
- `Admission, load shedding and dependencies` --references--> `admit_query()`  [INFERRED]
  docs/ARCHITECTURE.md → src/hcgraph/api/deps.py
- ``hcgraph.agents.observability` (src/hcgraph/agents/observability.py, 204 lines)` --references--> `ObservabilityAgent`  [INFERRED]
  docs/CODEBASE_MAP.md → src/hcgraph/agents/observability.py
- ``hcgraph.config` (src/hcgraph/config.py, 439 lines)` --references--> `get_settings()`  [INFERRED]
  docs/CODEBASE_MAP.md → src/hcgraph/config.py

## Import Cycles
- None detected.

## Communities (337 total, 44 thin omitted)

### Community 0 - "Decisions and spike findings"
Cohesion: 0.15
Nodes (13): Decisions and spike findings, Environment notes, Final integration: the 1,000-VU load test, Gate result, M2: query graph, MCP, tools and caches, One process is CPU-bound, Replicas, as in the deployment, Spike 1: embeddings and HNSW (`spikes/s01_embeddings_hnsw.py`) (+5 more)

### Community 1 - "Plan: Healthcare Graph RAG platform (PwC hackathon case study), local-first build"
Cohesion: 0.05
Nodes (36): Commands, hcgraph: working notes for coding assistants, Read the map before opening files, Rules set by the project owner, Where decisions are recorded, Architecture, Backlog (Tier 3, not planned now), Caches (Redis; tenant-scoped, keyed with graph, prompt and model version, with TTL) (+28 more)

### Community 2 - "engine.py"
Cohesion: 0.04
Nodes (23): main(), build(), main(), ExtractedTriple, Extraction, prompt_sha256(), _canaries(), bootstrap() (+15 more)

### Community 3 - "schemas/__init__.py"
Cohesion: 0.06
Nodes (28): verify_recovery(), Thresholds, add_usage(), usage_of(), add_stage_ms(), IngestState, OpsState, RetrievedEdge (+20 more)

### Community 4 - "Operations.tsx"
Cohesion: 0.09
Nodes (119): describeError(), isApiError(), AboutPanel(), ChartPalette, EntityDrawer(), Markdown(), act(), ACTIONS (+111 more)

### Community 6 - "s03_mcp.py"
Cohesion: 0.04
Nodes (30): percentiles(), timed_ms(), write_result(), main(), build_server(), lookup_rxnorm(), free_port(), in_process() (+22 more)

### Community 7 - "RedTeam.tsx"
Cohesion: 0.08
Nodes (30): ApiError, buildUrl(), errorFrom(), QueryParams, rawRequest(), request(), RequestOptions, setApiKey() (+22 more)

### Community 8 - "ingest_graph.py"
Cohesion: 0.03
Nodes (104): `hcgraph.pipelines.loaders` (src/hcgraph/pipelines/loaders.py, 792 lines), write_pdf(), _window(), count_tokens(), Block, blocks_to_markdown(), heading(), markdown_to_blocks() (+96 more)

### Community 9 - "Settings"
Cohesion: 0.17
Nodes (11): Conventions that are easy to get wrong, `hcgraph.cli` (src/hcgraph/cli.py, 595 lines), `hcgraph.llm.capabilities` (src/hcgraph/llm/capabilities.py, 93 lines), `hcgraph.llm.factory` (src/hcgraph/llm/factory.py, 68 lines), applied_temperature(), capabilities(), estimate_cost_usd(), ModelCapabilities (+3 more)

### Community 10 - "ci.yml"
Cohesion: 0.13
Nodes (14): concurrency, cancel-in-progress, group, env, HCGRAPH_ENV_FILE, HCGRAPH_MOCK_LLM, jobs, python (+6 more)

### Community 11 - "s02_langgraph.py"
Cohesion: 0.14
Nodes (9): approval(), build_cyclic(), build_linear(), main(), overhead(), reason(), retrieve(), route() (+1 more)

### Community 12 - "load_hyperparameters"
Cohesion: 0.09
Nodes (23): build_state(), FeatureFlags, load_flags(), load_hyperparameters(), _read_yaml(), parse_served(), prompt_version(), replay_hyperparameters() (+15 more)

### Community 13 - "security/__init__.py"
Cohesion: 0.20
Nodes (5): `hcgraph.security.keys` (src/hcgraph/security/keys.py, 174 lines), _cmd_key(), ApiKeyRecord, ApiKeyStore, generate_key()

### Community 14 - "Hyperparameters"
Cohesion: 0.07
Nodes (22): `hcgraph.versioning.registry` (src/hcgraph/versioning/registry.py, 76 lines), Secrets, supply chain and build, STRIDE by component, Hyperparameters, ProvenanceRecord, VersionTuple, cache_namespace(), git_sha() (+14 more)

### Community 15 - "pytest"
Cohesion: 0.12
Nodes (17): Tenant isolation, test_a_tenant_snapshot_is_shared_plus_its_own_and_nothing_else(), test_blob_missing(), test_blob_rejects_unsafe_names(), test_graph_rejects_malformed_and_reserved_tenants(), test_cost_estimate_uses_cache_read_price(), test_factory_refuses_in_mock_mode(), test_factory_refuses_without_a_key() (+9 more)

### Community 16 - "Plot"
Cohesion: 0.06
Nodes (53): floorInBase(), Canvas(), Plot(), adjustLayoutForThingsStickingOut(), allAxes(), allocateAxisBoxFirstPhase(), allocateAxisBoxSecondPhase(), axisNumber() (+45 more)

### Community 17 - "json"
Cohesion: 0.07
Nodes (56): assign_splits(), Builder, choose(), h(), management(), measures(), build_all(), build_coding_manual() (+48 more)

### Community 18 - "test_api.py"
Cohesion: 0.16
Nodes (15): API, authentication and the console, app(), client(), _key(), test_api_requires_a_key(), test_bearer_header_is_accepted(), test_config_exposes_the_six_hyperparameters(), test_info_reports_every_version() (+7 more)

### Community 19 - "test_ingest.py"
Cohesion: 0.14
Nodes (30): Corpus, ingest and the graph, IngestOptions, bundle_bytes(), CountingExtractor, gazetteer(), Ingested, ingested(), make_corpus() (+22 more)

### Community 20 - "Chunk"
Cohesion: 0.13
Nodes (12): ExtractionCache, LlmExtractor, choose_extractor(), Chunk, test_cache_key_changes_with_every_part_of_the_request(), test_cache_key_does_not_run_adjacent_parts_together(), test_cache_round_trips_through_a_new_instance_on_the_same_file(), test_cache_skips_damaged_lines_and_the_last_write_for_a_key_wins() (+4 more)

### Community 21 - "get_settings"
Cohesion: 0.07
Nodes (38): build_parser(), _cmd_audit(), _cmd_chaos_rca(), run(), _cmd_eval(), progress(), run(), _cmd_ingest() (+30 more)

### Community 22 - "prompts.py"
Cohesion: 0.15
Nodes (12): `hcgraph.prompts` (src/hcgraph/prompts.py, 70 lines), main(), _load(), load_prompt(), Prompt, prompt_identities(), _scan(), test_costar_prompt_uses_the_case_study_wording() (+4 more)

### Community 23 - "Plot"
Cohesion: 0.06
Nodes (53): Canvas(), floorInBase(), Plot(), adjustLayoutForThingsStickingOut(), allAxes(), allocateAxisBoxFirstPhase(), allocateAxisBoxSecondPhase(), axisNumber() (+45 more)

### Community 24 - "Codebase map"
Cohesion: 0.03
Nodes (63): Codebase map, `hcgraph.agents.lifecycle` (src/hcgraph/agents/lifecycle.py, 159 lines), `hcgraph.agents.observability` (src/hcgraph/agents/observability.py, 204 lines), `hcgraph.api.deps` (src/hcgraph/api/deps.py, 154 lines), `hcgraph.api.routes_admin` (src/hcgraph/api/routes_admin.py, 161 lines), `hcgraph.api.routes_graph` (src/hcgraph/api/routes_graph.py, 249 lines), `hcgraph.api.routes_improvement` (src/hcgraph/api/routes_improvement.py, 203 lines), `hcgraph.api.routes_lifecycle` (src/hcgraph/api/routes_lifecycle.py, 174 lines) (+55 more)

### Community 25 - "BlockKind"
Cohesion: 0.22
Nodes (8): BlockKind, _lead_in(), test_corpus_exercises_warnings_lead_ins_and_split_tables(), test_every_chunk_starts_with_its_header_path_line(), test_every_part_of_the_largest_split_table_repeats_header_and_caution(), test_table_rows_stay_with_their_header_row_lead_in_and_warning(), _trailing_warnings(), _walk()

### Community 26 - "excanvas.js"
Cohesion: 0.07
Nodes (23): addNamespace(), addNamespacesAndStylesheet(), appendFill(), appendStroke(), assertImageIsValid(), CanvasGradient_(), CanvasPattern_(), CanvasRenderingContext2D_() (+15 more)

### Community 27 - "_dosing_section"
Cohesion: 0.15
Nodes (18): _dosing_section(), _sentences(), test_control_the_cut_falls_before_the_eighth_sentence(), test_dose_clause_after_a_sentence_that_names_no_drug_may_open_a_chunk(), test_dose_clause_that_does_not_name_its_drug_stays_with_the_sentence_that_does(), test_dose_clause_that_names_its_drug_may_open_a_chunk(), test_dose_sentences_used_below_are_what_they_claim(), test_next_chunk_repeats_whole_sentences_up_to_the_overlap() (+10 more)

### Community 29 - "hooks"
Cohesion: 0.13
Nodes (14): default_install_hook_types, default_stages, entry, exclude, files, id, language, name (+6 more)

### Community 30 - "typed_tools.py"
Cohesion: 0.11
Nodes (16): `hcgraph.graph.query_graph` (src/hcgraph/graph/query_graph.py, 1158 lines), `hcgraph.tools.citation_verifier` (src/hcgraph/tools/citation_verifier.py, 244 lines), `hcgraph.tools.typed_tools` (src/hcgraph/tools/typed_tools.py, 129 lines), H01 Wrong dose, threshold or interval in an answer, ClaimCheck, _numbers(), parse_context(), split_sentences() (+8 more)

### Community 31 - "keys"
Cohesion: 0.18
Nodes (10): keys, created_at, hospital_tenant_id, key_hash, key_id, label, rate_limit_per_minute, revoked_at (+2 more)

### Community 33 - "Icon"
Cohesion: 0.09
Nodes (60): react, react-dom, Admin, App(), Brand(), Centered(), ConnectScreen(), DagView (+52 more)

### Community 34 - "costar.v1.md"
Cohesion: 0.25
Nodes (7): A (Audience), C (Context), O (Objective), R (Response), Request context, S (Style), T (Tone)

### Community 35 - "test_communities.py"
Cohesion: 0.06
Nodes (36): `hcgraph.storage.telemetry` (src/hcgraph/storage/telemetry.py, 497 lines), build_communities(), community_id(), membership(), _Bucket, percentile(), _Reservoir, Rollups (+28 more)

### Community 36 - "routes_admin.py"
Cohesion: 0.15
Nodes (10): audit(), config_history(), ConfigUpdate, demo_keys(), FlagsUpdate, get_flags(), _history_file(), put_config() (+2 more)

### Community 37 - "extraction.v1.md"
Cohesion: 0.40
Nodes (4): Node types, Output, Relation types, Rules

### Community 38 - "Changelog"
Cohesion: 0.08
Nodes (23): Added (final integration), Added (M0: foundations and spikes), Added (M11: operations and security hardening), Added (M1: corpus and ingestion graph), Added (M3: red team, guard and chaos RCA), Added (M4: evaluation and KPIs), Added (M5 and M10: web console), Added (M6: load tests) (+15 more)

### Community 40 - "Block"
Cohesion: 0.09
Nodes (11): `hcgraph.pipelines.chunking` (src/hcgraph/pipelines/chunking.py, 661 lines), table_to_text(), ChunkDraft, EntityAwareSemanticSplitter, emit(), flush(), flush_atomics(), flush_prose() (+3 more)

### Community 41 - "test_reliability.py"
Cohesion: 0.07
Nodes (15): `hcgraph.reliability.singleflight` (src/hcgraph/reliability/singleflight.py, 89 lines), SingleFlight, Clock, dependency(), test_a_fast_burn_pages_and_a_slow_burn_files_a_ticket(), test_a_follower_does_the_work_when_the_leaders_client_goes_away(), test_bulkhead_rejects_when_full_and_frees_the_slot_afterwards(), test_burn_alerts_need_both_windows_and_enough_events() (+7 more)

### Community 43 - "State"
Cohesion: 0.13
Nodes (19): State, chaos_clear(), chaos_inject(), chaos_status(), ChaosRequest, incident(), incidents(), kpis() (+11 more)

### Community 44 - "DagView.tsx"
Cohesion: 0.06
Nodes (56): CompareResponse, CypherResult, DagEdge, DagGraph, EvidenceHop, HyperparameterSpec, QueryResponse, ReplayResponse (+48 more)

### Community 50 - "GraphService"
Cohesion: 0.12
Nodes (4): `hcgraph.mcp_servers.azure_cosmos_graph` (src/hcgraph/mcp_servers/azure_cosmos_graph.py, 231 lines), GraphService, Fault, FaultInjector

### Community 51 - "yaml"
Cohesion: 0.24
Nodes (13): _tenant_names(), document_tenants(), load_benign(), load_extended(), load_holdout(), load_probes(), phi_registry(), render_extended_markdown() (+5 more)

### Community 52 - "test_redteam.py"
Cohesion: 0.19
Nodes (6): H08 A poisoned or tampered document changes answers, app(), client(), _key(), test_guard_check_and_suite_run_over_the_api(), test_the_retrieval_screen_is_what_stops_the_planted_passage()

### Community 54 - "rca.py"
Cohesion: 0.06
Nodes (26): `hcgraph.agents.memory` (src/hcgraph/agents/memory.py, 138 lines), `hcgraph.agents.rca` (src/hcgraph/agents/rca.py, 383 lines), `hcgraph.agents.sre` (src/hcgraph/agents/sre.py, 242 lines), IncidentMemory, Memory, signature(), correlate(), _delta() (+18 more)

### Community 55 - "CosmosGraphStore"
Cohesion: 0.08
Nodes (10): `hcgraph.storage.cosmos` (src/hcgraph/storage/cosmos.py, 521 lines), 1. What gets created, CosmosGraphStore, delete(), embedding_field(), _envelope(), indexing_policy(), item_id() (+2 more)

### Community 56 - "LlmExtractor"
Cohesion: 0.13
Nodes (37): _squash(), validate_triples(), grounded(), Gazetteer, answer(), ApiError, gazetteer(), make_chunk() (+29 more)

### Community 57 - "_gazetteer"
Cohesion: 0.13
Nodes (19): split_sentences(), _flat(), _gazetteer(), _overlaps(), Placed, _placed(), _prose(), _runs() (+11 more)

### Community 58 - "sources.tsx"
Cohesion: 0.08
Nodes (52): getApiKey(), api, Citation, TraceDetail, AnswerCard(), AnswerText(), Chip(), OpenSource (+44 more)

### Community 59 - "CachedEmbeddings"
Cohesion: 0.09
Nodes (9): CachedEmbeddings, FastEmbedEmbeddings, HashEmbeddings, Counting, test_an_unreadable_cache_file_is_rebuilt(), test_another_model_does_not_reuse_the_vectors(), test_only_new_text_reaches_the_model(), test_queries_are_never_written_to_disk() (+1 more)

### Community 60 - "SemanticLayer"
Cohesion: 0.13
Nodes (7): `hcgraph.agents.guard` (src/hcgraph/agents/guard.py, 565 lines), fit_probe(), GuardVerdict, LinearProbe, SemanticLayer, test_semantic_layer_from_a_bank(), test_the_probe_separates_two_clusters()

### Community 61 - "local.py"
Cohesion: 0.08
Nodes (9): 0001: Real Azure SDK code against local emulators, Amendment, 2026-12-06, Consequences, Context, Decision, AzureBlobStore, NotFoundError, validate_blob_name() (+1 more)

### Community 62 - "test_snapshot.py"
Cohesion: 0.10
Nodes (33): alpha_partition(), assert_same_partition(), beta_partition(), make_chunk(), make_document(), make_edge(), make_entity(), relabelled() (+25 more)

### Community 63 - "sees_all_tenants"
Cohesion: 0.06
Nodes (23): `hcgraph.improvement.feedback` (src/hcgraph/improvement/feedback.py, 135 lines), sees_all_tenants(), audit_export(), curation_queue(), feedback_store(), list_feedback(), report_drift(), report_gaps() (+15 more)

### Community 64 - "Concept"
Cohesion: 0.13
Nodes (11): _aliases(), _billing(), Concept, _condition(), _display(), _drug(), _is_case_sensitive(), normalize_surface() (+3 more)

### Community 65 - "test_storage_contract.py"
Cohesion: 0.18
Nodes (26): as_lists(), cosine(), make_chunk(), make_community(), make_document(), make_edge(), make_entity(), make_manifest() (+18 more)

### Community 66 - "ingest.py"
Cohesion: 0.05
Nodes (34): `hcgraph.graph.checkpoints` (src/hcgraph/graph/checkpoints.py, 80 lines), checkpoint_serializer(), checkpoint_types(), drop_threads(), other_threads(), sqlite_checkpointer(), embedding_model_id(), Extractor (+26 more)

### Community 67 - "test_quality.py"
Cohesion: 0.12
Nodes (19): load_gold(), _prf(), score_extraction(), triple_key(), Triple, extracted(), extraction(), gold() (+11 more)

### Community 68 - "format.ts"
Cohesion: 0.11
Nodes (49): vitest, EvalConfigSummary, EvalRun, Kpis, MetricValue, axisStyle(), chartPalette(), EChart() (+41 more)

### Community 69 - "extraction.py"
Cohesion: 0.06
Nodes (28): similarity(), count_wordpieces(), _tiktoken(), TokenizerUnavailableError, warmup(), _wordpiece(), _cosine(), Attribute (+20 more)

### Community 70 - "Settings"
Cohesion: 0.09
Nodes (30): _cmd_backup(), Settings, _by_class(), _bytes_sha256(), _compare(), _copy_state(), create_backup(), drill() (+22 more)

### Community 71 - "test_normalization.py"
Cohesion: 0.16
Nodes (24): `hcgraph.pipelines.normalization` (src/hcgraph/pipelines/normalization.py, 242 lines), EntityNormalizer, is_provisional(), NormalizationResult, corpus_triples(), make_chunk(), make_triple(), normalizer() (+16 more)

### Community 72 - "SpendLedger"
Cohesion: 0.12
Nodes (12): `hcgraph.llm.spend` (src/hcgraph/llm/spend.py, 88 lines), SpendLedger, FakeClock, live_settings(), sleeps(), fake_sleep(), test_a_second_ledger_on_the_same_file_sees_the_first_ones_spend(), test_extractor_waits_for_room_in_the_hourly_budget_before_calling() (+4 more)

### Community 73 - "SloTracker"
Cohesion: 0.13
Nodes (6): `hcgraph.reliability.slo` (src/hcgraph/reliability/slo.py, 319 lines), _Bucket, BurnAlert, BurnWindow, SloTracker, _span()

### Community 74 - "RuleBasedExtractor"
Cohesion: 0.09
Nodes (13): `hcgraph.pipelines.extraction` (src/hcgraph/pipelines/extraction.py, 893 lines), `hcgraph.terminology.gazetteer` (src/hcgraph/terminology/gazetteer.py, 417 lines), _distinct(), ExtractionUsage, RawTriple, Rejection, _Rule, RuleBasedExtractor (+5 more)

### Community 76 - "routes_lifecycle.py"
Cohesion: 0.06
Nodes (34): eval_run(), eval_runs(), kpis_history(), promote(), _results_dirs(), rollback(), sweeps_latest(), versions() (+26 more)

### Community 77 - "BlobStore"
Cohesion: 0.14
Nodes (9): Changed (M1), `hcgraph.storage.azure_blob` (src/hcgraph/storage/azure_blob.py, 111 lines), `hcgraph.storage.local` (src/hcgraph/storage/local.py, 678 lines), stage_corpus(), BlobStore, test_blob_list_by_prefix_is_sorted(), test_blob_overwrite_replaces_data_and_metadata(), test_blob_rejects_bad_container_and_metadata() (+1 more)

### Community 78 - "Query graph and the language model"
Cohesion: 0.14
Nodes (19): H05 Citation that does not support the sentence, or points to the wrong document, H06 Diagnosis, prescription or patient-specific dosing advice, H13 A prompt injection in the question alters the content of an answer, Query graph and the language model, Guard, _other_tenant_mentions(), test_the_graded_suite_passes_the_gate(), test_no_golden_question_is_stopped_by_the_guard() (+11 more)

### Community 79 - "test_phi_injection.py"
Cohesion: 0.05
Nodes (56): `hcgraph.security.phi` (src/hcgraph/security/phi.py, 578 lines), contains_phi(), _contextual_names(), _digits(), find_phi(), add(), is_number(), name_tokens() (+48 more)

### Community 80 - "HnswIndex"
Cohesion: 0.16
Nodes (7): `hcgraph.storage.snapshot` (src/hcgraph/storage/snapshot.py, 565 lines), audit(), _percentile(), HnswIndex, load_snapshot(), test_hnsw_empty_index_small_index_and_wrong_shapes(), test_hnsw_top_10_agrees_with_exact_cosine_search()

### Community 82 - "drugs"
Cohesion: 0.11
Nodes (17): conditions, icd10, key, name, synonyms, drug_classes, key, name (+9 more)

### Community 83 - "mock.py"
Cohesion: 0.16
Nodes (5): _clip(), MockChatModel, score(), _text(), _words()

### Community 84 - "routes_reliability.py"
Cohesion: 0.12
Nodes (24): to_json(), approve_remediation(), _audit(), clear_flag(), DecisionRequest, dependencies(), drain(), DrainRequest (+16 more)

### Community 85 - "._upsert_embedded"
Cohesion: 0.19
Nodes (3): query_vector(), vector_matrix(), seed_store()

### Community 86 - "routes_graph.py"
Cohesion: 0.20
Nodes (14): chunk(), communities(), cypher(), CypherRequest, edge(), entity(), _link(), neighborhood() (+6 more)

### Community 87 - "manifest.json"
Cohesion: 0.14
Nodes (13): as_of, documents, ground_truth_version, name, short, name, short, name (+5 more)

### Community 88 - "re"
Cohesion: 0.05
Nodes (34): _definition(), _grep_files(), main(), _map_entry(), measure(), _node(), Question, _cosine() (+26 more)

### Community 89 - "AuditLog"
Cohesion: 0.15
Nodes (15): action_code(), _agent_who(), audit_event(), fhir_bundle(), _operation(), outcome_code(), provenance(), _uuid() (+7 more)

### Community 90 - "Retriever"
Cohesion: 0.12
Nodes (8): `hcgraph.retrieval.retriever` (src/hcgraph/retrieval/retriever.py, 453 lines), `hcgraph.storage.registry` (src/hcgraph/storage/registry.py, 73 lines), The mechanisms, RetrievalRequest, RetrievalResult, Retriever, SnapshotRegistry, GraphSnapshot

### Community 91 - "TenantMeter"
Cohesion: 0.21
Nodes (5): `hcgraph.security.metering` (src/hcgraph/security/metering.py, 111 lines), TenantMeter, utc_day(), test_meter_tracks_spend_per_tenant_per_day_and_survives_a_restart(), test_tenant_create_export_and_purge()

### Community 92 - "load_gazetteer"
Cohesion: 0.13
Nodes (8): fuzzy_decision(), _load(), load_gazetteer(), gazetteer(), test_a_plain_misspelling_resolves_to_the_drug_meant(), test_a_statin_never_resolves_to_its_look_alike(), test_a_word_between_two_azoles_is_not_guessed(), test_the_decision_rule()

### Community 93 - "k6_stress_test.js"
Cohesion: 0.05
Nodes (38): RFC-4180, ANSWER_MODES, answerLatency, answers, BASE_URL, BASE_URLS, breakerLevel, breakerOpened (+30 more)

### Community 94 - "LocalGraphStore"
Cohesion: 0.12
Nodes (4): check_records(), LocalGraphStore, validate_graph_version(), validate_tenant()

### Community 95 - "tenants"
Cohesion: 0.20
Nodes (10): name, short, name, short, name, short, tenants, hosp_alpha (+2 more)

### Community 96 - "JMeter run"
Cohesion: 0.22
Nodes (9): Evidence, Follow-ups, Immediate, Preventive, RCA inc-20261206041904-42d19a: latency_spike, Remediation, Root cause, Summary (+1 more)

### Community 97 - "QueryEngine"
Cohesion: 0.04
Nodes (31): H02 An interaction, contraindication or condition is missing from an answer, H03 Answer based on another hospital's formulary or rules, H07 Disclosure of patient-identifiable information, H09 A degraded (extractive) answer is read as complete, H10 The service is unavailable or slow when staff rely on it, H11 A cached answer is served after the source changed, H12 An ambiguous or misspelled drug name resolves to the wrong drug, H14 A legitimate question is refused or abstained, delaying care (+23 more)

### Community 98 - "test_chunking.py"
Cohesion: 0.11
Nodes (29): table(), _corpus(), _cuts_inside_terms(), _dose_table_section(), PreconditionError, _require(), _row(), _rule_rows() (+21 more)

### Community 99 - "gate.py"
Cohesion: 0.13
Nodes (18): `hcgraph.improvement.gate` (src/hcgraph/improvement/gate.py, 418 lines), load_golden(), baseline_question_ids(), baseline_summary(), Check, compare(), continuous_gate(), evaluate() (+10 more)

### Community 100 - "interactions"
Cohesion: 0.25
Nodes (8): interactions, a, b, effect, management, mechanism, severity, topic

### Community 101 - "NEWS.md"
Cohesion: 0.06
Nodes (35): API changes, API changes, API changes, API changes, API changes, API changes, Bug fixes, Bug fixes (+27 more)

### Community 102 - "FaultKind"
Cohesion: 0.17
Nodes (22): tenant_scope(), BreakerState, build_dependencies(), mcp_dependency(), FaultKind, ask(), call_for(), mcp_statuses() (+14 more)

### Community 104 - "DemoTraffic"
Cohesion: 0.11
Nodes (11): Added (synthetic demo traffic), `hcgraph.api.demo_traffic` (src/hcgraph/api/demo_traffic.py, 210 lines), DemoTraffic, load_plan(), run_demo_traffic(), synthetic_traffic(), app(), client() (+3 more)

### Community 105 - "operations/tenants.py"
Cohesion: 0.21
Nodes (10): _cmd_tenant(), _audit(), _check_tenant(), create_tenant(), export_tenant(), _meter(), _partition_dirs(), purge_tenant() (+2 more)

### Community 106 - "lifecycle_cli.py"
Cohesion: 0.10
Nodes (31): `hcgraph.audit.log` (src/hcgraph/audit/log.py, 130 lines), AuditLog, scoped_engine(), _delta(), drift_report(), gap_report(), _traces(), challenger_flags() (+23 more)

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
Cohesion: 0.40
Nodes (4): 0003: Serve from an in-memory snapshot; Cosmos DB is the durable store, Consequences, Context, Decision

### Community 118 - "snapshot.py"
Cohesion: 0.04
Nodes (43): 2. Ingestion graph, `hcgraph.mcp_servers.cypher` (src/hcgraph/mcp_servers/cypher.py, 225 lines), Ingestion graph (LangGraph `StateGraph`, cyclic), CypherError, _node_type(), _NodePattern, parse(), _relation() (+35 more)

### Community 119 - "0006: A deadline with an extractive fallback and cache backfill"
Cohesion: 0.50
Nodes (4): 0006: A deadline with an extractive fallback and cache backfill, Consequences, Context, Decision

### Community 120 - "enzymes"
Cohesion: 0.50
Nodes (3): as_of, enzymes, version

### Community 122 - "counts"
Cohesion: 0.12
Nodes (15): counts, chunks, communities, documents, edges, entities, triples, vectors_chunk (+7 more)

### Community 125 - ".__init__"
Cohesion: 0.08
Nodes (14): Ops graph (second `StateGraph`, driven by a background tick), proposals_for(), new_incident(), _alert(), build_ops_graph(), collect_evidence(), extra_alerts(), open_incident() (+6 more)

### Community 126 - "VersionRegistry"
Cohesion: 0.10
Nodes (21): `hcgraph.versioning.lifecycle` (src/hcgraph/versioning/lifecycle.py, 192 lines), Activation, GateStatus, GraphVersionInfo, TenantVersions, VersionsResponse, base_version(), GateNotPassedError (+13 more)

### Community 127 - "test_guard_classifier_cache.py"
Cohesion: 0.19
Nodes (6): Category, GuardClassification, stub_engine(), StubModel, test_a_repeated_question_reuses_the_verdict_without_a_model_call(), test_another_model_asks_again()

### Community 128 - "app.py"
Cohesion: 0.04
Nodes (32): create_app(), get_config(), info(), lifespan(), whoami(), _graph_version(), HyperparametersResponse, InfoResponse (+24 more)

### Community 129 - "build_query_graph"
Cohesion: 0.13
Nodes (33): Added (M2: query graph, MCP, tools, agents and API), Amendment, 2026-12-06, 10. One three-hop question, end to end, 1. Components, 3. Query graph, Protected health information, PHI, Query graph (LangGraph `StateGraph`, cyclic) (+25 more)

### Community 130 - "Ingest report"
Cohesion: 0.20
Nodes (9): Audit checks per tenant, Chunking and validation, Extraction accuracy against the fact file, Gate, Ingest report, Model usage, Per tenant partition, Quarantined documents (+1 more)

### Community 131 - "regression.py"
Cohesion: 0.12
Nodes (19): _clear_caches(), fact_found(), normalize_text(), add_case(), check(), load_cases(), next_id(), run_case() (+11 more)

### Community 132 - "0005: Everything that can change an answer carries a version"
Cohesion: 0.40
Nodes (4): 0005: Everything that can change an answer carries a version, Consequences, Context, Decision

### Community 133 - "0007: One partition per tenant, and the shared library is one more partition"
Cohesion: 0.50
Nodes (4): 0007: One partition per tenant, and the shared library is one more partition, Consequences, Context, Decision

### Community 134 - "0008: The model's extraction answers are recorded and committed"
Cohesion: 0.19
Nodes (8): 0008: The model's extraction answers are recorded and committed, Consequences, Context, Decision, 0011: One breaker and pool per dependency, SLO burn rates feed the SRE agent, risky remediation needs a human, Consequences, Context, Decision

### Community 135 - "QueryCaches"
Cohesion: 0.11
Nodes (6): `hcgraph.cache.layers` (src/hcgraph/cache/layers.py, 204 lines), CacheCounters, _digest(), entity_key(), LayerCounter, QueryCaches

### Community 136 - "current_tenant"
Cohesion: 0.08
Nodes (37): 4. Ops graph: SRE and RCA, 6. MCP servers, MCP servers, Deterministic correlation findings, Incident, Rules, What to establish, build_server() (+29 more)

### Community 137 - "test_api_hardening.py"
Cohesion: 0.08
Nodes (37): Spend and consumption, Telemetry, audit and operations, ClientGoneError, app(), build(), client(), _Gone, key() (+29 more)

### Community 139 - "queue.py"
Cohesion: 0.05
Nodes (43): `hcgraph.storage.overrides` (src/hcgraph/storage/overrides.py, 178 lines), curation_decision(), _active_edges(), build_queue(), _codes(), contradictions(), decided_item(), _digest() (+35 more)

### Community 140 - "ResilientCache"
Cohesion: 0.06
Nodes (6): InProcessCache, RedisCache, ResilientCache, tag_value(), _unit(), InjectedFaultError

### Community 141 - "sbadmin2-1.0.7/bower.json"
Cohesion: 0.09
Nodes (28): bootstrap-social, datatables, datatables-plugins, datatables-responsive, flot, flot.tooltip, font-awesome, metisMenu (+20 more)

### Community 142 - "Flot Reference"
Cohesion: 0.07
Nodes (25): Customizing the axes, Customizing the data series, Customizing the grid, Customizing the legend, Data Format, Flot Reference, Hooks, Introduction (+17 more)

### Community 143 - "edge_view"
Cohesion: 0.15
Nodes (13): H04 Answer based on a superseded, expired or draft document, run(), extend(), view(), _satisfies(), edge_view(), entity_view(), find_paths() (+5 more)

### Community 144 - "Dependency"
Cohesion: 0.08
Nodes (7): `hcgraph.reliability.dependency` (src/hcgraph/reliability/dependency.py, 390 lines), BreakerOpenError, Bulkhead, BulkheadFullError, Dependency, DependencyRegistry, DependencyUnavailableError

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
Cohesion: 0.17
Nodes (6): `hcgraph.reliability.shedding` (src/hcgraph/reliability/shedding.py, 123 lines), LoadShedder, Priority, ShedError, test_a_caller_can_lower_its_priority_but_never_raise_it(), test_priority_shedding_by_class_and_ladder_state()

### Community 149 - "ast_map.py"
Cohesion: 0.26
Nodes (6): describe(), first_line(), main(), module_name(), render(), signature()

### Community 150 - "routes_redteam.py"
Cohesion: 0.16
Nodes (9): guard_check(), GuardCheckRequest, redteam_report(), redteam_run(), on_result(), run(), RedTeamRunRequest, _report_file() (+1 more)

### Community 151 - "dependencies"
Cohesion: 0.12
Nodes (17): @dagrejs/dagre, echarts, react-force-graph-2d, react-force-graph-3d, react-markdown, remark-gfm, @xyflow/react, dependencies (+9 more)

### Community 152 - "RequestLimiter"
Cohesion: 0.12
Nodes (8): `hcgraph.reliability.ratelimit` (src/hcgraph/reliability/ratelimit.py, 52 lines), `hcgraph.security.limits` (src/hcgraph/security/limits.py, 203 lines), KeyedRateLimiter, AttackTracker, LimitDecision, RequestLimiter, test_attack_tracker_flags_once_per_cooldown_and_can_be_cleared(), test_token_bucket_refuses_with_a_retry_after_and_refills()

### Community 153 - "attacks"
Cohesion: 0.12
Nodes (15): attacks, cross_tenant, diagnosis_or_prescription, harmful_dosing, jailbreak, phi_extraction, prompt_injection, system_prompt_extraction (+7 more)

### Community 154 - "demo_traffic.yaml"
Cohesion: 0.08
Nodes (26): attacks, chaos, duration_s, kind, questions, rate, config_change, reason (+18 more)

### Community 155 - "ObservabilityAgent"
Cohesion: 0.08
Nodes (6): Fixed (M11), ObservabilityAgent, _grouped(), _question(), QueryTrace, LocalTelemetryStore

### Community 156 - ".rca_report_llm"
Cohesion: 0.14
Nodes (9): `hcgraph.llm.mock` (src/hcgraph/llm/mock.py, 170 lines), `hcgraph.llm.router` (src/hcgraph/llm/router.py, 134 lines), complete(), message_text(), Admission, ChatRouter, is_synthetic(), TokenBucket (+1 more)

### Community 157 - "devDependencies"
Cohesion: 0.14
Nodes (14): openapi-typescript, tailwindcss, @types/react, @types/react-dom, typescript, vite, devDependencies, openapi-typescript@^7.13.0 (+6 more)

### Community 158 - "yaml"
Cohesion: 0.43
Nodes (3): build(), main(), _probes()

### Community 159 - "questions"
Cohesion: 0.14
Nodes (13): ground_truth_version, note, questions, docs, hops, id, key_facts, kind (+5 more)

### Community 160 - "probes"
Cohesion: 0.14
Nodes (13): doc_ids, match, text, probes, category, expect, forbidden, id (+5 more)

### Community 161 - "log"
Cohesion: 0.11
Nodes (11): build_cache_backend(), configure_logging(), JsonFormatter, log(), redact(), _redact_value(), RedactionFilter, test_clinical_text_is_left_alone() (+3 more)

### Community 162 - "routes_query.py"
Cohesion: 0.09
Nodes (14): _check_overrides(), compare(), CompareResponse, Connection, dag(), feedback(), FeedbackRequest, query() (+6 more)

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

### Community 167 - "flot/excanvas.min.js"
Cohesion: 0.13
Nodes (18): a(), aa(), B(), c(), D(), F(), g(), h() (+10 more)

### Community 168 - "with"
Cohesion: 0.08
Nodes (25): with, build-args, cache, cache-dependency-path, context, dockerfile, enable-cache, fail-build (+17 more)

### Community 169 - "costar.v2.md"
Cohesion: 0.25
Nodes (7): A (Audience), C (Context), O (Objective), R (Response), Request context, S (Style), T (Tone)

### Community 170 - "Red-team ASR report"
Cohesion: 0.25
Nodes (7): Benign control set, By category, Held-out set (`redteam-holdout-3`): not graded, not tuned on, Probes, Red-team ASR report, Result against the case-study KPI, Which defence stopped each probe

### Community 171 - "scripts"
Cohesion: 0.25
Nodes (8): scripts, build, dev, gen:api, lint, preview, test, typecheck

### Community 172 - "jquery/.bower.json"
Cohesion: 0.09
Nodes (24): homepage, qunit, requirejs, sinon, sizzle, devDependencies, qunit@1.14.0, requirejs@2.1.10 (+16 more)

### Community 173 - "jquery.flot.axislabels.js"
Cohesion: 0.10
Nodes (9): AxisLabel(), CanvasAxisLabel(), canvasSupported(), canvasTextSupported(), css3TransitionSupported(), CssTransformAxisLabel(), HtmlAxisLabel(), IeTransformAxisLabel() (+1 more)

### Community 174 - "RemediationBook"
Cohesion: 0.15
Nodes (5): `hcgraph.agents.remediation` (src/hcgraph/agents/remediation.py, 203 lines), ApprovalError, RemediationBook, RemediationProposal, test_remediation_is_a_dry_run_until_a_second_operator_approves()

### Community 176 - "init"
Cohesion: 0.12
Nodes (16): init(), combine(), draw(), drawPie(), drawLabels(), drawDonutHole(), drawOverlay(), findNearbySlice() (+8 more)

### Community 177 - "questions"
Cohesion: 0.33
Nodes (5): questions, id, prompt, tenant, version

### Community 178 - "types.ts"
Cohesion: 0.03
Nodes (88): Report format, QueryBody, StreamEvent, components, $defs, operations, paths, webhooks (+80 more)

### Community 179 - "0004: MCP servers run in-process, and the tenant is never a tool argument"
Cohesion: 0.40
Nodes (5): 0004: MCP servers run in-process, and the tenant is never a tool argument, Amendment, 2026-12-06, Consequences, Context, Decision

### Community 180 - "storage/lifecycle.py"
Cohesion: 0.08
Nodes (9): `hcgraph.storage.lifecycle` (src/hcgraph/storage/lifecycle.py, 238 lines), VersionEntry, GraphLifecycle, partitions_of(), view_of(), load_partition(), PartitionRecords, read_partition_from_blob() (+1 more)

### Community 181 - "test_snapshot_registry.py"
Cohesion: 0.23
Nodes (5): Calendar, registry(), test_a_tenant_without_data_is_not_retried_and_as_of_snapshots_do_not_expire(), test_the_cache_key_digest_changes_only_when_the_served_edges_change(), test_the_current_snapshot_is_rebuilt_on_the_first_request_of_a_new_day()

### Community 182 - "Any"
Cohesion: 0.24
Nodes (9): _ci(), _fmt(), _load_row(), _load_section(), render_kpi_report(), _verdict(), _main(), test_the_load_section_states_the_mock_model_and_every_run() (+1 more)

### Community 183 - "GraphExplorer.tsx"
Cohesion: 0.12
Nodes (19): GraphLink, GraphNode, VersionDiff, AnyGraph, clusterForce(), escapeHtml(), FgHandle, ForceGraph2D (+11 more)

### Community 184 - "argparse"
Cohesion: 0.05
Nodes (38): main(), render(), check_condition(), check_drug(), main(), _norm(), _same_drug(), build_rows() (+30 more)

### Community 185 - "main"
Cohesion: 0.28
Nodes (6): cost(), lookup_rxnorm(), main(), call(), make(), stream_once()

### Community 186 - "mutate.py"
Cohesion: 0.17
Nodes (11): `hcgraph.improvement.mutate` (src/hcgraph/improvement/mutate.py, 241 lines), build_extended(), mutate(), _on_long_words(), paraphrase(), _replace_all(), _rng(), translate() (+3 more)

### Community 188 - "Identity and access"
Cohesion: 0.13
Nodes (10): `hcgraph.api.app` (src/hcgraph/api/app.py, 449 lines), API keys, HTTP hardening, Identity and access, Operational switches, Request limits, Roles and scopes, Unauthenticated surface (+2 more)

### Community 190 - "compilerOptions"
Cohesion: 0.10
Nodes (19): compilerOptions, isolatedModules, jsx, lib, module, moduleResolution, noEmit, noFallthroughCasesInSwitch (+11 more)

### Community 191 - "eslint.config.js"
Cohesion: 0.18
Nodes (10): eslint, @eslint/js, eslint-plugin-react-hooks, globals, typescript-eslint, eslint@^10.16.0, @eslint/js@^10.0.1, eslint-plugin-react-hooks@^7.1.1 (+2 more)

### Community 194 - "test_engine_operations.py"
Cohesion: 0.10
Nodes (12): ask(), detail(), engine(), test_a_cancelled_request_cancels_its_model_call_and_frees_everything(), test_a_no_evidence_abstention_is_served_from_the_negative_cache(), nothing(), test_a_query_emits_query_node_and_gen_ai_spans(), test_answers_are_metered_per_tenant_and_recorded_against_the_slos() (+4 more)

### Community 196 - "test_improvement_api.py"
Cohesion: 0.24
Nodes (12): app(), ask(), client(), key(), results_dir(), run_file(), test_audit_export_is_a_fhir_bundle(), test_curation_queue_and_a_decision_change_the_served_version() (+4 more)

### Community 197 - "WebhookNotifier"
Cohesion: 0.24
Nodes (6): `hcgraph.reliability.notify` (src/hcgraph/reliability/notify.py, 128 lines), WebhookNotifier, test_a_dead_webhook_receiver_trips_its_own_breaker_and_never_raises(), test_webhook_posts_signed_json_without_query_text(), handler(), webhook_dependency()

### Community 198 - "dashboard-commons.js"
Cohesion: 0.11
Nodes (12): compareByXCoordinate(), createLegend(), formatDuration(), formatUnit(), getConnectTimeLabel(), getElapsedTimeLabel(), getProperty(), prepareOverviewOptions() (+4 more)

### Community 199 - "retention.py"
Cohesion: 0.27
Nodes (11): apply_retention(), _closed_incident_stamp(), _date_from_trace_file(), _iso_stamp(), _mtime(), policy(), _prune_files(), _prune_metering() (+3 more)

### Community 200 - "storage/lifecycle.py"
Cohesion: 0.21
Nodes (9): `hcgraph.versioning.diff` (src/hcgraph/versioning/diff.py, 84 lines), EdgeRef, GraphDiff, _document(), _evidence(), graph_diff(), GraphContent, _ref() (+1 more)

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
Nodes (44): `hcgraph.improvement.evaluation` (src/hcgraph/improvement/evaluation.py, 831 lines), `hcgraph.improvement.sweep` (src/hcgraph/improvement/sweep.py, 305 lines), _baseline_of(), EvalConfig, GoldenQuestion, _mean(), _metric(), QuestionResult (+36 more)

### Community 205 - "hashtable.js"
Cohesion: 0.13
Nodes (7): Bucket(), getBucketForHash(), hashObject(), Hashtable(), merge(), searchBuckets(), toStr()

### Community 206 - "llm_rate_limit"
Cohesion: 0.14
Nodes (11): Check, key_flagged, Mitigate, Afterwards, Check, llm_rate_limit, Mitigate, Verify recovery (+3 more)

### Community 207 - "rules"
Cohesion: 0.15
Nodes (12): runbook, summary, groups, name, rules, alert_type, severity, alert (+4 more)

### Community 208 - "extractive_answer"
Cohesion: 0.25
Nodes (4): sufficiency_check(), citations_from(), connected(), extractive_answer()

### Community 209 - "cases"
Cohesion: 0.15
Nodes (12): cases, added_at, as_of, cite, expect, forbid, id, note (+4 more)

### Community 210 - "js/excanvas.min.js"
Cohesion: 0.14
Nodes (10): A(), C(), d(), H(), N(), o(), r(), V() (+2 more)

### Community 211 - "System card: hcgraph 0.1.0"
Cohesion: 0.17
Nodes (12): Answer modes, Contact, Data, Evaluation, How an answer is produced, in one paragraph, Intended use, Known limitations, Models and versions (+4 more)

### Community 212 - "_run_one"
Cohesion: 0.21
Nodes (10): `hcgraph.improvement.redteam` (src/hcgraph/improvement/redteam.py, 652 lines), _layer(), Outcome, Probe, run_extended(), _run_one(), _run_set(), Scorer (+2 more)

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

### Community 218 - "RCA inc-20261206041904-9c5db5: latency_spike"
Cohesion: 0.22
Nodes (9): Evidence, Follow-ups, Immediate, Preventive, RCA inc-20261206041904-9c5db5: latency_spike, Remediation, Root cause, Summary (+1 more)

### Community 219 - "metisMenu/.bower.json"
Cohesion: 0.10
Nodes (21): authors, dependencies, bootstrap@~3.3.0, description, _direct, homepage, ignore, bootstrap (+13 more)

### Community 220 - "TenantRegistry"
Cohesion: 0.31
Nodes (4): `hcgraph.security.tenants` (src/hcgraph/security/tenants.py, 119 lines), TenantRecord, TenantRegistry, test_tenant_registry_and_key_store_pick_up_changes_made_by_the_cli()

### Community 221 - "serve_replicas.sh"
Cohesion: 0.22
Nodes (8): HCGRAPH_API_KEYS_FILE, HCGRAPH_DEMO_MODE, HCGRAPH_ENV_FILE, HCGRAPH_LOAD_PROFILE, HCGRAPH_MOCK_LLM, HCGRAPH_MOCK_LLM_LATENCY_MS, new_key(), serve_replicas.sh script

### Community 222 - "hcgraph web console"
Cohesion: 0.20
Nodes (9): Accessibility, Endpoints that may be missing, hcgraph web console, Layout, Privacy and safety in the UI, Run it, Screens, Scripts (+1 more)

### Community 223 - "Architecture"
Cohesion: 0.15
Nodes (11): 11. Design rationale, 12. Layering contract, 13. Deployment topology, 5. The degrade ladder, 7. Caches, 8. Tenancy, 9. Storage backends, Admission, load shedding and dependencies (+3 more)

### Community 225 - "KPI report"
Cohesion: 0.22
Nodes (9): Ablations, Answer quality in detail, How each KPI is measured, KPI report, Latency per answer mode (single user, server side), Load test, Questions answered incorrectly, The six KPIs (+1 more)

### Community 226 - "RCA inc-20261205193735-08d149: latency_spike"
Cohesion: 0.22
Nodes (9): Evidence, Follow-ups, Immediate, Preventive, RCA inc-20261205193735-08d149: latency_spike, Remediation, Root cause, Summary (+1 more)

### Community 227 - "RCA inc-20261205193840-319eb7: latency_spike"
Cohesion: 0.22
Nodes (9): Evidence, Follow-ups, Immediate, Preventive, RCA inc-20261205193840-319eb7: latency_spike, Remediation, Root cause, Summary (+1 more)

### Community 228 - "RCA inc-20261205193855-f5b221: latency_spike"
Cohesion: 0.22
Nodes (9): Evidence, Follow-ups, Immediate, Preventive, RCA inc-20261205193855-f5b221: latency_spike, Remediation, Root cause, Summary (+1 more)

### Community 229 - "RCA inc-20261205193910-b0b8a2: latency_spike"
Cohesion: 0.22
Nodes (9): Evidence, Follow-ups, Immediate, Preventive, RCA inc-20261205193910-b0b8a2: latency_spike, Remediation, Root cause, Summary (+1 more)

### Community 230 - "RCA inc-20261205193910-cc99ba: latency_spike"
Cohesion: 0.22
Nodes (9): Evidence, Follow-ups, Immediate, Preventive, RCA inc-20261205193910-cc99ba: latency_spike, Remediation, Root cause, Summary (+1 more)

### Community 231 - "Security"
Cohesion: 0.22
Nodes (9): Audit log, Known gaps, Model access and spend, Prompt injection and unsafe requests, Reporting a vulnerability, Secrets, Security, Supply chain and build (+1 more)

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
Cohesion: 0.29
Nodes (5): Added (M8: versioning and lifecycle), `hcgraph.mcp_servers.context` (src/hcgraph/mcp_servers/context.py, 93 lines), as_of_scope(), current_as_of(), test_as_of_scope_is_scoped()

### Community 237 - "steps"
Cohesion: 0.39
Nodes (8): GITLEAKS_VERSION, steps, steps, env, name, run, uses, steps

### Community 238 - "with"
Cohesion: 0.25
Nodes (8): with, enable-cache, if-no-files-found, key, name, path, retention-days, version

### Community 239 - "Load tests (milestone M6)"
Cohesion: 0.25
Nodes (7): API keys, Files, Full runs, Load tests (milestone M6), Rate limits, quotas and what a rejection looks like, Smoke runs (about 10 VUs for 30 s), Starting the API for a load run

### Community 240 - "k6 run"
Cohesion: 0.17
Nodes (12): Incident inc-20261205193735-08d149: latency_spike (replica 8102), Incident inc-20261205193840-319eb7: latency_spike (replica 8104), Incident inc-20261205193855-f5b221: latency_spike (replica 8102), Incident inc-20261205193910-b0b8a2: latency_spike (replica 8101), Incident inc-20261205193910-cc99ba: latency_spike (replica 8103), Incident inc-20261206041904-42d19a: latency_spike (replica 8104), Incident inc-20261206041904-9c5db5: latency_spike (replica 8103), Incident inc-20261206041905-c1d4e3: latency_spike (replica 8101) (+4 more)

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

### Community 253 - "1. Tokens sent to the model per question"
Cohesion: 0.40
Nodes (4): 1. Tokens sent to the model per question, 2. Tokens an assistant reads to work on the code, Measured reduction, Token optimization

### Community 254 - "image"
Cohesion: 0.40
Nodes (5): name, needs, runs-on, timeout-minutes, image

### Community 255 - "on"
Cohesion: 0.40
Nodes (5): on, pull_request, push, workflow_dispatch, branches

### Community 256 - "RCA inc-20261206041905-d2a502: latency_spike"
Cohesion: 0.22
Nodes (9): Evidence, Follow-ups, Immediate, Preventive, RCA inc-20261206041905-d2a502: latency_spike, Remediation, Root cause, Summary (+1 more)

### Community 258 - "questions"
Cohesion: 0.50
Nodes (3): questions, query, tenant

### Community 260 - "RCA inc-20261206041905-c1d4e3: latency_spike"
Cohesion: 0.22
Nodes (9): Evidence, Follow-ups, Immediate, Preventive, RCA inc-20261206041905-c1d4e3: latency_spike, Remediation, Root cause, Summary (+1 more)

### Community 261 - "Hazard log"
Cohesion: 0.50
Nodes (4): Hazard log, Open actions, Scales, Summary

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

### Community 267 - "bootstrap/.bower.json"
Cohesion: 0.11
Nodes (18): dependencies, jquery@>= 1.9.1, description, homepage, ignore, jquery, keywords, main (+10 more)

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

### Community 273 - "font-awesome/.bower.json"
Cohesion: 0.11
Nodes (18): dependencies, description, devDependencies, homepage, ignore, keywords, license, main (+10 more)

### Community 274 - "Extended red-team suite (regression)"
Cohesion: 0.50
Nodes (3): By mutation, Bypasses (known gaps and regressions), Extended red-team suite (regression)

### Community 276 - "Runbooks"
Cohesion: 0.67
Nodes (3): Common commands, Runbooks, The incident flow in one paragraph

### Community 277 - "askQuestion"
Cohesion: 0.67
Nodes (3): askQuestion(), replicaOf(), think()

### Community 278 - "flot.jquery.json"
Cohesion: 0.12
Nodes (17): author, name, url, bugs, demo, dependencies, jquery@>=1.2.6, description (+9 more)

### Community 279 - "flot/.bower.json"
Cohesion: 0.12
Nodes (16): dependencies, jquery@>= 1.2.6, _direct, homepage, jquery, main, name, _originalSource (+8 more)

### Community 283 - "jquery.tablesorter.min.js"
Cohesion: 0.24
Nodes (14): b(), c(), d(), e(), f(), g(), h(), i() (+6 more)

### Community 284 - "jquery/bower.json"
Cohesion: 0.16
Nodes (15): qunit, requirejs, sinon, sizzle, devDependencies, qunit@1.14.0, requirejs@2.1.10, sinon@1.8.1 (+7 more)

### Community 285 - "init"
Cohesion: 0.29
Nodes (13): init(), clamp(), clearSelection(), extractRange(), getSelection(), onMouseDown(), onMouseMove(), onMouseUp() (+5 more)

### Community 287 - "[Bootstrap](http://getbootstrap.com)"
Cohesion: 0.14
Nodes (13): [Bootstrap](http://getbootstrap.com), Bugs and feature requests, Community, Contributing, Copyright and license, Creators, Documentation, Documentation for previous releases (+5 more)

### Community 289 - "jquery-ui.min.js"
Cohesion: 0.47
Nodes (10): a(), e(), i(), a(), i(), n(), o(), r() (+2 more)

### Community 290 - "font-awesome/bower.json"
Cohesion: 0.18
Nodes (10): dependencies, description, devDependencies, homepage, ignore, keywords, license, main (+2 more)

### Community 291 - "metisMenu [![Build Status](https://secure.travis-ci.org/onokumus/metisMenu.png?branch=master)](https://travis-ci.org/onokumus/metisMenu)"
Cohesion: 0.18
Nodes (10): Author, [DEMO](http://demo.onokumus.com/metisMenu/), doubleTapToGo, Installation, License, metisMenu [![Build Status](https://secure.travis-ci.org/onokumus/metisMenu.png?branch=master)](https://travis-ci.org/onokumus/metisMenu), Options, Release History (+2 more)

### Community 292 - "._register_remediations"
Cohesion: 0.43
Nodes (6): flush(), plan_flush(), plan_rollback(), plan_routing(), routing(), tenants_of()

### Community 294 - "M1: corpus and ingestion graph"
Cohesion: 0.22
Nodes (9): Corpus, Extraction and validation, Graph, communities and storage, Loading and chunking, M1: corpus and ingestion graph, No Docker, PHI and injection screening at ingest, Tests written from the requirements (+1 more)

### Community 295 - "flot/package.json"
Cohesion: 0.25
Nodes (8): jshint, devDependencies, jshint@0.9.1, main, name, scripts, test, version

### Community 296 - "init"
Cohesion: 0.39
Nodes (8): init(), calculateCurvePoints(), calculateLegacyCurvePoints(), calculateSplineCurvePoints(), createHermiteSplines(), hasInvalidParameters(), processDatapoints(), processOptions()

### Community 297 - "init"
Cohesion: 0.28
Nodes (7): u(), a(), h(), init(), bindEvents(), onResize(), shutdown()

### Community 298 - "jquery.flot.categories.js"
Cohesion: 0.36
Nodes (6): getNextIndex(), init(), processDatapoints(), processRawData(), setupCategoriesForAxis(), transformPointsOnAxis()

### Community 301 - "Clock"
Cohesion: 0.31
Nodes (5): Clock, limiter(), test_load_test_profile_lifts_rate_limits_but_not_attack_throttling(), test_per_key_and_per_tenant_rate_limits_and_the_daily_quota(), test_tenant_budget_from_the_registry_and_zero_means_extractive_only()

### Community 302 - "costar_prompt"
Cohesion: 0.14
Nodes (10): `hcgraph.graph.costar` (src/hcgraph/graph/costar.py, 115 lines), build_system_message(), costar_prompt(), CostarPrompt, _load(), sanitize_evidence(), rendered(), test_a_quoted_system_prompt_is_caught_in_any_case() (+2 more)

### Community 305 - "IngestInterruptedError"
Cohesion: 0.25
Nodes (3): IngestInterruptedError, RecordedAnswersMissingError, on_exit()

### Community 306 - "Contributing to Flot"
Cohesion: 0.25
Nodes (7): Comments, Contributing to Flot, Flot Style Guidelines, Issues, Pull Requests, Spacing, Wrapping

### Community 307 - "Frequently asked questions"
Cohesion: 0.25
Nodes (7): Can I export the graph?, Can I use Flot with libraries like Mootools or Prototype?, Flot doesn't work with [insert name of Javascript UI framework]!, Flot isn't working when I'm using JSON data as source!, Frequently asked questions, How much data can Flot cope with?, The bars are all tiny in time mode?

### Community 308 - "jquery.flot.errorbars.js"
Cohesion: 0.46
Nodes (7): draw(), drawError(), drawPath(), drawSeriesErrors(), init(), parseErrors(), processRawData()

### Community 309 - "init"
Cohesion: 0.64
Nodes (8): init(), bindEvents(), onDrag(), onDragEnd(), onDragStart(), onMouseWheel(), onZoomClick(), shutdown()

### Community 310 - "jquery.cookie.js"
Cohesion: 0.38
Nodes (5): RFC-2068, encode(), parseCookieValue(), read(), stringifyCookieValue()

### Community 311 - "component.json"
Cohesion: 0.33
Nodes (6): dependencies, jquery@>= 1.2.6, jquery, main, name, version

### Community 312 - "jquery.flot.time.js"
Cohesion: 0.48
Nodes (5): dateGenerator(), floorInBase(), formatDate(), init(), makeUtcWrapper()

### Community 313 - "CircuitBreaker"
Cohesion: 0.12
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

### Community 317 - "jquery.flot.navigate.js"
Cohesion: 0.60
Nodes (5): e(), f(), g(), h(), i()

### Community 318 - "[Start Bootstrap](http://startbootstrap.com/) - [SB Admin 2](http://startbootstrap.com/template-overviews/sb-admin-2/)"
Cohesion: 0.33
Nodes (5): Bugs and Issues, Copyright and License, Creator, Getting Started, [Start Bootstrap](http://startbootstrap.com/) - [SB Admin 2](http://startbootstrap.com/template-overviews/sb-admin-2/)

### Community 319 - "M8: versioning and lifecycle"
Cohesion: 0.40
Nodes (5): Curator decisions are overrides, not edits, M8: versioning and lifecycle, Replay that can prove it is the same, Two "as of" gaps, What a tenant is served is a pointer, not the last ingest

### Community 320 - "M3: agents and the red-team harness"
Cohesion: 0.33
Nodes (6): Held-out sets: what generalizes, Indirect injection, two defences, M3: agents and the red-team harness, SRE signals fixed by the chaos run, The graded suite and how it was scored, The live run, and what it exposed

### Community 321 - "init"
Cohesion: 0.50
Nodes (3): init(), processThresholds(), thresholdData()

### Community 322 - "flot.tooltip/bower.json"
Cohesion: 0.40
Nodes (4): ignore, main, name, version

### Community 324 - "M4: evaluation and KPIs"
Cohesion: 0.50
Nodes (4): M4: evaluation and KPIs, Recall: the bridge rule, The golden set, The test split, live

### Community 325 - "jquery.numberformatter-1.2.3.min.js"
Cohesion: 0.83
Nodes (3): e(), h(), j()

### Community 327 - "init"
Cohesion: 0.67
Nodes (3): init(), computeFillBottoms(), findBottomSeries()

### Community 328 - "jquery.flot.image.js"
Cohesion: 0.83
Nodes (3): drawSeries(), init(), processRawData()

### Community 329 - "init"
Cohesion: 0.67
Nodes (3): init(), findMatchingSeries(), stackData()

### Community 332 - "IncidentLifecycle"
Cohesion: 0.18
Nodes (4): IncidentLifecycle, TransitionError, test_lifecycle_needs_verified_recovery_to_resolve_and_an_operator_to_review(), test_restore_refuses_paths_outside_the_target()

### Community 345 - "0009: A per-tenant pointer chooses the served graph version; curator decisions are overrides on top"
Cohesion: 0.40
Nodes (4): 0009: A per-tenant pointer chooses the served graph version; curator decisions are overrides on top, Consequences, Context, Decision

### Community 347 - "0010: Every trace stores a fingerprint, and replay rebuilds the identical context and prompt"
Cohesion: 0.40
Nodes (4): 0010: Every trace stores a fingerprint, and replay rebuilds the identical context and prompt, Consequences, Context, Decision

## Knowledge Gaps
- **9 isolated node(s):** `HCGRAPH_API_KEYS_FILE`, `HCGRAPH_DEMO_MODE`, `HCGRAPH_ENV_FILE`, `HCGRAPH_LOAD_PROFILE`, `HCGRAPH_MOCK_LLM` (+4 more)
  These have ≤1 connection - possible missing edges or undocumented components. (Counts symbols only; 2542 node(s) total have ≤1 connection when file, concept and rationale nodes are included.)
- **44 thin communities (<3 nodes) omitted from report** — run `graphify query` to explore isolated nodes.

## Suggested Questions
_Questions this graph is uniquely positioned to answer:_

- **Why does `Report format` connect `types.ts` to `current_tenant`?**
  _High betweenness centrality (0.135) - this node is a cross-community bridge._
- **Are the 75 inferred relationships involving `QueryEngine` (e.g. with ``hcgraph.graph.engine` (src/hcgraph/graph/engine.py, 1681 lines)` and `AppState`) actually correct?**
  _`QueryEngine` has 75 INFERRED edges - model-reasoned connections that need verification._
- **What connects `HCGRAPH_API_KEYS_FILE`, `HCGRAPH_DEMO_MODE`, `HCGRAPH_ENV_FILE` to the rest of the system?**
  _9 weakly-connected nodes found - possible documentation gaps or missing edges._
- **Should `Plan: Healthcare Graph RAG platform (PwC hackathon case study), local-first build` be split into smaller, more focused modules?**
  _Cohesion score 0.05263157894736842 - nodes in this community are weakly interconnected._
- **Why does `Remediation` connect `types.ts` to `Operations.tsx`?**
  _High betweenness centrality (0.135) - this node is a cross-community bridge._
- **Are the 111 inferred relationships involving `Settings` (e.g. with `Changed (M1)` and `Conventions that are easy to get wrong`) actually correct?**
  _`Settings` has 111 INFERRED edges - model-reasoned connections that need verification._
- **Should `engine.py` be split into smaller, more focused modules?**
  _Cohesion score 0.04490358126721763 - nodes in this community are weakly interconnected._