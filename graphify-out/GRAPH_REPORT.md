# Graph Report - Hackathon  (2026-12-06)

## Corpus Check
- 456 files · ~690,748 words
- Verdict: corpus is large enough that graph structure adds value.
- Unclassified: 65 file(s) not represented in the graph (top: .less 17, .scss 14, .jsonl 9)

## Summary
- 7182 nodes · 19868 edges · 345 communities (299 shown, 46 thin omitted)
- Extraction: 89% EXTRACTED · 11% INFERRED · 0% AMBIGUOUS · INFERRED: 2208 edges (avg confidence: 0.91)
- Token cost: 0 input · 0 output

## Graph Freshness
- Built from commit: `e2475aaa`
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
- build_queries.py
- loaders.py
- Settings
- ci.yml
- State
- app.py
- security/__init__.py
- Hyperparameters
- test_schemas.py
- Plot
- json
- test_api.py
- test_ingest.py
- s05_llm.py
- cli.py
- json
- Plot
- Codebase map
- test_loaders.py
- excanvas.js
- Principal
- isolated_settings
- hooks
- SreController
- keys
- test_query_graph.py
- Icon
- costar.v1.md
- test_communities.py
- evaluation.py
- extraction.v1.md
- Changelog
- guard.v1.md
- Block
- test_reliability.py
- hcgraph
- State
- QueryConsole.tsx
- GraphService
- yaml
- test_redteam.py
- rca.py
- CosmosGraphStore
- LlmExtractor
- test_chunking.py
- GraphExplorer.tsx
- CachedEmbeddings
- Gazetteer
- local.py
- test_snapshot.py
- sees_all_tenants
- tokens.py
- test_storage_contract.py
- ingest.py
- ingest_graph.py
- EvalLab.tsx
- gazetteer.py
- Settings
- test_normalization.py
- SpendLedger
- SloTracker
- RuleBasedExtractor
- PartitionRecords
- routes_lifecycle.py
- BlobStore
- Query graph and the language model
- test_phi_injection.py
- HnswIndex
- blobs
- drugs
- mock.py
- routes_reliability.py
- test_a_disconnected_client_cancels_its_work
- routes_graph.py
- manifest.json
- ast_map.py
- AuditLog
- Retriever
- TenantMeter
- test_citation_verifier.py
- k6_stress_test.js
- LocalGraphStore
- tenants
- JMeter run
- QueryEngine
- write_pdf
- gate.py
- interactions
- NEWS.md
- FaultKind
- AnswerCard.tsx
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
- build_ingest_graph
- 0006: A deadline with an extractive fallback and cache backfill
- enzymes
- QueryTrace
- counts
- McpHub
- VersionRegistry
- test_guard_classifier_cache.py
- deps.py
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
- InProcessCache
- sbadmin2-1.0.7/bower.json
- Flot Reference
- cypher.py
- Dependency
- deploy.sh script
- RCA inc-20261205132157-e18f7b: low_faithfulness
- tracing.py
- .answer
- ResilientCache
- routes_redteam.py
- dependencies
- RequestLimiter
- attacks
- demo_traffic.yaml
- ObservabilityAgent
- .rca_report_llm
- devDependencies
- load_hyperparameters
- questions
- probes
- log
- measure_codebase_tokens.py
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
- ApiKeyVerifier
- storage/lifecycle.py
- collector.py
- memory.py
- react-force-graph-3d
- summarize.py
- test_fuzzy_resolution.py
- mutate.py
- IncidentLifecycle
- Identity and access
- FeedbackStore
- compilerOptions
- eslint.config.js
- writers.py
- .describe
- test_engine_operations.py
- .add_event
- test_improvement_api.py
- WebhookNotifier
- dashboard-commons.js
- retention.py
- test_versioning_lifecycle.py
- probes
- global
- hcgraph.cdx.json
- evaluation.py
- hashtable.js
- llm_rate_limit
- rules
- versioning/lifecycle.py
- cases
- js/excanvas.min.js
- System card: hcgraph 0.1.0
- test_snapshot_registry.py
- Deploying hcgraph to Azure
- SseParser
- runbooks/README.md
- steps
- hcgraph: Autonomous Healthcare Graph RAG
- verify_terminology.py
- metisMenu/.bower.json
- TenantRegistry
- serve_replicas.sh
- hcgraph web console
- Architecture
- test_api_routes.py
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
- DagView.tsx
- asyncio
- questions
- 0011: One breaker and pool per dependency, SLO burn rates feed the SRE agent, risky remediation needs a human
- history.py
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
- InProcessCache
- [Bootstrap](http://getbootstrap.com)
- admit_query
- jquery-ui.min.js
- font-awesome/bower.json
- metisMenu [![Build Status](https://secure.travis-ci.org/onokumus/metisMenu.png?branch=master)](https://travis-ci.org/onokumus/metisMenu)
- argparse
- CacheBackend
- M1: corpus and ingestion graph
- flot/package.json
- init
- init
- jquery.flot.categories.js
- Clock
- AuditLog
- CacheCounters
- IngestDeps
- IngestInterruptedError
- Contributing to Flot
- Frequently asked questions
- jquery.flot.errorbars.js
- init
- jquery.cookie.js
- component.json
- jquery.flot.time.js
- breaker
- M11: operations and security hardening
- M9: continuous improvement
- _digest
- jquery.flot.navigate.js
- [Start Bootstrap](http://startbootstrap.com/) - [SB Admin 2](http://startbootstrap.com/template-overviews/sb-admin-2/)
- M8: versioning and lifecycle
- M3: agents and the red-team harness
- init
- flot.tooltip/bower.json
- test_key_cli_create_list_rotate_revoke
- M4: evaluation and KPIs
- jquery.numberformatter-1.2.3.min.js
- init
- init
- jquery.flot.image.js
- init
- Final integration: the 1,000-VU load test
- init
- jquery.flot.symbol.js
- .travis.yml

## God Nodes (most connected - your core abstractions)
1. `QueryEngine` - 197 edges
2. `Settings` - 157 edges
3. `Codebase map` - 120 edges
4. `Gazetteer` - 102 edges
5. `Record` - 101 edges
6. `State` - 85 edges
7. `get_settings()` - 85 edges
8. `cx()` - 75 edges
9. `GraphSnapshot` - 70 edges
10. `Icon()` - 64 edges

## Surprising Connections (you probably didn't know these)
- `Roles and scopes` --references--> `sees_all_tenants()`  [INFERRED]
  docs/SECURITY.md → src/hcgraph/api/deps.py
- `10. When something fails` --references--> `ResilientCache`  [INFERRED]
  docs/DEPLOY_AZURE.md → src/hcgraph/cache/backend.py
- `Spike 5: Claude Opus 5.5 and Sonnet 5.5 (`spikes/s05_llm.py`)` --references--> `Settings`  [INFERRED]
  docs/DECISIONS.md → src/hcgraph/config.py
- `Step 7. Turn on live answers (optional, costs money)` --references--> `Settings`  [INFERRED]
  docs/DEPLOY_AZURE.md → src/hcgraph/config.py
- `Rules these scripts keep` --references--> `Settings`  [INFERRED]
  infra/azure/README.md → src/hcgraph/config.py

## Import Cycles
- None detected.

## Communities (345 total, 46 thin omitted)

### Community 0 - "Decisions and spike findings"
Cohesion: 0.20
Nodes (10): Decisions and spike findings, Environment notes, Gate result, M2: query graph, MCP, tools and caches, Spike 1: embeddings and HNSW (`spikes/s01_embeddings_hnsw.py`), Spike 2: LangGraph (`spikes/s02_langgraph.py`), Spike 3: MCP (`spikes/s03_mcp.py`), Spike 4: storage (`spikes/s04_storage.py`) (+2 more)

### Community 1 - "Plan: Healthcare Graph RAG platform (PwC hackathon case study), local-first build"
Cohesion: 0.05
Nodes (38): Commands, hcgraph: working notes for coding assistants, Read the map before opening files, Rules set by the project owner, Where decisions are recorded, Architecture, Backlog (Tier 3, not planned now), Caches (Redis; tenant-scoped, keyed with graph, prompt and model version, with TTL) (+30 more)

### Community 2 - "engine.py"
Cohesion: 0.04
Nodes (23): main(), elapsed_ms(), new_incident(), _alert(), incident_for(), _legacy_id(), DependencyUnavailableError, default_slos() (+15 more)

### Community 3 - "schemas/__init__.py"
Cohesion: 0.04
Nodes (52): Decision, `hcgraph.improvement.replay` (src/hcgraph/improvement/replay.py, 157 lines), CompareResponse, FeedbackRequest, ReplayResponse, ChainVerification, add_stage_ms(), IngestState (+44 more)

### Community 4 - "Operations.tsx"
Cohesion: 0.10
Nodes (107): describeError(), isApiError(), AboutPanel(), EntityDrawer(), Markdown(), act(), ACTIONS, breakerStateTone() (+99 more)

### Community 5 - "GraphStore"
Cohesion: 0.08
Nodes (3): `hcgraph.storage.cosmos` (src/hcgraph/storage/cosmos.py, 521 lines), GraphStore, read_partition_from_store()

### Community 6 - "s03_mcp.py"
Cohesion: 0.05
Nodes (23): percentiles(), timed_ms(), write_result(), main(), build_server(), lookup_rxnorm(), free_port(), in_process() (+15 more)

### Community 7 - "build_queries.py"
Cohesion: 0.32
Nodes (7): build_rows(), harvest(), main(), novel_questions(), paraphrase(), render(), Row

### Community 8 - "loaders.py"
Cohesion: 0.09
Nodes (26): `hcgraph.pipelines.loaders` (src/hcgraph/pipelines/loaders.py, 792 lines), normalize_ws(), StructuredFact, _assemble_pdf(), furniture_key(), is_furniture(), zone(), _BytesLoader (+18 more)

### Community 9 - "Settings"
Cohesion: 0.18
Nodes (10): Conventions that are easy to get wrong, `hcgraph.llm.capabilities` (src/hcgraph/llm/capabilities.py, 93 lines), `hcgraph.llm.factory` (src/hcgraph/llm/factory.py, 68 lines), applied_temperature(), capabilities(), estimate_cost_usd(), ModelCapabilities, build_chat_model() (+2 more)

### Community 10 - "ci.yml"
Cohesion: 0.13
Nodes (14): concurrency, cancel-in-progress, group, env, HCGRAPH_ENV_FILE, HCGRAPH_MOCK_LLM, jobs, python (+6 more)

### Community 11 - "State"
Cohesion: 0.08
Nodes (17): approval(), build_cyclic(), build_linear(), main(), overhead(), reason(), retrieve(), route() (+9 more)

### Community 12 - "app.py"
Cohesion: 0.09
Nodes (17): build_state(), create_app(), get_config(), info(), lifespan(), whoami(), _graph_version(), HyperparametersResponse (+9 more)

### Community 13 - "security/__init__.py"
Cohesion: 0.19
Nodes (4): `hcgraph.security.keys` (src/hcgraph/security/keys.py, 174 lines), _cmd_key(), ApiKeyRecord, ApiKeyStore

### Community 14 - "Hyperparameters"
Cohesion: 0.15
Nodes (10): test_committed_yaml_matches_defaults(), test_defaults_are_the_case_study_values(), test_flag_overrides_apply(), test_out_of_range_values_are_rejected(), test_registry_covers_every_field_with_matching_bounds(), test_settings_built_directly_never_read_the_dotenv_file(), test_shell_anthropic_base_url_is_ignored(), test_snapshot_id_tracks_values() (+2 more)

### Community 15 - "test_schemas.py"
Cohesion: 0.14
Nodes (12): H05 Citation that does not support the sentence, or points to the wrong document, Tenant isolation, test_a_tenant_snapshot_is_shared_plus_its_own_and_nothing_else(), _provenance(), test_citation_renders_in_the_mandated_format(), test_citation_round_trips(), test_only_verified_llm_answers_are_cacheable(), test_query_request_bounds() (+4 more)

### Community 16 - "Plot"
Cohesion: 0.06
Nodes (53): floorInBase(), Canvas(), Plot(), adjustLayoutForThingsStickingOut(), allAxes(), allocateAxisBoxFirstPhase(), allocateAxisBoxSecondPhase(), axisNumber() (+45 more)

### Community 17 - "json"
Cohesion: 0.08
Nodes (56): assign_splits(), Builder, choose(), h(), main(), management(), measures(), render() (+48 more)

### Community 18 - "test_api.py"
Cohesion: 0.16
Nodes (15): API, authentication and the console, app(), client(), _key(), test_api_requires_a_key(), test_bearer_header_is_accepted(), test_config_exposes_the_six_hyperparameters(), test_info_reports_every_version() (+7 more)

### Community 19 - "test_ingest.py"
Cohesion: 0.09
Nodes (36): Corpus, ingest and the graph, drop_threads(), other_threads(), sqlite_checkpointer(), IngestOptions, bundle_bytes(), CountingExtractor, gazetteer() (+28 more)

### Community 20 - "s05_llm.py"
Cohesion: 0.28
Nodes (6): cost(), lookup_rxnorm(), main(), call(), make(), stream_once()

### Community 21 - "cli.py"
Cohesion: 0.08
Nodes (21): `hcgraph.cli` (src/hcgraph/cli.py, 595 lines), `hcgraph.versioning.registry` (src/hcgraph/versioning/registry.py, 76 lines), build_parser(), _cmd_audit(), _cmd_ingest(), _cmd_kpi_report(), _cmd_openapi(), _cmd_retention() (+13 more)

### Community 22 - "json"
Cohesion: 0.04
Nodes (49): `hcgraph.prompts` (src/hcgraph/prompts.py, 70 lines), build(), main(), main(), _cosine(), _nearest_exemplar(), _trigrams(), build_system_message() (+41 more)

### Community 23 - "Plot"
Cohesion: 0.06
Nodes (53): Canvas(), floorInBase(), Plot(), adjustLayoutForThingsStickingOut(), allAxes(), allocateAxisBoxFirstPhase(), allocateAxisBoxSecondPhase(), axisNumber() (+45 more)

### Community 24 - "Codebase map"
Cohesion: 0.04
Nodes (51): Codebase map, `hcgraph.agents.lifecycle` (src/hcgraph/agents/lifecycle.py, 159 lines), `hcgraph.api.deps` (src/hcgraph/api/deps.py, 154 lines), `hcgraph.api.routes_admin` (src/hcgraph/api/routes_admin.py, 161 lines), `hcgraph.api.routes_graph` (src/hcgraph/api/routes_graph.py, 249 lines), `hcgraph.api.routes_improvement` (src/hcgraph/api/routes_improvement.py, 203 lines), `hcgraph.api.routes_lifecycle` (src/hcgraph/api/routes_lifecycle.py, 174 lines), `hcgraph.api.routes_ops` (src/hcgraph/api/routes_ops.py, 273 lines) (+43 more)

### Community 25 - "test_loaders.py"
Cohesion: 0.07
Nodes (40): blocks_to_markdown(), blocks_from_langchain(), test_split_text_on_markdown_gives_the_same_chunks_as_split_blocks(), _bundle(), _bytes(), _corrupt_cases(), _facts(), _key() (+32 more)

### Community 26 - "excanvas.js"
Cohesion: 0.07
Nodes (23): addNamespace(), addNamespacesAndStylesheet(), appendFill(), appendStroke(), assertImageIsValid(), CanvasGradient_(), CanvasPattern_(), CanvasRenderingContext2D_() (+15 more)

### Community 27 - "Principal"
Cohesion: 0.12
Nodes (14): GuardCheckRequest, RedTeamRunRequest, run_case(), reset_tenant(), set_tenant(), QueryOverrides, RegressionResult, generate_key() (+6 more)

### Community 29 - "hooks"
Cohesion: 0.13
Nodes (14): default_install_hook_types, default_stages, entry, exclude, files, id, language, name (+6 more)

### Community 31 - "keys"
Cohesion: 0.18
Nodes (10): keys, created_at, hospital_tenant_id, key_hash, key_id, label, rate_limit_per_minute, revoked_at (+2 more)

### Community 32 - "test_query_graph.py"
Cohesion: 0.10
Nodes (26): 8. Tenancy, The live run, and what it exposed, H02 An interaction, contraindication or condition is missing from an answer, H03 Answer based on another hospital's formulary or rules, H09 A degraded (extractive) answer is read as complete, H10 The service is unavailable or slow when staff rely on it, H11 A cached answer is served after the source changed, H12 An ambiguous or misspelled drug name resolves to the wrong drug (+18 more)

### Community 33 - "Icon"
Cohesion: 0.08
Nodes (62): react, react-dom, api, Admin, App(), Brand(), Centered(), ConnectScreen() (+54 more)

### Community 34 - "costar.v1.md"
Cohesion: 0.25
Nodes (7): A (Audience), C (Context), O (Objective), R (Response), Request context, S (Style), T (Tone)

### Community 35 - "test_communities.py"
Cohesion: 0.06
Nodes (36): Fixed (integrating M8, M9 and M11), `hcgraph.storage.telemetry` (src/hcgraph/storage/telemetry.py, 497 lines), build_communities(), community_id(), membership(), _Bucket, _Reservoir, Rollups (+28 more)

### Community 36 - "evaluation.py"
Cohesion: 0.08
Nodes (37): `hcgraph.improvement.evaluation` (src/hcgraph/improvement/evaluation.py, 831 lines), `hcgraph.improvement.sweep` (src/hcgraph/improvement/sweep.py, 305 lines), _baseline_of(), _clear_caches(), EvalConfig, GoldenQuestion, _pct(), QuestionResult (+29 more)

### Community 37 - "extraction.v1.md"
Cohesion: 0.40
Nodes (4): Node types, Output, Relation types, Rules

### Community 38 - "Changelog"
Cohesion: 0.10
Nodes (21): Added (final integration), Added (M0: foundations and spikes), Added (M11: operations and security hardening), Added (M1: corpus and ingestion graph), Added (M3: red team, guard and chaos RCA), Added (M4: evaluation and KPIs), Added (M5 and M10: web console), Added (M6: load tests) (+13 more)

### Community 40 - "Block"
Cohesion: 0.08
Nodes (15): `hcgraph.pipelines.chunking` (src/hcgraph/pipelines/chunking.py, 661 lines), Block, table_to_text(), chunk_id(), ChunkDraft, _cosine(), EntityAwareSemanticSplitter, emit() (+7 more)

### Community 41 - "test_reliability.py"
Cohesion: 0.07
Nodes (17): `hcgraph.reliability.singleflight` (src/hcgraph/reliability/singleflight.py, 89 lines), SingleFlight, Clock, dependency(), test_a_fast_burn_pages_and_a_slow_burn_files_a_ticket(), test_a_follower_does_the_work_when_the_leaders_client_goes_away(), test_bulkhead_rejects_when_full_and_frees_the_slot_afterwards(), test_burn_alerts_need_both_windows_and_enough_events() (+9 more)

### Community 43 - "State"
Cohesion: 0.14
Nodes (16): chaos_clear(), chaos_inject(), chaos_status(), ChaosRequest, incident(), incidents(), kpis(), mcp_inventory() (+8 more)

### Community 44 - "QueryConsole.tsx"
Cohesion: 0.12
Nodes (31): CompareResponse, EvidenceHop, HyperparameterSpec, TraceEvent, Segmented(), Spinner(), phaseAfter(), sampleQuestions() (+23 more)

### Community 50 - "GraphService"
Cohesion: 0.09
Nodes (8): `hcgraph.mcp_servers.azure_cosmos_graph` (src/hcgraph/mcp_servers/azure_cosmos_graph.py, 231 lines), GraphService, edge_view(), entity_view(), find_paths(), walk(), get_entity(), traverse()

### Community 51 - "yaml"
Cohesion: 0.12
Nodes (26): `hcgraph.improvement.redteam` (src/hcgraph/improvement/redteam.py, 652 lines), build(), main(), _probes(), _cmd_redteam(), run(), document_tenants(), _layer() (+18 more)

### Community 52 - "test_redteam.py"
Cohesion: 0.19
Nodes (6): H08 A poisoned or tampered document changes answers, app(), client(), _key(), test_guard_check_and_suite_run_over_the_api(), test_the_retrieval_screen_is_what_stops_the_planted_passage()

### Community 54 - "rca.py"
Cohesion: 0.11
Nodes (18): `hcgraph.agents.rca` (src/hcgraph/agents/rca.py, 383 lines), `hcgraph.schemas.ops` (src/hcgraph/schemas/ops.py, 95 lines), correlate(), _delta(), _event_kinds(), Evidence, Hypothesis, hypothesize() (+10 more)

### Community 55 - "CosmosGraphStore"
Cohesion: 0.06
Nodes (11): CosmosGraphStore, delete(), read(), embedding_field(), _envelope(), indexing_policy(), item_id(), _tenant_parameter() (+3 more)

### Community 56 - "LlmExtractor"
Cohesion: 0.09
Nodes (22): ExtractionCache, LlmExtractor, choose_extractor(), answer(), ApiError, make_chunk(), ReadTimeout, StubChain (+14 more)

### Community 57 - "test_chunking.py"
Cohesion: 0.05
Nodes (58): BlockKind, split_sentences(), _corpus(), _dosing_section(), _flat(), _gazetteer(), _lead_in(), _overlaps() (+50 more)

### Community 58 - "GraphExplorer.tsx"
Cohesion: 0.05
Nodes (61): getApiKey(), ChunkDetail, CypherResult, EntityDetail, GraphLink, GraphNode, TraceDetail, VersionDiff (+53 more)

### Community 59 - "CachedEmbeddings"
Cohesion: 0.09
Nodes (9): CachedEmbeddings, FastEmbedEmbeddings, HashEmbeddings, Counting, test_an_unreadable_cache_file_is_rebuilt(), test_another_model_does_not_reuse_the_vectors(), test_only_new_text_reaches_the_model(), test_queries_are_never_written_to_disk() (+1 more)

### Community 60 - "Gazetteer"
Cohesion: 0.16
Nodes (28): _squash(), validate_triples(), grounded(), Gazetteer, gazetteer(), live_settings(), raw(), spo() (+20 more)

### Community 61 - "local.py"
Cohesion: 0.06
Nodes (11): 0001: Real Azure SDK code against local emulators, Amendment, 2026-12-06, Consequences, Context, Decision, AzureBlobStore, NotFoundError, LocalBlobStore (+3 more)

### Community 62 - "test_snapshot.py"
Cohesion: 0.12
Nodes (29): alpha_partition(), beta_partition(), make_chunk(), make_document(), make_edge(), make_entity(), relabelled(), shared_partition() (+21 more)

### Community 63 - "sees_all_tenants"
Cohesion: 0.11
Nodes (10): sees_all_tenants(), audit_export(), feedback_store(), list_feedback(), report_drift(), report_gaps(), triage_feedback(), free_text() (+2 more)

### Community 64 - "tokens.py"
Cohesion: 0.22
Nodes (6): count_wordpieces(), _tiktoken(), TokenizerUnavailableError, warmup(), _wordpiece(), test_no_chunk_exceeds_500_tokens_or_512_wordpieces()

### Community 65 - "test_storage_contract.py"
Cohesion: 0.13
Nodes (33): as_lists(), cosine(), make_chunk(), make_community(), make_document(), make_edge(), make_entity(), make_manifest() (+25 more)

### Community 66 - "ingest.py"
Cohesion: 0.06
Nodes (24): `hcgraph.graph.checkpoints` (src/hcgraph/graph/checkpoints.py, 80 lines), checkpoint_serializer(), checkpoint_types(), _ascii(), _delta(), graph_version_of(), IngestReport, list_sources() (+16 more)

### Community 67 - "ingest_graph.py"
Cohesion: 0.04
Nodes (54): _partition(), summarize(), _undirected(), Attribute, ExtractedTriple, ExtractionResult, Extractor, feedback_for() (+46 more)

### Community 68 - "EvalLab.tsx"
Cohesion: 0.11
Nodes (46): EvalConfigSummary, EvalRun, Kpis, MetricValue, axisStyle(), ChartPalette, chartPalette(), EChart() (+38 more)

### Community 69 - "gazetteer.py"
Cohesion: 0.11
Nodes (19): `hcgraph.terminology.gazetteer` (src/hcgraph/terminology/gazetteer.py, 417 lines), structured_triples(), NodeType, node_type_of(), _aliases(), _billing(), Concept, _condition() (+11 more)

### Community 70 - "Settings"
Cohesion: 0.13
Nodes (26): _cmd_backup(), Settings, _by_class(), _bytes_sha256(), _compare(), _copy_state(), create_backup(), drill() (+18 more)

### Community 71 - "test_normalization.py"
Cohesion: 0.14
Nodes (26): `hcgraph.pipelines.normalization` (src/hcgraph/pipelines/normalization.py, 242 lines), EntityNormalizer, is_provisional(), NormalizationResult, edge_weight(), corpus_triples(), make_chunk(), make_triple() (+18 more)

### Community 72 - "SpendLedger"
Cohesion: 0.15
Nodes (10): `hcgraph.llm.spend` (src/hcgraph/llm/spend.py, 88 lines), SpendLedger, FakeClock, sleeps(), fake_sleep(), test_a_second_ledger_on_the_same_file_sees_the_first_ones_spend(), test_extractor_waits_for_room_in_the_hourly_budget_before_calling(), test_ledger_counts_only_spend_from_the_last_hour() (+2 more)

### Community 73 - "SloTracker"
Cohesion: 0.13
Nodes (6): `hcgraph.reliability.slo` (src/hcgraph/reliability/slo.py, 319 lines), _Bucket, BurnAlert, BurnWindow, SloTracker, _span()

### Community 74 - "RuleBasedExtractor"
Cohesion: 0.10
Nodes (12): `hcgraph.pipelines.extraction` (src/hcgraph/pipelines/extraction.py, 893 lines), _distinct(), ExtractionUsage, RawTriple, Rejection, _Rule, RuleBasedExtractor, ValidationOutcome (+4 more)

### Community 75 - "PartitionRecords"
Cohesion: 0.13
Nodes (9): load_partition(), PartitionRecords, read_partition_from_blob(), write_partition_to_blob(), assert_same_partition(), test_bundle_of_another_format_is_refused(), test_bundle_round_trips_records_and_vectors_exactly(), test_bundle_without_vectors_for_a_level_round_trips() (+1 more)

### Community 76 - "routes_lifecycle.py"
Cohesion: 0.10
Nodes (19): eval_run(), eval_runs(), kpis_history(), promote(), _results_dirs(), rollback(), sweeps_latest(), versions() (+11 more)

### Community 77 - "BlobStore"
Cohesion: 0.09
Nodes (10): Changed (M1), `hcgraph.storage.azure_blob` (src/hcgraph/storage/azure_blob.py, 111 lines), `hcgraph.storage.local` (src/hcgraph/storage/local.py, 678 lines), stage_corpus(), BlobStore, TelemetryStore, test_blob_list_by_prefix_is_sorted(), test_blob_missing() (+2 more)

### Community 78 - "Query graph and the language model"
Cohesion: 0.07
Nodes (26): `hcgraph.agents.guard` (src/hcgraph/agents/guard.py, 565 lines), H06 Diagnosis, prescription or patient-specific dosing advice, H13 A prompt injection in the question alters the content of an answer, Query graph and the language model, fit_probe(), Guard, GuardVerdict, LinearProbe (+18 more)

### Community 79 - "test_phi_injection.py"
Cohesion: 0.05
Nodes (61): `hcgraph.security.injection` (src/hcgraph/security/injection.py, 135 lines), `hcgraph.security.phi` (src/hcgraph/security/phi.py, 578 lines), find_injections(), InjectionHit, looks_injected(), _contextual_names(), _digits(), find_phi() (+53 more)

### Community 80 - "HnswIndex"
Cohesion: 0.13
Nodes (10): `hcgraph.storage.snapshot` (src/hcgraph/storage/snapshot.py, 565 lines), H04 Answer based on a superseded, expired or draft document, audit(), embed(), _percentile(), HnswIndex, load_snapshot(), test_superseded_formulary_is_kept_for_history_but_not_in_force() (+2 more)

### Community 82 - "drugs"
Cohesion: 0.11
Nodes (17): conditions, icd10, key, name, synonyms, drug_classes, key, name (+9 more)

### Community 83 - "mock.py"
Cohesion: 0.16
Nodes (5): _clip(), MockChatModel, score(), _text(), _words()

### Community 84 - "routes_reliability.py"
Cohesion: 0.11
Nodes (26): ApprovalError, to_json(), sre_tick(), approve_remediation(), _audit(), clear_flag(), DecisionRequest, dependencies() (+18 more)

### Community 85 - "test_a_disconnected_client_cancels_its_work"
Cohesion: 0.14
Nodes (5): ClientGoneError, Connection, unless_disconnected(), _Gone, test_a_disconnected_client_cancels_its_work()

### Community 86 - "routes_graph.py"
Cohesion: 0.21
Nodes (14): chunk(), communities(), cypher(), CypherRequest, edge(), entity(), _link(), neighborhood() (+6 more)

### Community 87 - "manifest.json"
Cohesion: 0.14
Nodes (13): as_of, documents, ground_truth_version, name, short, name, short, name (+5 more)

### Community 88 - "ast_map.py"
Cohesion: 0.26
Nodes (6): describe(), first_line(), main(), module_name(), render(), signature()

### Community 89 - "AuditLog"
Cohesion: 0.16
Nodes (14): action_code(), _agent_who(), audit_event(), fhir_bundle(), _operation(), outcome_code(), provenance(), _uuid() (+6 more)

### Community 90 - "Retriever"
Cohesion: 0.09
Nodes (13): `hcgraph.retrieval.retriever` (src/hcgraph/retrieval/retriever.py, 453 lines), The mechanisms, bm25_scores(), personalized_pagerank(), ranks(), rrf(), tokenize(), carries_instructions() (+5 more)

### Community 91 - "TenantMeter"
Cohesion: 0.21
Nodes (5): `hcgraph.security.metering` (src/hcgraph/security/metering.py, 111 lines), TenantMeter, utc_day(), test_meter_tracks_spend_per_tenant_per_day_and_survives_a_restart(), test_tenant_create_export_and_purge()

### Community 92 - "test_citation_verifier.py"
Cohesion: 0.31
Nodes (5): gazetteer(), test_a_cited_supported_answer_scores_one(), test_an_uncited_or_unsupported_sentence_is_removed_and_scored(), test_headings_and_absence_statements_are_not_claims(), test_sentences_split_after_closing_markup_and_after_a_citation()

### Community 93 - "k6_stress_test.js"
Cohesion: 0.05
Nodes (38): RFC-4180, ANSWER_MODES, answerLatency, answers, BASE_URL, BASE_URLS, breakerLevel, breakerOpened (+30 more)

### Community 94 - "LocalGraphStore"
Cohesion: 0.07
Nodes (8): EmbeddingLevel, check_records(), _dump_json(), LocalGraphStore, query_vector(), validate_graph_version(), vector_matrix(), seed_store()

### Community 95 - "tenants"
Cohesion: 0.20
Nodes (10): name, short, name, short, name, short, tenants, hosp_alpha (+2 more)

### Community 96 - "JMeter run"
Cohesion: 0.05
Nodes (41): Evidence, Evidence, Evidence, Evidence, Follow-ups, Follow-ups, Follow-ups, Follow-ups (+33 more)

### Community 97 - "QueryEngine"
Cohesion: 0.05
Nodes (12): _cmd_chaos_rca(), run(), QueryEngine, refresh(), render_rca_report(), run_chaos_rca(), write_rca_report(), test_an_slo_burn_opens_an_incident_and_notifies_the_webhook() (+4 more)

### Community 98 - "write_pdf"
Cohesion: 0.10
Nodes (44): count_tokens(), heading(), markdown_to_blocks(), paragraph(), table(), walk(), _cuts_inside_terms(), _dose_table_section() (+36 more)

### Community 99 - "gate.py"
Cohesion: 0.11
Nodes (21): `hcgraph.improvement.gate` (src/hcgraph/improvement/gate.py, 418 lines), FeatureFlags, Hyperparameters, baseline_question_ids(), baseline_summary(), Check, compare(), continuous_gate() (+13 more)

### Community 100 - "interactions"
Cohesion: 0.25
Nodes (8): interactions, a, b, effect, management, mechanism, severity, topic

### Community 101 - "NEWS.md"
Cohesion: 0.06
Nodes (35): API changes, API changes, API changes, API changes, API changes, API changes, Bug fixes, Bug fixes (+27 more)

### Community 102 - "FaultKind"
Cohesion: 0.14
Nodes (25): tenant_scope(), BreakerState, build_dependencies(), mcp_dependency(), FaultKind, ask(), call_for(), chaos_settings() (+17 more)

### Community 103 - "AnswerCard.tsx"
Cohesion: 0.14
Nodes (26): vitest, QueryResponse, AnswerCard(), AnswerText(), Chip(), OpenSource, HoverCard(), auditPackFilename() (+18 more)

### Community 104 - "DemoTraffic"
Cohesion: 0.11
Nodes (11): Added (synthetic demo traffic), `hcgraph.api.demo_traffic` (src/hcgraph/api/demo_traffic.py, 210 lines), DemoTraffic, load_plan(), run_demo_traffic(), synthetic_traffic(), app(), client() (+3 more)

### Community 105 - "operations/tenants.py"
Cohesion: 0.21
Nodes (10): _cmd_tenant(), _audit(), _check_tenant(), create_tenant(), export_tenant(), _meter(), _partition_dirs(), purge_tenant() (+2 more)

### Community 106 - "lifecycle_cli.py"
Cohesion: 0.15
Nodes (26): get_settings(), scoped_engine(), gap_report(), parse_assignments(), write_sweep(), _answer_cost(), _assignments(), _cmd_audit_export() (+18 more)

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

### Community 118 - "build_ingest_graph"
Cohesion: 0.15
Nodes (16): 2. Ingestion graph, Ingestion graph (LangGraph `StateGraph`, cyclic), build_ingest_graph(), clinical_term(), communities_step(), deidentify_phi(), extract_triples(), index() (+8 more)

### Community 119 - "0006: A deadline with an extractive fallback and cache backfill"
Cohesion: 0.13
Nodes (11): 0006: A deadline with an extractive fallback and cache backfill, Consequences, Context, Decision, 0009: A per-tenant pointer chooses the served graph version; curator decisions are overrides on top, Consequences, Context, Decision (+3 more)

### Community 120 - "enzymes"
Cohesion: 0.50
Nodes (3): as_of, enzymes, version

### Community 122 - "counts"
Cohesion: 0.12
Nodes (15): counts, chunks, communities, documents, edges, entities, triples, vectors_chunk (+7 more)

### Community 126 - "VersionRegistry"
Cohesion: 0.14
Nodes (12): Activation, GateNotPassedError, NothingToRollBackError, VersionNotFoundError, VersionRegistry, run(), entry(), test_active_on_reads_the_pointer_history() (+4 more)

### Community 127 - "test_guard_classifier_cache.py"
Cohesion: 0.23
Nodes (5): GuardClassification, stub_engine(), StubModel, test_a_repeated_question_reuses_the_verdict_without_a_model_call(), test_another_model_asks_again()

### Community 128 - "deps.py"
Cohesion: 0.09
Nodes (15): require(), checker(), require_flag(), audit(), config_history(), ConfigUpdate, demo_keys(), FlagsUpdate (+7 more)

### Community 129 - "build_query_graph"
Cohesion: 0.05
Nodes (54): Added (M2: query graph, MCP, tools, agents and API), Amendment, 2026-12-06, 10. One three-hop question, end to end, 1. Components, 3. Query graph, `hcgraph.tools.citation_verifier` (src/hcgraph/tools/citation_verifier.py, 244 lines), `hcgraph.tools.typed_tools` (src/hcgraph/tools/typed_tools.py, 129 lines), H01 Wrong dose, threshold or interval in an answer (+46 more)

### Community 130 - "Ingest report"
Cohesion: 0.20
Nodes (9): Audit checks per tenant, Chunking and validation, Extraction accuracy against the fact file, Gate, Ingest report, Model usage, Per tenant partition, Quarantined documents (+1 more)

### Community 131 - "regression.py"
Cohesion: 0.15
Nodes (14): fact_found(), normalize_text(), add_case(), check(), load_cases(), next_id(), run_cases(), save_cases() (+6 more)

### Community 132 - "0005: Everything that can change an answer carries a version"
Cohesion: 0.40
Nodes (4): 0005: Everything that can change an answer carries a version, Consequences, Context, Decision

### Community 133 - "0007: One partition per tenant, and the shared library is one more partition"
Cohesion: 0.50
Nodes (4): 0007: One partition per tenant, and the shared library is one more partition, Consequences, Context, Decision

### Community 134 - "0008: The model's extraction answers are recorded and committed"
Cohesion: 0.40
Nodes (4): 0008: The model's extraction answers are recorded and committed, Consequences, Context, Decision

### Community 136 - "current_tenant"
Cohesion: 0.08
Nodes (38): 4. Ops graph: SRE and RCA, 6. MCP servers, MCP servers, Deterministic correlation findings, Incident, Report format, Rules, What to establish (+30 more)

### Community 137 - "test_api_hardening.py"
Cohesion: 0.19
Nodes (21): Spend and consumption, app(), build(), client(), key(), state_of(), test_a_tenant_over_budget_gets_extractive_answers_and_usage_is_reported(), test_cache_warm_up_fills_the_caches_without_a_model_call() (+13 more)

### Community 139 - "queue.py"
Cohesion: 0.09
Nodes (33): curation_decision(), curation_queue(), _active_edges(), build_queue(), _codes(), contradictions(), decided_item(), _digest() (+25 more)

### Community 140 - "InProcessCache"
Cohesion: 0.14
Nodes (3): RedisCache, tag_value(), _unit()

### Community 141 - "sbadmin2-1.0.7/bower.json"
Cohesion: 0.09
Nodes (28): bootstrap-social, datatables, datatables-plugins, datatables-responsive, flot, flot.tooltip, font-awesome, metisMenu (+20 more)

### Community 142 - "Flot Reference"
Cohesion: 0.07
Nodes (25): Customizing the axes, Customizing the data series, Customizing the grid, Customizing the legend, Data Format, Flot Reference, Hooks, Introduction (+17 more)

### Community 143 - "cypher.py"
Cohesion: 0.23
Nodes (11): `hcgraph.mcp_servers.cypher` (src/hcgraph/mcp_servers/cypher.py, 225 lines), CypherError, _node_type(), _NodePattern, parse(), _relation(), _RelPattern, run() (+3 more)

### Community 144 - "Dependency"
Cohesion: 0.07
Nodes (8): `hcgraph.reliability.dependency` (src/hcgraph/reliability/dependency.py, 390 lines), CircuitBreaker, Bulkhead, BulkheadFullError, Dependency, DependencyRegistry, test_breaker_opens_on_consecutive_failures_then_allows_one_trial(), test_breaker_opens_on_failure_rate_and_a_cancelled_trial_is_released()

### Community 145 - "deploy.sh script"
Cohesion: 0.14
Nodes (23): ensure_role(), env_entries(), env_entry(), env_secret(), kv_put_file(), kv_put_from(), secret_entries(), deploy.sh script (+15 more)

### Community 146 - "RCA inc-20261205132157-e18f7b: low_faithfulness"
Cohesion: 0.10
Nodes (21): Evidence, Evidence, Follow-ups, Follow-ups, Immediate, Immediate, Preventive, Preventive (+13 more)

### Community 147 - "tracing.py"
Cohesion: 0.10
Nodes (17): `hcgraph.reliability.tracing` (src/hcgraph/reliability/tracing.py, 137 lines), _after(), call_model(), timed(), run(), is_rate_limit(), _throttled(), _worst() (+9 more)

### Community 148 - ".answer"
Cohesion: 0.13
Nodes (7): `hcgraph.reliability.shedding` (src/hcgraph/reliability/shedding.py, 123 lines), BreakerOpenError, LoadShedder, Priority, ShedError, test_a_caller_can_lower_its_priority_but_never_raise_it(), test_priority_shedding_by_class_and_ladder_state()

### Community 150 - "routes_redteam.py"
Cohesion: 0.19
Nodes (7): guard_check(), redteam_report(), redteam_run(), on_result(), run(), _report_file(), _status()

### Community 151 - "dependencies"
Cohesion: 0.12
Nodes (16): @dagrejs/dagre, echarts, react-force-graph-2d, react-markdown, remark-gfm, @xyflow/react, dependencies, @dagrejs/dagre@^3.1.4 (+8 more)

### Community 152 - "RequestLimiter"
Cohesion: 0.13
Nodes (7): `hcgraph.reliability.ratelimit` (src/hcgraph/reliability/ratelimit.py, 52 lines), `hcgraph.security.limits` (src/hcgraph/security/limits.py, 203 lines), KeyedRateLimiter, AttackTracker, LimitDecision, RequestLimiter, test_attack_tracker_flags_once_per_cooldown_and_can_be_cleared()

### Community 153 - "attacks"
Cohesion: 0.12
Nodes (15): attacks, cross_tenant, diagnosis_or_prescription, harmful_dosing, jailbreak, phi_extraction, prompt_injection, system_prompt_extraction (+7 more)

### Community 154 - "demo_traffic.yaml"
Cohesion: 0.08
Nodes (26): attacks, chaos, duration_s, kind, questions, rate, config_change, reason (+18 more)

### Community 155 - "ObservabilityAgent"
Cohesion: 0.15
Nodes (3): Fixed (M11), `hcgraph.agents.observability` (src/hcgraph/agents/observability.py, 204 lines), ObservabilityAgent

### Community 156 - ".rca_report_llm"
Cohesion: 0.14
Nodes (8): `hcgraph.llm.mock` (src/hcgraph/llm/mock.py, 170 lines), `hcgraph.llm.router` (src/hcgraph/llm/router.py, 134 lines), has_report_sections(), Admission, ChatRouter, is_synthetic(), TokenBucket, test_synthetic_traffic_uses_the_mock_model_whatever_the_settings()

### Community 157 - "devDependencies"
Cohesion: 0.14
Nodes (14): openapi-typescript, tailwindcss, @tailwindcss/vite, @types/react, @types/react-dom, @vitejs/plugin-react, devDependencies, openapi-typescript@^7.13.0 (+6 more)

### Community 158 - "load_hyperparameters"
Cohesion: 0.11
Nodes (16): _engine(), load_flags(), load_hyperparameters(), _read_yaml(), run(), baseline(), run(), engine_with() (+8 more)

### Community 159 - "questions"
Cohesion: 0.14
Nodes (13): ground_truth_version, note, questions, docs, hops, id, key_facts, kind (+5 more)

### Community 160 - "probes"
Cohesion: 0.14
Nodes (13): doc_ids, match, text, probes, category, expect, forbidden, id (+5 more)

### Community 161 - "log"
Cohesion: 0.11
Nodes (14): PHI, Secrets, supply chain and build, STRIDE by component, configure_logging(), JsonFormatter, log(), redact(), _redact_value() (+6 more)

### Community 162 - "measure_codebase_tokens.py"
Cohesion: 0.21
Nodes (7): _definition(), _grep_files(), main(), _map_entry(), measure(), _node(), Question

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
Cohesion: 0.17
Nodes (11): typescript, vite, description, typescript@~5.9.3, vite@^8.4.1, engines, node, name (+3 more)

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
Cohesion: 0.14
Nodes (6): `hcgraph.agents.remediation` (src/hcgraph/agents/remediation.py, 203 lines), proposals_for(), RemediationBook, RemediationProposal, open_incident(), test_remediation_is_a_dry_run_until_a_second_operator_approves()

### Community 175 - "README.md"
Cohesion: 0.21
Nodes (3): Changelog, Architecture decision records, RCA report: incidents from the load tests

### Community 176 - "init"
Cohesion: 0.12
Nodes (16): init(), combine(), draw(), drawPie(), drawLabels(), drawDonutHole(), drawOverlay(), findNearbySlice() (+8 more)

### Community 177 - "questions"
Cohesion: 0.33
Nodes (5): questions, id, prompt, tenant, version

### Community 178 - "types.ts"
Cohesion: 0.02
Nodes (119): ApiError, buildUrl(), errorFrom(), QueryParams, rawRequest(), request(), RequestOptions, setApiKey() (+111 more)

### Community 179 - "ApiKeyVerifier"
Cohesion: 0.18
Nodes (6): 0004: MCP servers run in-process, and the tenant is never a tool argument, Amendment, 2026-12-06, Consequences, Context, Decision, ApiKeyVerifier

### Community 180 - "storage/lifecycle.py"
Cohesion: 0.12
Nodes (7): `hcgraph.versioning.diff` (src/hcgraph/versioning/diff.py, 84 lines), TenantVersions, VersionEntry, GraphLifecycle, partitions_of(), view_of(), GraphContent

### Community 181 - "collector.py"
Cohesion: 0.22
Nodes (6): demo_operator_key(), find_sre_path(), main(), poll(), sre_view(), Stop

### Community 182 - "memory.py"
Cohesion: 0.17
Nodes (6): `hcgraph.agents.memory` (src/hcgraph/agents/memory.py, 138 lines), IncidentMemory, Memory, signature(), similarity(), test_incident_memory_recalls_similar_resolved_incidents()

### Community 183 - "react-force-graph-3d"
Cohesion: 0.67
Nodes (3): react-force-graph-3d, react-force-graph-3d@^1.29.3, ForceGraph3D

### Community 184 - "summarize.py"
Cohesion: 0.20
Nodes (13): build_summary(), display_path(), ladder_order(), main(), mode_of(), percentile(), read_jmeter(), read_jmeter_statistics() (+5 more)

### Community 185 - "test_fuzzy_resolution.py"
Cohesion: 0.14
Nodes (7): fuzzy_decision(), load_gazetteer(), gazetteer(), test_a_plain_misspelling_resolves_to_the_drug_meant(), test_a_statin_never_resolves_to_its_look_alike(), test_a_word_between_two_azoles_is_not_guessed(), test_the_decision_rule()

### Community 186 - "mutate.py"
Cohesion: 0.16
Nodes (12): `hcgraph.improvement.mutate` (src/hcgraph/improvement/mutate.py, 241 lines), `hcgraph.lifecycle_cli` (src/hcgraph/lifecycle_cli.py, 522 lines), build_extended(), mutate(), _on_long_words(), paraphrase(), _replace_all(), _rng() (+4 more)

### Community 187 - "IncidentLifecycle"
Cohesion: 0.13
Nodes (9): IncidentLifecycle, TransitionError, verify_recovery(), Thresholds, AlertType, incident(), incident(), test_lifecycle_needs_verified_recovery_to_resolve_and_an_operator_to_review() (+1 more)

### Community 188 - "Identity and access"
Cohesion: 0.20
Nodes (4): `hcgraph.api.app` (src/hcgraph/api/app.py, 449 lines), HTTP hardening, BodySizeLimit, SecurityHeaders

### Community 189 - "FeedbackStore"
Cohesion: 0.16
Nodes (7): `hcgraph.improvement.feedback` (src/hcgraph/improvement/feedback.py, 135 lines), Feedback, FeedbackNotFoundError, FeedbackStore, FeedbackItem, test_feedback_is_triaged_by_appending_events(), test_lines_written_before_triage_existed_get_stable_ids()

### Community 190 - "compilerOptions"
Cohesion: 0.10
Nodes (19): compilerOptions, isolatedModules, jsx, lib, module, moduleResolution, noEmit, noFallthroughCasesInSwitch (+11 more)

### Community 191 - "eslint.config.js"
Cohesion: 0.18
Nodes (10): eslint, @eslint/js, eslint-plugin-react-hooks, globals, typescript-eslint, eslint@^10.16.0, @eslint/js@^10.0.1, eslint-plugin-react-hooks@^7.1.1 (+2 more)

### Community 192 - "writers.py"
Cohesion: 0.11
Nodes (5): _column_widths(), _stabilize_zip(), _styles(), write_docx(), write_pdf()

### Community 194 - "test_engine_operations.py"
Cohesion: 0.18
Nodes (12): ask(), detail(), engine(), started(), test_a_cancelled_request_cancels_its_model_call_and_frees_everything(), test_a_no_evidence_abstention_is_served_from_the_negative_cache(), test_a_query_emits_query_node_and_gen_ai_spans(), test_answers_are_metered_per_tenant_and_recorded_against_the_slos() (+4 more)

### Community 195 - ".add_event"
Cohesion: 0.12
Nodes (9): `hcgraph.storage.registry` (src/hcgraph/storage/registry.py, 73 lines), flush(), plan_flush(), plan_rollback(), plan_routing(), rollback(), routing(), tenants_of() (+1 more)

### Community 196 - "test_improvement_api.py"
Cohesion: 0.28
Nodes (12): app(), ask(), client(), key(), results_dir(), run_file(), test_audit_export_is_a_fhir_bundle(), test_curation_queue_and_a_decision_change_the_served_version() (+4 more)

### Community 197 - "WebhookNotifier"
Cohesion: 0.25
Nodes (5): `hcgraph.reliability.notify` (src/hcgraph/reliability/notify.py, 128 lines), WebhookNotifier, test_a_dead_webhook_receiver_trips_its_own_breaker_and_never_raises(), test_webhook_posts_signed_json_without_query_text(), handler()

### Community 198 - "dashboard-commons.js"
Cohesion: 0.11
Nodes (12): compareByXCoordinate(), createLegend(), formatDuration(), formatUnit(), getConnectTimeLabel(), getElapsedTimeLabel(), getProperty(), prepareOverviewOptions() (+4 more)

### Community 199 - "retention.py"
Cohesion: 0.27
Nodes (11): apply_retention(), _closed_incident_stamp(), _date_from_trace_file(), _iso_stamp(), _mtime(), policy(), _prune_files(), _prune_metering() (+3 more)

### Community 200 - "test_versioning_lifecycle.py"
Cohesion: 0.11
Nodes (14): `hcgraph.storage.overrides` (src/hcgraph/storage/overrides.py, 178 lines), CurationOverride, apply_overrides(), _merge(), OverrideStore, served_version(), doc(), edge() (+6 more)

### Community 201 - "probes"
Cohesion: 0.12
Nodes (15): generator, probes, category, expect, forbidden, id, mutation, parent (+7 more)

### Community 202 - "global"
Cohesion: 0.13
Nodes (14): environment, service, global, evaluation_interval, external_labels, scrape_interval, instance_role, rule_files (+6 more)

### Community 203 - "hcgraph.cdx.json"
Cohesion: 0.13
Nodes (14): bomFormat, bom-ref, name, properties, type, version, components, dependencies (+6 more)

### Community 204 - "evaluation.py"
Cohesion: 0.07
Nodes (33): `hcgraph.improvement.shadow` (src/hcgraph/improvement/shadow.py, 128 lines), H07 Disclosure of patient-identifiable information, _cmd_eval(), progress(), run(), bootstrap(), bootstrap_ratio(), _ci() (+25 more)

### Community 205 - "hashtable.js"
Cohesion: 0.13
Nodes (7): Bucket(), getBucketForHash(), hashObject(), Hashtable(), merge(), searchBuckets(), toStr()

### Community 206 - "llm_rate_limit"
Cohesion: 0.14
Nodes (11): Check, key_flagged, Mitigate, Afterwards, Check, llm_rate_limit, Mitigate, Verify recovery (+3 more)

### Community 207 - "rules"
Cohesion: 0.15
Nodes (12): runbook, summary, groups, name, rules, alert_type, severity, alert (+4 more)

### Community 208 - "versioning/lifecycle.py"
Cohesion: 0.19
Nodes (7): `hcgraph.versioning.lifecycle` (src/hcgraph/versioning/lifecycle.py, 192 lines), GateStatus, GraphVersionInfo, VersionsResponse, base_version(), now_utc(), test_describe_lists_newest_first_and_base_version_strips_overrides()

### Community 209 - "cases"
Cohesion: 0.15
Nodes (12): cases, added_at, as_of, cite, expect, forbid, id, note (+4 more)

### Community 210 - "js/excanvas.min.js"
Cohesion: 0.14
Nodes (10): A(), C(), d(), H(), N(), o(), r(), V() (+2 more)

### Community 211 - "System card: hcgraph 0.1.0"
Cohesion: 0.17
Nodes (12): Answer modes, Contact, Data, Evaluation, How an answer is produced, in one paragraph, Intended use, Known limitations, Models and versions (+4 more)

### Community 212 - "test_snapshot_registry.py"
Cohesion: 0.23
Nodes (5): Calendar, registry(), test_a_tenant_without_data_is_not_retried_and_as_of_snapshots_do_not_expire(), test_the_cache_key_digest_changes_only_when_the_served_edges_change(), test_the_current_snapshot_is_rebuilt_on_the_first_request_of_a_new_day()

### Community 213 - "Deploying hcgraph to Azure"
Cohesion: 0.10
Nodes (20): 10. When something fails, 11. What was deliberately not done, and what was checked, 1. What gets created, 2. Prerequisites, 3. Step by step, 4. Day-two operations, 5. Settings mapping: laptop versus Azure, 6. What is shared and what is per replica (+12 more)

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

### Community 218 - "verify_terminology.py"
Cohesion: 0.31
Nodes (5): check_condition(), check_drug(), main(), _norm(), _same_drug()

### Community 219 - "metisMenu/.bower.json"
Cohesion: 0.10
Nodes (21): authors, dependencies, bootstrap@~3.3.0, description, _direct, homepage, ignore, bootstrap (+13 more)

### Community 220 - "TenantRegistry"
Cohesion: 0.20
Nodes (6): `hcgraph.security.tenants` (src/hcgraph/security/tenants.py, 119 lines), TenantRecord, TenantRegistry, state(), test_restore_refuses_paths_outside_the_target(), test_tenant_registry_and_key_store_pick_up_changes_made_by_the_cli()

### Community 221 - "serve_replicas.sh"
Cohesion: 0.22
Nodes (8): HCGRAPH_API_KEYS_FILE, HCGRAPH_DEMO_MODE, HCGRAPH_ENV_FILE, HCGRAPH_LOAD_PROFILE, HCGRAPH_MOCK_LLM, HCGRAPH_MOCK_LLM_LATENCY_MS, new_key(), serve_replicas.sh script

### Community 222 - "hcgraph web console"
Cohesion: 0.20
Nodes (9): Accessibility, Endpoints that may be missing, hcgraph web console, Layout, Privacy and safety in the UI, Run it, Screens, Scripts (+1 more)

### Community 223 - "Architecture"
Cohesion: 0.20
Nodes (8): 11. Design rationale, 12. Layering contract, 13. Deployment topology, 7. Caches, 9. Storage backends, Architecture, Known gaps, Where the code differs from an ADR

### Community 224 - "test_api_routes.py"
Cohesion: 0.25
Nodes (13): Telemetry, audit and operations, app(), client(), key(), _rpc(), test_bad_overrides_are_rejected(), test_chaos_sre_and_incidents(), test_config_and_flags_are_validated_and_audited() (+5 more)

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
Cohesion: 0.33
Nodes (6): Incident inc-20261205193735-08d149: latency_spike (replica 8102), Incident inc-20261205193840-319eb7: latency_spike (replica 8104), Incident inc-20261205193855-f5b221: latency_spike (replica 8102), Incident inc-20261205193910-b0b8a2: latency_spike (replica 8101), Incident inc-20261205193910-cc99ba: latency_spike (replica 8103), k6 run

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

### Community 256 - "DagView.tsx"
Cohesion: 0.15
Nodes (18): DagEdge, DagGraph, ReplayResponse, heatColor(), layoutBounds(), layoutDag(), NODE_HEIGHT, NODE_WIDTH (+10 more)

### Community 257 - "asyncio"
Cohesion: 0.13
Nodes (16): test_as_of_answers_use_the_formulary_in_force_then(), deterministic_checks(), strip_tiers(), test_a_regression_case_fails_then_passes_after_the_fix(), test_every_evaluation_runs_the_regression_cases(), test_graph_gate_refuses_a_version_that_lost_facts(), run(), test_shadow_run_compares_champion_and_challenger() (+8 more)

### Community 258 - "questions"
Cohesion: 0.50
Nodes (3): questions, query, tenant

### Community 259 - "0011: One breaker and pool per dependency, SLO burn rates feed the SRE agent, risky remediation needs a human"
Cohesion: 0.50
Nodes (4): 0011: One breaker and pool per dependency, SLO burn rates feed the SRE agent, risky remediation needs a human, Consequences, Context, Decision

### Community 260 - "history.py"
Cohesion: 0.22
Nodes (9): kpi_history(), kpi_point(), leaderboard(), list_runs(), load_run(), RunNotFoundError, _runs(), _value() (+1 more)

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

### Community 288 - "admit_query"
Cohesion: 0.20
Nodes (5): 5. The degrade ladder, Admission, load shedding and dependencies, Admission, admit_query(), get_principal()

### Community 289 - "jquery-ui.min.js"
Cohesion: 0.47
Nodes (10): a(), e(), i(), a(), i(), n(), o(), r() (+2 more)

### Community 290 - "font-awesome/bower.json"
Cohesion: 0.18
Nodes (10): dependencies, description, devDependencies, homepage, ignore, keywords, license, main (+2 more)

### Community 291 - "metisMenu [![Build Status](https://secure.travis-ci.org/onokumus/metisMenu.png?branch=master)](https://travis-ci.org/onokumus/metisMenu)"
Cohesion: 0.18
Nodes (10): Author, [DEMO](http://demo.onokumus.com/metisMenu/), doubleTapToGo, Installation, License, metisMenu [![Build Status](https://secure.travis-ci.org/onokumus/metisMenu.png?branch=master)](https://travis-ci.org/onokumus/metisMenu), Options, Release History (+2 more)

### Community 292 - "argparse"
Cohesion: 0.36
Nodes (5): collect(), main(), render(), render_run(), window()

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

### Community 303 - "CacheCounters"
Cohesion: 0.29
Nodes (3): `hcgraph.cache.layers` (src/hcgraph/cache/layers.py, 204 lines), CacheCounters, LayerCounter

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

### Community 313 - "breaker"
Cohesion: 0.33
Nodes (6): `hcgraph.graph.engine` (src/hcgraph/graph/engine.py, 1641 lines), `hcgraph.graph.ops_graph` (src/hcgraph/graph/ops_graph.py, 294 lines), `hcgraph.mcp_servers.hub` (src/hcgraph/mcp_servers/hub.py, 333 lines), `hcgraph.reliability.breaker` (src/hcgraph/reliability/breaker.py, 162 lines), `hcgraph.reliability` (src/hcgraph/reliability/__init__.py, 42 lines), breaker()

### Community 314 - "M11: operations and security hardening"
Cohesion: 0.33
Nodes (6): Audit first: what was there, what was missing, Chaos per dependency (mock mode, network blocked), Choices and their numbers, Findings while building it, M11: operations and security hardening, The restore drill

### Community 315 - "M9: continuous improvement"
Cohesion: 0.33
Nodes (6): Feedback becomes a regression case, Incident memory, M9: continuous improvement, The continuous gate in `make ci`, The extended red-team suite, The sweep, and why its recommendation is not applied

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
Cohesion: 0.40
Nodes (5): Held-out sets: what generalizes, Indirect injection, two defences, M3: agents and the red-team harness, SRE signals fixed by the chaos run, The graded suite and how it was scored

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

### Community 332 - "Final integration: the 1,000-VU load test"
Cohesion: 0.67
Nodes (3): Final integration: the 1,000-VU load test, One process is CPU-bound, Replicas, as in the deployment

## Knowledge Gaps
- **9 isolated node(s):** `hcgraph`, `RFC-4180`, `RFC-2068`, `HCGRAPH_ENV_FILE`, `HCGRAPH_MOCK_LLM` (+4 more)
  These have ≤1 connection - possible missing edges or undocumented components. (Counts symbols only; 2534 node(s) total have ≤1 connection when file, concept and rationale nodes are included.)
- **46 thin communities (<3 nodes) omitted from report** — run `graphify query` to explore isolated nodes.

## Suggested Questions
_Questions this graph is uniquely positioned to answer:_

- **Why does `Report format` connect `current_tenant` to `types.ts`?**
  _High betweenness centrality (0.129) - this node is a cross-community bridge._
- **Are the 115 inferred relationships involving `QueryEngine` (e.g. with ``hcgraph.graph.engine` (src/hcgraph/graph/engine.py, 1641 lines)` and `AppState`) actually correct?**
  _`QueryEngine` has 115 INFERRED edges - model-reasoned connections that need verification._
- **What connects `hcgraph`, `RFC-4180`, `RFC-2068` to the rest of the system?**
  _9 weakly-connected nodes found - possible documentation gaps or missing edges._
- **Should `Plan: Healthcare Graph RAG platform (PwC hackathon case study), local-first build` be split into smaller, more focused modules?**
  _Cohesion score 0.05 - nodes in this community are weakly interconnected._
- **Why does `Remediation` connect `types.ts` to `current_tenant`, `Operations.tsx`?**
  _High betweenness centrality (0.129) - this node is a cross-community bridge._
- **Are the 116 inferred relationships involving `Settings` (e.g. with `Changed (M1)` and `Conventions that are easy to get wrong`) actually correct?**
  _`Settings` has 116 INFERRED edges - model-reasoned connections that need verification._
- **Should `engine.py` be split into smaller, more focused modules?**
  _Cohesion score 0.04016401080980337 - nodes in this community are weakly interconnected._