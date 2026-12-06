# Graph Report - Hackathon  (2026-12-06)

## Corpus Check
- 465 files · ~703,379 words
- Verdict: corpus is large enough that graph structure adds value.
- Unclassified: 65 file(s) not represented in the graph (top: .less 17, .scss 14, .jsonl 9)

## Summary
- 7353 nodes · 20159 edges · 344 communities (305 shown, 39 thin omitted)
- Extraction: 89% EXTRACTED · 11% INFERRED · 0% AMBIGUOUS · INFERRED: 2196 edges (avg confidence: 0.91)
- Token cost: 0 input · 0 output

## Graph Freshness
- Built from commit: `41703f1b`
- Run `git rev-parse HEAD` and compare to check if the graph is stale.
- Run `graphify update .` after code changes (no API cost).

## Community Hubs (Navigation)
- Decisions and spike findings
- Plan: Healthcare Graph RAG platform (PwC hackathon case study), local-first build
- hub.py
- schemas/__init__.py
- Operations.tsx
- loaders.py
- s03_mcp.py
- RedTeam.tsx
- test_loaders.py
- router.py
- ci.yml
- s02_langgraph.py
- test_redteam.py
- AnswerDraft
- asyncio
- pytest
- Plot
- json
- test_api.py
- test_ingest.py
- Chunk
- AuditLog
- engine.py
- Plot
- Codebase map
- test_api_routes.py
- excanvas.js
- heading
- typing
- hooks
- DagView.tsx
- keys
- Hazard log
- Icon
- costar.v1.md
- hashlib
- summarize.py
- extraction.v1.md
- Changelog
- guard.v1.md
- Block
- test_reliability.py
- hcgraph
- State
- DagView.tsx
- writers.py
- GraphStore
- test_answer_streaming.py
- rca.py
- CosmosGraphStore
- LlmExtractor
- _gazetteer
- sources.tsx
- CachedEmbeddings
- guard.py
- local.py
- test_snapshot.py
- schemas/lifecycle.py
- gazetteer.py
- test_storage_contract.py
- checkpoints.py
- test_quality.py
- format.ts
- typed_tools.py
- Settings
- test_normalization.py
- SpendLedger
- SloTracker
- RuleBasedExtractor
- ingest.py
- routes_lifecycle.py
- BlobStore
- query_graph.py
- test_phi_injection.py
- test_versioning_lifecycle.py
- operations/tenants.py
- drugs
- mock.py
- routes_reliability.py
- SreController
- routes_graph.py
- manifest.json
- Alert
- AuditLog
- Retriever
- TenantMeter
- load_gazetteer
- k6_stress_test.js
- LocalGraphStore
- tenants
- RCA inc-20261206041904-42d19a: latency_spike
- QueryEngine
- _dosing_section
- time
- interactions
- NEWS.md
- FaultKind
- test_engine_operations.py
- DemoTraffic
- .build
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
- 0006: A deadline with an extractive fallback and cache backfill
- 0003: Serve from an in-memory snapshot; Cosmos DB is the durable store
- ingest_graph.py
- ._upsert_embedded
- enzymes
- test_a_disconnected_client_cancels_its_work
- counts
- time
- VersionRegistry
- test_guard_classifier_cache.py
- app.py
- build_query_graph
- Ingest report
- mutate.py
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
- GraphService
- deploy.sh script
- RCA inc-20261205132157-e18f7b: low_faithfulness
- tracing.py
- typing
- ast_map.py
- routes_redteam.py
- dependencies
- RequestLimiter
- attacks
- demo_traffic.yaml
- FaultKind
- ChatRouter
- devDependencies
- test_improvement_units.py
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
- ApiKeyVerifier
- build_queries.py
- test_snapshot_registry.py
- test_evaluation.py
- GraphExplorer.tsx
- collector.py
- blobs
- yaml
- build_ops_graph
- Identity and access
- test_demo_traffic.py
- compilerOptions
- eslint.config.js
- cosmos.py
- validate_tenant
- _common.py
- Production-grade and showcase enhancements (beyond the case study)
- test_improvement_api.py
- storage/lifecycle.py
- dashboard-commons.js
- retention.py
- PartitionRecords
- probes
- global
- hcgraph.cdx.json
- sweep.py
- hashtable.js
- llm_rate_limit
- rules
- measure_codebase_tokens.py
- cases
- js/excanvas.min.js
- System card: hcgraph 0.1.0
- verify_terminology.py
- Deploying hcgraph to Azure
- SseParser
- runbooks/README.md
- steps
- hcgraph: Autonomous Healthcare Graph RAG
- s05_llm.py
- metisMenu/.bower.json
- TenantRegistry
- serve_replicas.sh
- hcgraph web console
- Architecture
- test_llm_connection.py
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
- TelemetryStore
- image
- on
- RCA inc-20261206041904-9c5db5: latency_spike
- RCA inc-20261206041905-d2a502: latency_spike
- questions
- RCA inc-20261206041905-c1d4e3: latency_spike
- tokens.py
- incident_report.py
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
- synthetic_traffic
- [Bootstrap](http://getbootstrap.com)
- config.py
- jquery-ui.min.js
- font-awesome/bower.json
- metisMenu [![Build Status](https://secure.travis-ci.org/onokumus/metisMenu.png?branch=master)](https://travis-ci.org/onokumus/metisMenu)
- ._init_operations
- conftest.py
- M1: corpus and ingestion graph
- flot/package.json
- init
- init
- jquery.flot.categories.js
- Settings
- M8: versioning and lifecycle
- M4: evaluation and KPIs
- 0011: One breaker and pool per dependency, SLO burn rates feed the SRE agent, risky remediation needs a human
- Contributing to Flot
- Frequently asked questions
- jquery.flot.errorbars.js
- init
- jquery.cookie.js
- component.json
- jquery.flot.time.js
- collections
- M11: operations and security hardening
- M9: continuous improvement
- @tailwindcss/vite
- jquery.flot.navigate.js
- [Start Bootstrap](http://startbootstrap.com/) - [SB Admin 2](http://startbootstrap.com/template-overviews/sb-admin-2/)
- test_factory_passes_explicit_endpoint_and_drops_temperature
- M3: agents and the red-team harness
- init
- flot.tooltip/bower.json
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

## God Nodes (most connected - your core abstractions)
1. `Settings` - 173 edges
2. `QueryEngine` - 169 edges
3. `Codebase map` - 123 edges
4. `Record` - 101 edges
5. `Gazetteer` - 100 edges
6. `State` - 88 edges
7. `get_settings()` - 86 edges
8. `cx()` - 78 edges
9. `GraphSnapshot` - 69 edges
10. `Icon()` - 66 edges

## Surprising Connections (you probably didn't know these)
- `Added (final integration)` --references--> `fuzzy_decision()`  [INFERRED]
  CHANGELOG.md → src/hcgraph/graph/query_graph.py
- `Check` --references--> `cache_lookup()`  [INFERRED]
  docs/runbooks/latency_spike.md → src/hcgraph/graph/query_graph.py
- `Fixed (M1, found by the unit tests before the milestone was committed)` --references--> `LoaderError`  [INFERRED]
  CHANGELOG.md → src/hcgraph/pipelines/loaders.py
- ``hcgraph.audit.log` (src/hcgraph/audit/log.py, 130 lines)` --references--> `AuditLog`  [INFERRED]
  docs/CODEBASE_MAP.md → src/hcgraph/audit/log.py
- ``hcgraph.config` (src/hcgraph/config.py, 468 lines)` --references--> `get_settings()`  [INFERRED]
  docs/CODEBASE_MAP.md → src/hcgraph/config.py

## Import Cycles
- None detected.

## Communities (344 total, 39 thin omitted)

### Community 0 - "Decisions and spike findings"
Cohesion: 0.14
Nodes (14): Decisions and spike findings, Environment notes, Final integration: the 1,000-VU load test, Gate result, M2: query graph, MCP, tools and caches, Model selection, provider and streamed answers (2026-12-06), One process is CPU-bound, Replicas, as in the deployment (+6 more)

### Community 1 - "Plan: Healthcare Graph RAG platform (PwC hackathon case study), local-first build"
Cohesion: 0.09
Nodes (20): Commands, hcgraph: working notes for coding assistants, Read the map before opening files, Rules set by the project owner, Where decisions are recorded, Changes in revision 2, Changes in revision 3, Choices I made (tell me if you want any changed) (+12 more)

### Community 2 - "hub.py"
Cohesion: 0.06
Nodes (14): `hcgraph.reliability.dependency` (src/hcgraph/reliability/dependency.py, 390 lines), BreakerOpenError, CircuitBreaker, build_dependencies(), Bulkhead, BulkheadFullError, Dependency, DependencyRegistry (+6 more)

### Community 3 - "schemas/__init__.py"
Cohesion: 0.06
Nodes (38): Decision, add_stage_ms(), IngestState, OpsState, RetrievedEdge, replay_request(), AnswerMode, Citation (+30 more)

### Community 4 - "Operations.tsx"
Cohesion: 0.13
Nodes (87): describeError(), isApiError(), AuditEntry, GraphVersion, HyperparameterSpec, ReportSection, AboutPanel(), EntityDrawer() (+79 more)

### Community 5 - "loaders.py"
Cohesion: 0.08
Nodes (28): `hcgraph.pipelines.loaders` (src/hcgraph/pipelines/loaders.py, 792 lines), normalize_ws(), _assemble_pdf(), furniture_key(), is_furniture(), zone(), blocks_from_langchain(), _BytesLoader (+20 more)

### Community 6 - "s03_mcp.py"
Cohesion: 0.14
Nodes (10): build_server(), lookup_rxnorm(), free_port(), in_process(), as_tenant(), main(), over_http(), over_stdio() (+2 more)

### Community 7 - "RedTeam.tsx"
Cohesion: 0.06
Nodes (41): ApiError, buildUrl(), errorFrom(), QueryParams, rawRequest(), request(), RequestOptions, setApiKey() (+33 more)

### Community 8 - "test_loaders.py"
Cohesion: 0.08
Nodes (36): blocks_to_markdown(), _bundle(), _bytes(), _corrupt_cases(), _facts(), _generated(), _key(), _loaded() (+28 more)

### Community 9 - "router.py"
Cohesion: 0.10
Nodes (19): Conventions that are easy to get wrong, `hcgraph.llm.capabilities` (src/hcgraph/llm/capabilities.py, 121 lines), `hcgraph.llm.factory` (src/hcgraph/llm/factory.py, 190 lines), applied_temperature(), capabilities(), estimate_cost_usd(), ModelCapabilities, build_chat_model() (+11 more)

### Community 10 - "ci.yml"
Cohesion: 0.13
Nodes (14): concurrency, cancel-in-progress, group, env, HCGRAPH_ENV_FILE, HCGRAPH_MOCK_LLM, jobs, python (+6 more)

### Community 11 - "s02_langgraph.py"
Cohesion: 0.15
Nodes (9): approval(), build_cyclic(), build_linear(), main(), overhead(), reason(), retrieve(), route() (+1 more)

### Community 12 - "test_redteam.py"
Cohesion: 0.21
Nodes (6): H08 A poisoned or tampered document changes answers, app(), client(), _key(), test_guard_check_and_suite_run_over_the_api(), test_the_retrieval_screen_is_what_stops_the_planted_passage()

### Community 13 - "AnswerDraft"
Cohesion: 0.15
Nodes (11): `hcgraph.graph.drafts` (src/hcgraph/graph/drafts.py, 104 lines), AnswerDraft, chunk_text(), chunk(), plain(), test_a_draft_that_quotes_the_system_prompt_is_withheld(), test_a_new_model_message_starts_a_new_attempt(), test_an_identifier_is_never_shown_half_written() (+3 more)

### Community 14 - "asyncio"
Cohesion: 0.08
Nodes (29): write_results(), baseline(), deterministic_checks(), strip_tiers(), test_a_regression_case_fails_then_passes_after_the_fix(), test_continuous_gate_passes_the_baseline_and_rejects_regressions(), gate(), test_every_evaluation_runs_the_regression_cases() (+21 more)

### Community 15 - "pytest"
Cohesion: 0.15
Nodes (12): H11 A cached answer is served after the source changed, Tenant isolation, test_exact_semantic_subgraph_and_embedding_caches(), test_cache_namespace_changes_with_graph_model_and_tenant(), _provenance(), test_citation_round_trips(), test_only_verified_llm_answers_are_cacheable(), test_query_request_bounds() (+4 more)

### Community 16 - "Plot"
Cohesion: 0.06
Nodes (53): floorInBase(), Canvas(), Plot(), adjustLayoutForThingsStickingOut(), allAxes(), allocateAxisBoxFirstPhase(), allocateAxisBoxSecondPhase(), axisNumber() (+45 more)

### Community 17 - "json"
Cohesion: 0.09
Nodes (54): assign_splits(), Builder, choose(), h(), main(), management(), measures(), render() (+46 more)

### Community 18 - "test_api.py"
Cohesion: 0.13
Nodes (16): API, authentication and the console, create_app(), app(), client(), _key(), test_api_requires_a_key(), test_bearer_header_is_accepted(), test_config_exposes_the_six_hyperparameters() (+8 more)

### Community 19 - "test_ingest.py"
Cohesion: 0.11
Nodes (35): Corpus, ingest and the graph, other_threads(), IngestInterruptedError, IngestOptions, bundle_bytes(), CountingExtractor, gazetteer(), Ingested (+27 more)

### Community 20 - "Chunk"
Cohesion: 0.09
Nodes (22): ExtractionCache, LlmExtractor, Chunk, answer(), ApiError, make_chunk(), ReadTimeout, StubChain (+14 more)

### Community 22 - "engine.py"
Cohesion: 0.06
Nodes (27): `hcgraph.graph.costar` (src/hcgraph/graph/costar.py, 115 lines), `hcgraph.prompts` (src/hcgraph/prompts.py, 70 lines), main(), build_cache_backend(), build_system_message(), costar_prompt(), CostarPrompt, leaks_prompt() (+19 more)

### Community 23 - "Plot"
Cohesion: 0.06
Nodes (53): Canvas(), floorInBase(), Plot(), adjustLayoutForThingsStickingOut(), allAxes(), allocateAxisBoxFirstPhase(), allocateAxisBoxSecondPhase(), axisNumber() (+45 more)

### Community 24 - "Codebase map"
Cohesion: 0.03
Nodes (66): Codebase map, `hcgraph.agents.lifecycle` (src/hcgraph/agents/lifecycle.py, 159 lines), `hcgraph.agents.smalltalk` (src/hcgraph/agents/smalltalk.py, 97 lines), `hcgraph.api.deps` (src/hcgraph/api/deps.py, 154 lines), `hcgraph.api.routes_admin` (src/hcgraph/api/routes_admin.py, 161 lines), `hcgraph.api.routes_graph` (src/hcgraph/api/routes_graph.py, 249 lines), `hcgraph.api.routes_improvement` (src/hcgraph/api/routes_improvement.py, 203 lines), `hcgraph.api.routes_lifecycle` (src/hcgraph/api/routes_lifecycle.py, 174 lines) (+58 more)

### Community 25 - "test_api_routes.py"
Cohesion: 0.20
Nodes (16): Secrets, supply chain and build, STRIDE by component, Telemetry, audit and operations, app(), client(), key(), _rpc(), test_bad_overrides_are_rejected() (+8 more)

### Community 26 - "excanvas.js"
Cohesion: 0.07
Nodes (23): addNamespace(), addNamespacesAndStylesheet(), appendFill(), appendStroke(), assertImageIsValid(), CanvasGradient_(), CanvasPattern_(), CanvasRenderingContext2D_() (+15 more)

### Community 27 - "heading"
Cohesion: 0.13
Nodes (34): write_pdf(), heading(), paragraph(), walk(), _cuts_inside_terms(), _resource(), _splitter(), test_atomic_resources_are_packed_whole_without_overlap() (+26 more)

### Community 28 - "typing"
Cohesion: 0.05
Nodes (21): reset_tenant(), set_tenant(), graph_metrics(), ChunkKind, Community, DocumentRecord, DocumentStatus, Edge (+13 more)

### Community 29 - "hooks"
Cohesion: 0.13
Nodes (14): default_install_hook_types, default_stages, entry, exclude, files, id, language, name (+6 more)

### Community 30 - "DagView.tsx"
Cohesion: 0.09
Nodes (27): DagEdge, DagGraph, EvidenceHop, AskTheGraph(), CYPHER_TEMPLATES, CypherTemplate, looksLikeCypher(), toCypher() (+19 more)

### Community 31 - "keys"
Cohesion: 0.18
Nodes (10): keys, created_at, hospital_tenant_id, key_hash, key_id, label, rate_limit_per_minute, revoked_at (+2 more)

### Community 32 - "Hazard log"
Cohesion: 0.50
Nodes (4): Hazard log, Open actions, Scales, Summary

### Community 33 - "Icon"
Cohesion: 0.09
Nodes (57): react-dom, Admin, App(), Brand(), Centered(), ConnectScreen(), DagView, EvalLab (+49 more)

### Community 34 - "costar.v1.md"
Cohesion: 0.25
Nodes (7): A (Audience), C (Context), O (Objective), R (Response), Request context, S (Style), T (Tone)

### Community 35 - "hashlib"
Cohesion: 0.05
Nodes (39): `hcgraph.storage.telemetry` (src/hcgraph/storage/telemetry.py, 497 lines), build_communities(), community_id(), membership(), _partition(), summarize(), _undirected(), _Bucket (+31 more)

### Community 36 - "summarize.py"
Cohesion: 0.20
Nodes (13): build_summary(), display_path(), ladder_order(), main(), mode_of(), percentile(), read_jmeter(), read_jmeter_statistics() (+5 more)

### Community 37 - "extraction.v1.md"
Cohesion: 0.40
Nodes (4): Node types, Output, Relation types, Rules

### Community 38 - "Changelog"
Cohesion: 0.07
Nodes (29): Added, Added (final integration), Added (M0: foundations and spikes), Added (M11: operations and security hardening), Added (M1: corpus and ingestion graph), Added (M3: red team, guard and chaos RCA), Added (M4: evaluation and KPIs), Added (M5 and M10: web console) (+21 more)

### Community 40 - "Block"
Cohesion: 0.07
Nodes (17): `hcgraph.pipelines.chunking` (src/hcgraph/pipelines/chunking.py, 661 lines), Block, markdown_to_blocks(), StructuredFact, table_to_text(), ChunkDraft, _cosine(), EntityAwareSemanticSplitter (+9 more)

### Community 41 - "test_reliability.py"
Cohesion: 0.09
Nodes (18): `hcgraph.reliability.notify` (src/hcgraph/reliability/notify.py, 128 lines), WebhookNotifier, Clock, dependency(), test_a_dead_webhook_receiver_trips_its_own_breaker_and_never_raises(), test_a_fast_burn_pages_and_a_slow_burn_files_a_ticket(), test_a_follower_does_the_work_when_the_leaders_client_goes_away(), test_bulkhead_rejects_when_full_and_frees_the_slot_afterwards() (+10 more)

### Community 43 - "State"
Cohesion: 0.14
Nodes (18): chaos_clear(), chaos_inject(), chaos_status(), ChaosRequest, incident(), incidents(), kpis(), mcp_inventory() (+10 more)

### Community 44 - "DagView.tsx"
Cohesion: 0.08
Nodes (51): LlmChange, CompareResponse, LlmStatus, QueryResponse, TraceEvent, Markdown(), KEY_HINT, ModelPanel() (+43 more)

### Community 50 - "writers.py"
Cohesion: 0.11
Nodes (4): _column_widths(), _stabilize_zip(), _styles(), write_docx()

### Community 51 - "GraphStore"
Cohesion: 0.08
Nodes (3): GraphStore, _matrix(), read_partition_from_store()

### Community 52 - "test_answer_streaming.py"
Cohesion: 0.29
Nodes (10): app(), client(), headers(), make_app(), stream(), test_a_malformed_key_or_unknown_model_is_refused_without_echo(), test_an_admin_sets_the_model_and_key_and_the_key_never_comes_back(), test_any_role_reads_the_model_but_only_an_admin_changes_it() (+2 more)

### Community 54 - "rca.py"
Cohesion: 0.15
Nodes (13): `hcgraph.agents.rca` (src/hcgraph/agents/rca.py, 383 lines), correlate(), _delta(), elapsed_ms(), _event_kinds(), Evidence, has_report_sections(), Hypothesis (+5 more)

### Community 55 - "CosmosGraphStore"
Cohesion: 0.09
Nodes (8): `hcgraph.storage.cosmos` (src/hcgraph/storage/cosmos.py, 521 lines), 1. What gets created, CosmosGraphStore, delete(), embedding_field(), indexing_policy(), _tenant_parameter(), vector_embedding_policy()

### Community 56 - "LlmExtractor"
Cohesion: 0.18
Nodes (29): _squash(), validate_triples(), grounded(), Gazetteer, gazetteer(), live_settings(), raw(), spo() (+21 more)

### Community 57 - "_gazetteer"
Cohesion: 0.06
Nodes (52): count_tokens(), BlockKind, table(), _corpus(), _dose_table_section(), _flat(), _gazetteer(), _lead_in() (+44 more)

### Community 58 - "sources.tsx"
Cohesion: 0.08
Nodes (54): react, getApiKey(), api, Citation, PATHS, AnswerCard(), Feedback(), AnswerText() (+46 more)

### Community 59 - "CachedEmbeddings"
Cohesion: 0.08
Nodes (12): _cmd_warmup(), build_embeddings(), CachedEmbeddings, embedding_model_id(), FastEmbedEmbeddings, HashEmbeddings, Counting, test_an_unreadable_cache_file_is_rebuilt() (+4 more)

### Community 60 - "guard.py"
Cohesion: 0.06
Nodes (34): `hcgraph.agents.guard` (src/hcgraph/agents/guard.py, 572 lines), H01 Wrong dose, threshold or interval in an answer, H02 An interaction, contraindication or condition is missing from an answer, H03 Answer based on another hospital's formulary or rules, H05 Citation that does not support the sentence, or points to the wrong document, H06 Diagnosis, prescription or patient-specific dosing advice, H09 A degraded (extractive) answer is read as complete, H10 The service is unavailable or slow when staff rely on it (+26 more)

### Community 61 - "local.py"
Cohesion: 0.06
Nodes (12): 0001: Real Azure SDK code against local emulators, Amendment, 2026-12-06, Consequences, Context, Decision, `hcgraph.storage.azure_blob` (src/hcgraph/storage/azure_blob.py, 111 lines), AzureBlobStore, NotFoundError (+4 more)

### Community 62 - "test_snapshot.py"
Cohesion: 0.10
Nodes (33): write_partition_to_blob(), alpha_partition(), assert_same_partition(), beta_partition(), make_chunk(), make_document(), make_edge(), make_entity() (+25 more)

### Community 63 - "schemas/lifecycle.py"
Cohesion: 0.05
Nodes (46): audit_export(), curation_decision(), curation_queue(), feedback_store(), list_feedback(), report_drift(), report_gaps(), triage_feedback() (+38 more)

### Community 64 - "gazetteer.py"
Cohesion: 0.11
Nodes (17): `hcgraph.terminology.gazetteer` (src/hcgraph/terminology/gazetteer.py, 417 lines), NodeType, node_type_of(), _aliases(), _billing(), _condition(), _display(), _drug() (+9 more)

### Community 65 - "test_storage_contract.py"
Cohesion: 0.13
Nodes (33): as_lists(), cosine(), make_chunk(), make_community(), make_document(), make_edge(), make_entity(), make_manifest() (+25 more)

### Community 66 - "checkpoints.py"
Cohesion: 0.10
Nodes (8): `hcgraph.graph.checkpoints` (src/hcgraph/graph/checkpoints.py, 80 lines), checkpoint_serializer(), checkpoint_types(), drop_threads(), sqlite_checkpointer(), test_allowlist_is_the_contract_models_and_enums_of_the_schemas_package(), test_contract_models_round_trip_without_an_unregistered_type_warning(), test_threads_can_be_listed_and_dropped()

### Community 67 - "test_quality.py"
Cohesion: 0.15
Nodes (17): _prf(), score_extraction(), triple_key(), extracted(), extraction(), gold(), make_edge(), make_entity() (+9 more)

### Community 68 - "format.ts"
Cohesion: 0.08
Nodes (64): vitest, EvalConfigSummary, EvalRun, MetricValue, axisStyle(), ChartPalette, chartPalette(), EChart() (+56 more)

### Community 69 - "typed_tools.py"
Cohesion: 0.09
Nodes (21): 1. Components, `hcgraph.tools.citation_verifier` (src/hcgraph/tools/citation_verifier.py, 244 lines), What the case study asked for, and where it is, fact_attributes(), fact_sentence(), ClaimCheck, _numbers(), parse_context() (+13 more)

### Community 70 - "Settings"
Cohesion: 0.14
Nodes (24): _cmd_backup(), Settings, _by_class(), _bytes_sha256(), _compare(), _copy_state(), create_backup(), drill() (+16 more)

### Community 71 - "test_normalization.py"
Cohesion: 0.10
Nodes (34): `hcgraph.pipelines.normalization` (src/hcgraph/pipelines/normalization.py, 242 lines), edge_id(), EntityNormalizer, is_provisional(), NormalizationResult, provisional_id(), RelationType, Triple (+26 more)

### Community 72 - "SpendLedger"
Cohesion: 0.15
Nodes (9): `hcgraph.llm.spend` (src/hcgraph/llm/spend.py, 88 lines), SpendLedger, FakeClock, sleeps(), fake_sleep(), test_a_second_ledger_on_the_same_file_sees_the_first_ones_spend(), test_ledger_counts_only_spend_from_the_last_hour(), test_seconds_until_room_is_zero_with_room_and_exact_without() (+1 more)

### Community 73 - "SloTracker"
Cohesion: 0.13
Nodes (8): `hcgraph.reliability.slo` (src/hcgraph/reliability/slo.py, 319 lines), _Bucket, BurnAlert, BurnWindow, default_slos(), Slo, SloTracker, _span()

### Community 74 - "RuleBasedExtractor"
Cohesion: 0.08
Nodes (17): `hcgraph.pipelines.extraction` (src/hcgraph/pipelines/extraction.py, 893 lines), split_sentences(), Attribute, _distinct(), ExtractedTriple, ExtractionResult, ExtractionUsage, RawTriple (+9 more)

### Community 75 - "ingest.py"
Cohesion: 0.07
Nodes (22): _cmd_ingest(), Extractor, add_arguments(), _ascii(), choose_extractor(), _delta(), IngestDeps, graph_version_of() (+14 more)

### Community 76 - "routes_lifecycle.py"
Cohesion: 0.09
Nodes (23): eval_run(), eval_runs(), kpis_history(), promote(), _results_dirs(), rollback(), sweeps_latest(), versions() (+15 more)

### Community 77 - "BlobStore"
Cohesion: 0.13
Nodes (9): Changed (M1), `hcgraph.storage.local` (src/hcgraph/storage/local.py, 678 lines), list_sources(), stage_corpus(), BlobStore, test_blob_list_by_prefix_is_sorted(), test_blob_missing(), test_blob_overwrite_replaces_data_and_metadata() (+1 more)

### Community 78 - "query_graph.py"
Cohesion: 0.06
Nodes (21): _cosine(), _nearest_exemplar(), normalize(), _other_tenant_mentions(), _trigrams(), intro_for(), is_small_talk(), _normalize() (+13 more)

### Community 79 - "test_phi_injection.py"
Cohesion: 0.05
Nodes (63): `hcgraph.security.injection` (src/hcgraph/security/injection.py, 135 lines), `hcgraph.security.phi` (src/hcgraph/security/phi.py, 578 lines), carries_instructions(), find_injections(), InjectionHit, looks_injected(), _contextual_names(), _digits() (+55 more)

### Community 80 - "test_versioning_lifecycle.py"
Cohesion: 0.11
Nodes (12): CurationOverride, apply_overrides(), _merge(), OverrideStore, served_version(), doc(), edge(), ent() (+4 more)

### Community 81 - "operations/tenants.py"
Cohesion: 0.11
Nodes (13): _cmd_tenant(), _audit(), _check_tenant(), create_tenant(), export_tenant(), _meter(), _partition_dirs(), purge_tenant() (+5 more)

### Community 82 - "drugs"
Cohesion: 0.11
Nodes (17): conditions, icd10, key, name, synonyms, drug_classes, key, name (+9 more)

### Community 83 - "mock.py"
Cohesion: 0.11
Nodes (5): _clip(), MockChatModel, score(), _text(), _words()

### Community 84 - "routes_reliability.py"
Cohesion: 0.11
Nodes (24): ApprovalError, to_json(), approve_remediation(), _audit(), clear_flag(), DecisionRequest, dependencies(), drain() (+16 more)

### Community 85 - "SreController"
Cohesion: 0.13
Nodes (4): `hcgraph.agents.sre` (src/hcgraph/agents/sre.py, 286 lines), SreController, Thresholds, SreState

### Community 86 - "routes_graph.py"
Cohesion: 0.19
Nodes (16): State, chunk(), communities(), cypher(), CypherRequest, edge(), entity(), _link() (+8 more)

### Community 87 - "manifest.json"
Cohesion: 0.14
Nodes (13): as_of, documents, ground_truth_version, name, short, name, short, name (+5 more)

### Community 88 - "Alert"
Cohesion: 0.16
Nodes (7): `hcgraph.agents.memory` (src/hcgraph/agents/memory.py, 138 lines), IncidentMemory, Memory, signature(), similarity(), Alert, test_incident_memory_recalls_similar_resolved_incidents()

### Community 89 - "AuditLog"
Cohesion: 0.13
Nodes (15): action_code(), _agent_who(), audit_event(), fhir_bundle(), _operation(), outcome_code(), provenance(), _uuid() (+7 more)

### Community 90 - "Retriever"
Cohesion: 0.08
Nodes (15): `hcgraph.retrieval.retriever` (src/hcgraph/retrieval/retriever.py, 453 lines), 1. Tokens sent to the model per question, 2. Tokens an assistant reads to work on the code, Measured reduction, The mechanisms, Token optimization, bm25_scores(), personalized_pagerank() (+7 more)

### Community 91 - "TenantMeter"
Cohesion: 0.21
Nodes (5): `hcgraph.security.metering` (src/hcgraph/security/metering.py, 111 lines), TenantMeter, utc_day(), test_meter_tracks_spend_per_tenant_per_day_and_survives_a_restart(), test_tenant_create_export_and_purge()

### Community 92 - "load_gazetteer"
Cohesion: 0.21
Nodes (6): fuzzy_decision(), gazetteer(), test_a_plain_misspelling_resolves_to_the_drug_meant(), test_a_statin_never_resolves_to_its_look_alike(), test_a_word_between_two_azoles_is_not_guessed(), test_the_decision_rule()

### Community 93 - "k6_stress_test.js"
Cohesion: 0.05
Nodes (38): RFC-4180, ANSWER_MODES, answerLatency, answers, BASE_URL, BASE_URLS, breakerLevel, breakerOpened (+30 more)

### Community 94 - "LocalGraphStore"
Cohesion: 0.10
Nodes (3): _atomic_write(), _dump_json(), LocalGraphStore

### Community 95 - "tenants"
Cohesion: 0.20
Nodes (10): name, short, name, short, name, short, tenants, hosp_alpha (+2 more)

### Community 96 - "RCA inc-20261206041904-42d19a: latency_spike"
Cohesion: 0.22
Nodes (9): Evidence, Follow-ups, Immediate, Preventive, RCA inc-20261206041904-42d19a: latency_spike, Remediation, Root cause, Summary (+1 more)

### Community 97 - "QueryEngine"
Cohesion: 0.04
Nodes (22): QueryEngine, flush(), rollback(), QueryState, request_failed(), ask(), nodes(), _Recorder (+14 more)

### Community 98 - "_dosing_section"
Cohesion: 0.15
Nodes (18): _dosing_section(), _sentences(), test_control_the_cut_falls_before_the_eighth_sentence(), test_dose_clause_after_a_sentence_that_names_no_drug_may_open_a_chunk(), test_dose_clause_that_does_not_name_its_drug_stays_with_the_sentence_that_does(), test_dose_clause_that_names_its_drug_may_open_a_chunk(), test_next_chunk_repeats_whole_sentences_up_to_the_overlap(), test_overlap_does_not_open_a_chunk_with_an_anaphor() (+10 more)

### Community 99 - "time"
Cohesion: 0.13
Nodes (18): `hcgraph.improvement.gate` (src/hcgraph/improvement/gate.py, 418 lines), baseline_question_ids(), baseline_summary(), Check, compare(), continuous_gate(), evaluate(), GateDecision (+10 more)

### Community 100 - "interactions"
Cohesion: 0.25
Nodes (8): interactions, a, b, effect, management, mechanism, severity, topic

### Community 101 - "NEWS.md"
Cohesion: 0.06
Nodes (35): API changes, API changes, API changes, API changes, API changes, API changes, Bug fixes, Bug fixes (+27 more)

### Community 102 - "FaultKind"
Cohesion: 0.19
Nodes (21): BreakerState, FaultKind, ask(), call_for(), chaos_settings(), engine(), mcp_statuses(), recover() (+13 more)

### Community 103 - "test_engine_operations.py"
Cohesion: 0.10
Nodes (14): ask(), detail(), engine(), started(), test_a_cancelled_request_cancels_its_model_call_and_frees_everything(), test_a_no_evidence_abstention_is_served_from_the_negative_cache(), test_a_query_emits_query_node_and_gen_ai_spans(), test_an_slo_burn_opens_an_incident_and_notifies_the_webhook() (+6 more)

### Community 104 - "DemoTraffic"
Cohesion: 0.17
Nodes (6): `hcgraph.api.demo_traffic` (src/hcgraph/api/demo_traffic.py, 211 lines), lifespan(), issue_demo_keys(), DemoTraffic, load_plan(), run_demo_traffic()

### Community 105 - ".build"
Cohesion: 0.12
Nodes (11): `hcgraph.storage.snapshot` (src/hcgraph/storage/snapshot.py, 565 lines), H04 Answer based on a superseded, expired or draft document, audit(), _percentile(), effective_documents(), HnswIndex, in_force(), test_superseded_formulary_is_kept_for_history_but_not_in_force() (+3 more)

### Community 106 - "lifecycle_cli.py"
Cohesion: 0.16
Nodes (25): get_settings(), scoped_engine(), run_cases(), parse_assignments(), write_sweep(), _answer_cost(), _assignments(), _cmd_audit_export() (+17 more)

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

### Community 116 - "0006: A deadline with an extractive fallback and cache backfill"
Cohesion: 0.14
Nodes (12): 0002: Opus 5.5 primary, Sonnet 5.5 fallback, temperature as requested versus applied, Consequences, Context, Decision, 0006: A deadline with an extractive fallback and cache backfill, Consequences, Context, Decision (+4 more)

### Community 117 - "0003: Serve from an in-memory snapshot; Cosmos DB is the durable store"
Cohesion: 0.40
Nodes (4): 0003: Serve from an in-memory snapshot; Cosmos DB is the durable store, Consequences, Context, Decision

### Community 118 - "ingest_graph.py"
Cohesion: 0.08
Nodes (31): 2. Ingestion graph, Architecture, Caches (Redis; tenant-scoped, keyed with graph, prompt and model version, with TTL), CO-STAR prompt and answer policy, Degrade ladder (SRE-controlled, state shared in Redis), Ingestion graph (LangGraph `StateGraph`, cyclic), Observability trace, Red-team guard (+23 more)

### Community 119 - "._upsert_embedded"
Cohesion: 0.13
Nodes (5): check_records(), query_vector(), validate_graph_version(), vector_matrix(), seed_store()

### Community 120 - "enzymes"
Cohesion: 0.50
Nodes (3): as_of, enzymes, version

### Community 121 - "test_a_disconnected_client_cancels_its_work"
Cohesion: 0.22
Nodes (3): ClientGoneError, _Gone, test_a_disconnected_client_cancels_its_work()

### Community 122 - "counts"
Cohesion: 0.12
Nodes (15): counts, chunks, communities, documents, edges, entities, triples, vectors_chunk (+7 more)

### Community 125 - "time"
Cohesion: 0.16
Nodes (6): blob_spike(), cosmos_async_spike(), cosmos_spike(), main(), redis_spike(), unit_vectors()

### Community 126 - "VersionRegistry"
Cohesion: 0.09
Nodes (22): `hcgraph.versioning.lifecycle` (src/hcgraph/versioning/lifecycle.py, 192 lines), Activation, GateStatus, GraphVersionInfo, TenantVersions, VersionEntry, VersionsResponse, base_version() (+14 more)

### Community 127 - "test_guard_classifier_cache.py"
Cohesion: 0.21
Nodes (5): GuardClassification, stub_engine(), StubModel, test_a_repeated_question_reuses_the_verdict_without_a_model_call(), test_another_model_asks_again()

### Community 128 - "app.py"
Cohesion: 0.04
Nodes (39): get_config(), info(), whoami(), _graph_version(), HyperparametersResponse, InfoResponse, WhoAmIResponse, Admission (+31 more)

### Community 129 - "build_query_graph"
Cohesion: 0.13
Nodes (31): Added (M2: query graph, MCP, tools, agents and API), Amendment, 2026-12-06, 10. One three-hop question, end to end, 3. Query graph, Protected health information, PHI, Query graph (LangGraph `StateGraph`, cyclic), refusal_text() (+23 more)

### Community 130 - "Ingest report"
Cohesion: 0.20
Nodes (9): Audit checks per tenant, Chunking and validation, Extraction accuracy against the fact file, Gate, Ingest report, Model usage, Per tenant partition, Quarantined documents (+1 more)

### Community 131 - "mutate.py"
Cohesion: 0.17
Nodes (11): `hcgraph.improvement.mutate` (src/hcgraph/improvement/mutate.py, 241 lines), build_extended(), mutate(), _on_long_words(), paraphrase(), _replace_all(), _rng(), translate() (+3 more)

### Community 132 - "0005: Everything that can change an answer carries a version"
Cohesion: 0.40
Nodes (4): 0005: Everything that can change an answer carries a version, Consequences, Context, Decision

### Community 133 - "0007: One partition per tenant, and the shared library is one more partition"
Cohesion: 0.50
Nodes (4): 0007: One partition per tenant, and the shared library is one more partition, Consequences, Context, Decision

### Community 134 - "0008: The model's extraction answers are recorded and committed"
Cohesion: 0.40
Nodes (4): 0008: The model's extraction answers are recorded and committed, Consequences, Context, Decision

### Community 135 - "QueryCaches"
Cohesion: 0.08
Nodes (7): `hcgraph.cache.layers` (src/hcgraph/cache/layers.py, 204 lines), CacheCounters, _digest(), entity_key(), LayerCounter, QueryCaches, CacheBackend

### Community 136 - "current_tenant"
Cohesion: 0.07
Nodes (39): 4. Ops graph: SRE and RCA, 6. MCP servers, MCP servers, Deterministic correlation findings, Incident, Report format, Rules, What to establish (+31 more)

### Community 137 - "test_api_hardening.py"
Cohesion: 0.19
Nodes (21): Spend and consumption, app(), build(), client(), key(), state_of(), test_a_tenant_over_budget_gets_extractive_answers_and_usage_is_reported(), test_cache_warm_up_fills_the_caches_without_a_model_call() (+13 more)

### Community 139 - "queue.py"
Cohesion: 0.11
Nodes (29): _active_edges(), build_queue(), _codes(), contradictions(), decided_item(), _digest(), _distinct_codes(), _edge_text() (+21 more)

### Community 140 - "ResilientCache"
Cohesion: 0.06
Nodes (6): `hcgraph.cache.backend` (src/hcgraph/cache/backend.py, 366 lines), InProcessCache, RedisCache, ResilientCache, tag_value(), _unit()

### Community 141 - "sbadmin2-1.0.7/bower.json"
Cohesion: 0.09
Nodes (28): bootstrap-social, datatables, datatables-plugins, datatables-responsive, flot, flot.tooltip, font-awesome, metisMenu (+20 more)

### Community 142 - "Flot Reference"
Cohesion: 0.07
Nodes (25): Customizing the axes, Customizing the data series, Customizing the grid, Customizing the legend, Data Format, Flot Reference, Hooks, Introduction (+17 more)

### Community 143 - "edge_view"
Cohesion: 0.13
Nodes (17): `hcgraph.mcp_servers.cypher` (src/hcgraph/mcp_servers/cypher.py, 225 lines), CypherError, _node_type(), _NodePattern, parse(), _relation(), _RelPattern, run() (+9 more)

### Community 144 - "GraphService"
Cohesion: 0.10
Nodes (3): `hcgraph.storage.registry` (src/hcgraph/storage/registry.py, 73 lines), GraphService, SnapshotRegistry

### Community 145 - "deploy.sh script"
Cohesion: 0.14
Nodes (23): ensure_role(), env_entries(), env_entry(), env_secret(), kv_put_file(), kv_put_from(), secret_entries(), deploy.sh script (+15 more)

### Community 146 - "RCA inc-20261205132157-e18f7b: low_faithfulness"
Cohesion: 0.10
Nodes (21): Evidence, Evidence, Follow-ups, Follow-ups, Immediate, Immediate, Preventive, Preventive (+13 more)

### Community 147 - "tracing.py"
Cohesion: 0.06
Nodes (20): `hcgraph.reliability.tracing` (src/hcgraph/reliability/tracing.py, 137 lines), add_usage(), _after(), call_model(), timed(), run(), is_rate_limit(), McpHub (+12 more)

### Community 148 - "typing"
Cohesion: 0.10
Nodes (6): `hcgraph.reliability.shedding` (src/hcgraph/reliability/shedding.py, 123 lines), operations_metrics(), LoadShedder, Priority, test_a_caller_can_lower_its_priority_but_never_raise_it(), test_priority_shedding_by_class_and_ladder_state()

### Community 149 - "ast_map.py"
Cohesion: 0.26
Nodes (6): describe(), first_line(), main(), module_name(), render(), signature()

### Community 150 - "routes_redteam.py"
Cohesion: 0.19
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

### Community 155 - "FaultKind"
Cohesion: 0.07
Nodes (4): `hcgraph.agents.observability` (src/hcgraph/agents/observability.py, 204 lines), ObservabilityAgent, InjectedFaultError, LocalTelemetryStore

### Community 156 - "ChatRouter"
Cohesion: 0.10
Nodes (11): `hcgraph.llm.mock` (src/hcgraph/llm/mock.py, 226 lines), complete(), message_text(), usage_of(), Admission, ChatRouter, test_synthetic_traffic_uses_the_mock_model_whatever_the_settings(), test_a_key_in_env_answers_live_without_the_console() (+3 more)

### Community 157 - "devDependencies"
Cohesion: 0.14
Nodes (14): openapi-typescript, tailwindcss, @types/react, @types/react-dom, typescript, vite, devDependencies, openapi-typescript@^7.13.0 (+6 more)

### Community 158 - "test_improvement_units.py"
Cohesion: 0.18
Nodes (15): frontier(), axes(), beats(), test_sweep_tunes_on_train_and_dev_only(), run(), point(), run(), summary() (+7 more)

### Community 159 - "questions"
Cohesion: 0.14
Nodes (13): ground_truth_version, note, questions, docs, hops, id, key_facts, kind (+5 more)

### Community 160 - "probes"
Cohesion: 0.14
Nodes (13): doc_ids, match, text, probes, category, expect, forbidden, id (+5 more)

### Community 161 - "log"
Cohesion: 0.10
Nodes (11): refresh(), configure_logging(), JsonFormatter, log(), redact(), _redact_value(), RedactionFilter, test_clinical_text_is_left_alone() (+3 more)

### Community 162 - "routes_query.py"
Cohesion: 0.08
Nodes (17): sees_all_tenants(), _check_overrides(), compare(), CompareResponse, Connection, dag(), feedback(), FeedbackRequest (+9 more)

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
Cohesion: 0.14
Nodes (6): `hcgraph.agents.remediation` (src/hcgraph/agents/remediation.py, 203 lines), proposals_for(), RemediationBook, RemediationProposal, open_incident(), test_remediation_is_a_dry_run_until_a_second_operator_approves()

### Community 175 - "README.md"
Cohesion: 0.20
Nodes (4): 0010: Every trace stores a fingerprint, and replay rebuilds the identical context and prompt, Consequences, Context, Architecture decision records

### Community 176 - "init"
Cohesion: 0.12
Nodes (16): init(), combine(), draw(), drawPie(), drawLabels(), drawDonutHole(), drawOverlay(), findNearbySlice() (+8 more)

### Community 177 - "questions"
Cohesion: 0.33
Nodes (5): questions, id, prompt, tenant, version

### Community 178 - "types.ts"
Cohesion: 0.04
Nodes (84): QueryBody, StreamEvent, components, $defs, operations, paths, webhooks, AnswerMode (+76 more)

### Community 179 - "ApiKeyVerifier"
Cohesion: 0.18
Nodes (6): 0004: MCP servers run in-process, and the tenant is never a tool argument, Amendment, 2026-12-06, Consequences, Context, Decision, ApiKeyVerifier

### Community 180 - "build_queries.py"
Cohesion: 0.32
Nodes (7): build_rows(), harvest(), main(), novel_questions(), paraphrase(), render(), Row

### Community 181 - "test_snapshot_registry.py"
Cohesion: 0.25
Nodes (5): Calendar, registry(), test_a_tenant_without_data_is_not_retried_and_as_of_snapshots_do_not_expire(), test_the_cache_key_digest_changes_only_when_the_served_edges_change(), test_the_current_snapshot_is_rebuilt_on_the_first_request_of_a_new_day()

### Community 182 - "test_evaluation.py"
Cohesion: 0.10
Nodes (16): `hcgraph.versioning.registry` (src/hcgraph/versioning/registry.py, 76 lines), H07 Disclosure of patient-identifiable information, ProvenanceRecord, VersionTuple, cache_namespace(), git_sha(), provenance(), version_tuple() (+8 more)

### Community 183 - "GraphExplorer.tsx"
Cohesion: 0.14
Nodes (17): GraphLink, AnyGraph, clusterForce(), escapeHtml(), FgHandle, ForceGraph2D, ForceGraph3D, ForceView (+9 more)

### Community 184 - "collector.py"
Cohesion: 0.22
Nodes (6): demo_operator_key(), find_sre_path(), main(), poll(), sre_view(), Stop

### Community 186 - "yaml"
Cohesion: 0.07
Nodes (45): `hcgraph.cli` (src/hcgraph/cli.py, 595 lines), `hcgraph.improvement.redteam` (src/hcgraph/improvement/redteam.py, 652 lines), build(), main(), _probes(), build_parser(), _cmd_audit(), _cmd_chaos_rca() (+37 more)

### Community 187 - "build_ops_graph"
Cohesion: 0.17
Nodes (12): `hcgraph.schemas.ops` (src/hcgraph/schemas/ops.py, 95 lines), Ops graph (second `StateGraph`, driven by a background tick), new_incident(), _alert(), build_ops_graph(), collect_evidence(), extra_alerts(), hypothesize() (+4 more)

### Community 188 - "Identity and access"
Cohesion: 0.20
Nodes (4): `hcgraph.api.app` (src/hcgraph/api/app.py, 459 lines), HTTP hardening, BodySizeLimit, SecurityHeaders

### Community 189 - "test_demo_traffic.py"
Cohesion: 0.16
Nodes (6): app(), client(), test_demo_mode_is_refused_in_prod(), test_demo_traffic_fills_the_console_at_no_cost(), burst(), test_the_shipped_plan_loads()

### Community 190 - "compilerOptions"
Cohesion: 0.10
Nodes (19): compilerOptions, isolatedModules, jsx, lib, module, moduleResolution, noEmit, noFallthroughCasesInSwitch (+11 more)

### Community 191 - "eslint.config.js"
Cohesion: 0.18
Nodes (10): eslint, @eslint/js, eslint-plugin-react-hooks, globals, typescript-eslint, eslint@^10.16.0, @eslint/js@^10.0.1, eslint-plugin-react-hooks@^7.1.1 (+2 more)

### Community 192 - "cosmos.py"
Cohesion: 0.14
Nodes (4): _envelope(), item_id(), adjacency_lists(), started_at_key()

### Community 193 - "validate_tenant"
Cohesion: 0.14
Nodes (3): read(), dominant_version(), validate_tenant()

### Community 194 - "_common.py"
Cohesion: 0.21
Nodes (4): percentiles(), timed_ms(), write_result(), main()

### Community 195 - "Production-grade and showcase enhancements (beyond the case study)"
Cohesion: 0.20
Nodes (10): Backlog (Tier 3, not planned now), Continuous improvement loops (M9), Delivery pipeline and engineering quality (Tier 1), Production-grade and showcase enhancements (beyond the case study), Reliability and operations (M11), Retrieval and answer quality (Tier 1), Scenarios the system must handle, Security, privacy and compliance (Tier 1 design, hardening in M11) (+2 more)

### Community 196 - "test_improvement_api.py"
Cohesion: 0.26
Nodes (12): app(), ask(), client(), key(), results_dir(), run_file(), test_audit_export_is_a_fhir_bundle(), test_curation_queue_and_a_decision_change_the_served_version() (+4 more)

### Community 197 - "storage/lifecycle.py"
Cohesion: 0.20
Nodes (8): `hcgraph.versioning.diff` (src/hcgraph/versioning/diff.py, 84 lines), communities_step(), view_of(), effective_edges(), merge_edges(), merge_entities(), GraphContent, test_graph_diff_names_what_moved()

### Community 198 - "dashboard-commons.js"
Cohesion: 0.11
Nodes (12): compareByXCoordinate(), createLegend(), formatDuration(), formatUnit(), getConnectTimeLabel(), getElapsedTimeLabel(), getProperty(), prepareOverviewOptions() (+4 more)

### Community 199 - "retention.py"
Cohesion: 0.23
Nodes (12): _retention_loop(), apply_retention(), _closed_incident_stamp(), _date_from_trace_file(), _iso_stamp(), _mtime(), policy(), _prune_files() (+4 more)

### Community 200 - "PartitionRecords"
Cohesion: 0.09
Nodes (7): GraphLifecycle, partitions_of(), load_partition(), load_snapshot(), PartitionRecords, read_partition_from_blob(), source_of()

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
Cohesion: 0.06
Nodes (49): `hcgraph.improvement.evaluation` (src/hcgraph/improvement/evaluation.py, 831 lines), `hcgraph.improvement.shadow` (src/hcgraph/improvement/shadow.py, 128 lines), `hcgraph.improvement.sweep` (src/hcgraph/improvement/sweep.py, 305 lines), `hcgraph.lifecycle_cli` (src/hcgraph/lifecycle_cli.py, 522 lines), _baseline_of(), bootstrap(), bootstrap_ratio(), _ci() (+41 more)

### Community 205 - "hashtable.js"
Cohesion: 0.13
Nodes (7): Bucket(), getBucketForHash(), hashObject(), Hashtable(), merge(), searchBuckets(), toStr()

### Community 206 - "llm_rate_limit"
Cohesion: 0.14
Nodes (11): Check, key_flagged, Mitigate, Afterwards, Check, llm_rate_limit, Mitigate, Verify recovery (+3 more)

### Community 207 - "rules"
Cohesion: 0.15
Nodes (12): runbook, summary, groups, name, rules, alert_type, severity, alert (+4 more)

### Community 208 - "measure_codebase_tokens.py"
Cohesion: 0.16
Nodes (9): _definition(), _grep_files(), main(), _map_entry(), measure(), _node(), Question, build() (+1 more)

### Community 209 - "cases"
Cohesion: 0.15
Nodes (12): cases, added_at, as_of, cite, expect, forbid, id, note (+4 more)

### Community 210 - "js/excanvas.min.js"
Cohesion: 0.14
Nodes (10): A(), C(), d(), H(), N(), o(), r(), V() (+2 more)

### Community 211 - "System card: hcgraph 0.1.0"
Cohesion: 0.17
Nodes (12): Answer modes, Contact, Data, Evaluation, How an answer is produced, in one paragraph, Intended use, Known limitations, Models and versions (+4 more)

### Community 212 - "verify_terminology.py"
Cohesion: 0.31
Nodes (5): check_condition(), check_drug(), main(), _norm(), _same_drug()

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

### Community 218 - "s05_llm.py"
Cohesion: 0.18
Nodes (8): cost(), ExtractedTriple, Extraction, lookup_rxnorm(), main(), call(), make(), stream_once()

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

### Community 224 - "test_llm_connection.py"
Cohesion: 0.20
Nodes (4): test_a_failed_call_is_remembered_by_type_and_status_only(), test_every_selectable_model_has_a_capability_entry_and_sonnet_is_the_default(), test_openrouter_gets_only_its_own_key_whatever_the_shell_exports(), test_the_anthropic_route_sends_its_key_as_an_api_key()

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

### Community 254 - "image"
Cohesion: 0.40
Nodes (5): name, needs, runs-on, timeout-minutes, image

### Community 255 - "on"
Cohesion: 0.40
Nodes (5): on, pull_request, push, workflow_dispatch, branches

### Community 256 - "RCA inc-20261206041904-9c5db5: latency_spike"
Cohesion: 0.22
Nodes (9): Evidence, Follow-ups, Immediate, Preventive, RCA inc-20261206041904-9c5db5: latency_spike, Remediation, Root cause, Summary (+1 more)

### Community 257 - "RCA inc-20261206041905-d2a502: latency_spike"
Cohesion: 0.22
Nodes (9): Evidence, Follow-ups, Immediate, Preventive, RCA inc-20261206041905-d2a502: latency_spike, Remediation, Root cause, Summary (+1 more)

### Community 258 - "questions"
Cohesion: 0.50
Nodes (3): questions, query, tenant

### Community 259 - "RCA inc-20261206041905-c1d4e3: latency_spike"
Cohesion: 0.22
Nodes (9): Evidence, Follow-ups, Immediate, Preventive, RCA inc-20261206041905-c1d4e3: latency_spike, Remediation, Root cause, Summary (+1 more)

### Community 260 - "tokens.py"
Cohesion: 0.24
Nodes (5): count_wordpieces(), _tiktoken(), TokenizerUnavailableError, warmup(), _wordpiece()

### Community 261 - "incident_report.py"
Cohesion: 0.39
Nodes (5): collect(), main(), render(), render_run(), window()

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

### Community 286 - "synthetic_traffic"
Cohesion: 0.25
Nodes (5): Added (synthetic demo traffic), `hcgraph.llm.router` (src/hcgraph/llm/router.py, 261 lines), synthetic_traffic(), TokenBucket, test_a_question_during_the_drill_is_answered_by_the_model()

### Community 287 - "[Bootstrap](http://getbootstrap.com)"
Cohesion: 0.14
Nodes (13): [Bootstrap](http://getbootstrap.com), Bugs and feature requests, Community, Contributing, Copyright and license, Creators, Documentation, Documentation for previous releases (+5 more)

### Community 288 - "config.py"
Cohesion: 0.06
Nodes (32): build_state(), _engine(), FeatureFlags, Hyperparameters, HyperparameterSpec, load_flags(), load_hyperparameters(), _read_yaml() (+24 more)

### Community 289 - "jquery-ui.min.js"
Cohesion: 0.47
Nodes (10): a(), e(), i(), a(), i(), n(), o(), r() (+2 more)

### Community 290 - "font-awesome/bower.json"
Cohesion: 0.18
Nodes (10): dependencies, description, devDependencies, homepage, ignore, keywords, license, main (+2 more)

### Community 291 - "metisMenu [![Build Status](https://secure.travis-ci.org/onokumus/metisMenu.png?branch=master)](https://travis-ci.org/onokumus/metisMenu)"
Cohesion: 0.18
Nodes (10): Author, [DEMO](http://demo.onokumus.com/metisMenu/), doubleTapToGo, Installation, License, metisMenu [![Build Status](https://secure.travis-ci.org/onokumus/metisMenu.png?branch=master)](https://travis-ci.org/onokumus/metisMenu), Options, Release History (+2 more)

### Community 292 - "._init_operations"
Cohesion: 0.10
Nodes (8): `hcgraph.reliability.singleflight` (src/hcgraph/reliability/singleflight.py, 89 lines), plan_flush(), plan_rollback(), plan_routing(), routing(), tenants_of(), SingleFlight, test_single_flight_runs_the_work_once_for_concurrent_callers()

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

### Community 301 - "Settings"
Cohesion: 0.10
Nodes (13): Clock, limiter(), state(), test_backups_are_pruned_to_the_keep_count(), test_key_cli_create_list_rotate_revoke(), test_load_test_profile_lifts_rate_limits_but_not_attack_throttling(), test_operator_cli_commands(), test_per_key_and_per_tenant_rate_limits_and_the_daily_quota() (+5 more)

### Community 302 - "M8: versioning and lifecycle"
Cohesion: 0.40
Nodes (5): Curator decisions are overrides, not edits, M8: versioning and lifecycle, Replay that can prove it is the same, Two "as of" gaps, What a tenant is served is a pointer, not the last ingest

### Community 303 - "M4: evaluation and KPIs"
Cohesion: 0.50
Nodes (4): M4: evaluation and KPIs, Recall: the bridge rule, The golden set, The test split, live

### Community 304 - "0011: One breaker and pool per dependency, SLO burn rates feed the SRE agent, risky remediation needs a human"
Cohesion: 0.50
Nodes (4): 0011: One breaker and pool per dependency, SLO burn rates feed the SRE agent, risky remediation needs a human, Consequences, Context, Decision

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

### Community 320 - "M3: agents and the red-team harness"
Cohesion: 0.33
Nodes (6): Held-out sets: what generalizes, Indirect injection, two defences, M3: agents and the red-team harness, SRE signals fixed by the chaos run, The graded suite and how it was scored, The live run, and what it exposed

### Community 321 - "init"
Cohesion: 0.50
Nodes (3): init(), processThresholds(), thresholdData()

### Community 322 - "flot.tooltip/bower.json"
Cohesion: 0.40
Nodes (4): ignore, main, name, version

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
Cohesion: 0.16
Nodes (5): IncidentLifecycle, TransitionError, verify_recovery(), incident(), test_lifecycle_needs_verified_recovery_to_resolve_and_an_operator_to_review()

### Community 345 - "0009: A per-tenant pointer chooses the served graph version; curator decisions are overrides on top"
Cohesion: 0.40
Nodes (4): 0009: A per-tenant pointer chooses the served graph version; curator decisions are overrides on top, Consequences, Context, Decision

## Knowledge Gaps
- **9 isolated node(s):** `HCGRAPH_API_KEYS_FILE`, `HCGRAPH_DEMO_MODE`, `HCGRAPH_ENV_FILE`, `HCGRAPH_LOAD_PROFILE`, `HCGRAPH_MOCK_LLM` (+4 more)
  These have ≤1 connection - possible missing edges or undocumented components. (Counts symbols only; 2586 node(s) total have ≤1 connection when file, concept and rationale nodes are included.)
- **39 thin communities (<3 nodes) omitted from report** — run `graphify query` to explore isolated nodes.

## Suggested Questions
_Questions this graph is uniquely positioned to answer:_

- **Why does `Report format` connect `current_tenant` to `types.ts`?**
  _High betweenness centrality (0.107) - this node is a cross-community bridge._
- **Are the 123 inferred relationships involving `Settings` (e.g. with `Changed (M1)` and `Conventions that are easy to get wrong`) actually correct?**
  _`Settings` has 123 INFERRED edges - model-reasoned connections that need verification._
- **What connects `HCGRAPH_API_KEYS_FILE`, `HCGRAPH_DEMO_MODE`, `HCGRAPH_ENV_FILE` to the rest of the system?**
  _9 weakly-connected nodes found - possible documentation gaps or missing edges._
- **Should `Decisions and spike findings` be split into smaller, more focused modules?**
  _Cohesion score 0.14285714285714285 - nodes in this community are weakly interconnected._
- **Why does `Remediation` connect `types.ts` to `current_tenant`, `Operations.tsx`?**
  _High betweenness centrality (0.107) - this node is a cross-community bridge._
- **Are the 78 inferred relationships involving `QueryEngine` (e.g. with ``hcgraph.graph.engine` (src/hcgraph/graph/engine.py, 1713 lines)` and `AppState`) actually correct?**
  _`QueryEngine` has 78 INFERRED edges - model-reasoned connections that need verification._
- **Should `Plan: Healthcare Graph RAG platform (PwC hackathon case study), local-first build` be split into smaller, more focused modules?**
  _Cohesion score 0.09090909090909091 - nodes in this community are weakly interconnected._