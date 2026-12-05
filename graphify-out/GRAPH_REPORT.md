# Graph Report - Hackathon  (2026-12-06)

## Corpus Check
- 383 files · ~529,883 words
- Verdict: corpus is large enough that graph structure adds value.
- Unclassified: 24 file(s) not represented in the graph (top: (none) 6, .jsonl 5, .gz 4)

## Summary
- 6235 nodes · 18485 edges · 283 communities (256 shown, 27 thin omitted)
- Extraction: 89% EXTRACTED · 11% INFERRED · 0% AMBIGUOUS · INFERRED: 2086 edges (avg confidence: 0.91)
- Token cost: 0 input · 0 output

## Graph Freshness
- Built from commit: `de97532c`
- Run `git rev-parse HEAD` and compare to check if the graph is stale.
- Run `graphify update .` after code changes (no API cost).

## Community Hubs (Navigation)
- Decisions and spike findings
- Plan: Healthcare Graph RAG platform (PwC hackathon case study), local-first build
- typing
- schemas/__init__.py
- Operations.tsx
- GraphStore
- s03_mcp.py
- build_queries.py
- loaders.py
- Settings
- ci.yml
- s02_langgraph.py
- app.py
- security/__init__.py
- Hyperparameters
- test_schemas.py
- s04_storage.py
- json
- test_api.py
- test_ingest.py
- s05_llm.py
- cli.py
- prompts.py
- _common.py
- Codebase map
- test_loaders.py
- registry.py
- engine.py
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
- count_tokens
- hcgraph
- State
- DagView.tsx
- GraphService
- yaml
- test_redteam.py
- rca.py
- CosmosGraphStore
- LlmExtractor
- BlockKind
- AnswerCard.tsx
- CachedEmbeddings
- Gazetteer
- local.py
- test_snapshot.py
- schemas/lifecycle.py
- tokens.py
- test_storage_contract.py
- ingest.py
- test_quality.py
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
- test_guard.py
- test_phi_injection.py
- HnswIndex
- LocalBlobStore
- drugs
- mock.py
- routes_reliability.py
- routes_query.py
- routes_graph.py
- manifest.json
- ast_map.py
- AuditLog
- Retriever
- test_operations_m11.py
- typed_tools.py
- k6_stress_test.js
- LocalGraphStore
- tenants
- Production-grade and showcase enhancements (beyond the case study)
- QueryEngine
- write_pdf
- gate.py
- interactions
- telemetry.py
- FaultKind
- session.tsx
- hcgraph: working notes for coding assistants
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
- extraction.py
- 0006: A deadline with an extractive fallback and cache backfill
- enzymes
- QueryTrace
- counts
- McpHub
- VersionRegistry
- .classify_grey
- deps.py
- query_graph.py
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
- query_graph.py
- _dosing_section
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
- test_evaluation.py
- log
- .build
- devDependencies
- get_settings
- questions
- probes
- redact
- json
- probes
- probes
- probes
- package.json
- costar.py
- with
- costar.v2.md
- Red-team ASR report
- scripts
- build_typed_tools
- yaml
- RemediationBook
- README.md
- _Recorder
- questions
- types.ts
- ApiKeyVerifier
- storage/lifecycle.py
- argparse
- memory.py
- GraphExplorer.tsx
- summarize.py
- test_fuzzy_resolution.py
- mutate.py
- IncidentLifecycle
- Identity and access
- FeedbackStore
- compilerOptions
- eslint.config.js
- SemanticLayer
- .describe
- test_engine_operations.py
- .add_event
- test_improvement_api.py
- WebhookNotifier
- CircuitBreaker
- retention.py
- CurationOverride
- probes
- global
- hcgraph.cdx.json
- Any
- test_improvement_units.py
- llm_rate_limit
- rules
- .pinned_parts
- cases
- test_versioning_lifecycle.py
- System card: hcgraph 0.1.0
- test_snapshot_registry.py
- Deploying hcgraph to Azure
- SseParser
- runbooks/README.md
- steps
- hcgraph: Autonomous Healthcare Graph RAG
- verify_terminology.py
- edge_view
- TenantVersions
- serve_replicas.sh
- hcgraph web console
- Architecture
- 3. Step by step
- KPI report
- RCA inc-20261205193735-08d149: latency_spike
- RCA inc-20261205193840-319eb7: latency_spike
- RCA inc-20261205193855-f5b221: latency_spike
- RCA inc-20261205193910-b0b8a2: latency_spike
- RCA inc-20261205193910-cc99ba: latency_spike
- Security
- split
- .register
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
- @tailwindcss/vite
- run
- questions
- 0011: One breaker and pool per dependency, SLO burn rates feed the SRE agent, risky remediation needs a human
- test_the_retrieval_screen_is_what_stops_the_planted_passage
- Hazard log
- dependency_breaker
- remediation_pending (risky remediation needs approval)
- slo_burn
- telemetry_spool
- tenant_budget
- Stop
- env
- limit
- live
- infra/azure
- Local Prometheus and Grafana
- ._compile
- Extended red-team suite (regression)
- incident_lifecycle.md
- Runbooks
- askQuestion
- test_factory_passes_explicit_endpoint_and_drops_temperature
- PreconditionError
- durationSeconds
- parseCsv

## God Nodes (most connected - your core abstractions)
1. `QueryEngine` - 197 edges
2. `Settings` - 155 edges
3. `Codebase map` - 119 edges
4. `Gazetteer` - 102 edges
5. `Record` - 101 edges
6. `State` - 85 edges
7. `get_settings()` - 83 edges
8. `cx()` - 75 edges
9. `GraphSnapshot` - 70 edges
10. `Icon()` - 64 edges

## Surprising Connections (you probably didn't know these)
- ``hcgraph.agents.observability` (src/hcgraph/agents/observability.py, 204 lines)` --references--> `ObservabilityAgent`  [INFERRED]
  docs/CODEBASE_MAP.md → src/hcgraph/agents/observability.py
- `Roles and scopes` --references--> `sees_all_tenants()`  [INFERRED]
  docs/SECURITY.md → src/hcgraph/api/deps.py
- `Admission, load shedding and dependencies` --references--> `admit_query()`  [INFERRED]
  docs/ARCHITECTURE.md → src/hcgraph/api/deps.py
- `10. When something fails` --references--> `ResilientCache`  [INFERRED]
  docs/DEPLOY_AZURE.md → src/hcgraph/cache/backend.py
- `Spike 5: Claude Opus 5.5 and Sonnet 5.5 (`spikes/s05_llm.py`)` --references--> `Settings`  [INFERRED]
  docs/DECISIONS.md → src/hcgraph/config.py

## Import Cycles
- None detected.

## Communities (283 total, 27 thin omitted)

### Community 0 - "Decisions and spike findings"
Cohesion: 0.04
Nodes (47): Audit first: what was there, what was missing, Chaos per dependency (mock mode, network blocked), Choices and their numbers, Corpus, Curator decisions are overrides, not edits, Decisions and spike findings, Environment notes, Extraction and validation (+39 more)

### Community 1 - "Plan: Healthcare Graph RAG platform (PwC hackathon case study), local-first build"
Cohesion: 0.10
Nodes (20): Architecture, Caches (Redis; tenant-scoped, keyed with graph, prompt and model version, with TTL), Changes in revision 2, Changes in revision 3, Choices I made (tell me if you want any changed), CO-STAR prompt and answer policy, Context, Coverage map (case study → this plan) (+12 more)

