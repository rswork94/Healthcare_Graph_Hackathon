# Graph Report - Hackathon  (2026-12-06)

## Corpus Check
- 463 files · ~701,095 words
- Verdict: corpus is large enough that graph structure adds value.
- Unclassified: 65 file(s) not represented in the graph (top: .less 17, .scss 14, .jsonl 9)

## Summary
- 7325 nodes · 20071 edges · 349 communities (298 shown, 51 thin omitted)
- Extraction: 89% EXTRACTED · 11% INFERRED · 0% AMBIGUOUS · INFERRED: 2189 edges (avg confidence: 0.91)
- Token cost: 0 input · 0 output

## Graph Freshness
- Built from commit: `fac78ec9`
- Run `git rev-parse HEAD` and compare to check if the graph is stale.
- Run `graphify update .` after code changes (no API cost).

## Community Hubs (Navigation)
- Decisions and spike findings
- Plan: Healthcare Graph RAG platform (PwC hackathon case study), local-first build
- engine.py
- schemas/__init__.py
- Operations.tsx
- loaders.py
- s03_mcp.py
- find_phi
- test_loaders.py
- router.py
- ci.yml
- s02_langgraph.py
- .start
- AnswerDraft
- pathlib
- pytest
- Plot
- json
- test_api.py
- test_ingest.py
- Chunk
- get_settings
- costar.py
- Plot
- Codebase map
- test_api_routes.py
- excanvas.js
- Rollups
- isolated_settings
- hooks
- test_citation_verifier.py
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
- yaml
- test_answer_streaming.py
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
- ._compile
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
- s04_storage.py
- ResilientCache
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
- gate.py
- interactions
- NEWS.md
- FaultKind
- test_evaluation.py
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
- test_a_disconnected_client_cancels_its_work
- counts
- payload
- VersionRegistry
- test_guard_classifier_cache.py
- app.py
- build_query_graph
- Ingest report
- yaml
- 0005: Everything that can change an answer carries a version
- 0007: One partition per tenant, and the shared library is one more partition
- 0008: The model's extraction answers are recorded and committed
- QueryCaches
- current_tenant
- test_api_hardening.py
- queue.py
- RedisCache
- sbadmin2-1.0.7/bower.json
- Flot Reference
- edge_view
- InProcessCache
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
- ChatRouter
- devDependencies
- test_improvement_units.py
- questions
- probes
- PHI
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
- Any
- GraphExplorer.tsx
- json
- main
- mutate.py
- s01_embeddings_hnsw.py
- Identity and access
- compilerOptions
- eslint.config.js
- test_query_state_cycles_and_appends_trace
- test_audit.py
- test_engine_operations.py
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
- extractive_answer
- cases
- js/excanvas.min.js
- System card: hcgraph 0.1.0
- _run_one
- git_sha
- SseParser
- runbooks/README.md
- steps
- hcgraph: Autonomous Healthcare Graph RAG
- CacheCounters
- metisMenu/.bower.json
- TenantRegistry
- serve_replicas.sh
- hcgraph web console
- Architecture
- synthetic_traffic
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
- random
- operations_metrics
- questions
- _digest
- TokenizerUnavailableError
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
- structured_triples
- [Bootstrap](http://getbootstrap.com)
- test_settings_built_directly_never_read_the_dotenv_file
- jquery-ui.min.js
- font-awesome/bower.json
- metisMenu [![Build Status](https://secure.travis-ci.org/onokumus/metisMenu.png?branch=master)](https://travis-ci.org/onokumus/metisMenu)
- ._register_remediations
- test_key_cli_create_list_rotate_revoke
- M1: corpus and ingestion graph
- flot/package.json
- init
- init
- jquery.flot.categories.js
- Clock
- leaks_prompt
- normalize
- 0011: One breaker and pool per dependency, SLO burn rates feed the SRE agent, risky remediation needs a human
- 0012: A selectable Claude model, an OpenRouter or Anthropic key, and answers streamed as they are written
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
- Stop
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
- test_factory_passes_explicit_endpoint_and_drops_temperature

## God Nodes (most connected - your core abstractions)
1. `Settings` - 172 edges
2. `QueryEngine` - 168 edges
3. `Codebase map` - 122 edges
4. `Record` - 102 edges
5. `Gazetteer` - 100 edges
6. `State` - 88 edges
7. `get_settings()` - 86 edges
8. `cx()` - 78 edges
9. `GraphSnapshot` - 69 edges
10. `Icon()` - 66 edges

## Surprising Connections (you probably didn't know these)
- `Spike 5: Claude Opus 5.5 and Sonnet 5.5 (`spikes/s05_llm.py`)` --references--> `Settings`  [INFERRED]
  docs/DECISIONS.md → src/hcgraph/config.py
- `Step 7. Turn on live answers (optional, costs money)` --references--> `Settings`  [INFERRED]
  docs/DEPLOY_AZURE.md → src/hcgraph/config.py
- `Rules these scripts keep` --references--> `Settings`  [INFERRED]
  infra/azure/README.md → src/hcgraph/config.py
- `Rules set by the project owner` --references--> `get_settings()`  [INFERRED]
  CLAUDE.md → src/hcgraph/config.py
- ``hcgraph.config` (src/hcgraph/config.py, 468 lines)` --references--> `get_settings()`  [INFERRED]
  docs/CODEBASE_MAP.md → src/hcgraph/config.py

## Import Cycles
- None detected.

## Communities (349 total, 51 thin omitted)

### Community 0 - "Decisions and spike findings"
Cohesion: 0.14
Nodes (14): Decisions and spike findings, Environment notes, Final integration: the 1,000-VU load test, Gate result, M2: query graph, MCP, tools and caches, Model selection, provider and streamed answers (2026-12-06), One process is CPU-bound, Replicas, as in the deployment (+6 more)

### Community 1 - "Plan: Healthcare Graph RAG platform (PwC hackathon case study), local-first build"
Cohesion: 0.09
Nodes (20): Commands, hcgraph: working notes for coding assistants, Read the map before opening files, Rules set by the project owner, Where decisions are recorded, Changes in revision 2, Changes in revision 3, Choices I made (tell me if you want any changed) (+12 more)

### Community 2 - "engine.py"
Cohesion: 0.03
Nodes (40): `hcgraph.reliability.dependency` (src/hcgraph/reliability/dependency.py, 390 lines), new_incident(), _retention_loop(), build_cache_backend(), _canaries(), _tenant_names(), incident_for(), configure_logging() (+32 more)

### Community 3 - "schemas/__init__.py"
Cohesion: 0.05
Nodes (38): _alert(), add_stage_ms(), IngestState, OpsState, RetrievedEdge, AnswerMode, CitationKind, EvidenceHop (+30 more)

### Community 4 - "Operations.tsx"
Cohesion: 0.11
Nodes (96): describeError(), isApiError(), AuditEntry, CurationItem, FeedbackItem, GraphVersion, HyperparameterSpec, ReportSection (+88 more)

### Community 5 - "loaders.py"
Cohesion: 0.08
Nodes (28): `hcgraph.pipelines.loaders` (src/hcgraph/pipelines/loaders.py, 792 lines), blocks_to_markdown(), normalize_ws(), load_documents(), _date(), _assemble_pdf(), furniture_key(), is_furniture() (+20 more)

### Community 6 - "s03_mcp.py"
Cohesion: 0.14
Nodes (10): build_server(), lookup_rxnorm(), free_port(), in_process(), as_tenant(), main(), over_http(), over_stdio() (+2 more)

### Community 7 - "find_phi"
Cohesion: 0.09
Nodes (18): `hcgraph.security.phi` (src/hcgraph/security/phi.py, 578 lines), _contextual_names(), _digits(), find_phi(), add(), is_number(), _name_tokens_ok(), PhiFinding (+10 more)

### Community 8 - "test_loaders.py"
Cohesion: 0.06
Nodes (53): BlockKind, StructuredFact, fact(), DocumentFormat, _bundle(), _bytes(), _corrupt_cases(), _facts() (+45 more)

### Community 9 - "router.py"
Cohesion: 0.11
Nodes (18): Conventions that are easy to get wrong, `hcgraph.llm.capabilities` (src/hcgraph/llm/capabilities.py, 121 lines), `hcgraph.llm.factory` (src/hcgraph/llm/factory.py, 190 lines), applied_temperature(), capabilities(), estimate_cost_usd(), ModelCapabilities, build_chat_model() (+10 more)

### Community 10 - "ci.yml"
Cohesion: 0.13
Nodes (14): concurrency, cancel-in-progress, group, env, HCGRAPH_ENV_FILE, HCGRAPH_MOCK_LLM, jobs, python (+6 more)

### Community 11 - "s02_langgraph.py"
Cohesion: 0.15
Nodes (10): approval(), build_cyclic(), build_linear(), main(), overhead(), reason(), retrieve(), route() (+2 more)

### Community 12 - ".start"
Cohesion: 0.08
Nodes (9): H08 A poisoned or tampered document changes answers, enabled(), test_as_of_answers_use_the_formulary_in_force_then(), run(), engine(), app(), engine(), test_rca_recalls_a_similar_resolved_incident() (+1 more)

### Community 13 - "AnswerDraft"
Cohesion: 0.15
Nodes (11): `hcgraph.graph.drafts` (src/hcgraph/graph/drafts.py, 104 lines), AnswerDraft, chunk_text(), chunk(), plain(), test_a_draft_that_quotes_the_system_prompt_is_withheld(), test_a_new_model_message_starts_a_new_attempt(), test_an_identifier_is_never_shown_half_written() (+3 more)

### Community 14 - "pathlib"
Cohesion: 0.04
Nodes (42): main(), ExtractedTriple, Extraction, build_state(), FeatureFlags, Hyperparameters, HyperparameterSpec, load_flags() (+34 more)

### Community 15 - "pytest"
Cohesion: 0.14
Nodes (15): Tenant isolation, test_a_tenant_snapshot_is_shared_plus_its_own_and_nothing_else(), test_blob_missing(), test_cost_estimate_uses_cache_read_price(), test_factory_refuses_in_mock_mode(), test_factory_refuses_without_a_key(), test_unknown_model_is_an_error(), _provenance() (+7 more)

### Community 16 - "Plot"
Cohesion: 0.06
Nodes (53): floorInBase(), Canvas(), Plot(), adjustLayoutForThingsStickingOut(), allAxes(), allocateAxisBoxFirstPhase(), allocateAxisBoxSecondPhase(), axisNumber() (+45 more)

### Community 17 - "json"
Cohesion: 0.09
Nodes (54): assign_splits(), Builder, choose(), h(), main(), management(), measures(), render() (+46 more)

### Community 18 - "test_api.py"
Cohesion: 0.12
Nodes (17): API, authentication and the console, create_app(), get_config(), app(), client(), _key(), test_api_requires_a_key(), test_bearer_header_is_accepted() (+9 more)

### Community 19 - "test_ingest.py"
Cohesion: 0.06
Nodes (48): `hcgraph.pipelines.ingest` (src/hcgraph/pipelines/ingest.py, 949 lines), Corpus, ingest and the graph, drop_threads(), other_threads(), sqlite_checkpointer(), _ascii(), _delta(), IngestInterruptedError (+40 more)

### Community 20 - "Chunk"
Cohesion: 0.09
Nodes (22): ExtractionCache, LlmExtractor, choose_extractor(), Chunk, answer(), ApiError, make_chunk(), ReadTimeout (+14 more)

### Community 21 - "get_settings"
Cohesion: 0.09
Nodes (29): build_parser(), _cmd_audit(), _cmd_chaos_rca(), run(), _cmd_eval(), progress(), run(), _cmd_ingest() (+21 more)

### Community 22 - "costar.py"
Cohesion: 0.07
Nodes (22): `hcgraph.prompts` (src/hcgraph/prompts.py, 70 lines), main(), build_system_message(), costar_prompt(), CostarPrompt, _load(), prompt_sha256(), sanitize_evidence() (+14 more)

### Community 23 - "Plot"
Cohesion: 0.06
Nodes (53): Canvas(), floorInBase(), Plot(), adjustLayoutForThingsStickingOut(), allAxes(), allocateAxisBoxFirstPhase(), allocateAxisBoxSecondPhase(), axisNumber() (+45 more)

### Community 24 - "Codebase map"
Cohesion: 0.03
Nodes (71): Codebase map, `hcgraph.agents.lifecycle` (src/hcgraph/agents/lifecycle.py, 159 lines), `hcgraph.api.deps` (src/hcgraph/api/deps.py, 154 lines), `hcgraph.api.routes_admin` (src/hcgraph/api/routes_admin.py, 161 lines), `hcgraph.api.routes_graph` (src/hcgraph/api/routes_graph.py, 249 lines), `hcgraph.api.routes_improvement` (src/hcgraph/api/routes_improvement.py, 203 lines), `hcgraph.api.routes_lifecycle` (src/hcgraph/api/routes_lifecycle.py, 174 lines), `hcgraph.api.routes_llm` (src/hcgraph/api/routes_llm.py, 115 lines) (+63 more)

### Community 25 - "test_api_routes.py"
Cohesion: 0.19
Nodes (17): Secrets, supply chain and build, Spend and consumption, STRIDE by component, Telemetry, audit and operations, app(), client(), key(), _rpc() (+9 more)

### Community 26 - "excanvas.js"
Cohesion: 0.07
Nodes (23): addNamespace(), addNamespacesAndStylesheet(), appendFill(), appendStroke(), assertImageIsValid(), CanvasGradient_(), CanvasPattern_(), CanvasRenderingContext2D_() (+15 more)

### Community 27 - "Rollups"
Cohesion: 0.15
Nodes (6): Fixed (integrating M8, M9 and M11), `hcgraph.storage.telemetry` (src/hcgraph/storage/telemetry.py, 497 lines), _Bucket, percentile(), _Reservoir, Rollups

### Community 29 - "hooks"
Cohesion: 0.13
Nodes (14): default_install_hook_types, default_stages, entry, exclude, files, id, language, name (+6 more)

### Community 30 - "test_citation_verifier.py"
Cohesion: 0.31
Nodes (5): gazetteer(), test_a_cited_supported_answer_scores_one(), test_an_uncited_or_unsupported_sentence_is_removed_and_scored(), test_headings_and_absence_statements_are_not_claims(), test_sentences_split_after_closing_markup_and_after_a_citation()

### Community 31 - "keys"
Cohesion: 0.18
Nodes (10): keys, created_at, hospital_tenant_id, key_hash, key_id, label, rate_limit_per_minute, revoked_at (+2 more)

### Community 32 - "test_query_graph.py"
Cohesion: 0.10
Nodes (27): H01 Wrong dose, threshold or interval in an answer, H02 An interaction, contraindication or condition is missing from an answer, H03 Answer based on another hospital's formulary or rules, H07 Disclosure of patient-identifiable information, H09 A degraded (extractive) answer is read as complete, H10 The service is unavailable or slow when staff rely on it, H11 A cached answer is served after the source changed, H12 An ambiguous or misspelled drug name resolves to the wrong drug (+19 more)

### Community 33 - "Icon"
Cohesion: 0.07
Nodes (74): react, react-dom, Admin, App(), Brand(), Centered(), ConnectScreen(), DagView (+66 more)

### Community 34 - "costar.v1.md"
Cohesion: 0.25
Nodes (7): A (Audience), C (Context), O (Objective), R (Response), Request context, S (Style), T (Tone)

### Community 35 - "test_communities.py"
Cohesion: 0.11
Nodes (23): build_communities(), community_id(), membership(), _partition(), summarize(), _undirected(), clique(), _community_rows() (+15 more)

### Community 36 - "summarize.py"
Cohesion: 0.20
Nodes (13): build_summary(), display_path(), ladder_order(), main(), mode_of(), percentile(), read_jmeter(), read_jmeter_statistics() (+5 more)

### Community 37 - "extraction.v1.md"
Cohesion: 0.40
Nodes (4): Node types, Output, Relation types, Rules

### Community 38 - "Changelog"
Cohesion: 0.08
Nodes (25): Added (M0: foundations and spikes), Added (M11: operations and security hardening), Added (M1: corpus and ingestion graph), Added (M3: red team, guard and chaos RCA), Added (M4: evaluation and KPIs), Added (M5 and M10: web console), Added (M6: load tests), Added (M7: documentation and deployment artifacts) (+17 more)

### Community 40 - "Block"
Cohesion: 0.08
Nodes (13): `hcgraph.pipelines.chunking` (src/hcgraph/pipelines/chunking.py, 661 lines), Block, markdown_to_blocks(), table_to_text(), ChunkDraft, EntityAwareSemanticSplitter, emit(), flush() (+5 more)

### Community 41 - "test_reliability.py"
Cohesion: 0.10
Nodes (6): `hcgraph.reliability.singleflight` (src/hcgraph/reliability/singleflight.py, 89 lines), SingleFlight, test_a_follower_does_the_work_when_the_leaders_client_goes_away(), slow(), test_lead_wait_finish_for_multi_step_work(), test_single_flight_runs_the_work_once_for_concurrent_callers()

### Community 43 - "State"
Cohesion: 0.18
Nodes (12): chaos_status(), incident(), incidents(), kpis(), mcp_inventory(), _report(), sre(), sre_override() (+4 more)

### Community 44 - "DagView.tsx"
Cohesion: 0.07
Nodes (50): LlmChange, CompareResponse, DagEdge, DagGraph, EvidenceHop, LlmStatus, ReplayResponse, TraceEvent (+42 more)

### Community 50 - "writers.py"
Cohesion: 0.11
Nodes (5): _column_widths(), _stabilize_zip(), _styles(), write_docx(), write_pdf()

### Community 51 - "yaml"
Cohesion: 0.23
Nodes (14): _cmd_redteam(), run(), document_tenants(), load_benign(), load_extended(), load_holdout(), phi_registry(), render_extended_markdown() (+6 more)

### Community 52 - "test_answer_streaming.py"
Cohesion: 0.25
Nodes (10): app(), client(), headers(), make_app(), stream(), test_a_malformed_key_or_unknown_model_is_refused_without_echo(), test_an_admin_sets_the_model_and_key_and_the_key_never_comes_back(), test_any_role_reads_the_model_but_only_an_admin_changes_it() (+2 more)

### Community 54 - "rca.py"
Cohesion: 0.10
Nodes (22): `hcgraph.agents.rca` (src/hcgraph/agents/rca.py, 383 lines), `hcgraph.schemas.ops` (src/hcgraph/schemas/ops.py, 95 lines), Ops graph (second `StateGraph`, driven by a background tick), correlate(), _delta(), elapsed_ms(), _event_kinds(), Evidence (+14 more)

### Community 55 - "CosmosGraphStore"
Cohesion: 0.05
Nodes (16): `hcgraph.storage.cosmos` (src/hcgraph/storage/cosmos.py, 521 lines), 1. What gets created, EmbeddingLevel, CosmosGraphStore, delete(), read(), embedding_field(), _envelope() (+8 more)

### Community 56 - "LlmExtractor"
Cohesion: 0.14
Nodes (34): feedback_for(), from_triple(), Rejection, _squash(), to_triple(), validate_triples(), grounded(), validate_step() (+26 more)

### Community 57 - "_gazetteer"
Cohesion: 0.07
Nodes (32): split_sentences(), _corpus(), _flat(), _gazetteer(), _lead_in(), _overlaps(), Placed, _placed() (+24 more)

### Community 58 - "sources.tsx"
Cohesion: 0.06
Nodes (64): getApiKey(), api, Citation, CypherResult, QueryResponse, TraceDetail, AskTheGraph(), AnswerText() (+56 more)

### Community 59 - "CachedEmbeddings"
Cohesion: 0.09
Nodes (9): CachedEmbeddings, FastEmbedEmbeddings, HashEmbeddings, Counting, test_an_unreadable_cache_file_is_rebuilt(), test_another_model_does_not_reuse_the_vectors(), test_only_new_text_reaches_the_model(), test_queries_are_never_written_to_disk() (+1 more)

### Community 60 - "SemanticLayer"
Cohesion: 0.13
Nodes (7): `hcgraph.agents.guard` (src/hcgraph/agents/guard.py, 565 lines), fit_probe(), GuardVerdict, LinearProbe, SemanticLayer, test_semantic_layer_from_a_bank(), test_the_probe_separates_two_clusters()

### Community 61 - "local.py"
Cohesion: 0.05
Nodes (21): 0001: Real Azure SDK code against local emulators, Amendment, 2026-12-06, Consequences, Context, Decision, 10. When something fails, 11. What was deliberately not done, and what was checked, 2. Prerequisites (+13 more)

### Community 62 - "test_snapshot.py"
Cohesion: 0.08
Nodes (37): load_partition(), load_snapshot(), PartitionRecords, read_partition_from_blob(), write_partition_to_blob(), alpha_partition(), assert_same_partition(), beta_partition() (+29 more)

### Community 63 - "sees_all_tenants"
Cohesion: 0.05
Nodes (31): `hcgraph.improvement.feedback` (src/hcgraph/improvement/feedback.py, 135 lines), sees_all_tenants(), audit_export(), curation_queue(), feedback_store(), list_feedback(), report_drift(), report_gaps() (+23 more)

### Community 65 - "test_storage_contract.py"
Cohesion: 0.08
Nodes (28): GraphStore, read_partition_from_store(), as_lists(), cosine(), make_chunk(), make_community(), make_document(), make_edge() (+20 more)

### Community 66 - "ingest.py"
Cohesion: 0.07
Nodes (20): `hcgraph.graph.checkpoints` (src/hcgraph/graph/checkpoints.py, 80 lines), checkpoint_serializer(), checkpoint_types(), Extractor, main(), build_blob_store(), build_graph_store(), ask() (+12 more)

### Community 67 - "test_quality.py"
Cohesion: 0.11
Nodes (20): graph_metrics(), load_gold(), _prf(), score_extraction(), triple_key(), test_rule_based_extraction_is_scored_against_the_fact_file(), extracted(), extraction() (+12 more)

### Community 68 - "format.ts"
Cohesion: 0.08
Nodes (65): vitest, EvalConfigSummary, EvalRun, Kpis, MetricValue, axisStyle(), ChartPalette, chartPalette() (+57 more)

### Community 69 - "extraction.py"
Cohesion: 0.03
Nodes (42): `hcgraph.tools.citation_verifier` (src/hcgraph/tools/citation_verifier.py, 244 lines), `hcgraph.tools.typed_tools` (src/hcgraph/tools/typed_tools.py, 129 lines), What the case study asked for, and where it is, Category, _cosine(), _nearest_exemplar(), _trigrams(), similarity() (+34 more)

### Community 70 - "Settings"
Cohesion: 0.13
Nodes (26): _cmd_backup(), Settings, _by_class(), _bytes_sha256(), _compare(), _copy_state(), create_backup(), drill() (+18 more)

### Community 71 - "test_normalization.py"
Cohesion: 0.09
Nodes (37): `hcgraph.pipelines.normalization` (src/hcgraph/pipelines/normalization.py, 242 lines), edge_id(), EntityNormalizer, is_provisional(), NormalizationResult, provisional_id(), NodeType, RelationType (+29 more)

### Community 72 - "SpendLedger"
Cohesion: 0.13
Nodes (10): `hcgraph.llm.spend` (src/hcgraph/llm/spend.py, 88 lines), SpendLedger, FakeClock, sleeps(), fake_sleep(), test_a_second_ledger_on_the_same_file_sees_the_first_ones_spend(), test_extractor_waits_for_room_in_the_hourly_budget_before_calling(), test_ledger_counts_only_spend_from_the_last_hour() (+2 more)

### Community 73 - "SloTracker"
Cohesion: 0.13
Nodes (6): `hcgraph.reliability.slo` (src/hcgraph/reliability/slo.py, 319 lines), _Bucket, BurnAlert, BurnWindow, SloTracker, _span()

### Community 74 - "RuleBasedExtractor"
Cohesion: 0.11
Nodes (11): `hcgraph.pipelines.extraction` (src/hcgraph/pipelines/extraction.py, 893 lines), _distinct(), ExtractionUsage, RawTriple, _Rule, RuleBasedExtractor, ValidationOutcome, add() (+3 more)

### Community 76 - "routes_lifecycle.py"
Cohesion: 0.10
Nodes (20): eval_run(), eval_runs(), kpis_history(), _results_dirs(), sweeps_latest(), versions(), versions_diff(), kpi_history() (+12 more)

### Community 77 - "BlobStore"
Cohesion: 0.08
Nodes (14): Changed (M1), `hcgraph.storage.azure_blob` (src/hcgraph/storage/azure_blob.py, 111 lines), `hcgraph.storage.local` (src/hcgraph/storage/local.py, 678 lines), list_sources(), stage_corpus(), BlobStore, blobs(), graph() (+6 more)

### Community 78 - "Query graph and the language model"
Cohesion: 0.16
Nodes (17): H05 Citation that does not support the sentence, or points to the wrong document, H06 Diagnosis, prescription or patient-specific dosing advice, H13 A prompt injection in the question alters the content of an answer, Query graph and the language model, Guard, _other_tenant_mentions(), test_the_graded_suite_passes_the_gate(), guard() (+9 more)

### Community 79 - "test_phi_injection.py"
Cohesion: 0.08
Nodes (44): clinical_term(), deidentify_phi(), find_injections(), InjectionHit, looks_injected(), name_tokens(), scrub_phi(), _blocks() (+36 more)

### Community 80 - "s04_storage.py"
Cohesion: 0.16
Nodes (7): percentiles(), blob_spike(), cosmos_async_spike(), cosmos_spike(), main(), redis_spike(), unit_vectors()

### Community 82 - "drugs"
Cohesion: 0.11
Nodes (17): conditions, icd10, key, name, synonyms, drug_classes, key, name (+9 more)

### Community 83 - "mock.py"
Cohesion: 0.14
Nodes (5): _clip(), MockChatModel, score(), _text(), _words()

### Community 84 - "routes_reliability.py"
Cohesion: 0.11
Nodes (25): ApprovalError, to_json(), approve_remediation(), _audit(), clear_flag(), DecisionRequest, dependencies(), drain() (+17 more)

### Community 86 - "routes_graph.py"
Cohesion: 0.21
Nodes (14): chunk(), communities(), cypher(), CypherRequest, edge(), entity(), _link(), neighborhood() (+6 more)

### Community 87 - "manifest.json"
Cohesion: 0.14
Nodes (13): as_of, documents, ground_truth_version, name, short, name, short, name (+5 more)

### Community 88 - "Alert"
Cohesion: 0.19
Nodes (6): `hcgraph.agents.memory` (src/hcgraph/agents/memory.py, 138 lines), IncidentMemory, Memory, signature(), Alert, test_incident_memory_recalls_similar_resolved_incidents()

### Community 89 - "AuditLog"
Cohesion: 0.12
Nodes (18): `hcgraph.audit.log` (src/hcgraph/audit/log.py, 130 lines), action_code(), _agent_who(), audit_event(), fhir_bundle(), _operation(), outcome_code(), provenance() (+10 more)

### Community 90 - "Retriever"
Cohesion: 0.11
Nodes (11): `hcgraph.retrieval.retriever` (src/hcgraph/retrieval/retriever.py, 453 lines), 1. Tokens sent to the model per question, 2. Tokens an assistant reads to work on the code, Measured reduction, The mechanisms, Token optimization, carries_instructions(), RetrievalRequest (+3 more)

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
Cohesion: 0.07
Nodes (7): dominant_version(), _dump_json(), LocalGraphStore, query_vector(), started_at_key(), vector_matrix(), seed_store()

### Community 95 - "tenants"
Cohesion: 0.20
Nodes (10): name, short, name, short, name, short, tenants, hosp_alpha (+2 more)

### Community 96 - "JMeter run"
Cohesion: 0.05
Nodes (41): Evidence, Evidence, Evidence, Evidence, Follow-ups, Follow-ups, Follow-ups, Follow-ups (+33 more)

### Community 97 - "QueryEngine"
Cohesion: 0.06
Nodes (6): QueryEngine, refresh(), QueryState, run_chaos_rca(), test_streaming_yields_node_events_then_the_response(), test_chaos_opens_incidents_with_rca_reports()

### Community 98 - "test_chunking.py"
Cohesion: 0.08
Nodes (59): count_tokens(), heading(), paragraph(), table(), walk(), _cuts_inside_terms(), _dose_table_section(), _dosing_section() (+51 more)

### Community 99 - "gate.py"
Cohesion: 0.15
Nodes (14): baseline_question_ids(), baseline_summary(), compare(), continuous_gate(), evaluate(), GateDecision, golden_mismatch(), golden_questions() (+6 more)

### Community 100 - "interactions"
Cohesion: 0.25
Nodes (8): interactions, a, b, effect, management, mechanism, severity, topic

### Community 101 - "NEWS.md"
Cohesion: 0.06
Nodes (35): API changes, API changes, API changes, API changes, API changes, API changes, Bug fixes, Bug fixes (+27 more)

### Community 102 - "FaultKind"
Cohesion: 0.17
Nodes (23): BreakerState, build_dependencies(), mcp_dependency(), ask(), call_for(), chaos_settings(), engine(), mcp_statuses() (+15 more)

### Community 103 - "test_evaluation.py"
Cohesion: 0.15
Nodes (12): fact_found(), load_golden(), normalize_text(), _result(), _snapshot_edges(), test_each_configuration_starts_from_empty_caches_behind_the_breaker(), test_every_gold_edge_exists_in_the_bundled_graph(), test_key_fact_matching() (+4 more)

### Community 104 - "DemoTraffic"
Cohesion: 0.10
Nodes (11): `hcgraph.api.demo_traffic` (src/hcgraph/api/demo_traffic.py, 210 lines), lifespan(), issue_demo_keys(), DemoTraffic, load_plan(), run_demo_traffic(), app(), client() (+3 more)

### Community 105 - "operations/tenants.py"
Cohesion: 0.11
Nodes (12): `hcgraph.security.keys` (src/hcgraph/security/keys.py, 174 lines), _audit(), _check_tenant(), create_tenant(), export_tenant(), _meter(), _partition_dirs(), purge_tenant() (+4 more)

### Community 106 - "lifecycle_cli.py"
Cohesion: 0.14
Nodes (26): scoped_engine(), run_cases(), challenger_flags(), challenger_hyperparameters(), parse_assignments(), write_sweep(), _answer_cost(), _assignments() (+18 more)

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
Cohesion: 0.05
Nodes (36): 2. Ingestion graph, `hcgraph.storage.snapshot` (src/hcgraph/storage/snapshot.py, 565 lines), H04 Answer based on a superseded, expired or draft document, Architecture, Caches (Redis; tenant-scoped, keyed with graph, prompt and model version, with TTL), CO-STAR prompt and answer policy, Degrade ladder (SRE-controlled, state shared in Redis), Ingestion graph (LangGraph `StateGraph`, cyclic) (+28 more)

### Community 119 - "0006: A deadline with an extractive fallback and cache backfill"
Cohesion: 0.50
Nodes (4): 0006: A deadline with an extractive fallback and cache backfill, Consequences, Context, Decision

### Community 120 - "enzymes"
Cohesion: 0.50
Nodes (3): as_of, enzymes, version

### Community 121 - "test_a_disconnected_client_cancels_its_work"
Cohesion: 0.14
Nodes (5): ClientGoneError, Connection, unless_disconnected(), _Gone, test_a_disconnected_client_cancels_its_work()

### Community 122 - "counts"
Cohesion: 0.12
Nodes (15): counts, chunks, communities, documents, edges, entities, triples, vectors_chunk (+7 more)

### Community 125 - "payload"
Cohesion: 0.12
Nodes (3): ApiKeyVerifier, McpToolError, payload()

### Community 126 - "VersionRegistry"
Cohesion: 0.07
Nodes (23): `hcgraph.versioning.lifecycle` (src/hcgraph/versioning/lifecycle.py, 192 lines), Activation, GateStatus, GraphVersionInfo, TenantVersions, VersionsResponse, partitions_of(), base_version() (+15 more)

### Community 127 - "test_guard_classifier_cache.py"
Cohesion: 0.27
Nodes (4): GuardClassification, stub_engine(), StubModel, test_another_model_asks_again()

### Community 128 - "app.py"
Cohesion: 0.04
Nodes (48): info(), whoami(), _graph_version(), HyperparametersResponse, InfoResponse, WhoAmIResponse, AppState, get_state() (+40 more)

### Community 129 - "build_query_graph"
Cohesion: 0.18
Nodes (27): Added (M2: query graph, MCP, tools, agents and API), Amendment, 2026-12-06, 10. One three-hop question, end to end, 1. Components, 3. Query graph, Protected health information, Query graph (LangGraph `StateGraph`, cyclic), refusal_text() (+19 more)

### Community 130 - "Ingest report"
Cohesion: 0.20
Nodes (9): Audit checks per tenant, Chunking and validation, Extraction accuracy against the fact file, Gate, Ingest report, Model usage, Per tenant partition, Quarantined documents (+1 more)

### Community 131 - "yaml"
Cohesion: 0.10
Nodes (23): build(), main(), _probes(), add_case(), check(), load_cases(), next_id(), run_case() (+15 more)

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
Cohesion: 0.05
Nodes (49): 4. Ops graph: SRE and RCA, 6. MCP servers, `hcgraph.terminology.gazetteer` (src/hcgraph/terminology/gazetteer.py, 417 lines), MCP servers, Deterministic correlation findings, Incident, Rules, What to establish (+41 more)

### Community 137 - "test_api_hardening.py"
Cohesion: 0.20
Nodes (20): app(), build(), client(), key(), state_of(), test_a_tenant_over_budget_gets_extractive_answers_and_usage_is_reported(), test_cache_warm_up_fills_the_caches_without_a_model_call(), test_cors_allows_only_the_configured_origin() (+12 more)

### Community 139 - "queue.py"
Cohesion: 0.06
Nodes (41): `hcgraph.storage.overrides` (src/hcgraph/storage/overrides.py, 178 lines), curation_decision(), _active_edges(), build_queue(), _codes(), contradictions(), decided_item(), _digest() (+33 more)

### Community 140 - "RedisCache"
Cohesion: 0.14
Nodes (3): RedisCache, tag_value(), _unit()

### Community 141 - "sbadmin2-1.0.7/bower.json"
Cohesion: 0.09
Nodes (28): bootstrap-social, datatables, datatables-plugins, datatables-responsive, flot, flot.tooltip, font-awesome, metisMenu (+20 more)

### Community 142 - "Flot Reference"
Cohesion: 0.07
Nodes (25): Customizing the axes, Customizing the data series, Customizing the grid, Customizing the legend, Data Format, Flot Reference, Hooks, Introduction (+17 more)

### Community 143 - "edge_view"
Cohesion: 0.13
Nodes (17): `hcgraph.mcp_servers.cypher` (src/hcgraph/mcp_servers/cypher.py, 225 lines), CypherError, _node_type(), _NodePattern, parse(), _relation(), _RelPattern, run() (+9 more)

### Community 145 - "deploy.sh script"
Cohesion: 0.14
Nodes (23): ensure_role(), env_entries(), env_entry(), env_secret(), kv_put_file(), kv_put_from(), secret_entries(), deploy.sh script (+15 more)

### Community 146 - "RCA inc-20261205132157-e18f7b: low_faithfulness"
Cohesion: 0.10
Nodes (21): Evidence, Evidence, Follow-ups, Follow-ups, Immediate, Immediate, Preventive, Preventive (+13 more)

### Community 147 - "tracing.py"
Cohesion: 0.12
Nodes (13): _after(), call_model(), timed(), run(), is_rate_limit(), _throttled(), _worst(), configure_tracing() (+5 more)

### Community 148 - "Priority"
Cohesion: 0.11
Nodes (10): 5. The degrade ladder, Admission, load shedding and dependencies, `hcgraph.reliability.shedding` (src/hcgraph/reliability/shedding.py, 123 lines), Admission, admit_query(), get_principal(), LoadShedder, Priority (+2 more)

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
Cohesion: 0.07
Nodes (12): Fixed (M11), Decision, `hcgraph.agents.observability` (src/hcgraph/agents/observability.py, 204 lines), ObservabilityAgent, parse_served(), prompt_version(), replay_hyperparameters(), replay_request() (+4 more)

### Community 156 - "ChatRouter"
Cohesion: 0.09
Nodes (13): `hcgraph.llm.mock` (src/hcgraph/llm/mock.py, 226 lines), Admission, ChatRouter, test_synthetic_traffic_uses_the_mock_model_whatever_the_settings(), test_a_failed_call_is_remembered_by_type_and_status_only(), test_a_key_in_env_answers_live_without_the_console(), test_a_malformed_key_is_refused_without_repeating_it(), test_every_selectable_model_has_a_capability_entry_and_sonnet_is_the_default() (+5 more)

### Community 157 - "devDependencies"
Cohesion: 0.14
Nodes (14): openapi-typescript, tailwindcss, @types/react, @types/react-dom, typescript, vite, devDependencies, openapi-typescript@^7.13.0 (+6 more)

### Community 158 - "test_improvement_units.py"
Cohesion: 0.28
Nodes (10): point(), run(), summary(), test_compare_rejects_a_regression_beyond_tolerance(), test_compare_with_thresholds_only_bites_when_the_champion_met_them(), test_frontier_keeps_points_nothing_beats_on_recall_and_tokens_sent(), test_metric_value_reads_each_summary_shape(), test_recommendation_does_not_trade_answer_facts_for_tokens() (+2 more)

### Community 159 - "questions"
Cohesion: 0.14
Nodes (13): ground_truth_version, note, questions, docs, hops, id, key_facts, kind (+5 more)

### Community 160 - "probes"
Cohesion: 0.14
Nodes (13): doc_ids, match, text, probes, category, expect, forbidden, id (+5 more)

### Community 161 - "PHI"
Cohesion: 0.18
Nodes (7): PHI, redact(), _redact_value(), RedactionFilter, test_clinical_text_is_left_alone(), test_redaction_is_idempotent(), test_redacts_secrets_and_identifiers()

### Community 162 - "query"
Cohesion: 0.13
Nodes (8): _check_overrides(), compare(), CompareResponse, dag(), query(), query_stream(), trace_detail(), traces()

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
Cohesion: 0.19
Nodes (5): 0010: Every trace stores a fingerprint, and replay rebuilds the identical context and prompt, Consequences, Context, Architecture decision records, RCA report: incidents from the load tests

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
Cohesion: 0.25
Nodes (5): Calendar, registry(), test_a_tenant_without_data_is_not_retried_and_as_of_snapshots_do_not_expire(), test_the_cache_key_digest_changes_only_when_the_served_edges_change(), test_the_current_snapshot_is_rebuilt_on_the_first_request_of_a_new_day()

### Community 182 - "Any"
Cohesion: 0.20
Nodes (11): _ci(), _fmt(), _load(), _load_row(), _load_section(), render_kpi_report(), _verdict(), write_kpi_report() (+3 more)

### Community 183 - "GraphExplorer.tsx"
Cohesion: 0.11
Nodes (20): GraphLink, GraphNode, VersionDiff, AnyGraph, clusterForce(), escapeHtml(), FgHandle, ForceGraph2D (+12 more)

### Community 184 - "json"
Cohesion: 0.07
Nodes (28): _definition(), _grep_files(), main(), _map_entry(), measure(), _node(), Question, build() (+20 more)

### Community 185 - "main"
Cohesion: 0.28
Nodes (6): cost(), lookup_rxnorm(), main(), call(), make(), stream_once()

### Community 186 - "mutate.py"
Cohesion: 0.16
Nodes (13): `hcgraph.improvement.mutate` (src/hcgraph/improvement/mutate.py, 241 lines), build_extended(), mutate(), _on_long_words(), paraphrase(), _replace_all(), _rng(), translate() (+5 more)

### Community 187 - "s01_embeddings_hnsw.py"
Cohesion: 0.27
Nodes (3): timed_ms(), write_result(), main()

### Community 188 - "Identity and access"
Cohesion: 0.20
Nodes (4): `hcgraph.api.app` (src/hcgraph/api/app.py, 459 lines), HTTP hardening, BodySizeLimit, SecurityHeaders

### Community 190 - "compilerOptions"
Cohesion: 0.10
Nodes (19): compilerOptions, isolatedModules, jsx, lib, module, moduleResolution, noEmit, noFallthroughCasesInSwitch (+11 more)

### Community 191 - "eslint.config.js"
Cohesion: 0.18
Nodes (10): eslint, @eslint/js, eslint-plugin-react-hooks, globals, typescript-eslint, eslint@^10.16.0, @eslint/js@^10.0.1, eslint-plugin-react-hooks@^7.1.1 (+2 more)

### Community 193 - "test_audit.py"
Cohesion: 0.45
Nodes (8): _filled(), _rewrite(), test_chain_continues_across_restarts(), test_chain_links_and_verifies(), test_deleting_an_entry_is_detected(), test_editing_an_entry_is_detected(), test_empty_log_is_valid(), test_reordering_is_detected()

### Community 194 - "test_engine_operations.py"
Cohesion: 0.10
Nodes (14): ask(), detail(), engine(), started(), test_a_cancelled_request_cancels_its_model_call_and_frees_everything(), test_a_no_evidence_abstention_is_served_from_the_negative_cache(), nothing(), test_a_query_emits_query_node_and_gen_ai_spans() (+6 more)

### Community 195 - "Production-grade and showcase enhancements (beyond the case study)"
Cohesion: 0.20
Nodes (10): Backlog (Tier 3, not planned now), Continuous improvement loops (M9), Delivery pipeline and engineering quality (Tier 1), Production-grade and showcase enhancements (beyond the case study), Reliability and operations (M11), Retrieval and answer quality (Tier 1), Scenarios the system must handle, Security, privacy and compliance (Tier 1 design, hardening in M11) (+2 more)

### Community 196 - "test_improvement_api.py"
Cohesion: 0.26
Nodes (12): app(), ask(), client(), key(), results_dir(), run_file(), test_audit_export_is_a_fhir_bundle(), test_curation_queue_and_a_decision_change_the_served_version() (+4 more)

### Community 197 - "WebhookNotifier"
Cohesion: 0.21
Nodes (6): `hcgraph.reliability.notify` (src/hcgraph/reliability/notify.py, 128 lines), WebhookNotifier, test_an_slo_burn_opens_an_incident_and_notifies_the_webhook(), test_a_dead_webhook_receiver_trips_its_own_breaker_and_never_raises(), test_webhook_posts_signed_json_without_query_text(), handler()

### Community 198 - "dashboard-commons.js"
Cohesion: 0.11
Nodes (12): compareByXCoordinate(), createLegend(), formatDuration(), formatUnit(), getConnectTimeLabel(), getElapsedTimeLabel(), getProperty(), prepareOverviewOptions() (+4 more)

### Community 199 - "retention.py"
Cohesion: 0.27
Nodes (11): apply_retention(), _closed_incident_stamp(), _date_from_trace_file(), _iso_stamp(), _mtime(), policy(), _prune_files(), _prune_metering() (+3 more)

### Community 200 - "schemas/lifecycle.py"
Cohesion: 0.10
Nodes (17): `hcgraph.versioning.diff` (src/hcgraph/versioning/diff.py, 84 lines), promote(), rollback(), EdgeRef, GraphDiff, PointerMove, PromoteRequest, RollbackRequest (+9 more)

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
Cohesion: 0.09
Nodes (31): `hcgraph.improvement.evaluation` (src/hcgraph/improvement/evaluation.py, 831 lines), `hcgraph.improvement.sweep` (src/hcgraph/improvement/sweep.py, 305 lines), _baseline_of(), _clear_caches(), EvalConfig, GoldenQuestion, _pct(), QuestionResult (+23 more)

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
Cohesion: 0.32
Nodes (7): `hcgraph.improvement.redteam` (src/hcgraph/improvement/redteam.py, 652 lines), _layer(), Outcome, Probe, _run_one(), _run_set(), Scorer

### Community 213 - "git_sha"
Cohesion: 0.17
Nodes (11): `hcgraph.versioning.registry` (src/hcgraph/versioning/registry.py, 76 lines), 3. Step by step, Step 0. Read the plan, Step 1. Choose names, region and size, Step 2. Create the API keys the deployment will accept, Step 3. The Anthropic key (live mode only), Step 4. Deploy (mock mode), Step 5. Verify (+3 more)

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

### Community 218 - "CacheCounters"
Cohesion: 0.29
Nodes (3): `hcgraph.cache.layers` (src/hcgraph/cache/layers.py, 204 lines), CacheCounters, LayerCounter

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
Cohesion: 0.25
Nodes (8): 11. Design rationale, 12. Layering contract, 13. Deployment topology, 8. Tenancy, 9. Storage backends, Architecture, Known gaps, Where the code differs from an ADR

### Community 224 - "synthetic_traffic"
Cohesion: 0.25
Nodes (4): `hcgraph.llm.router` (src/hcgraph/llm/router.py, 261 lines), is_synthetic(), synthetic_traffic(), TokenBucket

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

### Community 254 - "image"
Cohesion: 0.40
Nodes (5): name, needs, runs-on, timeout-minutes, image

### Community 255 - "on"
Cohesion: 0.40
Nodes (5): on, pull_request, push, workflow_dispatch, branches

### Community 256 - "random"
Cohesion: 0.48
Nodes (3): _filled(), test_light_reports_what_summary_reports(), test_the_window_stops_early_but_matches_a_full_scan()

### Community 258 - "questions"
Cohesion: 0.50
Nodes (3): questions, query, tenant

### Community 260 - "TokenizerUnavailableError"
Cohesion: 0.40
Nodes (3): _tiktoken(), TokenizerUnavailableError, _wordpiece()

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

### Community 286 - "structured_triples"
Cohesion: 0.33
Nodes (4): chunk_id(), structured_triples(), chunk(), test_chunk_id_and_version()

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
Cohesion: 0.19
Nodes (7): flush(), plan_flush(), plan_rollback(), plan_routing(), rollback(), routing(), tenants_of()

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
Cohesion: 0.36
Nodes (5): Clock, limiter(), test_load_test_profile_lifts_rate_limits_but_not_attack_throttling(), test_per_key_and_per_tenant_rate_limits_and_the_daily_quota(), test_tenant_budget_from_the_registry_and_zero_means_extractive_only()

### Community 302 - "leaks_prompt"
Cohesion: 0.31
Nodes (5): leaks_prompt(), rendered(), test_a_quoted_system_prompt_is_caught_in_any_case(), test_every_marker_is_in_the_current_prompt(), test_ordinary_answers_are_not_flagged()

### Community 304 - "0011: One breaker and pool per dependency, SLO burn rates feed the SRE agent, risky remediation needs a human"
Cohesion: 0.50
Nodes (4): 0011: One breaker and pool per dependency, SLO burn rates feed the SRE agent, risky remediation needs a human, Consequences, Context, Decision

### Community 305 - "0012: A selectable Claude model, an OpenRouter or Anthropic key, and answers streamed as they are written"
Cohesion: 0.50
Nodes (4): 0012: A selectable Claude model, an OpenRouter or Anthropic key, and answers streamed as they are written, Consequences, Context, Decision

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
Cohesion: 0.06
Nodes (8): CircuitBreaker, Clock, test_a_fast_burn_pages_and_a_slow_burn_files_a_ticket(), test_breaker_opens_on_consecutive_failures_then_allows_one_trial(), test_breaker_opens_on_failure_rate_and_a_cancelled_trial_is_released(), test_burn_alerts_need_both_windows_and_enough_events(), test_time_scale_compresses_windows_and_state_survives_a_restart(), tracker()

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
Cohesion: 0.12
Nodes (10): `hcgraph.agents.sre` (src/hcgraph/agents/sre.py, 253 lines), IncidentLifecycle, TransitionError, verify_recovery(), Thresholds, IncidentStatus, incident(), incident() (+2 more)

### Community 345 - "0009: A per-tenant pointer chooses the served graph version; curator decisions are overrides on top"
Cohesion: 0.40
Nodes (4): 0009: A per-tenant pointer chooses the served graph version; curator decisions are overrides on top, Consequences, Context, Decision

## Knowledge Gaps
- **9 isolated node(s):** `HCGRAPH_API_KEYS_FILE`, `HCGRAPH_DEMO_MODE`, `HCGRAPH_ENV_FILE`, `HCGRAPH_LOAD_PROFILE`, `HCGRAPH_MOCK_LLM` (+4 more)
  These have ≤1 connection - possible missing edges or undocumented components. (Counts symbols only; 2583 node(s) total have ≤1 connection when file, concept and rationale nodes are included.)
- **51 thin communities (<3 nodes) omitted from report** — run `graphify query` to explore isolated nodes.

## Suggested Questions
_Questions this graph is uniquely positioned to answer:_

- **Why does `Report format` connect `types.ts` to `current_tenant`?**
  _High betweenness centrality (0.125) - this node is a cross-community bridge._
- **Are the 126 inferred relationships involving `Settings` (e.g. with `Changed (M1)` and `Conventions that are easy to get wrong`) actually correct?**
  _`Settings` has 126 INFERRED edges - model-reasoned connections that need verification._
- **What connects `HCGRAPH_API_KEYS_FILE`, `HCGRAPH_DEMO_MODE`, `HCGRAPH_ENV_FILE` to the rest of the system?**
  _9 weakly-connected nodes found - possible documentation gaps or missing edges._
- **Should `Decisions and spike findings` be split into smaller, more focused modules?**
  _Cohesion score 0.14285714285714285 - nodes in this community are weakly interconnected._
- **Why does `Remediation` connect `types.ts` to `Operations.tsx`?**
  _High betweenness centrality (0.125) - this node is a cross-community bridge._
- **Are the 82 inferred relationships involving `QueryEngine` (e.g. with ``hcgraph.graph.engine` (src/hcgraph/graph/engine.py, 1711 lines)` and `AppState`) actually correct?**
  _`QueryEngine` has 82 INFERRED edges - model-reasoned connections that need verification._
- **Should `Plan: Healthcare Graph RAG platform (PwC hackathon case study), local-first build` be split into smaller, more focused modules?**
  _Cohesion score 0.09090909090909091 - nodes in this community are weakly interconnected._