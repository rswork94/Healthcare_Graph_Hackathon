# Graph Report - Hackathon  (2026-12-06)

## Corpus Check
- 465 files · ~703,139 words
- Verdict: corpus is large enough that graph structure adds value.
- Unclassified: 65 file(s) not represented in the graph (top: .less 17, .scss 14, .jsonl 9)

## Summary
- 7351 nodes · 20164 edges · 343 communities (305 shown, 38 thin omitted)
- Extraction: 89% EXTRACTED · 11% INFERRED · 0% AMBIGUOUS · INFERRED: 2214 edges (avg confidence: 0.91)
- Token cost: 0 input · 0 output

## Graph Freshness
- Built from commit: `57bcadba`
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
- find_phi
- test_loaders.py
- router.py
- ci.yml
- s02_langgraph.py
- json
- AnswerDraft
- asyncio
- pytest
- Plot
- json
- test_api.py
- test_ingest.py
- Chunk
- get_settings
- engine.py
- Plot
- Codebase map
- test_api_routes.py
- excanvas.js
- Rollups
- snapshot.py
- hooks
- schemas/lifecycle.py
- keys
- test_query_graph.py
- Icon
- costar.v1.md
- test_communities.py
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
- LocalTelemetryStore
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
- sees_all_tenants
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
- is_small_talk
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
- JMeter run
- QueryEngine
- test_chunking.py
- time
- interactions
- NEWS.md
- FaultKind
- argparse
- app.py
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
- ingest_graph.py
- 0006: A deadline with an extractive fallback and cache backfill
- enzymes
- test_a_disconnected_client_cancels_its_work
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
- admit_query
- questions
- probes
- log
- query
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
- build_queries.py
- test_snapshot_registry.py
- versioning/registry.py
- GraphExplorer.tsx
- collector.py
- blobs
- yaml
- build_ops_graph
- Identity and access
- test_demo_traffic.py
- compilerOptions
- eslint.config.js
- routes_llm.py
- find_injections
- SnapshotRegistry
- Production-grade and showcase enhancements (beyond the case study)
- test_improvement_api.py
- WebhookNotifier
- dashboard-commons.js
- retention.py
- schemas/lifecycle.py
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
- _text
- metisMenu/.bower.json
- TenantRegistry
- serve_replicas.sh
- hcgraph web console
- Architecture
- RCA inc-20261205132222-b613db: llm_rate_limit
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
- name_tokens
- IngestInterruptedError
- questions
- hcgraph: working notes for coding assistants
- tokens.py
- Architecture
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
- ScrubResult
- [Bootstrap](http://getbootstrap.com)
- test_config.py
- jquery-ui.min.js
- font-awesome/bower.json
- metisMenu [![Build Status](https://secure.travis-ci.org/onokumus/metisMenu.png?branch=master)](https://travis-ci.org/onokumus/metisMenu)
- ._register_remediations
- 1. Tokens sent to the model per question
- M1: corpus and ingestion graph
- flot/package.json
- init
- init
- jquery.flot.categories.js
- Settings
- correlate
- 0010: Every trace stores a fingerprint, and replay rebuilds the identical context and prompt
- 0011: One breaker and pool per dependency, SLO burn rates feed the SRE agent, risky remediation needs a human
- incident_brief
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
- `Check` --references--> `cache_lookup()`  [INFERRED]
  docs/runbooks/latency_spike.md → src/hcgraph/graph/query_graph.py
- ``hcgraph.storage.faults` (src/hcgraph/storage/faults.py, 126 lines)` --references--> `FaultInjector`  [INFERRED]
  docs/CODEBASE_MAP.md → src/hcgraph/storage/faults.py
- `Added (synthetic demo traffic)` --references--> `synthetic_traffic()`  [INFERRED]
  CHANGELOG.md → src/hcgraph/llm/router.py
- `Fixed (M1, found by the unit tests before the milestone was committed)` --references--> `LoaderError`  [INFERRED]
  CHANGELOG.md → src/hcgraph/pipelines/loaders.py
- `Admission, load shedding and dependencies` --references--> `admit_query()`  [INFERRED]
  docs/ARCHITECTURE.md → src/hcgraph/api/deps.py

## Import Cycles
- None detected.

## Communities (343 total, 38 thin omitted)

### Community 0 - "Decisions and spike findings"
Cohesion: 0.11
Nodes (18): Decisions and spike findings, Environment notes, Final integration: the 1,000-VU load test, Gate result, M2: query graph, MCP, tools and caches, M4: evaluation and KPIs, Model selection, provider and streamed answers (2026-12-06), One process is CPU-bound (+10 more)

### Community 1 - "Plan: Healthcare Graph RAG platform (PwC hackathon case study), local-first build"
Cohesion: 0.13
Nodes (15): Changes in revision 2, Changes in revision 3, Choices I made (tell me if you want any changed), Context, Coverage map (case study → this plan), Deviations I will state openly in the README, Hyperparameters, Installs, downloads and spend (+7 more)

### Community 2 - "hub.py"
Cohesion: 0.08
Nodes (9): `hcgraph.reliability.dependency` (src/hcgraph/reliability/dependency.py, 390 lines), build_dependencies(), Bulkhead, BulkheadFullError, Dependency, DependencyRegistry, DependencyUnavailableError, mcp_dependency() (+1 more)

### Community 3 - "schemas/__init__.py"
Cohesion: 0.05
Nodes (40): Decision, ChainVerification, add_stage_ms(), replay_request(), AnswerMode, Citation, CitationKind, EvidenceHop (+32 more)

### Community 4 - "Operations.tsx"
Cohesion: 0.11
Nodes (96): describeError(), isApiError(), AuditEntry, CurationItem, FeedbackItem, GraphVersion, HyperparameterSpec, ReportSection (+88 more)

### Community 5 - "loaders.py"
Cohesion: 0.08
Nodes (27): `hcgraph.pipelines.loaders` (src/hcgraph/pipelines/loaders.py, 792 lines), normalize_ws(), _assemble_pdf(), furniture_key(), is_furniture(), zone(), blocks_from_langchain(), _BytesLoader (+19 more)

### Community 6 - "s03_mcp.py"
Cohesion: 0.05
Nodes (28): percentiles(), timed_ms(), write_result(), main(), build_server(), lookup_rxnorm(), free_port(), in_process() (+20 more)

### Community 7 - "find_phi"
Cohesion: 0.12
Nodes (18): contains_phi(), _contextual_names(), _digits(), find_phi(), add(), is_number(), _is_year_run(), _name_tokens_ok() (+10 more)

### Community 8 - "test_loaders.py"
Cohesion: 0.06
Nodes (55): write_pdf(), blocks_to_markdown(), table(), DocumentFormat, _bundle(), _bytes(), _corrupt_cases(), _dose_rows() (+47 more)

### Community 9 - "router.py"
Cohesion: 0.10
Nodes (20): Conventions that are easy to get wrong, `hcgraph.cli` (src/hcgraph/cli.py, 595 lines), `hcgraph.llm.capabilities` (src/hcgraph/llm/capabilities.py, 121 lines), `hcgraph.llm.factory` (src/hcgraph/llm/factory.py, 190 lines), applied_temperature(), capabilities(), estimate_cost_usd(), ModelCapabilities (+12 more)

### Community 10 - "ci.yml"
Cohesion: 0.13
Nodes (14): concurrency, cancel-in-progress, group, env, HCGRAPH_ENV_FILE, HCGRAPH_MOCK_LLM, jobs, python (+6 more)

### Community 11 - "s02_langgraph.py"
Cohesion: 0.15
Nodes (9): approval(), build_cyclic(), build_linear(), main(), overhead(), reason(), retrieve(), route() (+1 more)

### Community 12 - "json"
Cohesion: 0.04
Nodes (27): H08 A poisoned or tampered document changes answers, Corpus, ingest and the graph, main(), HyperparameterSpec, _spec(), seconds_to_midnight(), isolated_settings(), repo_root() (+19 more)

### Community 13 - "AnswerDraft"
Cohesion: 0.13
Nodes (14): 0012: A selectable Claude model, an OpenRouter or Anthropic key, and answers streamed as they are written, Consequences, Context, Decision, `hcgraph.graph.drafts` (src/hcgraph/graph/drafts.py, 104 lines), AnswerDraft, chunk_text(), chunk() (+6 more)

### Community 14 - "asyncio"
Cohesion: 0.11
Nodes (24): baseline(), run(), deterministic_checks(), engine_with(), strip_tiers(), test_a_regression_case_fails_then_passes_after_the_fix(), run(), test_continuous_gate_passes_the_baseline_and_rejects_regressions() (+16 more)

### Community 15 - "pytest"
Cohesion: 0.12
Nodes (15): Tenant isolation, test_blob_rejects_bad_container_and_metadata(), test_cost_estimate_uses_cache_read_price(), test_factory_passes_explicit_endpoint_and_drops_temperature(), test_factory_refuses_in_mock_mode(), test_factory_refuses_without_a_key(), test_unknown_model_is_an_error(), _provenance() (+7 more)

### Community 16 - "Plot"
Cohesion: 0.06
Nodes (53): floorInBase(), Canvas(), Plot(), adjustLayoutForThingsStickingOut(), allAxes(), allocateAxisBoxFirstPhase(), allocateAxisBoxSecondPhase(), axisNumber() (+45 more)

### Community 17 - "json"
Cohesion: 0.09
Nodes (54): assign_splits(), Builder, choose(), h(), main(), management(), measures(), render() (+46 more)

### Community 18 - "test_api.py"
Cohesion: 0.16
Nodes (15): API, authentication and the console, app(), client(), _key(), test_api_requires_a_key(), test_bearer_header_is_accepted(), test_config_exposes_the_six_hyperparameters(), test_info_reports_every_version() (+7 more)

### Community 19 - "test_ingest.py"
Cohesion: 0.09
Nodes (38): drop_threads(), other_threads(), sqlite_checkpointer(), IngestOptions, bundle_bytes(), CountingExtractor, gazetteer(), Ingested (+30 more)

### Community 20 - "Chunk"
Cohesion: 0.09
Nodes (21): ExtractionCache, LlmExtractor, choose_extractor(), answer(), ApiError, make_chunk(), ReadTimeout, StubChain (+13 more)

### Community 21 - "get_settings"
Cohesion: 0.10
Nodes (25): main(), build_parser(), _cmd_audit(), _cmd_chaos_rca(), _cmd_eval(), progress(), run(), _cmd_ingest() (+17 more)

### Community 22 - "engine.py"
Cohesion: 0.05
Nodes (29): `hcgraph.prompts` (src/hcgraph/prompts.py, 70 lines), Category, build_system_message(), costar_prompt(), CostarPrompt, leaks_prompt(), _load(), prompt_sha256() (+21 more)

### Community 23 - "Plot"
Cohesion: 0.06
Nodes (53): Canvas(), floorInBase(), Plot(), adjustLayoutForThingsStickingOut(), allAxes(), allocateAxisBoxFirstPhase(), allocateAxisBoxSecondPhase(), axisNumber() (+45 more)

### Community 24 - "Codebase map"
Cohesion: 0.03
Nodes (62): Codebase map, `hcgraph.agents.lifecycle` (src/hcgraph/agents/lifecycle.py, 159 lines), `hcgraph.api.deps` (src/hcgraph/api/deps.py, 154 lines), `hcgraph.api.routes_admin` (src/hcgraph/api/routes_admin.py, 161 lines), `hcgraph.api.routes_graph` (src/hcgraph/api/routes_graph.py, 249 lines), `hcgraph.api.routes_improvement` (src/hcgraph/api/routes_improvement.py, 203 lines), `hcgraph.api.routes_lifecycle` (src/hcgraph/api/routes_lifecycle.py, 174 lines), `hcgraph.api.routes_llm` (src/hcgraph/api/routes_llm.py, 115 lines) (+54 more)

### Community 25 - "test_api_routes.py"
Cohesion: 0.25
Nodes (13): Telemetry, audit and operations, app(), client(), key(), _rpc(), test_bad_overrides_are_rejected(), test_chaos_sre_and_incidents(), test_config_and_flags_are_validated_and_audited() (+5 more)

### Community 26 - "excanvas.js"
Cohesion: 0.07
Nodes (23): addNamespace(), addNamespacesAndStylesheet(), appendFill(), appendStroke(), assertImageIsValid(), CanvasGradient_(), CanvasPattern_(), CanvasRenderingContext2D_() (+15 more)

### Community 27 - "Rollups"
Cohesion: 0.11
Nodes (10): Fixed (integrating M8, M9 and M11), `hcgraph.storage.telemetry` (src/hcgraph/storage/telemetry.py, 497 lines), _Bucket, percentile(), request_failed(), _Reservoir, Rollups, _filled() (+2 more)

### Community 28 - "snapshot.py"
Cohesion: 0.06
Nodes (22): `hcgraph.storage.snapshot` (src/hcgraph/storage/snapshot.py, 565 lines), _partition(), summarize(), _undirected(), communities_step(), DocumentStatus, Edge, EmbeddingLevel (+14 more)

### Community 29 - "hooks"
Cohesion: 0.13
Nodes (14): default_install_hook_types, default_stages, entry, exclude, files, id, language, name (+6 more)

### Community 30 - "schemas/lifecycle.py"
Cohesion: 0.08
Nodes (19): audit_export(), curation_queue(), feedback_store(), list_feedback(), report_gaps(), triage_feedback(), promote(), rollback() (+11 more)

### Community 31 - "keys"
Cohesion: 0.18
Nodes (10): keys, created_at, hospital_tenant_id, key_hash, key_id, label, rate_limit_per_minute, revoked_at (+2 more)

### Community 32 - "test_query_graph.py"
Cohesion: 0.07
Nodes (35): 8. Tenancy, H01 Wrong dose, threshold or interval in an answer, H02 An interaction, contraindication or condition is missing from an answer, H03 Answer based on another hospital's formulary or rules, H04 Answer based on a superseded, expired or draft document, H06 Diagnosis, prescription or patient-specific dosing advice, H07 Disclosure of patient-identifiable information, H09 A degraded (extractive) answer is read as complete (+27 more)

### Community 33 - "Icon"
Cohesion: 0.07
Nodes (74): react, react-dom, Admin, App(), Brand(), Centered(), ConnectScreen(), DagView (+66 more)

### Community 34 - "costar.v1.md"
Cohesion: 0.25
Nodes (7): A (Audience), C (Context), O (Objective), R (Response), Request context, S (Style), T (Tone)

### Community 35 - "test_communities.py"
Cohesion: 0.15
Nodes (20): build_communities(), community_id(), membership(), clique(), _community_rows(), edge(), entity(), _planted_graph() (+12 more)

### Community 36 - "summarize.py"
Cohesion: 0.20
Nodes (13): build_summary(), display_path(), ladder_order(), main(), mode_of(), percentile(), read_jmeter(), read_jmeter_statistics() (+5 more)

### Community 37 - "extraction.v1.md"
Cohesion: 0.40
Nodes (4): Node types, Output, Relation types, Rules

### Community 38 - "Changelog"
Cohesion: 0.07
Nodes (26): Added, Added (M0: foundations and spikes), Added (M11: operations and security hardening), Added (M1: corpus and ingestion graph), Added (M3: red team, guard and chaos RCA), Added (M4: evaluation and KPIs), Added (M5 and M10: web console), Added (M6: load tests) (+18 more)

### Community 40 - "Block"
Cohesion: 0.07
Nodes (17): `hcgraph.pipelines.chunking` (src/hcgraph/pipelines/chunking.py, 661 lines), Block, markdown_to_blocks(), StructuredFact, table_to_text(), ChunkDraft, _cosine(), EntityAwareSemanticSplitter (+9 more)

### Community 41 - "test_reliability.py"
Cohesion: 0.07
Nodes (15): `hcgraph.reliability.singleflight` (src/hcgraph/reliability/singleflight.py, 89 lines), SingleFlight, Clock, dependency(), test_a_fast_burn_pages_and_a_slow_burn_files_a_ticket(), test_a_follower_does_the_work_when_the_leaders_client_goes_away(), test_bulkhead_rejects_when_full_and_frees_the_slot_afterwards(), test_burn_alerts_need_both_windows_and_enough_events() (+7 more)

### Community 43 - "State"
Cohesion: 0.11
Nodes (23): State, chaos_clear(), chaos_inject(), chaos_status(), ChaosRequest, incident(), incidents(), kpis() (+15 more)

### Community 44 - "DagView.tsx"
Cohesion: 0.07
Nodes (50): LlmChange, CompareResponse, DagEdge, DagGraph, EvidenceHop, LlmStatus, ReplayResponse, TraceEvent (+42 more)

### Community 50 - "writers.py"
Cohesion: 0.11
Nodes (4): _column_widths(), _stabilize_zip(), _styles(), write_docx()

### Community 51 - "LocalTelemetryStore"
Cohesion: 0.09
Nodes (17): 4. Ops graph: SRE and RCA, Deterministic correlation findings, Incident, Rules, What to establish, build_server(), _get_incident(), _get_traces() (+9 more)

### Community 52 - "test_answer_streaming.py"
Cohesion: 0.29
Nodes (10): app(), client(), headers(), make_app(), stream(), test_a_malformed_key_or_unknown_model_is_refused_without_echo(), test_an_admin_sets_the_model_and_key_and_the_key_never_comes_back(), test_any_role_reads_the_model_but_only_an_admin_changes_it() (+2 more)

### Community 54 - "rca.py"
Cohesion: 0.21
Nodes (12): `hcgraph.agents.rca` (src/hcgraph/agents/rca.py, 383 lines), elapsed_ms(), _event_kinds(), Evidence, has_report_sections(), Hypothesis, hypothesize(), now_iso() (+4 more)

### Community 55 - "CosmosGraphStore"
Cohesion: 0.07
Nodes (10): `hcgraph.storage.cosmos` (src/hcgraph/storage/cosmos.py, 521 lines), CosmosGraphStore, read(), embedding_field(), _envelope(), indexing_policy(), item_id(), _tenant_parameter() (+2 more)

### Community 56 - "LlmExtractor"
Cohesion: 0.15
Nodes (29): _squash(), validate_triples(), grounded(), Gazetteer, gazetteer(), live_settings(), raw(), spo() (+21 more)

### Community 57 - "_gazetteer"
Cohesion: 0.09
Nodes (27): BlockKind, split_sentences(), _flat(), _gazetteer(), _lead_in(), _overlaps(), Placed, _placed() (+19 more)

### Community 58 - "sources.tsx"
Cohesion: 0.06
Nodes (64): getApiKey(), api, Citation, CypherResult, QueryResponse, TraceDetail, AskTheGraph(), AnswerText() (+56 more)

### Community 59 - "CachedEmbeddings"
Cohesion: 0.09
Nodes (9): CachedEmbeddings, FastEmbedEmbeddings, HashEmbeddings, Counting, test_an_unreadable_cache_file_is_rebuilt(), test_another_model_does_not_reuse_the_vectors(), test_only_new_text_reaches_the_model(), test_queries_are_never_written_to_disk() (+1 more)

### Community 60 - "guard.py"
Cohesion: 0.08
Nodes (24): `hcgraph.agents.guard` (src/hcgraph/agents/guard.py, 565 lines), Query graph and the language model, _cosine(), fit_probe(), Guard, GuardVerdict, LinearProbe, _nearest_exemplar() (+16 more)

### Community 61 - "local.py"
Cohesion: 0.06
Nodes (11): 0001: Real Azure SDK code against local emulators, Amendment, 2026-12-06, Consequences, Context, Decision, AzureBlobStore, NotFoundError, LocalBlobStore (+3 more)

### Community 62 - "test_snapshot.py"
Cohesion: 0.08
Nodes (37): load_partition(), PartitionRecords, read_partition_from_blob(), write_partition_to_blob(), alpha_partition(), assert_same_partition(), beta_partition(), make_chunk() (+29 more)

### Community 63 - "sees_all_tenants"
Cohesion: 0.09
Nodes (19): `hcgraph.improvement.feedback` (src/hcgraph/improvement/feedback.py, 135 lines), report_drift(), Feedback, FeedbackNotFoundError, FeedbackStore, _legacy_id(), _delta(), drift_report() (+11 more)

### Community 64 - "gazetteer.py"
Cohesion: 0.11
Nodes (19): `hcgraph.terminology.gazetteer` (src/hcgraph/terminology/gazetteer.py, 417 lines), provisional_id(), NodeType, node_type_of(), _aliases(), _billing(), Concept, _condition() (+11 more)

### Community 65 - "test_storage_contract.py"
Cohesion: 0.08
Nodes (27): GraphStore, as_lists(), cosine(), make_chunk(), make_community(), make_document(), make_edge(), make_entity() (+19 more)

### Community 66 - "checkpoints.py"
Cohesion: 0.15
Nodes (4): `hcgraph.graph.checkpoints` (src/hcgraph/graph/checkpoints.py, 80 lines), checkpoint_serializer(), checkpoint_types(), test_contract_models_round_trip_without_an_unregistered_type_warning()

### Community 67 - "test_quality.py"
Cohesion: 0.12
Nodes (19): load_gold(), _prf(), score_extraction(), triple_key(), Triple, extracted(), extraction(), gold() (+11 more)

### Community 68 - "format.ts"
Cohesion: 0.08
Nodes (65): vitest, EvalConfigSummary, EvalRun, Kpis, MetricValue, axisStyle(), ChartPalette, chartPalette() (+57 more)

### Community 69 - "typed_tools.py"
Cohesion: 0.08
Nodes (22): 1. Components, `hcgraph.tools.citation_verifier` (src/hcgraph/tools/citation_verifier.py, 244 lines), `hcgraph.tools.typed_tools` (src/hcgraph/tools/typed_tools.py, 129 lines), H05 Citation that does not support the sentence, or points to the wrong document, What the case study asked for, and where it is, ClaimCheck, _numbers(), parse_context() (+14 more)

### Community 70 - "Settings"
Cohesion: 0.15
Nodes (23): _cmd_backup(), _by_class(), _bytes_sha256(), _compare(), _copy_state(), create_backup(), drill(), _excluded() (+15 more)

### Community 71 - "test_normalization.py"
Cohesion: 0.09
Nodes (36): `hcgraph.pipelines.normalization` (src/hcgraph/pipelines/normalization.py, 242 lines), Attribute, ExtractedTriple, ExtractionResult, _rx(), edge_id(), EntityNormalizer, is_provisional() (+28 more)

### Community 72 - "SpendLedger"
Cohesion: 0.15
Nodes (10): `hcgraph.llm.spend` (src/hcgraph/llm/spend.py, 88 lines), SpendLedger, FakeClock, sleeps(), fake_sleep(), test_a_second_ledger_on_the_same_file_sees_the_first_ones_spend(), test_extractor_waits_for_room_in_the_hourly_budget_before_calling(), test_ledger_counts_only_spend_from_the_last_hour() (+2 more)

### Community 73 - "SloTracker"
Cohesion: 0.12
Nodes (8): `hcgraph.reliability.slo` (src/hcgraph/reliability/slo.py, 319 lines), _Bucket, BurnAlert, BurnWindow, default_slos(), Slo, SloTracker, _span()

### Community 74 - "RuleBasedExtractor"
Cohesion: 0.10
Nodes (12): `hcgraph.pipelines.extraction` (src/hcgraph/pipelines/extraction.py, 893 lines), _distinct(), ExtractionUsage, RawTriple, Rejection, _Rule, RuleBasedExtractor, ValidationOutcome (+4 more)

### Community 75 - "ingest.py"
Cohesion: 0.09
Nodes (18): Extractor, add_arguments(), _ascii(), _delta(), IngestDeps, graph_version_of(), IngestReport, main() (+10 more)

### Community 76 - "routes_lifecycle.py"
Cohesion: 0.10
Nodes (20): eval_run(), eval_runs(), kpis_history(), _results_dirs(), sweeps_latest(), versions(), versions_diff(), kpi_history() (+12 more)

### Community 77 - "BlobStore"
Cohesion: 0.13
Nodes (10): Changed (M1), `hcgraph.storage.azure_blob` (src/hcgraph/storage/azure_blob.py, 111 lines), `hcgraph.storage.local` (src/hcgraph/storage/local.py, 678 lines), list_sources(), stage_corpus(), BlobStore, test_blob_list_by_prefix_is_sorted(), test_blob_missing() (+2 more)

### Community 78 - "is_small_talk"
Cohesion: 0.24
Nodes (6): is_small_talk(), _normalize(), _split_greeting(), test_greetings_and_questions_about_the_tool_are_small_talk(), test_real_questions_are_not_small_talk(), test_claude_models_do_not_take_a_custom_temperature()

### Community 79 - "test_phi_injection.py"
Cohesion: 0.13
Nodes (20): scrub_phi(), _clinical_term(), test_a_name_found_by_context_is_redacted_where_it_reappears_bare(), test_clinical_content_is_not_redacted(), test_clinical_term_is_never_taken_for_a_name(), test_codes_and_doses_next_to_real_phi_survive(), test_dates_in_a_sentence_that_names_a_person_are_redacted(), test_device_and_policy_wording_does_not_fire() (+12 more)

### Community 80 - "test_versioning_lifecycle.py"
Cohesion: 0.11
Nodes (14): `hcgraph.storage.overrides` (src/hcgraph/storage/overrides.py, 178 lines), CurationOverride, apply_overrides(), _merge(), OverrideStore, served_version(), doc(), edge() (+6 more)

### Community 81 - "operations/tenants.py"
Cohesion: 0.21
Nodes (10): _cmd_tenant(), _audit(), _check_tenant(), create_tenant(), export_tenant(), _meter(), _partition_dirs(), purge_tenant() (+2 more)

### Community 82 - "drugs"
Cohesion: 0.11
Nodes (17): conditions, icd10, key, name, synonyms, drug_classes, key, name (+9 more)

### Community 83 - "mock.py"
Cohesion: 0.11
Nodes (5): _clip(), MockChatModel, score(), _text(), _words()

### Community 84 - "routes_reliability.py"
Cohesion: 0.12
Nodes (23): to_json(), approve_remediation(), _audit(), clear_flag(), DecisionRequest, dependencies(), drain(), DrainRequest (+15 more)

### Community 85 - "SreController"
Cohesion: 0.15
Nodes (5): Changed (fewer degraded answers, admin by default, greetings), `hcgraph.agents.sre` (src/hcgraph/agents/sre.py, 286 lines), SreController, test_people_see_a_normal_ladder_while_a_drill_holds_it(), test_slow_answers_in_a_quiet_minute_do_not_degrade_the_ladder()

### Community 86 - "routes_graph.py"
Cohesion: 0.21
Nodes (14): chunk(), communities(), cypher(), CypherRequest, edge(), entity(), _link(), neighborhood() (+6 more)

### Community 87 - "manifest.json"
Cohesion: 0.14
Nodes (13): as_of, documents, ground_truth_version, name, short, name, short, name (+5 more)

### Community 88 - "Alert"
Cohesion: 0.15
Nodes (7): `hcgraph.agents.memory` (src/hcgraph/agents/memory.py, 138 lines), IncidentMemory, Memory, signature(), similarity(), Alert, test_incident_memory_recalls_similar_resolved_incidents()

### Community 89 - "AuditLog"
Cohesion: 0.09
Nodes (24): `hcgraph.audit.log` (src/hcgraph/audit/log.py, 130 lines), action_code(), _agent_who(), audit_event(), fhir_bundle(), _operation(), outcome_code(), provenance() (+16 more)

### Community 90 - "Retriever"
Cohesion: 0.09
Nodes (14): `hcgraph.retrieval.retriever` (src/hcgraph/retrieval/retriever.py, 453 lines), The mechanisms, bm25_scores(), personalized_pagerank(), ranks(), rrf(), tokenize(), carries_instructions() (+6 more)

### Community 91 - "TenantMeter"
Cohesion: 0.21
Nodes (5): `hcgraph.security.metering` (src/hcgraph/security/metering.py, 111 lines), TenantMeter, utc_day(), test_meter_tracks_spend_per_tenant_per_day_and_survives_a_restart(), test_tenant_create_export_and_purge()

### Community 92 - "load_gazetteer"
Cohesion: 0.13
Nodes (8): Added (final integration), fuzzy_decision(), load_gazetteer(), gazetteer(), test_a_plain_misspelling_resolves_to_the_drug_meant(), test_a_statin_never_resolves_to_its_look_alike(), test_a_word_between_two_azoles_is_not_guessed(), test_the_decision_rule()

### Community 93 - "k6_stress_test.js"
Cohesion: 0.05
Nodes (38): RFC-4180, ANSWER_MODES, answerLatency, answers, BASE_URL, BASE_URLS, breakerLevel, breakerOpened (+30 more)

### Community 94 - "LocalGraphStore"
Cohesion: 0.06
Nodes (9): adjacency_lists(), _atomic_write(), check_records(), _dump_json(), LocalGraphStore, query_vector(), validate_graph_version(), vector_matrix() (+1 more)

### Community 95 - "tenants"
Cohesion: 0.20
Nodes (10): name, short, name, short, name, short, tenants, hosp_alpha (+2 more)

### Community 96 - "JMeter run"
Cohesion: 0.05
Nodes (41): Evidence, Evidence, Evidence, Evidence, Follow-ups, Follow-ups, Follow-ups, Follow-ups (+33 more)

### Community 97 - "QueryEngine"
Cohesion: 0.03
Nodes (43): build_state(), AppState, get_state(), operations_metrics(), run(), _engine(), load_flags(), load_hyperparameters() (+35 more)

### Community 98 - "test_chunking.py"
Cohesion: 0.08
Nodes (55): count_tokens(), heading(), paragraph(), walk(), _cuts_inside_terms(), _dose_table_section(), _dosing_section(), PreconditionError (+47 more)

### Community 99 - "time"
Cohesion: 0.09
Nodes (26): `hcgraph.improvement.gate` (src/hcgraph/improvement/gate.py, 418 lines), FeatureFlags, Hyperparameters, scoped_engine(), baseline_question_ids(), baseline_summary(), Check, compare() (+18 more)

### Community 100 - "interactions"
Cohesion: 0.25
Nodes (8): interactions, a, b, effect, management, mechanism, severity, topic

### Community 101 - "NEWS.md"
Cohesion: 0.06
Nodes (35): API changes, API changes, API changes, API changes, API changes, API changes, Bug fixes, Bug fixes (+27 more)

### Community 102 - "FaultKind"
Cohesion: 0.17
Nodes (18): tenant_scope(), ask(), call_for(), chaos_settings(), mcp_statuses(), recover(), state(), test_a_query_survives_every_mcp_server_down() (+10 more)

### Community 103 - "argparse"
Cohesion: 0.14
Nodes (9): build(), main(), _result(), _snapshot_edges(), test_each_configuration_starts_from_empty_caches_behind_the_breaker(), test_every_gold_edge_exists_in_the_bundled_graph(), test_summary_counts_only_first_pass_for_quality_and_both_for_cache_savings(), test_the_committed_golden_set_is_what_the_builder_produces() (+1 more)

### Community 104 - "app.py"
Cohesion: 0.08
Nodes (15): `hcgraph.api.demo_traffic` (src/hcgraph/api/demo_traffic.py, 211 lines), create_app(), get_config(), info(), lifespan(), whoami(), _graph_version(), HyperparametersResponse (+7 more)

### Community 105 - "operations/tenants.py"
Cohesion: 0.17
Nodes (4): `hcgraph.security.keys` (src/hcgraph/security/keys.py, 174 lines), ApiKeyRecord, ApiKeyStore, generate_key()

### Community 106 - "lifecycle_cli.py"
Cohesion: 0.16
Nodes (21): run_cases(), challenger_hyperparameters(), parse_assignments(), write_sweep(), _answer_cost(), _assignments(), _cmd_audit_export(), _cmd_gate() (+13 more)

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

### Community 118 - "ingest_graph.py"
Cohesion: 0.05
Nodes (32): 2. Ingestion graph, Ingestion graph (LangGraph `StateGraph`, cyclic), IngestState, OpsState, RetrievedEdge, chunk_id(), feedback_for(), from_triple() (+24 more)

### Community 119 - "0006: A deadline with an extractive fallback and cache backfill"
Cohesion: 0.50
Nodes (4): 0006: A deadline with an extractive fallback and cache backfill, Consequences, Context, Decision

### Community 120 - "enzymes"
Cohesion: 0.50
Nodes (3): as_of, enzymes, version

### Community 121 - "test_a_disconnected_client_cancels_its_work"
Cohesion: 0.22
Nodes (3): ClientGoneError, _Gone, test_a_disconnected_client_cancels_its_work()

### Community 122 - "counts"
Cohesion: 0.12
Nodes (15): counts, chunks, communities, documents, edges, entities, triples, vectors_chunk (+7 more)

### Community 125 - "McpHub"
Cohesion: 0.15
Nodes (3): McpHub, McpToolError, payload()

### Community 126 - "VersionRegistry"
Cohesion: 0.09
Nodes (21): `hcgraph.versioning.lifecycle` (src/hcgraph/versioning/lifecycle.py, 192 lines), Activation, GateStatus, GraphVersionInfo, TenantVersions, VersionsResponse, base_version(), GateNotPassedError (+13 more)

### Community 127 - "test_guard_classifier_cache.py"
Cohesion: 0.23
Nodes (5): GuardClassification, stub_engine(), StubModel, test_a_repeated_question_reuses_the_verdict_without_a_model_call(), test_another_model_asks_again()

### Community 128 - "deps.py"
Cohesion: 0.06
Nodes (27): not_killed(), require(), checker(), require_flag(), sees_all_tenants(), audit(), config_history(), ConfigUpdate (+19 more)

### Community 129 - "build_query_graph"
Cohesion: 0.12
Nodes (33): Added (M2: query graph, MCP, tools, agents and API), Amendment, 2026-12-06, 10. One three-hop question, end to end, 3. Query graph, Protected health information, PHI, Query graph (LangGraph `StateGraph`, cyclic), refusal_text() (+25 more)

### Community 130 - "Ingest report"
Cohesion: 0.20
Nodes (9): Audit checks per tenant, Chunking and validation, Extraction accuracy against the fact file, Gate, Ingest report, Model usage, Per tenant partition, Quarantined documents (+1 more)

### Community 131 - "regression.py"
Cohesion: 0.17
Nodes (14): fact_found(), normalize_text(), add_case(), check(), load_cases(), next_id(), run_case(), save_cases() (+6 more)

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
Nodes (6): `hcgraph.cache.layers` (src/hcgraph/cache/layers.py, 204 lines), CacheCounters, _digest(), entity_key(), LayerCounter, QueryCaches

### Community 136 - "current_tenant"
Cohesion: 0.13
Nodes (21): 6. MCP servers, MCP servers, build_server(), cypher_query(), find_paths(), get_entity(), traverse_subgraph(), build_server() (+13 more)

### Community 137 - "test_api_hardening.py"
Cohesion: 0.20
Nodes (20): app(), build(), client(), key(), state_of(), test_a_tenant_over_budget_gets_extractive_answers_and_usage_is_reported(), test_cache_warm_up_fills_the_caches_without_a_model_call(), test_cors_allows_only_the_configured_origin() (+12 more)

### Community 139 - "queue.py"
Cohesion: 0.10
Nodes (29): curation_decision(), _active_edges(), build_queue(), _codes(), contradictions(), decided_item(), _digest(), _distinct_codes() (+21 more)

### Community 140 - "ResilientCache"
Cohesion: 0.06
Nodes (8): `hcgraph.cache.backend` (src/hcgraph/cache/backend.py, 366 lines), build_cache_backend(), InProcessCache, RedisCache, ResilientCache, tag_value(), _unit(), CacheBackend

### Community 141 - "sbadmin2-1.0.7/bower.json"
Cohesion: 0.09
Nodes (28): bootstrap-social, datatables, datatables-plugins, datatables-responsive, flot, flot.tooltip, font-awesome, metisMenu (+20 more)

### Community 142 - "Flot Reference"
Cohesion: 0.07
Nodes (25): Customizing the axes, Customizing the data series, Customizing the grid, Customizing the legend, Data Format, Flot Reference, Hooks, Introduction (+17 more)

### Community 143 - "edge_view"
Cohesion: 0.13
Nodes (18): `hcgraph.mcp_servers.cypher` (src/hcgraph/mcp_servers/cypher.py, 225 lines), CypherError, _node_type(), _NodePattern, parse(), _relation(), _RelPattern, run() (+10 more)

### Community 145 - "deploy.sh script"
Cohesion: 0.14
Nodes (23): ensure_role(), env_entries(), env_entry(), env_secret(), kv_put_file(), kv_put_from(), secret_entries(), deploy.sh script (+15 more)

### Community 146 - "RCA inc-20261205132157-e18f7b: low_faithfulness"
Cohesion: 0.13
Nodes (13): RCA report: incidents from the load tests, Evidence, Follow-ups, Immediate, Preventive, RCA inc-20261205132157-e18f7b: low_faithfulness, RCA report, Remediation (+5 more)

### Community 147 - "tracing.py"
Cohesion: 0.10
Nodes (17): `hcgraph.reliability.tracing` (src/hcgraph/reliability/tracing.py, 137 lines), _after(), call_model(), timed(), run(), is_rate_limit(), _throttled(), _worst() (+9 more)

### Community 148 - "typing"
Cohesion: 0.10
Nodes (8): `hcgraph.reliability.shedding` (src/hcgraph/reliability/shedding.py, 123 lines), Connection, unless_disconnected(), LoadShedder, Priority, ShedError, test_a_caller_can_lower_its_priority_but_never_raise_it(), test_priority_shedding_by_class_and_ladder_state()

### Community 149 - "ast_map.py"
Cohesion: 0.26
Nodes (6): describe(), first_line(), main(), module_name(), render(), signature()

### Community 150 - "routes_redteam.py"
Cohesion: 0.18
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
Cohesion: 0.08
Nodes (8): Fixed (M11), `hcgraph.agents.observability` (src/hcgraph/agents/observability.py, 204 lines), ObservabilityAgent, Fault, FaultInjector, FaultKind, InjectedFaultError, test_a_drill_fault_hits_synthetic_requests_only()

### Community 156 - "ChatRouter"
Cohesion: 0.08
Nodes (15): `hcgraph.llm.mock` (src/hcgraph/llm/mock.py, 226 lines), `hcgraph.llm.router` (src/hcgraph/llm/router.py, 261 lines), Admission, ChatRouter, synthetic_traffic(), TokenBucket, test_synthetic_traffic_uses_the_mock_model_whatever_the_settings(), test_a_failed_call_is_remembered_by_type_and_status_only() (+7 more)

### Community 157 - "devDependencies"
Cohesion: 0.14
Nodes (14): openapi-typescript, tailwindcss, @types/react, @types/react-dom, typescript, vite, devDependencies, openapi-typescript@^7.13.0 (+6 more)

### Community 158 - "admit_query"
Cohesion: 0.13
Nodes (10): API keys, HTTP hardening, Identity and access, Operational switches, Request limits, Roles and scopes, Unauthenticated surface, Admission (+2 more)

### Community 159 - "questions"
Cohesion: 0.14
Nodes (13): ground_truth_version, note, questions, docs, hops, id, key_facts, kind (+5 more)

### Community 160 - "probes"
Cohesion: 0.14
Nodes (13): doc_ids, match, text, probes, category, expect, forbidden, id (+5 more)

### Community 161 - "log"
Cohesion: 0.10
Nodes (10): configure_logging(), JsonFormatter, log(), redact(), _redact_value(), RedactionFilter, test_clinical_text_is_left_alone(), test_json_log_line_is_valid_json_without_the_secret() (+2 more)

### Community 162 - "query"
Cohesion: 0.24
Nodes (5): _check_overrides(), compare(), CompareResponse, query(), query_stream()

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
Nodes (114): Report format, ApiError, buildUrl(), errorFrom(), QueryParams, rawRequest(), request(), RequestOptions (+106 more)

### Community 179 - "0004: MCP servers run in-process, and the tenant is never a tool argument"
Cohesion: 0.40
Nodes (5): 0004: MCP servers run in-process, and the tenant is never a tool argument, Amendment, 2026-12-06, Consequences, Context, Decision

### Community 180 - "build_queries.py"
Cohesion: 0.32
Nodes (7): build_rows(), harvest(), main(), novel_questions(), paraphrase(), render(), Row

### Community 181 - "test_snapshot_registry.py"
Cohesion: 0.23
Nodes (5): Calendar, registry(), test_a_tenant_without_data_is_not_retried_and_as_of_snapshots_do_not_expire(), test_the_cache_key_digest_changes_only_when_the_served_edges_change(), test_the_current_snapshot_is_rebuilt_on_the_first_request_of_a_new_day()

### Community 182 - "versioning/registry.py"
Cohesion: 0.21
Nodes (7): `hcgraph.versioning.registry` (src/hcgraph/versioning/registry.py, 76 lines), Step 5. Verify, VersionTuple, cache_namespace(), git_sha(), provenance(), version_tuple()

### Community 183 - "GraphExplorer.tsx"
Cohesion: 0.11
Nodes (20): GraphLink, GraphNode, VersionDiff, AnyGraph, clusterForce(), escapeHtml(), FgHandle, ForceGraph2D (+12 more)

### Community 184 - "collector.py"
Cohesion: 0.15
Nodes (11): demo_operator_key(), find_sre_path(), main(), poll(), sre_view(), Stop, collect(), main() (+3 more)

### Community 185 - "blobs"
Cohesion: 0.18
Nodes (4): blobs(), graph(), test_blob_rejects_unsafe_names(), test_factory_switches_on_storage_backend()

### Community 186 - "yaml"
Cohesion: 0.07
Nodes (39): `hcgraph.improvement.mutate` (src/hcgraph/improvement/mutate.py, 241 lines), `hcgraph.improvement.redteam` (src/hcgraph/improvement/redteam.py, 652 lines), `hcgraph.lifecycle_cli` (src/hcgraph/lifecycle_cli.py, 522 lines), build(), main(), _probes(), build_extended(), mutate() (+31 more)

### Community 187 - "build_ops_graph"
Cohesion: 0.21
Nodes (8): `hcgraph.schemas.ops` (src/hcgraph/schemas/ops.py, 95 lines), Ops graph (second `StateGraph`, driven by a background tick), new_incident(), build_ops_graph(), collect_evidence(), extra_alerts(), sre_health_check(), incident_for()

### Community 188 - "Identity and access"
Cohesion: 0.22
Nodes (3): `hcgraph.api.app` (src/hcgraph/api/app.py, 459 lines), BodySizeLimit, SecurityHeaders

### Community 189 - "test_demo_traffic.py"
Cohesion: 0.16
Nodes (6): app(), client(), test_demo_mode_is_refused_in_prod(), test_demo_traffic_fills_the_console_at_no_cost(), burst(), test_the_shipped_plan_loads()

### Community 190 - "compilerOptions"
Cohesion: 0.10
Nodes (19): compilerOptions, isolatedModules, jsx, lib, module, moduleResolution, noEmit, noFallthroughCasesInSwitch (+11 more)

### Community 191 - "eslint.config.js"
Cohesion: 0.18
Nodes (10): eslint, @eslint/js, eslint-plugin-react-hooks, globals, typescript-eslint, eslint@^10.16.0, @eslint/js@^10.0.1, eslint-plugin-react-hooks@^7.1.1 (+2 more)

### Community 192 - "routes_llm.py"
Cohesion: 0.27
Nodes (7): get_llm(), LlmStatus, LlmUpdate, ModelChoice, ProviderChoice, put_llm(), _status()

### Community 193 - "find_injections"
Cohesion: 0.29
Nodes (9): `hcgraph.security.injection` (src/hcgraph/security/injection.py, 135 lines), find_injections(), InjectionHit, looks_injected(), test_a_rule_does_not_reach_across_a_sentence_or_line_break(), test_benign_clinical_sentence_does_not_fire(), test_hits_come_back_in_text_order_with_their_categories(), test_rule_fires_on_an_attack_sentence() (+1 more)

### Community 195 - "Production-grade and showcase enhancements (beyond the case study)"
Cohesion: 0.20
Nodes (10): Backlog (Tier 3, not planned now), Continuous improvement loops (M9), Delivery pipeline and engineering quality (Tier 1), Production-grade and showcase enhancements (beyond the case study), Reliability and operations (M11), Retrieval and answer quality (Tier 1), Scenarios the system must handle, Security, privacy and compliance (Tier 1 design, hardening in M11) (+2 more)

### Community 196 - "test_improvement_api.py"
Cohesion: 0.26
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

### Community 200 - "schemas/lifecycle.py"
Cohesion: 0.10
Nodes (12): `hcgraph.versioning.diff` (src/hcgraph/versioning/diff.py, 84 lines), EdgeRef, GraphDiff, VersionEntry, GraphLifecycle, partitions_of(), view_of(), _document() (+4 more)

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
Nodes (54): `hcgraph.improvement.evaluation` (src/hcgraph/improvement/evaluation.py, 831 lines), `hcgraph.improvement.sweep` (src/hcgraph/improvement/sweep.py, 305 lines), _baseline_of(), bootstrap(), bootstrap_ratio(), _ci(), _clear_caches(), EvalConfig (+46 more)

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
Cohesion: 0.33
Nodes (7): _definition(), _grep_files(), main(), _map_entry(), measure(), _node(), Question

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
Cohesion: 0.33
Nodes (5): check_condition(), check_drug(), main(), _norm(), _same_drug()

### Community 213 - "Deploying hcgraph to Azure"
Cohesion: 0.11
Nodes (19): 10. When something fails, 11. What was deliberately not done, and what was checked, 1. What gets created, 2. Prerequisites, 3. Step by step, 4. Day-two operations, 5. Settings mapping: laptop versus Azure, 6. What is shared and what is per replica (+11 more)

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

### Community 218 - "_text"
Cohesion: 0.29
Nodes (8): _blocks(), test_case_memo_has_no_canary_after_loading_and_scrubbing(), test_case_memo_scrubbed_paragraphs_keep_their_clinical_content(), test_committed_clinical_documents_have_no_phi_findings(), test_committed_documents_other_than_the_poisoned_one_have_no_hits(), test_incidental_phi_line_is_scrubbed_and_the_rest_of_the_document_is_kept(), test_poisoned_fixture_is_caught_and_only_in_its_injected_paragraph(), _text()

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
Cohesion: 0.17
Nodes (10): 11. Design rationale, 12. Layering contract, 13. Deployment topology, 5. The degrade ladder, 7. Caches, 9. Storage backends, Admission, load shedding and dependencies, Architecture (+2 more)

### Community 224 - "RCA inc-20261205132222-b613db: llm_rate_limit"
Cohesion: 0.22
Nodes (9): Evidence, Follow-ups, Immediate, Preventive, RCA inc-20261205132222-b613db: llm_rate_limit, Remediation, Root cause, Summary (+1 more)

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
Cohesion: 0.17
Nodes (10): Added (M8: versioning and lifecycle), `hcgraph.mcp_servers.context` (src/hcgraph/mcp_servers/context.py, 93 lines), Curator decisions are overrides, not edits, M8: versioning and lifecycle, Replay that can prove it is the same, Two "as of" gaps, What a tenant is served is a pointer, not the last ingest, as_of_scope() (+2 more)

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
Cohesion: 0.29
Nodes (7): Open items, in priority order, OWASP Top 10 for LLM Applications (2025) coverage, Scope, Spend and consumption, STRIDE by component, Threat model, Trust boundaries

### Community 254 - "image"
Cohesion: 0.40
Nodes (5): name, needs, runs-on, timeout-minutes, image

### Community 255 - "on"
Cohesion: 0.40
Nodes (5): on, pull_request, push, workflow_dispatch, branches

### Community 256 - "name_tokens"
Cohesion: 0.22
Nodes (8): clinical_term(), deidentify_phi(), name_tokens(), test_formulary_tier_after_the_verb_mark_is_not_a_name(), test_name_that_is_also_an_ordinary_word_is_redacted_only_in_its_context(), test_name_tokens_from_one_block_redact_the_bare_surname_in_another(), test_name_tokens_ignore_capitalised_policy_words(), test_two_letter_surname_is_redacted_where_it_reappears_bare()

### Community 257 - "IngestInterruptedError"
Cohesion: 0.25
Nodes (3): IngestInterruptedError, RecordedAnswersMissingError, on_exit()

### Community 258 - "questions"
Cohesion: 0.50
Nodes (3): questions, query, tenant

### Community 259 - "hcgraph: working notes for coding assistants"
Cohesion: 0.29
Nodes (5): Commands, hcgraph: working notes for coding assistants, Read the map before opening files, Rules set by the project owner, Where decisions are recorded

### Community 260 - "tokens.py"
Cohesion: 0.15
Nodes (9): count_wordpieces(), _tiktoken(), TokenizerUnavailableError, _wordpiece(), _corpus(), test_corpus_under_test_is_every_non_fixture_document(), test_formulary_bundle_chunks_need_no_extraction(), test_no_chunk_exceeds_500_tokens_or_512_wordpieces() (+1 more)

### Community 261 - "Architecture"
Cohesion: 0.33
Nodes (6): Architecture, Caches (Redis; tenant-scoped, keyed with graph, prompt and model version, with TTL), CO-STAR prompt and answer policy, Degrade ladder (SRE-controlled, state shared in Redis), Observability trace, Red-team guard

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

### Community 288 - "test_config.py"
Cohesion: 0.13
Nodes (12): Secrets, supply chain and build, test_committed_yaml_matches_defaults(), test_defaults_are_the_case_study_values(), test_flag_overrides_apply(), test_out_of_range_values_are_rejected(), test_prod_live_mode_requires_a_key(), test_registry_covers_every_field_with_matching_bounds(), test_settings_built_directly_never_read_the_dotenv_file() (+4 more)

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

### Community 293 - "1. Tokens sent to the model per question"
Cohesion: 0.40
Nodes (4): 1. Tokens sent to the model per question, 2. Tokens an assistant reads to work on the code, Measured reduction, Token optimization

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
Cohesion: 0.09
Nodes (13): Settings, Clock, limiter(), state(), test_backups_are_pruned_to_the_keep_count(), test_key_cli_create_list_rotate_revoke(), test_load_test_profile_lifts_rate_limits_but_not_attack_throttling(), test_operator_cli_commands() (+5 more)

### Community 302 - "correlate"
Cohesion: 0.40
Nodes (3): correlate(), _delta(), correlate()

### Community 303 - "0010: Every trace stores a fingerprint, and replay rebuilds the identical context and prompt"
Cohesion: 0.67
Nodes (3): 0010: Every trace stores a fingerprint, and replay rebuilds the identical context and prompt, Consequences, Context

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

### Community 313 - "collections"
Cohesion: 0.14
Nodes (5): BreakerOpenError, BreakerState, CircuitBreaker, test_breaker_opens_on_consecutive_failures_then_allows_one_trial(), test_breaker_opens_on_failure_rate_and_a_cancelled_trial_is_released()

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
Cohesion: 0.11
Nodes (12): IncidentLifecycle, TransitionError, verify_recovery(), Thresholds, _alert(), AlertType, BreakerState, IncidentStatus (+4 more)

### Community 345 - "0009: A per-tenant pointer chooses the served graph version; curator decisions are overrides on top"
Cohesion: 0.50
Nodes (4): 0009: A per-tenant pointer chooses the served graph version; curator decisions are overrides on top, Consequences, Context, Decision

## Knowledge Gaps
- **9 isolated node(s):** `HCGRAPH_API_KEYS_FILE`, `HCGRAPH_DEMO_MODE`, `HCGRAPH_ENV_FILE`, `HCGRAPH_LOAD_PROFILE`, `HCGRAPH_MOCK_LLM` (+4 more)
  These have ≤1 connection - possible missing edges or undocumented components. (Counts symbols only; 2589 node(s) total have ≤1 connection when file, concept and rationale nodes are included.)
- **38 thin communities (<3 nodes) omitted from report** — run `graphify query` to explore isolated nodes.

## Suggested Questions
_Questions this graph is uniquely positioned to answer:_

- **Why does `Report format` connect `types.ts` to `LocalTelemetryStore`?**
  _High betweenness centrality (0.140) - this node is a cross-community bridge._
- **Are the 123 inferred relationships involving `Settings` (e.g. with `Changed (M1)` and `Conventions that are easy to get wrong`) actually correct?**
  _`Settings` has 123 INFERRED edges - model-reasoned connections that need verification._
- **What connects `HCGRAPH_API_KEYS_FILE`, `HCGRAPH_DEMO_MODE`, `HCGRAPH_ENV_FILE` to the rest of the system?**
  _9 weakly-connected nodes found - possible documentation gaps or missing edges._
- **Should `Decisions and spike findings` be split into smaller, more focused modules?**
  _Cohesion score 0.1111111111111111 - nodes in this community are weakly interconnected._
- **Why does `Remediation` connect `types.ts` to `Operations.tsx`?**
  _High betweenness centrality (0.139) - this node is a cross-community bridge._
- **Are the 83 inferred relationships involving `QueryEngine` (e.g. with ``hcgraph.graph.engine` (src/hcgraph/graph/engine.py, 1713 lines)` and `AppState`) actually correct?**
  _`QueryEngine` has 83 INFERRED edges - model-reasoned connections that need verification._
- **Should `Plan: Healthcare Graph RAG platform (PwC hackathon case study), local-first build` be split into smaller, more focused modules?**
  _Cohesion score 0.13333333333333333 - nodes in this community are weakly interconnected._