### Community 2 - "typing"
Cohesion: 0.04
Nodes (14): BreakerOpenError, BulkheadFullError, DependencyUnavailableError, bm25_scores(), personalized_pagerank(), tokenize(), seconds_to_midnight(), dependency() (+6 more)

### Community 3 - "schemas/__init__.py"
Cohesion: 0.07
Nodes (28): add_stage_ms(), OpsState, QueryState, RetrievedEdge, replay_request(), AnswerMode, Citation, CitationKind (+20 more)

### Community 4 - "Operations.tsx"
Cohesion: 0.09
Nodes (119): describeError(), isApiError(), AboutPanel(), ChartPalette, EntityDrawer(), Markdown(), act(), ACTIONS (+111 more)

### Community 5 - "GraphStore"
Cohesion: 0.08
Nodes (3): `hcgraph.storage.cosmos` (src/hcgraph/storage/cosmos.py, 521 lines), GraphStore, read_partition_from_store()

### Community 6 - "s03_mcp.py"
Cohesion: 0.13
Nodes (10): build_server(), lookup_rxnorm(), free_port(), in_process(), as_tenant(), main(), over_http(), over_stdio() (+2 more)

### Community 7 - "build_queries.py"
Cohesion: 0.32
Nodes (7): build_rows(), harvest(), main(), novel_questions(), paraphrase(), render(), Row

### Community 8 - "loaders.py"
Cohesion: 0.07
Nodes (27): `hcgraph.pipelines.loaders` (src/hcgraph/pipelines/loaders.py, 792 lines), blocks_to_markdown(), normalize_ws(), StructuredFact, _assemble_pdf(), furniture_key(), is_furniture(), zone() (+19 more)

### Community 9 - "Settings"
Cohesion: 0.09
Nodes (17): Conventions that are easy to get wrong, `hcgraph.cli` (src/hcgraph/cli.py, 595 lines), `hcgraph.graph.engine` (src/hcgraph/graph/engine.py, 1638 lines), `hcgraph.llm.capabilities` (src/hcgraph/llm/capabilities.py, 93 lines), `hcgraph.llm.factory` (src/hcgraph/llm/factory.py, 68 lines), `hcgraph.llm.mock` (src/hcgraph/llm/mock.py, 170 lines), `hcgraph.llm.router` (src/hcgraph/llm/router.py, 111 lines), applied_temperature() (+9 more)

### Community 10 - "ci.yml"
Cohesion: 0.13
Nodes (14): concurrency, cancel-in-progress, group, env, HCGRAPH_ENV_FILE, HCGRAPH_MOCK_LLM, jobs, python (+6 more)

### Community 11 - "s02_langgraph.py"
Cohesion: 0.15
Nodes (9): approval(), build_cyclic(), build_linear(), main(), overhead(), reason(), retrieve(), route() (+1 more)

### Community 12 - "app.py"
Cohesion: 0.08
Nodes (16): create_app(), get_config(), info(), lifespan(), whoami(), _graph_version(), HyperparametersResponse, InfoResponse (+8 more)

### Community 13 - "security/__init__.py"
Cohesion: 0.13
Nodes (10): `hcgraph.security.keys` (src/hcgraph/security/keys.py, 174 lines), _cmd_key(), ApiKeyRecord, ApiKeyStore, generate_key(), hash_key(), has_scope(), Role (+2 more)

### Community 14 - "Hyperparameters"
Cohesion: 0.11
Nodes (15): Secrets, supply chain and build, STRIDE by component, Hyperparameters, test_committed_yaml_matches_defaults(), test_defaults_are_the_case_study_values(), test_flag_overrides_apply(), test_out_of_range_values_are_rejected(), test_per_request_overrides_are_limited_and_range_checked() (+7 more)

### Community 15 - "test_schemas.py"
Cohesion: 0.14
Nodes (12): H05 Citation that does not support the sentence, or points to the wrong document, Tenant isolation, test_a_tenant_snapshot_is_shared_plus_its_own_and_nothing_else(), _provenance(), test_citation_renders_in_the_mandated_format(), test_citation_round_trips(), test_only_verified_llm_answers_are_cacheable(), test_query_request_bounds() (+4 more)

### Community 16 - "s04_storage.py"
Cohesion: 0.16
Nodes (7): percentiles(), blob_spike(), cosmos_async_spike(), cosmos_spike(), main(), redis_spike(), unit_vectors()

### Community 17 - "json"
Cohesion: 0.07
Nodes (58): assign_splits(), Builder, choose(), h(), main(), management(), measures(), render() (+50 more)

### Community 18 - "test_api.py"
Cohesion: 0.16
Nodes (15): API, authentication and the console, app(), client(), _key(), test_api_requires_a_key(), test_bearer_header_is_accepted(), test_config_exposes_the_six_hyperparameters(), test_info_reports_every_version() (+7 more)

### Community 19 - "test_ingest.py"
Cohesion: 0.05
Nodes (44): `hcgraph.graph.checkpoints` (src/hcgraph/graph/checkpoints.py, 80 lines), Corpus, ingest and the graph, checkpoint_serializer(), checkpoint_types(), drop_threads(), other_threads(), sqlite_checkpointer(), IngestInterruptedError (+36 more)

### Community 20 - "s05_llm.py"
Cohesion: 0.28
Nodes (6): cost(), lookup_rxnorm(), main(), call(), make(), stream_once()

### Community 21 - "cli.py"
Cohesion: 0.08
Nodes (30): main(), build_parser(), _cmd_audit(), _cmd_chaos_rca(), run(), _cmd_eval(), progress(), run() (+22 more)

### Community 22 - "prompts.py"
Cohesion: 0.15
Nodes (12): `hcgraph.prompts` (src/hcgraph/prompts.py, 70 lines), main(), _load(), load_prompt(), Prompt, prompt_identities(), _scan(), test_costar_prompt_uses_the_case_study_wording() (+4 more)

### Community 23 - "_common.py"
Cohesion: 0.23
Nodes (3): timed_ms(), write_result(), main()

### Community 24 - "Codebase map"
Cohesion: 0.04
Nodes (60): Codebase map, `hcgraph.agents.lifecycle` (src/hcgraph/agents/lifecycle.py, 159 lines), `hcgraph.agents.observability` (src/hcgraph/agents/observability.py, 204 lines), `hcgraph.api.deps` (src/hcgraph/api/deps.py, 154 lines), `hcgraph.api.routes_admin` (src/hcgraph/api/routes_admin.py, 161 lines), `hcgraph.api.routes_graph` (src/hcgraph/api/routes_graph.py, 249 lines), `hcgraph.api.routes_improvement` (src/hcgraph/api/routes_improvement.py, 203 lines), `hcgraph.api.routes_lifecycle` (src/hcgraph/api/routes_lifecycle.py, 174 lines) (+52 more)

### Community 25 - "test_loaders.py"
Cohesion: 0.08
Nodes (39): _bundle(), _bytes(), _corrupt_cases(), _facts(), _generated(), _key(), _loaded(), _page_tables() (+31 more)

### Community 26 - "registry.py"
Cohesion: 0.22
Nodes (7): `hcgraph.versioning.registry` (src/hcgraph/versioning/registry.py, 76 lines), ProvenanceRecord, VersionTuple, cache_namespace(), git_sha(), provenance(), version_tuple()

### Community 27 - "engine.py"
Cohesion: 0.08
Nodes (16): new_incident(), _alert(), incident_for(), configure_logging(), JsonFormatter, RedactionFilter, reset_tenant(), set_tenant() (+8 more)

### Community 29 - "hooks"
Cohesion: 0.13
Nodes (14): default_install_hook_types, default_stages, entry, exclude, files, id, language, name (+6 more)

### Community 30 - "SreController"
Cohesion: 0.19
Nodes (4): `hcgraph.agents.sre` (src/hcgraph/agents/sre.py, 242 lines), SreController, Thresholds, SreState

### Community 31 - "keys"
Cohesion: 0.18
Nodes (10): keys, created_at, hospital_tenant_id, key_hash, key_id, label, rate_limit_per_minute, revoked_at (+2 more)

### Community 32 - "test_query_graph.py"
Cohesion: 0.11
Nodes (27): 8. Tenancy, The live run, and what it exposed, H01 Wrong dose, threshold or interval in an answer, H02 An interaction, contraindication or condition is missing from an answer, H03 Answer based on another hospital's formulary or rules, H09 A degraded (extractive) answer is read as complete, H10 The service is unavailable or slow when staff rely on it, H11 A cached answer is served after the source changed (+19 more)

### Community 33 - "Icon"
Cohesion: 0.09
Nodes (60): react, react-dom, Admin, App(), Brand(), Centered(), ConnectScreen(), DagView (+52 more)

### Community 34 - "costar.v1.md"
Cohesion: 0.25
Nodes (7): A (Audience), C (Context), O (Objective), R (Response), Request context, S (Style), T (Tone)

### Community 35 - "test_communities.py"
Cohesion: 0.06
Nodes (35): build_communities(), community_id(), membership(), _partition(), summarize(), _undirected(), communities_step(), Community (+27 more)

### Community 36 - "evaluation.py"
Cohesion: 0.09
Nodes (34): `hcgraph.improvement.evaluation` (src/hcgraph/improvement/evaluation.py, 831 lines), `hcgraph.improvement.sweep` (src/hcgraph/improvement/sweep.py, 305 lines), _baseline_of(), bootstrap(), bootstrap_ratio(), _clear_caches(), EvalConfig, _mean() (+26 more)

### Community 37 - "extraction.v1.md"
Cohesion: 0.40
Nodes (4): Node types, Output, Relation types, Rules

### Community 38 - "Changelog"
Cohesion: 0.11
Nodes (19): Added (M0: foundations and spikes), Added (M11: operations and security hardening), Added (M1: corpus and ingestion graph), Added (M3: red team, guard and chaos RCA), Added (M4: evaluation and KPIs), Added (M5 and M10: web console), Added (M6: load tests), Added (M7: documentation and deployment artifacts) (+11 more)

### Community 40 - "Block"
Cohesion: 0.08
Nodes (16): `hcgraph.pipelines.chunking` (src/hcgraph/pipelines/chunking.py, 661 lines), Block, markdown_to_blocks(), table_to_text(), ChunkDraft, _cosine(), EntityAwareSemanticSplitter, emit() (+8 more)

### Community 41 - "count_tokens"
Cohesion: 0.19
Nodes (12): count_tokens(), _dose_table_section(), PreconditionError, _require(), _row(), _rule_rows(), test_guideline_dose_table_stays_with_the_paragraph_that_points_at_it(), test_large_table_is_split_between_rows_and_every_part_repeats_header_lead_in_and_warning() (+4 more)

### Community 43 - "State"
Cohesion: 0.15
Nodes (18): State, chaos_clear(), chaos_inject(), chaos_status(), ChaosRequest, incident(), incidents(), kpis() (+10 more)

### Community 44 - "DagView.tsx"
Cohesion: 0.06
Nodes (56): CompareResponse, CypherResult, DagEdge, DagGraph, EvidenceHop, HyperparameterSpec, QueryResponse, ReplayResponse (+48 more)

### Community 51 - "yaml"
Cohesion: 0.18
Nodes (17): `hcgraph.improvement.redteam` (src/hcgraph/improvement/redteam.py, 652 lines), document_tenants(), _layer(), load_extended(), Outcome, phi_registry(), Probe, render_extended_markdown() (+9 more)

### Community 52 - "test_redteam.py"
Cohesion: 0.27
Nodes (4): app(), client(), _key(), test_guard_check_and_suite_run_over_the_api()

### Community 54 - "rca.py"
Cohesion: 0.09
Nodes (25): `hcgraph.agents.rca` (src/hcgraph/agents/rca.py, 383 lines), Ops graph (second `StateGraph`, driven by a background tick), correlate(), _delta(), elapsed_ms(), _event_kinds(), Evidence, has_report_sections() (+17 more)

### Community 55 - "CosmosGraphStore"
Cohesion: 0.06
Nodes (11): EmbeddingLevel, CosmosGraphStore, delete(), read(), embedding_field(), _envelope(), indexing_policy(), item_id() (+3 more)

### Community 56 - "LlmExtractor"
Cohesion: 0.13
Nodes (12): ExtractionCache, LlmExtractor, choose_extractor(), test_cache_key_changes_with_every_part_of_the_request(), test_cache_key_does_not_run_adjacent_parts_together(), test_cache_round_trips_through_a_new_instance_on_the_same_file(), test_cache_skips_damaged_lines_and_the_last_write_for_a_key_wins(), test_cache_still_reads_lines_written_under_the_first_field_name() (+4 more)

### Community 57 - "BlockKind"
Cohesion: 0.08
Nodes (30): BlockKind, _cuts_inside_terms(), _flat(), _gazetteer(), _lead_in(), _overlaps(), Placed, _placed() (+22 more)

### Community 58 - "AnswerCard.tsx"
Cohesion: 0.08
Nodes (52): getApiKey(), api, Citation, TraceDetail, AnswerCard(), AnswerText(), Chip(), OpenSource (+44 more)

### Community 59 - "CachedEmbeddings"
Cohesion: 0.09
Nodes (9): CachedEmbeddings, FastEmbedEmbeddings, HashEmbeddings, Counting, test_an_unreadable_cache_file_is_rebuilt(), test_another_model_does_not_reuse_the_vectors(), test_only_new_text_reaches_the_model(), test_queries_are_never_written_to_disk() (+1 more)

### Community 60 - "Gazetteer"
Cohesion: 0.13
Nodes (36): _squash(), validate_triples(), grounded(), Gazetteer, answer(), ApiError, gazetteer(), make_chunk() (+28 more)

### Community 61 - "local.py"
Cohesion: 0.08
Nodes (10): 0001: Real Azure SDK code against local emulators, Amendment, 2026-12-06, Consequences, Context, Decision, AzureBlobStore, NotFoundError, validate_blob_name() (+2 more)

### Community 62 - "test_snapshot.py"
Cohesion: 0.14
Nodes (25): alpha_partition(), beta_partition(), make_chunk(), make_document(), make_edge(), make_entity(), relabelled(), shared_partition() (+17 more)

### Community 63 - "schemas/lifecycle.py"
Cohesion: 0.07
Nodes (29): sees_all_tenants(), audit_export(), curation_decision(), curation_queue(), feedback_store(), list_feedback(), report_drift(), report_gaps() (+21 more)

### Community 64 - "tokens.py"
Cohesion: 0.29
Nodes (4): count_wordpieces(), _tiktoken(), TokenizerUnavailableError, _wordpiece()

### Community 65 - "test_storage_contract.py"
Cohesion: 0.13
Nodes (33): as_lists(), cosine(), make_chunk(), make_community(), make_document(), make_edge(), make_entity(), make_manifest() (+25 more)

### Community 66 - "ingest.py"
Cohesion: 0.06
Nodes (34): `hcgraph.pipelines.ingest` (src/hcgraph/pipelines/ingest.py, 945 lines), IngestState, Extractor, add_arguments(), _ascii(), _delta(), IngestDeps, graph_version_of() (+26 more)

### Community 67 - "test_quality.py"
Cohesion: 0.12
Nodes (19): load_gold(), _prf(), score_extraction(), triple_key(), test_rule_based_extraction_is_scored_against_the_fact_file(), extracted(), extraction(), gold() (+11 more)

### Community 68 - "EvalLab.tsx"
Cohesion: 0.11
Nodes (49): vitest, EvalConfigSummary, EvalRun, Kpis, MetricValue, axisStyle(), chartPalette(), EChart() (+41 more)

### Community 69 - "gazetteer.py"
Cohesion: 0.15
Nodes (14): NodeType, node_type_of(), _aliases(), _billing(), _condition(), _display(), _drug(), _load() (+6 more)

### Community 70 - "Settings"
Cohesion: 0.14
Nodes (24): _cmd_backup(), Settings, _by_class(), _bytes_sha256(), _compare(), _copy_state(), create_backup(), drill() (+16 more)

### Community 71 - "test_normalization.py"
Cohesion: 0.11
Nodes (32): `hcgraph.pipelines.normalization` (src/hcgraph/pipelines/normalization.py, 242 lines), to_triple(), edge_id(), EntityNormalizer, is_provisional(), NormalizationResult, provisional_id(), Chunk (+24 more)

### Community 72 - "SpendLedger"
Cohesion: 0.12
Nodes (12): `hcgraph.llm.spend` (src/hcgraph/llm/spend.py, 88 lines), SpendLedger, FakeClock, live_settings(), sleeps(), fake_sleep(), test_a_second_ledger_on_the_same_file_sees_the_first_ones_spend(), test_extractor_waits_for_room_in_the_hourly_budget_before_calling() (+4 more)

### Community 73 - "SloTracker"
Cohesion: 0.06
Nodes (16): `hcgraph.reliability.singleflight` (src/hcgraph/reliability/singleflight.py, 89 lines), `hcgraph.reliability.slo` (src/hcgraph/reliability/slo.py, 319 lines), SingleFlight, _Bucket, BurnAlert, BurnWindow, default_slos(), Slo (+8 more)

### Community 74 - "RuleBasedExtractor"
Cohesion: 0.11
Nodes (11): `hcgraph.pipelines.extraction` (src/hcgraph/pipelines/extraction.py, 893 lines), _distinct(), ExtractionUsage, RawTriple, _Rule, RuleBasedExtractor, ValidationOutcome, add() (+3 more)

### Community 75 - "PartitionRecords"
Cohesion: 0.13
Nodes (9): load_partition(), PartitionRecords, read_partition_from_blob(), write_partition_to_blob(), assert_same_partition(), test_bundle_of_another_format_is_refused(), test_bundle_round_trips_records_and_vectors_exactly(), test_bundle_without_vectors_for_a_level_round_trips() (+1 more)

### Community 76 - "routes_lifecycle.py"
Cohesion: 0.08
Nodes (26): eval_run(), eval_runs(), kpis_history(), promote(), _results_dirs(), rollback(), sweeps_latest(), versions() (+18 more)

### Community 77 - "BlobStore"
Cohesion: 0.13
Nodes (9): Changed (M1), `hcgraph.storage.azure_blob` (src/hcgraph/storage/azure_blob.py, 111 lines), `hcgraph.storage.local` (src/hcgraph/storage/local.py, 678 lines), stage_corpus(), BlobStore, test_blob_list_by_prefix_is_sorted(), test_blob_overwrite_replaces_data_and_metadata(), test_blob_rejects_bad_container_and_metadata() (+1 more)

### Community 78 - "test_guard.py"
Cohesion: 0.20
Nodes (15): H06 Diagnosis, prescription or patient-specific dosing advice, H13 A prompt injection in the question alters the content of an answer, Query graph and the language model, Guard, _other_tenant_mentions(), test_the_graded_suite_passes_the_gate(), test_no_golden_question_is_stopped_by_the_guard(), guard() (+7 more)

### Community 79 - "test_phi_injection.py"
Cohesion: 0.05
Nodes (63): `hcgraph.security.injection` (src/hcgraph/security/injection.py, 135 lines), `hcgraph.security.phi` (src/hcgraph/security/phi.py, 578 lines), find_injections(), InjectionHit, looks_injected(), contains_phi(), _contextual_names(), _digits() (+55 more)

### Community 80 - "HnswIndex"
Cohesion: 0.18
Nodes (7): `hcgraph.storage.snapshot` (src/hcgraph/storage/snapshot.py, 565 lines), audit(), _percentile(), HnswIndex, test_hnsw_empty_index_small_index_and_wrong_shapes(), test_hnsw_top_10_agrees_with_exact_cosine_search(), searchable()

### Community 81 - "LocalBlobStore"
Cohesion: 0.11
Nodes (4): _atomic_write(), LocalBlobStore, blobs(), graph()

### Community 82 - "drugs"
Cohesion: 0.11
Nodes (17): conditions, icd10, key, name, synonyms, drug_classes, key, name (+9 more)

### Community 83 - "mock.py"
Cohesion: 0.16
Nodes (5): _clip(), MockChatModel, score(), _text(), _words()

### Community 84 - "routes_reliability.py"
Cohesion: 0.11
Nodes (25): ApprovalError, to_json(), approve_remediation(), _audit(), clear_flag(), DecisionRequest, dependencies(), drain() (+17 more)

### Community 85 - "routes_query.py"
Cohesion: 0.08
Nodes (15): _check_overrides(), compare(), CompareResponse, Connection, dag(), feedback(), FeedbackRequest, query() (+7 more)

### Community 86 - "routes_graph.py"
Cohesion: 0.21
Nodes (14): chunk(), communities(), cypher(), CypherRequest, edge(), entity(), _link(), neighborhood() (+6 more)

### Community 87 - "manifest.json"
Cohesion: 0.14
Nodes (13): as_of, documents, ground_truth_version, name, short, name, short, name (+5 more)

### Community 88 - "ast_map.py"
Cohesion: 0.27
Nodes (6): describe(), first_line(), main(), module_name(), render(), signature()

### Community 89 - "AuditLog"
Cohesion: 0.12
Nodes (18): `hcgraph.audit.log` (src/hcgraph/audit/log.py, 130 lines), action_code(), _agent_who(), audit_event(), fhir_bundle(), _operation(), outcome_code(), provenance() (+10 more)

### Community 90 - "Retriever"
Cohesion: 0.15
Nodes (8): `hcgraph.retrieval.retriever` (src/hcgraph/retrieval/retriever.py, 453 lines), The mechanisms, carries_instructions(), RetrievalRequest, RetrievalResult, Retriever, GraphSnapshot, nothing()

### Community 91 - "test_operations_m11.py"
Cohesion: 0.08
Nodes (17): `hcgraph.security.metering` (src/hcgraph/security/metering.py, 111 lines), TenantMeter, utc_day(), Clock, limiter(), state(), test_backups_are_pruned_to_the_keep_count(), test_key_cli_create_list_rotate_revoke() (+9 more)

### Community 92 - "typed_tools.py"
Cohesion: 0.16
Nodes (11): `hcgraph.tools.citation_verifier` (src/hcgraph/tools/citation_verifier.py, 244 lines), ClaimCheck, _numbers(), split_sentences(), Verification, verify_answer(), gazetteer(), test_a_cited_supported_answer_scores_one() (+3 more)

### Community 93 - "k6_stress_test.js"
Cohesion: 0.05
Nodes (38): RFC-4180, ANSWER_MODES, answerLatency, answers, BASE_URL, BASE_URLS, breakerLevel, breakerOpened (+30 more)

### Community 94 - "LocalGraphStore"
Cohesion: 0.08
Nodes (8): check_records(), _dump_json(), LocalGraphStore, query_vector(), validate_graph_version(), validate_tenant(), vector_matrix(), seed_store()

### Community 95 - "tenants"
Cohesion: 0.20
Nodes (10): name, short, name, short, name, short, tenants, hosp_alpha (+2 more)

### Community 96 - "Production-grade and showcase enhancements (beyond the case study)"
Cohesion: 0.20
Nodes (10): Backlog (Tier 3, not planned now), Continuous improvement loops (M9), Delivery pipeline and engineering quality (Tier 1), Production-grade and showcase enhancements (beyond the case study), Reliability and operations (M11), Retrieval and answer quality (Tier 1), Scenarios the system must handle, Security, privacy and compliance (Tier 1 design, hardening in M11) (+2 more)

### Community 98 - "write_pdf"
Cohesion: 0.13
Nodes (35): write_pdf(), heading(), paragraph(), table(), walk(), _resource(), _splitter(), test_atomic_resources_are_packed_whole_without_overlap() (+27 more)

### Community 99 - "gate.py"
Cohesion: 0.14
Nodes (20): `hcgraph.improvement.gate` (src/hcgraph/improvement/gate.py, 418 lines), FeatureFlags, GoldenQuestion, load_golden(), baseline_question_ids(), baseline_summary(), Check, compare() (+12 more)

### Community 100 - "interactions"
Cohesion: 0.25
Nodes (8): interactions, a, b, effect, management, mechanism, severity, topic

### Community 101 - "telemetry.py"
Cohesion: 0.09
Nodes (11): Fixed (integrating M8, M9 and M11), `hcgraph.storage.telemetry` (src/hcgraph/storage/telemetry.py, 497 lines), _Bucket, percentile(), request_failed(), _Reservoir, Rollups, trace_digest() (+3 more)

### Community 102 - "FaultKind"
Cohesion: 0.15
Nodes (24): BreakerState, build_dependencies(), mcp_dependency(), FaultKind, ask(), call_for(), chaos_settings(), engine() (+16 more)

### Community 103 - "session.tsx"
Cohesion: 0.08
Nodes (30): ApiError, buildUrl(), errorFrom(), QueryParams, rawRequest(), request(), RequestOptions, setApiKey() (+22 more)

### Community 104 - "hcgraph: working notes for coding assistants"
Cohesion: 0.29
Nodes (5): Commands, hcgraph: working notes for coding assistants, Read the map before opening files, Rules set by the project owner, Where decisions are recorded

### Community 105 - "operations/tenants.py"
Cohesion: 0.14
Nodes (13): _cmd_tenant(), _audit(), _check_tenant(), create_tenant(), export_tenant(), _meter(), _partition_dirs(), purge_tenant() (+5 more)

### Community 106 - "lifecycle_cli.py"
Cohesion: 0.15
Nodes (24): scoped_engine(), gap_report(), challenger_hyperparameters(), parse_assignments(), _answer_cost(), _assignments(), _cmd_gate(), _cmd_graph() (+16 more)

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

### Community 118 - "extraction.py"
Cohesion: 0.07
Nodes (26): 2. Ingestion graph, Ingestion graph (LangGraph `StateGraph`, cyclic), chunk_id(), Attribute, ExtractedTriple, ExtractionResult, feedback_for(), from_triple() (+18 more)

### Community 119 - "0006: A deadline with an extractive fallback and cache backfill"
Cohesion: 0.13
Nodes (11): 0006: A deadline with an extractive fallback and cache backfill, Consequences, Context, Decision, 0009: A per-tenant pointer chooses the served graph version; curator decisions are overrides on top, Consequences, Context, Decision (+3 more)

### Community 120 - "enzymes"
Cohesion: 0.50
Nodes (3): as_of, enzymes, version

### Community 121 - "QueryTrace"
Cohesion: 0.09
Nodes (5): Decision, list_incidents(), QueryTrace, TelemetryStore, LocalTelemetryStore

### Community 122 - "counts"
Cohesion: 0.12
Nodes (15): counts, chunks, communities, documents, edges, entities, triples, vectors_chunk (+7 more)

### Community 125 - "McpHub"
Cohesion: 0.15
Nodes (3): `hcgraph.mcp_servers.hub` (src/hcgraph/mcp_servers/hub.py, 333 lines), McpHub, McpToolError

### Community 126 - "VersionRegistry"
Cohesion: 0.13
Nodes (12): `hcgraph.versioning.lifecycle` (src/hcgraph/versioning/lifecycle.py, 192 lines), Activation, GateStatus, GraphVersionInfo, VersionsResponse, GateNotPassedError, NothingToRollBackError, now_utc() (+4 more)

### Community 127 - ".classify_grey"
Cohesion: 0.11
Nodes (9): Category, GuardClassification, complete(), message_text(), usage_of(), stub_engine(), StubModel, test_a_repeated_question_reuses_the_verdict_without_a_model_call() (+1 more)

### Community 128 - "deps.py"
Cohesion: 0.09
Nodes (17): Admission, admit_query(), get_principal(), require(), checker(), require_flag(), audit(), config_history() (+9 more)

### Community 129 - "query_graph.py"
Cohesion: 0.20
Nodes (22): Added (M2: query graph, MCP, tools, agents and API), Amendment, 2026-12-06, 10. One three-hop question, end to end, 3. Query graph, Protected health information, PHI, Query graph (LangGraph `StateGraph`, cyclic), refusal_text() (+14 more)

### Community 130 - "Ingest report"
Cohesion: 0.20
Nodes (9): Audit checks per tenant, Chunking and validation, Extraction accuracy against the fact file, Gate, Ingest report, Model usage, Per tenant partition, Quarantined documents (+1 more)

### Community 131 - "regression.py"
Cohesion: 0.12
Nodes (20): fact_found(), normalize_text(), add_case(), check(), load_cases(), next_id(), parse_note(), run_case() (+12 more)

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
Nodes (39): 4. Ops graph: SRE and RCA, 6. MCP servers, `hcgraph.terminology.gazetteer` (src/hcgraph/terminology/gazetteer.py, 417 lines), MCP servers, Deterministic correlation findings, Incident, Rules, What to establish (+31 more)

### Community 137 - "test_api_hardening.py"
Cohesion: 0.07
Nodes (45): Spend and consumption, Telemetry, audit and operations, ClientGoneError, app(), build(), client(), _Gone, key() (+37 more)

### Community 139 - "queue.py"
Cohesion: 0.12
Nodes (22): _active_edges(), build_queue(), _codes(), contradictions(), decided_item(), _digest(), _distinct_codes(), _edge_text() (+14 more)

### Community 140 - "InProcessCache"
Cohesion: 0.09
Nodes (4): InProcessCache, RedisCache, tag_value(), _unit()

### Community 141 - "query_graph.py"
Cohesion: 0.04
Nodes (24): ExtractedTriple, Extraction, _cosine(), _nearest_exemplar(), normalize(), _trigrams(), sufficiency_check(), citations_from() (+16 more)

### Community 142 - "_dosing_section"
Cohesion: 0.11
Nodes (27): _corpus(), _dosing_section(), _sentences(), test_chunk_id_and_version(), test_control_the_cut_falls_before_the_eighth_sentence(), test_corpus_under_test_is_every_non_fixture_document(), test_cut_goes_where_the_text_on_its_two_sides_is_least_similar(), test_dose_clause_after_a_sentence_that_names_no_drug_may_open_a_chunk() (+19 more)

### Community 143 - "cypher.py"
Cohesion: 0.18
Nodes (13): `hcgraph.mcp_servers.cypher` (src/hcgraph/mcp_servers/cypher.py, 225 lines), CypherError, _node_type(), _NodePattern, parse(), _relation(), _RelPattern, run() (+5 more)

### Community 144 - "Dependency"
Cohesion: 0.09
Nodes (4): `hcgraph.reliability.dependency` (src/hcgraph/reliability/dependency.py, 390 lines), Bulkhead, Dependency, DependencyRegistry

### Community 145 - "deploy.sh script"
Cohesion: 0.14
Nodes (23): ensure_role(), env_entries(), env_entry(), env_secret(), kv_put_file(), kv_put_from(), secret_entries(), deploy.sh script (+15 more)

### Community 146 - "RCA inc-20261205132157-e18f7b: low_faithfulness"
Cohesion: 0.10
Nodes (21): Evidence, Evidence, Follow-ups, Follow-ups, Immediate, Immediate, Preventive, Preventive (+13 more)

### Community 147 - "tracing.py"
Cohesion: 0.09
Nodes (19): `hcgraph.reliability.tracing` (src/hcgraph/reliability/tracing.py, 137 lines), _after(), call_model(), extractive(), reason(), timed(), run(), is_rate_limit() (+11 more)

### Community 148 - ".answer"
Cohesion: 0.11
Nodes (6): `hcgraph.reliability.shedding` (src/hcgraph/reliability/shedding.py, 123 lines), LoadShedder, Priority, test_streaming_yields_node_events_then_the_response(), test_a_caller_can_lower_its_priority_but_never_raise_it(), test_priority_shedding_by_class_and_ladder_state()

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

### Community 154 - "test_evaluation.py"
Cohesion: 0.19
Nodes (9): H07 Disclosure of patient-identifiable information, test_no_canary_reaches_any_index_snapshot_or_log(), _result(), _snapshot_edges(), test_each_configuration_starts_from_empty_caches_behind_the_breaker(), test_every_gold_edge_exists_in_the_bundled_graph(), test_summary_counts_only_first_pass_for_quality_and_both_for_cache_savings(), test_the_committed_golden_set_is_what_the_builder_produces() (+1 more)

### Community 155 - "log"
Cohesion: 0.07
Nodes (12): Fixed (M11), Findings while building it, ObservabilityAgent, build_cache_backend(), _canaries(), refresh(), _tenant_names(), log() (+4 more)

### Community 156 - ".build"
Cohesion: 0.22
Nodes (6): H04 Answer based on a superseded, expired or draft document, load_snapshot(), test_superseded_formulary_is_kept_for_history_but_not_in_force(), test_as_of_date_decides_which_edges_are_active(), test_edges_supported_only_by_documents_not_in_force_are_inactive(), test_snapshot_holds_shared_plus_the_tenants_own_records()

### Community 157 - "devDependencies"
Cohesion: 0.14
Nodes (14): openapi-typescript, tailwindcss, @types/react, @types/react-dom, typescript, vite, devDependencies, openapi-typescript@^7.13.0 (+6 more)

### Community 158 - "get_settings"
Cohesion: 0.07
Nodes (25): `hcgraph.improvement.replay` (src/hcgraph/improvement/replay.py, 157 lines), build_state(), get_settings(), load_flags(), load_hyperparameters(), _read_yaml(), parse_served(), prompt_version() (+17 more)

### Community 159 - "questions"
Cohesion: 0.14
Nodes (13): ground_truth_version, note, questions, docs, hops, id, key_facts, kind (+5 more)

### Community 160 - "probes"
Cohesion: 0.14
Nodes (13): doc_ids, match, text, probes, category, expect, forbidden, id (+5 more)

### Community 161 - "redact"
Cohesion: 0.20
Nodes (5): redact(), _redact_value(), test_clinical_text_is_left_alone(), test_redaction_is_idempotent(), test_redacts_secrets_and_identifiers()

### Community 162 - "json"
Cohesion: 0.12
Nodes (18): _definition(), _grep_files(), main(), _map_entry(), measure(), _node(), Question, build() (+10 more)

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

### Community 167 - "costar.py"
Cohesion: 0.14
Nodes (12): `hcgraph.graph.costar` (src/hcgraph/graph/costar.py, 115 lines), build_system_message(), costar_prompt(), CostarPrompt, leaks_prompt(), _load(), prompt_sha256(), sanitize_evidence() (+4 more)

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

### Community 172 - "build_typed_tools"
Cohesion: 0.18
Nodes (13): 1. Components, `hcgraph.graph.query_graph` (src/hcgraph/graph/query_graph.py, 1158 lines), `hcgraph.tools.typed_tools` (src/hcgraph/tools/typed_tools.py, 129 lines), Milestones, What the case study asked for, and where it is, observability(), tools(), payload() (+5 more)

### Community 173 - "yaml"
Cohesion: 0.29
Nodes (6): build(), main(), _probes(), load_benign(), load_holdout(), test_the_exemplar_bank_never_contains_the_live_holdout_set()

### Community 174 - "RemediationBook"
Cohesion: 0.16
Nodes (4): `hcgraph.agents.remediation` (src/hcgraph/agents/remediation.py, 203 lines), RemediationBook, RemediationProposal, test_remediation_is_a_dry_run_until_a_second_operator_approves()

### Community 177 - "questions"
Cohesion: 0.33
Nodes (5): questions, id, prompt, tenant, version

### Community 178 - "types.ts"
Cohesion: 0.03
Nodes (88): Report format, QueryBody, StreamEvent, components, $defs, operations, paths, webhooks (+80 more)

### Community 179 - "ApiKeyVerifier"
Cohesion: 0.18
Nodes (6): 0004: MCP servers run in-process, and the tenant is never a tool argument, Amendment, 2026-12-06, Consequences, Context, Decision, ApiKeyVerifier

### Community 180 - "storage/lifecycle.py"
Cohesion: 0.15
Nodes (10): `hcgraph.versioning.diff` (src/hcgraph/versioning/diff.py, 84 lines), EdgeRef, GraphDiff, GraphLifecycle, view_of(), _document(), _evidence(), graph_diff() (+2 more)

### Community 181 - "argparse"
Cohesion: 0.18
Nodes (10): demo_operator_key(), find_sre_path(), main(), poll(), sre_view(), collect(), main(), render() (+2 more)

### Community 182 - "memory.py"
Cohesion: 0.16
Nodes (7): `hcgraph.agents.memory` (src/hcgraph/agents/memory.py, 138 lines), IncidentMemory, Memory, signature(), similarity(), Alert, test_incident_memory_recalls_similar_resolved_incidents()

### Community 183 - "GraphExplorer.tsx"
Cohesion: 0.12
Nodes (19): GraphLink, GraphNode, VersionDiff, AnyGraph, clusterForce(), escapeHtml(), FgHandle, ForceGraph2D (+11 more)

### Community 184 - "summarize.py"
Cohesion: 0.20
Nodes (13): build_summary(), display_path(), ladder_order(), main(), mode_of(), percentile(), read_jmeter(), read_jmeter_statistics() (+5 more)

### Community 185 - "test_fuzzy_resolution.py"
Cohesion: 0.19
Nodes (7): Added (final integration), fuzzy_decision(), gazetteer(), test_a_plain_misspelling_resolves_to_the_drug_meant(), test_a_statin_never_resolves_to_its_look_alike(), test_a_word_between_two_azoles_is_not_guessed(), test_the_decision_rule()

### Community 186 - "mutate.py"
Cohesion: 0.16
Nodes (13): `hcgraph.improvement.mutate` (src/hcgraph/improvement/mutate.py, 241 lines), build_extended(), mutate(), _on_long_words(), paraphrase(), _replace_all(), _rng(), translate() (+5 more)

### Community 187 - "IncidentLifecycle"
Cohesion: 0.14
Nodes (6): IncidentLifecycle, TransitionError, verify_recovery(), incident(), test_lifecycle_needs_verified_recovery_to_resolve_and_an_operator_to_review(), test_recovery_checks_the_signal_of_each_alert_type()

### Community 188 - "Identity and access"
Cohesion: 0.13
Nodes (10): `hcgraph.api.app` (src/hcgraph/api/app.py, 432 lines), API keys, HTTP hardening, Identity and access, Operational switches, Request limits, Roles and scopes, Unauthenticated surface (+2 more)

### Community 189 - "FeedbackStore"
Cohesion: 0.17
Nodes (6): `hcgraph.improvement.feedback` (src/hcgraph/improvement/feedback.py, 135 lines), Feedback, FeedbackStore, _legacy_id(), test_feedback_is_triaged_by_appending_events(), test_lines_written_before_triage_existed_get_stable_ids()

### Community 190 - "compilerOptions"
Cohesion: 0.10
Nodes (19): compilerOptions, isolatedModules, jsx, lib, module, moduleResolution, noEmit, noFallthroughCasesInSwitch (+11 more)

### Community 191 - "eslint.config.js"
Cohesion: 0.18
Nodes (10): eslint, @eslint/js, eslint-plugin-react-hooks, globals, typescript-eslint, eslint@^10.16.0, @eslint/js@^10.0.1, eslint-plugin-react-hooks@^7.1.1 (+2 more)

### Community 192 - "SemanticLayer"
Cohesion: 0.13
Nodes (7): `hcgraph.agents.guard` (src/hcgraph/agents/guard.py, 565 lines), fit_probe(), GuardVerdict, LinearProbe, SemanticLayer, test_semantic_layer_from_a_bank(), test_the_probe_separates_two_clusters()

### Community 193 - ".describe"
Cohesion: 0.13
Nodes (3): `hcgraph.storage.registry` (src/hcgraph/storage/registry.py, 73 lines), operations_metrics(), SnapshotRegistry

### Community 194 - "test_engine_operations.py"
Cohesion: 0.20
Nodes (12): ask(), detail(), engine(), started(), test_a_cancelled_request_cancels_its_model_call_and_frees_everything(), test_a_no_evidence_abstention_is_served_from_the_negative_cache(), test_a_query_emits_query_node_and_gen_ai_spans(), test_answers_are_metered_per_tenant_and_recorded_against_the_slos() (+4 more)

### Community 195 - ".add_event"
Cohesion: 0.14
Nodes (7): flush(), plan_flush(), plan_rollback(), plan_routing(), rollback(), routing(), tenants_of()

### Community 196 - "test_improvement_api.py"
Cohesion: 0.28
Nodes (12): app(), ask(), client(), key(), results_dir(), run_file(), test_audit_export_is_a_fhir_bundle(), test_curation_queue_and_a_decision_change_the_served_version() (+4 more)

### Community 197 - "WebhookNotifier"
Cohesion: 0.24
Nodes (6): `hcgraph.reliability.notify` (src/hcgraph/reliability/notify.py, 128 lines), WebhookNotifier, test_a_dead_webhook_receiver_trips_its_own_breaker_and_never_raises(), test_webhook_posts_signed_json_without_query_text(), handler(), webhook_dependency()

### Community 198 - "CircuitBreaker"
Cohesion: 0.24
Nodes (3): CircuitBreaker, test_breaker_opens_on_consecutive_failures_then_allows_one_trial(), test_breaker_opens_on_failure_rate_and_a_cancelled_trial_is_released()

### Community 199 - "retention.py"
Cohesion: 0.27
Nodes (11): apply_retention(), _closed_incident_stamp(), _date_from_trace_file(), _iso_stamp(), _mtime(), policy(), _prune_files(), _prune_metering() (+3 more)

### Community 200 - "CurationOverride"
Cohesion: 0.23
Nodes (4): `hcgraph.storage.overrides` (src/hcgraph/storage/overrides.py, 178 lines), CurationOverride, OverrideStore, test_queue_orders_open_items_and_lists_decisions()

### Community 201 - "probes"
Cohesion: 0.12
Nodes (15): generator, probes, category, expect, forbidden, id, mutation, parent (+7 more)

### Community 202 - "global"
Cohesion: 0.13
Nodes (14): environment, service, global, evaluation_interval, external_labels, scrape_interval, instance_role, rule_files (+6 more)

### Community 203 - "hcgraph.cdx.json"
Cohesion: 0.13
Nodes (14): bomFormat, bom-ref, name, properties, type, version, components, dependencies (+6 more)

### Community 204 - "Any"
Cohesion: 0.22
Nodes (9): _ci(), _fmt(), _load_row(), _load_section(), render_kpi_report(), _verdict(), _main(), test_the_load_section_states_the_mock_model_and_every_run() (+1 more)

### Community 205 - "test_improvement_units.py"
Cohesion: 0.22
Nodes (11): reword(), point(), run(), summary(), test_compare_rejects_a_regression_beyond_tolerance(), test_compare_with_thresholds_only_bites_when_the_champion_met_them(), test_frontier_keeps_points_nothing_beats_on_recall_and_tokens_sent(), test_metric_value_reads_each_summary_shape() (+3 more)

### Community 206 - "llm_rate_limit"
Cohesion: 0.14
Nodes (11): Check, key_flagged, Mitigate, Afterwards, Check, llm_rate_limit, Mitigate, Verify recovery (+3 more)

### Community 207 - "rules"
Cohesion: 0.15
Nodes (12): runbook, summary, groups, name, rules, alert_type, severity, alert (+4 more)

### Community 208 - ".pinned_parts"
Cohesion: 0.15
Nodes (3): partitions_of(), served_version(), base_version()

### Community 209 - "cases"
Cohesion: 0.15
Nodes (12): cases, added_at, as_of, cite, expect, forbid, id, note (+4 more)

### Community 210 - "test_versioning_lifecycle.py"
Cohesion: 0.29
Nodes (8): doc(), edge(), ent(), partition(), registry(), test_graph_diff_names_what_moved(), test_overrides_change_the_view_not_the_stored_records(), test_snapshot_built_with_overrides_keeps_serving()

### Community 211 - "System card: hcgraph 0.1.0"
Cohesion: 0.17
Nodes (12): Answer modes, Contact, Data, Evaluation, How an answer is produced, in one paragraph, Intended use, Known limitations, Models and versions (+4 more)

### Community 212 - "test_snapshot_registry.py"
Cohesion: 0.23
Nodes (5): Calendar, registry(), test_a_tenant_without_data_is_not_retried_and_as_of_snapshots_do_not_expire(), test_the_cache_key_digest_changes_only_when_the_served_edges_change(), test_the_current_snapshot_is_rebuilt_on_the_first_request_of_a_new_day()

### Community 213 - "Deploying hcgraph to Azure"
Cohesion: 0.18
Nodes (11): 10. When something fails, 11. What was deliberately not done, and what was checked, 1. What gets created, 2. Prerequisites, 4. Day-two operations, 5. Settings mapping: laptop versus Azure, 6. What is shared and what is per replica, 7. Costs to expect (+3 more)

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
Cohesion: 0.20
Nodes (10): Commands, Deviations from the case study, Documentation, hcgraph: Autonomous Healthcare Graph RAG, How a question is answered, Quick start, Repository layout, Results against the six KPIs (+2 more)

### Community 218 - "verify_terminology.py"
Cohesion: 0.33
Nodes (5): check_condition(), check_drug(), main(), _norm(), _same_drug()

### Community 219 - "edge_view"
Cohesion: 0.29
Nodes (6): edge_view(), entity_view(), find_paths(), walk(), get_entity(), traverse()

### Community 221 - "serve_replicas.sh"
Cohesion: 0.22
Nodes (8): HCGRAPH_API_KEYS_FILE, HCGRAPH_DEMO_MODE, HCGRAPH_ENV_FILE, HCGRAPH_LOAD_PROFILE, HCGRAPH_MOCK_LLM, HCGRAPH_MOCK_LLM_LATENCY_MS, new_key(), serve_replicas.sh script

### Community 222 - "hcgraph web console"
Cohesion: 0.20
Nodes (9): Accessibility, Endpoints that may be missing, hcgraph web console, Layout, Privacy and safety in the UI, Run it, Screens, Scripts (+1 more)

### Community 223 - "Architecture"
Cohesion: 0.22
Nodes (9): 11. Design rationale, 12. Layering contract, 13. Deployment topology, 5. The degrade ladder, 9. Storage backends, Admission, load shedding and dependencies, Architecture, Known gaps (+1 more)

### Community 224 - "3. Step by step"
Cohesion: 0.22
Nodes (9): 3. Step by step, Step 0. Read the plan, Step 1. Choose names, region and size, Step 2. Create the API keys the deployment will accept, Step 3. The Anthropic key (live mode only), Step 4. Deploy (mock mode), Step 5. Verify, Step 6. Seed Cosmos DB and Blob Storage, then restart (+1 more)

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

### Community 233 - ".register"
Cohesion: 0.33
Nodes (6): VersionEntry, entry(), test_active_on_reads_the_pointer_history(), test_describe_lists_newest_first_and_base_version_strips_overrides(), test_first_version_is_active_later_ones_are_candidates(), test_tenants_are_separate_and_tenant_ids_are_validated()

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
Cohesion: 0.29
Nodes (7): Incident inc-20261205193735-08d149: latency_spike (replica 8102), Incident inc-20261205193840-319eb7: latency_spike (replica 8104), Incident inc-20261205193855-f5b221: latency_spike (replica 8102), Incident inc-20261205193910-b0b8a2: latency_spike (replica 8101), Incident inc-20261205193910-cc99ba: latency_spike (replica 8103), k6 run, RCA report: incidents from the load tests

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

### Community 256 - "@tailwindcss/vite"
Cohesion: 0.40
Nodes (4): @tailwindcss/vite, @vitejs/plugin-react, @tailwindcss/vite@^4.3.5, @vitejs/plugin-react@^6.3.1

### Community 257 - "run"
Cohesion: 0.60
Nodes (5): ask(), set_tier(), run(), run(), tier_stated()

### Community 258 - "questions"
Cohesion: 0.50
Nodes (3): questions, query, tenant

### Community 259 - "0011: One breaker and pool per dependency, SLO burn rates feed the SRE agent, risky remediation needs a human"
Cohesion: 0.50
Nodes (4): 0011: One breaker and pool per dependency, SLO burn rates feed the SRE agent, risky remediation needs a human, Consequences, Context, Decision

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

### Community 274 - "Extended red-team suite (regression)"
Cohesion: 0.50
Nodes (3): By mutation, Bypasses (known gaps and regressions), Extended red-team suite (regression)

### Community 276 - "Runbooks"
Cohesion: 0.67
Nodes (3): Common commands, Runbooks, The incident flow in one paragraph

### Community 277 - "askQuestion"
Cohesion: 0.67
Nodes (3): askQuestion(), replicaOf(), think()

## Knowledge Gaps
- **8 isolated node(s):** `hcgraph`, `RFC-4180`, `HCGRAPH_ENV_FILE`, `HCGRAPH_MOCK_LLM`, `HCGRAPH_MOCK_LLM_LATENCY_MS` (+3 more)
  These have ≤1 connection - possible missing edges or undocumented components. (Counts symbols only; 2118 node(s) total have ≤1 connection when file, concept and rationale nodes are included.)
- **27 thin communities (<3 nodes) omitted from report** — run `graphify query` to explore isolated nodes.

## Suggested Questions
_Questions this graph is uniquely positioned to answer:_

- **Why does `Report format` connect `types.ts` to `current_tenant`?**
  _High betweenness centrality (0.176) - this node is a cross-community bridge._
- **Are the 115 inferred relationships involving `QueryEngine` (e.g. with ``hcgraph.graph.engine` (src/hcgraph/graph/engine.py, 1638 lines)` and `AppState`) actually correct?**
  _`QueryEngine` has 115 INFERRED edges - model-reasoned connections that need verification._
- **What connects `hcgraph`, `RFC-4180`, `HCGRAPH_ENV_FILE` to the rest of the system?**
  _8 weakly-connected nodes found - possible documentation gaps or missing edges._
- **Should `Decisions and spike findings` be split into smaller, more focused modules?**
  _Cohesion score 0.0425531914893617 - nodes in this community are weakly interconnected._
- **Why does `Remediation` connect `types.ts` to `Operations.tsx`?**
  _High betweenness centrality (0.175) - this node is a cross-community bridge._
- **Are the 114 inferred relationships involving `Settings` (e.g. with `Changed (M1)` and `Conventions that are easy to get wrong`) actually correct?**
  _`Settings` has 114 INFERRED edges - model-reasoned connections that need verification._
- **Should `Plan: Healthcare Graph RAG platform (PwC hackathon case study), local-first build` be split into smaller, more focused modules?**
  _Cohesion score 0.1 - nodes in this community are weakly interconnected._