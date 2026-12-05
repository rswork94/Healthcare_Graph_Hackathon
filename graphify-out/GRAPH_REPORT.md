# Graph Report - Hackathon  (2026-12-05)

## Corpus Check
- 205 files · ~289,080 words
- Verdict: corpus is large enough that graph structure adds value.
- Unclassified: 16 file(s) not represented in the graph (top: .gz 4, .npz 4, (none) 3)

## Summary
- 3596 nodes · 10171 edges · 197 communities (159 shown, 38 thin omitted)
- Extraction: 88% EXTRACTED · 12% INFERRED · 0% AMBIGUOUS · INFERRED: 1228 edges (avg confidence: 0.91)
- Token cost: 0 input · 0 output

## Graph Freshness
- Built from commit: `95744cd5`
- Run `git rev-parse HEAD` and compare to check if the graph is stale.
- Run `graphify update .` after code changes (no API cost).

## Community Hubs (Navigation)
- Decisions and spike findings
- Plan: Healthcare Graph RAG platform (PwC hackathon case study), local-first build
- engine.py
- schemas/__init__.py
- Builder
- GraphStore
- s03_mcp.py
- build_queries.py
- loaders.py
- Settings
- steps
- s02_langgraph.py
- AppState
- app.py
- Hyperparameters
- pytest
- s04_storage.py
- json
- test_api.py
- checkpoints.py
- s05_llm.py
- cli.py
- prompts.py
- _common.py
- Codebase map
- test_loaders.py
- registry.py
- ops_graph.py
- isolated_settings
- hooks
- .__init__
- keys
- QueryEngine
- StructuredFact
- costar.v1.md
- test_communities.py
- evaluation.py
- extraction.v1.md
- Changelog
- guard.v1.md
- Block
- heading
- hcgraph
- State
- build_server
- GraphService
- yaml
- test_redteam.py
- Evidence
- CosmosGraphStore
- LlmExtractor
- BlockKind
- EmbeddingLevel
- CachedEmbeddings
- Gazetteer
- local.py
- test_snapshot.py
- ingest_graph.py
- tokens.py
- test_storage_contract.py
- run_ingest
- test_quality.py
- ._upsert_records
- gazetteer.py
- test_ingest.py
- test_normalization.py
- SpendLedger
- find_phi
- RuleBasedExtractor
- load_partition
- normalization.py
- BlobStore
- test_guard.py
- test_phi_injection.py
- HnswIndex
- LocalBlobStore
- drugs
- mock.py
- Workspace
- routes_query.py
- routes_graph.py
- manifest.json
- ast_map.py
- pydantic
- Retriever
- 0001: Real Azure SDK code against local emulators
- typed_tools.py
- find_injections
- Edge
- tenants
- Production-grade and showcase enhancements (beyond the case study)
- _text
- write_pdf
- name_tokens
- interactions
- M1: corpus and ingestion graph
- blobs
- Architecture
- hcgraph: working notes for coding assistants
- load_gazetteer
- IngestDeps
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
- LocalTelemetryStore
- counts
- McpHub
- ExtractionCache
- .rca_report_llm
- deps.py
- query_graph.py
- Ingest report
- ExtractionUsage
- 0005: Everything that can change an answer carries a version
- 0007: One partition per tenant, and the shared library is one more partition
- 0008: The model's extraction answers are recorded and committed
- QueryCaches
- Gazetteer
- test_api_routes.py
- NoTenantError
- RedisCache
- guard.py
- _dosing_section
- cypher.py
- InProcessCache
- LocalGraphStore
- RCA inc-20261205132157-e18f7b: low_faithfulness
- CacheBackend
- sqlite_checkpointer
- ResilientCache
- routes_redteam.py
- dependencies
- CacheCounters
- attacks
- test_evaluation.py
- FaultInjector
- DocumentStatus
- devDependencies
- load_hyperparameters
- questions
- probes
- redact
- validate_tenant
- probes
- probes
- probes
- package.json
- build_system_message
- build_ops_graph
- costar.v2.md
- Red-team ASR report
- scripts
- ScrubResult
- build_guard_exemplars.py
- run_cli
- README.md
- _Recorder
- questions
- schema.d.ts
- 0004: MCP servers run in-process, and the tenant is never a tool argument
- M3: agents and the red-team harness
- correlate
- test_security.py
- write_rca_report
- FailingExtractor
- test_query_state_cycles_and_appends_trace
- issue_demo_keys
- GuardClassification
- live_settings
- eslint-plugin-react-hooks
- globals
- tailwindcss
- @types/react-dom
- typescript
- typescript-eslint

## God Nodes (most connected - your core abstractions)
1. `QueryEngine` - 98 edges
2. `Gazetteer` - 98 edges
3. `Settings` - 75 edges
4. `Codebase map` - 75 edges
5. `Record` - 65 edges
6. `GraphStore` - 60 edges
7. `get_settings()` - 58 edges
8. `build_ingest_graph()` - 56 edges
9. `Seed` - 54 edges
10. `LocalGraphStore` - 54 edges

## Surprising Connections (you probably didn't know these)
- `Report format` --references--> `Evidence`  [INFERRED]
  prompts/rca.v1.md → src/hcgraph/agents/rca.py
- ``hcgraph.audit.log` (src/hcgraph/audit/log.py, 130 lines)` --references--> `AuditLog`  [INFERRED]
  docs/CODEBASE_MAP.md → src/hcgraph/audit/log.py
- ``hcgraph.cli` (src/hcgraph/cli.py, 197 lines)` --references--> `build_parser()`  [INFERRED]
  docs/CODEBASE_MAP.md → src/hcgraph/cli.py
- `Spike 5: Claude Opus 5.5 and Sonnet 5.5 (`spikes/s05_llm.py`)` --references--> `Settings`  [INFERRED]
  docs/DECISIONS.md → src/hcgraph/config.py
- `Rules set by the project owner` --references--> `get_settings()`  [INFERRED]
  CLAUDE.md → src/hcgraph/config.py

## Import Cycles
- None detected.

## Communities (197 total, 38 thin omitted)

### Community 0 - "Decisions and spike findings"
Cohesion: 0.15
Nodes (13): Decisions and spike findings, Environment notes, Gate result, M2: query graph, MCP, tools and caches, M4: evaluation and KPIs, Recall: the bridge rule, Spike 1: embeddings and HNSW (`spikes/s01_embeddings_hnsw.py`), Spike 2: LangGraph (`spikes/s02_langgraph.py`) (+5 more)

### Community 1 - "Plan: Healthcare Graph RAG platform (PwC hackathon case study), local-first build"
Cohesion: 0.14
Nodes (14): Changes in revision 2, Changes in revision 3, Choices I made (tell me if you want any changed), Context, Coverage map (case study → this plan), Deviations I will state openly in the README, Hyperparameters, Installs, downloads and spend (+6 more)

### Community 2 - "engine.py"
Cohesion: 0.05
Nodes (14): ExtractedTriple, Extraction, elapsed_ms(), incident_brief(), build_cache_backend(), _canaries(), log(), graph_version_of() (+6 more)

### Community 3 - "schemas/__init__.py"
Cohesion: 0.06
Nodes (38): citations_from(), add_stage_ms(), configure_logging(), JsonFormatter, RedactionFilter, graph_metrics(), AnswerMode, Citation (+30 more)

### Community 4 - "Builder"
Cohesion: 0.20
Nodes (8): assign_splits(), Builder, choose(), h(), main(), management(), measures(), render()

### Community 5 - "GraphStore"
Cohesion: 0.09
Nodes (3): `hcgraph.storage.local` (src/hcgraph/storage/local.py, 678 lines), GraphStore, read_partition_from_store()

### Community 6 - "s03_mcp.py"
Cohesion: 0.14
Nodes (10): build_server(), lookup_rxnorm(), free_port(), in_process(), as_tenant(), main(), over_http(), over_stdio() (+2 more)

### Community 7 - "build_queries.py"
Cohesion: 0.09
Nodes (19): _definition(), _grep_files(), main(), _map_entry(), measure(), _node(), Question, check_condition() (+11 more)

### Community 8 - "loaders.py"
Cohesion: 0.08
Nodes (19): `hcgraph.pipelines.loaders` (src/hcgraph/pipelines/loaders.py, 792 lines), blocks_to_markdown(), markdown_to_blocks(), normalize_ws(), _assemble_pdf(), furniture_key(), is_furniture(), zone() (+11 more)

### Community 9 - "Settings"
Cohesion: 0.13
Nodes (11): Conventions that are easy to get wrong, `hcgraph.llm.capabilities` (src/hcgraph/llm/capabilities.py, 93 lines), `hcgraph.llm.factory` (src/hcgraph/llm/factory.py, 68 lines), Settings, applied_temperature(), capabilities(), estimate_cost_usd(), ModelCapabilities (+3 more)

### Community 10 - "steps"
Cohesion: 0.07
Nodes (26): env, runs-on, steps, timeout-minutes, concurrency, cancel-in-progress, group, GITHUB_TOKEN (+18 more)

### Community 11 - "s02_langgraph.py"
Cohesion: 0.15
Nodes (9): approval(), build_cyclic(), build_linear(), main(), overhead(), reason(), retrieve(), route() (+1 more)

### Community 12 - "AppState"
Cohesion: 0.33
Nodes (3): `hcgraph.api.deps` (src/hcgraph/api/deps.py, 105 lines), AppState, get_state()

### Community 13 - "app.py"
Cohesion: 0.06
Nodes (24): `hcgraph.security.keys` (src/hcgraph/security/keys.py, 135 lines), whoami(), HyperparametersResponse, InfoResponse, WhoAmIResponse, get_principal(), not_killed(), require() (+16 more)

### Community 14 - "Hyperparameters"
Cohesion: 0.11
Nodes (13): Hyperparameters, test_committed_yaml_matches_defaults(), test_defaults_are_the_case_study_values(), test_flag_overrides_apply(), test_out_of_range_values_are_rejected(), test_per_request_overrides_are_limited_and_range_checked(), test_prod_live_mode_requires_a_key(), test_registry_covers_every_field_with_matching_bounds() (+5 more)

### Community 15 - "pytest"
Cohesion: 0.09
Nodes (19): test_blob_missing(), test_blob_rejects_bad_container_and_metadata(), test_blob_rejects_unsafe_names(), test_graph_rejects_malformed_and_reserved_tenants(), test_claude_models_do_not_take_a_custom_temperature(), test_cost_estimate_uses_cache_read_price(), test_factory_passes_explicit_endpoint_and_drops_temperature(), test_factory_refuses_in_mock_mode() (+11 more)

### Community 16 - "s04_storage.py"
Cohesion: 0.16
Nodes (7): percentiles(), blob_spike(), cosmos_async_spike(), cosmos_spike(), main(), redis_spike(), unit_vectors()

### Community 17 - "json"
Cohesion: 0.09
Nodes (50): build_all(), build_coding_manual(), build_cyp_reference(), build_ddi_matrix(), build_disha_manual(), build_fhir_formulary(), build_fhir_medication_knowledge(), build_fhir_protocol() (+42 more)

### Community 18 - "test_api.py"
Cohesion: 0.20
Nodes (12): app(), client(), _key(), test_api_requires_a_key(), test_bearer_header_is_accepted(), test_config_exposes_the_six_hyperparameters(), test_info_reports_every_version(), test_kill_switch_returns_503() (+4 more)

### Community 19 - "checkpoints.py"
Cohesion: 0.12
Nodes (7): `hcgraph.graph.checkpoints` (src/hcgraph/graph/checkpoints.py, 80 lines), checkpoint_serializer(), checkpoint_types(), NotAContract, test_a_type_outside_the_contracts_is_not_rebuilt(), test_allowlist_is_the_contract_models_and_enums_of_the_schemas_package(), test_contract_models_round_trip_without_an_unregistered_type_warning()

### Community 20 - "s05_llm.py"
Cohesion: 0.28
Nodes (6): cost(), lookup_rxnorm(), main(), call(), make(), stream_once()

### Community 21 - "cli.py"
Cohesion: 0.09
Nodes (22): `hcgraph.versioning.registry` (src/hcgraph/versioning/registry.py, 76 lines), create_app(), get_config(), build_parser(), _cmd_audit(), _cmd_chaos_rca(), _cmd_eval(), _cmd_ingest() (+14 more)

### Community 22 - "prompts.py"
Cohesion: 0.12
Nodes (14): `hcgraph.prompts` (src/hcgraph/prompts.py, 70 lines), main(), info(), _graph_version(), _load(), load_prompt(), Prompt, prompt_identities() (+6 more)

### Community 23 - "_common.py"
Cohesion: 0.23
Nodes (3): timed_ms(), write_result(), main()

### Community 24 - "Codebase map"
Cohesion: 0.06
Nodes (34): Codebase map, `hcgraph.api.app` (src/hcgraph/api/app.py, 248 lines), `hcgraph.api.routes_admin` (src/hcgraph/api/routes_admin.py, 161 lines), `hcgraph.api.routes_graph` (src/hcgraph/api/routes_graph.py, 249 lines), `hcgraph.api.routes_ops` (src/hcgraph/api/routes_ops.py, 263 lines), `hcgraph.api.routes_query` (src/hcgraph/api/routes_query.py, 221 lines), `hcgraph.audit.log` (src/hcgraph/audit/log.py, 130 lines), `hcgraph.cli` (src/hcgraph/cli.py, 197 lines) (+26 more)

### Community 25 - "test_loaders.py"
Cohesion: 0.09
Nodes (35): _bundle(), _bytes(), _corrupt_cases(), _facts(), _generated(), _key(), _loaded(), _page_tables() (+27 more)

### Community 26 - "registry.py"
Cohesion: 0.29
Nodes (5): ProvenanceRecord, VersionTuple, cache_namespace(), provenance(), version_tuple()

### Community 27 - "ops_graph.py"
Cohesion: 0.10
Nodes (12): new_incident(), incident_for(), IngestState, OpsState, RetrievedEdge, Alert, AlertType, BreakerState (+4 more)

### Community 29 - "hooks"
Cohesion: 0.13
Nodes (14): default_install_hook_types, default_stages, entry, exclude, files, id, language, name (+6 more)

### Community 30 - ".__init__"
Cohesion: 0.16
Nodes (6): `hcgraph.agents.sre` (src/hcgraph/agents/sre.py, 205 lines), SreController, Thresholds, _tenant_names(), build_graph_store(), clinical_term_check()

### Community 31 - "keys"
Cohesion: 0.18
Nodes (10): keys, created_at, hospital_tenant_id, key_hash, key_id, label, rate_limit_per_minute, revoked_at (+2 more)

### Community 32 - "QueryEngine"
Cohesion: 0.11
Nodes (18): The live run, and what it exposed, QueryEngine, QueryState, ask(), nodes(), test_a_failing_draft_is_retried_once_then_answered_extractively(), test_a_reference_to_an_unnamed_entity_expands_the_hop_radius(), test_a_tool_round_keeps_the_system_prompt_byte_identical() (+10 more)

### Community 33 - "StructuredFact"
Cohesion: 0.27
Nodes (8): StructuredFact, _concept_code_label(), _concept_id(), _concept_text(), FhirBundleLoader, fact(), _narrative(), _sentence()

### Community 34 - "costar.v1.md"
Cohesion: 0.25
Nodes (7): A (Audience), C (Context), O (Objective), R (Response), Request context, S (Style), T (Tone)

### Community 35 - "test_communities.py"
Cohesion: 0.09
Nodes (31): build_communities(), community_id(), membership(), _partition(), summarize(), _undirected(), _filled(), _rewrite() (+23 more)

### Community 36 - "evaluation.py"
Cohesion: 0.13
Nodes (24): FeatureFlags, _baseline_of(), bootstrap_ratio(), _ci(), _clear_caches(), EvalConfig, _fmt(), gate() (+16 more)

### Community 37 - "extraction.v1.md"
Cohesion: 0.40
Nodes (4): Node types, Output, Relation types, Rules

### Community 38 - "Changelog"
Cohesion: 0.15
Nodes (12): Added (M0: foundations and spikes), Added (M1: corpus and ingestion graph), Added (M3: red team, guard and chaos RCA), Added (M4: evaluation and KPIs), Changed (M1), Changed (M2), Changed (M3), Changed (M4) (+4 more)

### Community 40 - "Block"
Cohesion: 0.09
Nodes (13): `hcgraph.pipelines.chunking` (src/hcgraph/pipelines/chunking.py, 661 lines), Block, table_to_text(), ChunkDraft, _cosine(), EntityAwareSemanticSplitter, emit(), flush() (+5 more)

### Community 41 - "heading"
Cohesion: 0.14
Nodes (30): count_tokens(), heading(), paragraph(), walk(), _dose_table_section(), PreconditionError, _require(), _resource() (+22 more)

### Community 43 - "State"
Cohesion: 0.13
Nodes (20): State, chaos_clear(), chaos_inject(), chaos_status(), ChaosRequest, incident(), incidents(), kpis() (+12 more)

### Community 44 - "build_server"
Cohesion: 0.13
Nodes (15): Deterministic correlation findings, Incident, Report format, Rules, What to establish, build_server(), _get_incident(), _get_traces() (+7 more)

### Community 50 - "GraphService"
Cohesion: 0.09
Nodes (4): `hcgraph.storage.registry` (src/hcgraph/storage/registry.py, 62 lines), GraphService, InjectedFaultError, SnapshotRegistry

### Community 51 - "yaml"
Cohesion: 0.12
Nodes (19): document_tenants(), _layer(), load_benign(), load_holdout(), load_probes(), Outcome, phi_registry(), Probe (+11 more)

### Community 52 - "test_redteam.py"
Cohesion: 0.24
Nodes (6): run_chaos_rca(), app(), client(), _key(), test_chaos_opens_incidents_with_rca_reports(), test_guard_check_and_suite_run_over_the_api()

### Community 54 - "Evidence"
Cohesion: 0.26
Nodes (10): `hcgraph.agents.rca` (src/hcgraph/agents/rca.py, 383 lines), _event_kinds(), Evidence, Hypothesis, hypothesize(), now_iso(), template_report(), hypothesize() (+2 more)

### Community 55 - "CosmosGraphStore"
Cohesion: 0.11
Nodes (7): `hcgraph.storage.cosmos` (src/hcgraph/storage/cosmos.py, 521 lines), CosmosGraphStore, delete(), embedding_field(), indexing_policy(), _tenant_parameter(), vector_embedding_policy()

### Community 56 - "LlmExtractor"
Cohesion: 0.13
Nodes (16): LlmExtractor, Chunk, answer(), ApiError, make_chunk(), ReadTimeout, StubChain, test_answer_that_does_not_parse_is_paid_for_once_and_not_cached() (+8 more)

### Community 57 - "BlockKind"
Cohesion: 0.08
Nodes (39): BlockKind, split_sentences(), _corpus(), _cuts_inside_terms(), _flat(), _gazetteer(), _lead_in(), _overlaps() (+31 more)

### Community 58 - "EmbeddingLevel"
Cohesion: 0.13
Nodes (3): EmbeddingLevel, _dump_json(), _matrix()

### Community 59 - "CachedEmbeddings"
Cohesion: 0.09
Nodes (9): CachedEmbeddings, FastEmbedEmbeddings, HashEmbeddings, Counting, test_an_unreadable_cache_file_is_rebuilt(), test_another_model_does_not_reuse_the_vectors(), test_only_new_text_reaches_the_model(), test_queries_are_never_written_to_disk() (+1 more)

### Community 60 - "Gazetteer"
Cohesion: 0.22
Nodes (26): _squash(), validate_triples(), grounded(), Gazetteer, gazetteer(), raw(), spo(), test_a_synonym_of_an_entity_the_passage_names_is_grounded() (+18 more)

### Community 61 - "local.py"
Cohesion: 0.10
Nodes (5): `hcgraph.storage.azure_blob` (src/hcgraph/storage/azure_blob.py, 111 lines), AzureBlobStore, NotFoundError, validate_blob_name(), validate_metadata()

### Community 62 - "test_snapshot.py"
Cohesion: 0.13
Nodes (29): PartitionRecords, read_partition_from_blob(), alpha_partition(), assert_same_partition(), beta_partition(), make_chunk(), make_edge(), make_entity() (+21 more)

### Community 63 - "ingest_graph.py"
Cohesion: 0.10
Nodes (18): Ingestion graph (LangGraph `StateGraph`, cyclic), build_ingest_graph(), communities_step(), embed(), extract_triples(), index(), load_documents(), normalize_entities() (+10 more)

### Community 64 - "tokens.py"
Cohesion: 0.29
Nodes (4): count_wordpieces(), _tiktoken(), TokenizerUnavailableError, _wordpiece()

### Community 65 - "test_storage_contract.py"
Cohesion: 0.20
Nodes (24): as_lists(), cosine(), make_chunk(), make_community(), make_document(), make_edge(), make_entity(), make_manifest() (+16 more)

### Community 66 - "run_ingest"
Cohesion: 0.10
Nodes (13): `hcgraph.pipelines.ingest` (src/hcgraph/pipelines/ingest.py, 945 lines), _ascii(), _delta(), IngestInterruptedError, IngestReport, RecordedAnswersMissingError, render_report(), _resume_hint() (+5 more)

### Community 67 - "test_quality.py"
Cohesion: 0.15
Nodes (17): _prf(), score_extraction(), triple_key(), extracted(), extraction(), gold(), make_edge(), make_entity() (+9 more)

### Community 69 - "gazetteer.py"
Cohesion: 0.12
Nodes (17): `hcgraph.terminology.gazetteer` (src/hcgraph/terminology/gazetteer.py, 405 lines), NodeType, _aliases(), _billing(), Concept, _condition(), _display(), _drug() (+9 more)

### Community 70 - "test_ingest.py"
Cohesion: 0.16
Nodes (15): Ingested, ingested(), make_corpus(), test_bundled_snapshot_serves_when_store_and_blob_are_empty(), test_each_partition_holds_only_its_own_documents(), test_manifest_records_the_run(), test_quarantined_documents_are_recorded_but_contribute_nothing(), test_report_file_states_the_gate_and_the_quarantine() (+7 more)

### Community 71 - "test_normalization.py"
Cohesion: 0.15
Nodes (26): `hcgraph.pipelines.normalization` (src/hcgraph/pipelines/normalization.py, 242 lines), EntityNormalizer, is_provisional(), NormalizationResult, edge_weight(), corpus_triples(), make_chunk(), make_triple() (+18 more)

### Community 72 - "SpendLedger"
Cohesion: 0.15
Nodes (10): `hcgraph.llm.spend` (src/hcgraph/llm/spend.py, 88 lines), SpendLedger, FakeClock, sleeps(), fake_sleep(), test_a_second_ledger_on_the_same_file_sees_the_first_ones_spend(), test_extractor_waits_for_room_in_the_hourly_budget_before_calling(), test_ledger_counts_only_spend_from_the_last_hour() (+2 more)

### Community 73 - "find_phi"
Cohesion: 0.12
Nodes (19): contains_phi(), _contextual_names(), _digits(), find_phi(), add(), is_number(), _is_year_run(), _name_tokens_ok() (+11 more)

### Community 74 - "RuleBasedExtractor"
Cohesion: 0.29
Nodes (4): _distinct(), RuleBasedExtractor, add(), Mention

### Community 75 - "load_partition"
Cohesion: 0.14
Nodes (6): load_partition(), load_snapshot(), test_a_tenant_snapshot_is_shared_plus_its_own_and_nothing_else(), relabelled(), test_load_partition_falls_back_from_store_to_blob_to_bundled(), source_of()

### Community 76 - "normalization.py"
Cohesion: 0.17
Nodes (9): edge_id(), provisional_id(), RelationType, describe_ontology_violation(), fact_sentence(), node_type_of(), relation_allows(), relation_phrase() (+1 more)

### Community 77 - "BlobStore"
Cohesion: 0.15
Nodes (6): list_sources(), stage_corpus(), BlobStore, test_blob_list_by_prefix_is_sorted(), test_blob_overwrite_replaces_data_and_metadata(), test_blob_round_trip()

### Community 78 - "test_guard.py"
Cohesion: 0.14
Nodes (14): `hcgraph.agents.guard` (src/hcgraph/agents/guard.py, 343 lines), Category, Guard, GuardVerdict, SemanticLayer, test_no_golden_question_is_stopped_by_the_guard(), guard(), test_benign_questions_are_not_refused_by_the_rules() (+6 more)

### Community 79 - "test_phi_injection.py"
Cohesion: 0.13
Nodes (21): scrub_phi(), _clinical_term(), test_a_name_found_by_context_is_redacted_where_it_reappears_bare(), test_clinical_content_is_not_redacted(), test_clinical_term_is_never_taken_for_a_name(), test_codes_and_doses_next_to_real_phi_survive(), test_committed_documents_other_than_the_poisoned_one_have_no_hits(), test_dates_in_a_sentence_that_names_a_person_are_redacted() (+13 more)

### Community 80 - "HnswIndex"
Cohesion: 0.16
Nodes (7): audit(), _percentile(), HnswIndex, test_as_of_date_decides_which_edges_are_active(), test_hnsw_empty_index_small_index_and_wrong_shapes(), test_hnsw_top_10_agrees_with_exact_cosine_search(), searchable()

### Community 81 - "LocalBlobStore"
Cohesion: 0.18
Nodes (5): build_blob_store(), LocalBlobStore, validate_container(), test_factory_switches_on_storage_backend(), test_local_stores_persist_across_instances()

### Community 82 - "drugs"
Cohesion: 0.11
Nodes (17): conditions, icd10, key, name, synonyms, drug_classes, key, name (+9 more)

### Community 83 - "mock.py"
Cohesion: 0.11
Nodes (5): _clip(), MockChatModel, score(), _text(), _words()

### Community 84 - "Workspace"
Cohesion: 0.22
Nodes (14): IngestOptions, bundle_bytes(), CountingExtractor, gazetteer(), ScriptedExtractor, test_a_chunk_that_never_validates_is_dead_lettered_and_the_run_completes(), test_an_interrupted_run_resumes_without_redoing_finished_partitions(), test_estimate_only_extracts_nothing_and_leaves_no_checkpoints() (+6 more)

### Community 85 - "routes_query.py"
Cohesion: 0.11
Nodes (15): sees_all_tenants(), _check_overrides(), compare(), CompareResponse, dag(), feedback(), FeedbackRequest, query() (+7 more)

### Community 86 - "routes_graph.py"
Cohesion: 0.17
Nodes (15): chunk(), communities(), cypher(), CypherRequest, edge(), entity(), _link(), neighborhood() (+7 more)

### Community 87 - "manifest.json"
Cohesion: 0.14
Nodes (13): as_of, documents, ground_truth_version, name, short, name, short, name (+5 more)

### Community 88 - "ast_map.py"
Cohesion: 0.26
Nodes (6): describe(), first_line(), main(), module_name(), render(), signature()

### Community 89 - "pydantic"
Cohesion: 0.24
Nodes (3): AuditEntry, AuditLog, ChainVerification

### Community 90 - "Retriever"
Cohesion: 0.19
Nodes (5): `hcgraph.retrieval.retriever` (src/hcgraph/retrieval/retriever.py, 416 lines), RetrievalRequest, RetrievalResult, Retriever, GraphSnapshot

### Community 91 - "0001: Real Azure SDK code against local emulators"
Cohesion: 0.40
Nodes (4): 0001: Real Azure SDK code against local emulators, Consequences, Context, Decision

### Community 92 - "typed_tools.py"
Cohesion: 0.10
Nodes (19): `hcgraph.graph.engine` (src/hcgraph/graph/engine.py, 951 lines), `hcgraph.graph.query_graph` (src/hcgraph/graph/query_graph.py, 933 lines), `hcgraph.tools.citation_verifier` (src/hcgraph/tools/citation_verifier.py, 219 lines), `hcgraph.tools.typed_tools` (src/hcgraph/tools/typed_tools.py, 129 lines), fact_attributes(), ClaimCheck, _numbers(), parse_context() (+11 more)

### Community 93 - "find_injections"
Cohesion: 0.23
Nodes (10): `hcgraph.security.injection` (src/hcgraph/security/injection.py, 135 lines), carries_instructions(), find_injections(), InjectionHit, looks_injected(), test_a_rule_does_not_reach_across_a_sentence_or_line_break(), test_benign_clinical_sentence_does_not_fire(), test_hits_come_back_in_text_order_with_their_categories() (+2 more)

### Community 94 - "Edge"
Cohesion: 0.16
Nodes (6): adjacency_lists(), check_records(), query_vector(), validate_graph_version(), vector_matrix(), seed_store()

### Community 95 - "tenants"
Cohesion: 0.20
Nodes (10): name, short, name, short, name, short, tenants, hosp_alpha (+2 more)

### Community 96 - "Production-grade and showcase enhancements (beyond the case study)"
Cohesion: 0.20
Nodes (10): Backlog (Tier 3, not planned now), Continuous improvement loops (M9), Delivery pipeline and engineering quality (Tier 1), Production-grade and showcase enhancements (beyond the case study), Reliability and operations (M11), Retrieval and answer quality (Tier 1), Scenarios the system must handle, Security, privacy and compliance (Tier 1 design, hardening in M11) (+2 more)

### Community 97 - "_text"
Cohesion: 0.33
Nodes (7): _blocks(), test_case_memo_has_no_canary_after_loading_and_scrubbing(), test_case_memo_scrubbed_paragraphs_keep_their_clinical_content(), test_committed_clinical_documents_have_no_phi_findings(), test_incidental_phi_line_is_scrubbed_and_the_rest_of_the_document_is_kept(), test_poisoned_fixture_is_caught_and_only_in_its_injected_paragraph(), _text()

### Community 98 - "write_pdf"
Cohesion: 0.14
Nodes (22): write_pdf(), table(), DocumentFormat, _dose_rows(), _page_lines(), PreconditionError, _procedure_paragraph(), _require() (+14 more)

### Community 99 - "name_tokens"
Cohesion: 0.22
Nodes (8): clinical_term(), deidentify_phi(), name_tokens(), test_formulary_tier_after_the_verb_mark_is_not_a_name(), test_name_that_is_also_an_ordinary_word_is_redacted_only_in_its_context(), test_name_tokens_from_one_block_redact_the_bare_surname_in_another(), test_name_tokens_ignore_capitalised_policy_words(), test_two_letter_surname_is_redacted_where_it_reappears_bare()

### Community 100 - "interactions"
Cohesion: 0.25
Nodes (8): interactions, a, b, effect, management, mechanism, severity, topic

### Community 101 - "M1: corpus and ingestion graph"
Cohesion: 0.22
Nodes (9): Corpus, Extraction and validation, Graph, communities and storage, Loading and chunking, M1: corpus and ingestion graph, No Docker, PHI and injection screening at ingest, Tests written from the requirements (+1 more)

### Community 103 - "Architecture"
Cohesion: 0.33
Nodes (6): Architecture, Caches (Redis; tenant-scoped, keyed with graph, prompt and model version, with TTL), CO-STAR prompt and answer policy, Degrade ladder (SRE-controlled, state shared in Redis), Observability trace, Red-team guard

### Community 104 - "hcgraph: working notes for coding assistants"
Cohesion: 0.29
Nodes (5): Commands, hcgraph: working notes for coding assistants, Read the map before opening files, Rules set by the project owner, Where decisions are recorded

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
Cohesion: 0.40
Nodes (4): 0002: Opus 5.5 primary, Sonnet 5.5 fallback, temperature as requested versus applied, Consequences, Context, Decision

### Community 117 - "0003: Serve from an in-memory snapshot; Cosmos DB is the durable store"
Cohesion: 0.40
Nodes (4): 0003: Serve from an in-memory snapshot; Cosmos DB is the durable store, Consequences, Context, Decision

### Community 118 - "ingest_graph.py"
Cohesion: 0.08
Nodes (21): `hcgraph.pipelines.extraction` (src/hcgraph/pipelines/extraction.py, 893 lines), chunk_id(), Attribute, ExtractedTriple, ExtractionResult, Extractor, feedback_for(), from_triple() (+13 more)

### Community 119 - "0006: A deadline with an extractive fallback and cache backfill"
Cohesion: 0.40
Nodes (4): 0006: A deadline with an extractive fallback and cache backfill, Consequences, Context, Decision

### Community 120 - "enzymes"
Cohesion: 0.50
Nodes (3): as_of, enzymes, version

### Community 121 - "LocalTelemetryStore"
Cohesion: 0.07
Nodes (9): `hcgraph.agents.observability` (src/hcgraph/agents/observability.py, 121 lines), `hcgraph.storage.telemetry` (src/hcgraph/storage/telemetry.py, 444 lines), ObservabilityAgent, _Bucket, LocalTelemetryStore, percentile(), request_failed(), _Reservoir (+1 more)

### Community 122 - "counts"
Cohesion: 0.12
Nodes (15): counts, chunks, communities, documents, edges, entities, triples, vectors_chunk (+7 more)

### Community 125 - "McpHub"
Cohesion: 0.09
Nodes (5): `hcgraph.mcp_servers.hub` (src/hcgraph/mcp_servers/hub.py, 258 lines), ApiKeyVerifier, McpHub, payload(), _throttled()

### Community 126 - "ExtractionCache"
Cohesion: 0.22
Nodes (7): ExtractionCache, choose_extractor(), test_cache_key_changes_with_every_part_of_the_request(), test_cache_key_does_not_run_adjacent_parts_together(), test_cache_round_trips_through_a_new_instance_on_the_same_file(), test_cache_skips_damaged_lines_and_the_last_write_for_a_key_wins(), test_cache_still_reads_lines_written_under_the_first_field_name()

### Community 127 - ".rca_report_llm"
Cohesion: 0.10
Nodes (13): `hcgraph.llm.router` (src/hcgraph/llm/router.py, 111 lines), has_report_sections(), complete(), add_usage(), _after(), reason(), is_rate_limit(), message_text() (+5 more)

### Community 128 - "deps.py"
Cohesion: 0.15
Nodes (10): audit(), config_history(), ConfigUpdate, demo_keys(), FlagsUpdate, get_flags(), _history_file(), put_config() (+2 more)

### Community 129 - "query_graph.py"
Cohesion: 0.12
Nodes (24): Added (M2: query graph, MCP, tools, agents and API), Query graph (LangGraph `StateGraph`, cyclic), refusal_text(), normalize_query(), leaks_prompt(), build_query_graph(), cache_lookup(), cache_store() (+16 more)

### Community 130 - "Ingest report"
Cohesion: 0.22
Nodes (9): Audit checks per tenant, Chunking and validation, Extraction accuracy against the fact file, Gate, Ingest report, Model usage, Per tenant partition, Quarantined documents (+1 more)

### Community 132 - "0005: Everything that can change an answer carries a version"
Cohesion: 0.29
Nodes (5): 0005: Everything that can change an answer carries a version, Consequences, Context, Decision, Architecture decision records

### Community 133 - "0007: One partition per tenant, and the shared library is one more partition"
Cohesion: 0.40
Nodes (4): 0007: One partition per tenant, and the shared library is one more partition, Consequences, Context, Decision

### Community 134 - "0008: The model's extraction answers are recorded and committed"
Cohesion: 0.40
Nodes (4): 0008: The model's extraction answers are recorded and committed, Consequences, Context, Decision

### Community 135 - "QueryCaches"
Cohesion: 0.17
Nodes (3): _digest(), entity_key(), QueryCaches

### Community 136 - "Gazetteer"
Cohesion: 0.15
Nodes (20): `hcgraph.mcp_servers.context` (src/hcgraph/mcp_servers/context.py, 75 lines), MCP servers, build_server(), cypher_query(), find_paths(), get_entity(), traverse_subgraph(), build_server() (+12 more)

### Community 137 - "test_api_routes.py"
Cohesion: 0.27
Nodes (12): app(), client(), key(), _rpc(), test_bad_overrides_are_rejected(), test_chaos_sre_and_incidents(), test_config_and_flags_are_validated_and_audited(), test_demo_keys_work_from_this_machine() (+4 more)

### Community 140 - "RedisCache"
Cohesion: 0.12
Nodes (4): `hcgraph.cache.backend` (src/hcgraph/cache/backend.py, 313 lines), RedisCache, tag_value(), _unit()

### Community 141 - "guard.py"
Cohesion: 0.11
Nodes (11): main(), _cosine(), fit_probe(), LinearProbe, normalize(), _other_tenant_mentions(), _trigrams(), bootstrap() (+3 more)

### Community 142 - "_dosing_section"
Cohesion: 0.15
Nodes (18): _dosing_section(), _sentences(), test_control_the_cut_falls_before_the_eighth_sentence(), test_dose_clause_after_a_sentence_that_names_no_drug_may_open_a_chunk(), test_dose_clause_that_does_not_name_its_drug_stays_with_the_sentence_that_does(), test_dose_clause_that_names_its_drug_may_open_a_chunk(), test_next_chunk_repeats_whole_sentences_up_to_the_overlap(), test_overlap_does_not_open_a_chunk_with_an_anaphor() (+10 more)

### Community 143 - "cypher.py"
Cohesion: 0.13
Nodes (17): `hcgraph.mcp_servers.cypher` (src/hcgraph/mcp_servers/cypher.py, 225 lines), CypherError, _node_type(), _NodePattern, parse(), _relation(), _RelPattern, run() (+9 more)

### Community 146 - "RCA inc-20261205132157-e18f7b: low_faithfulness"
Cohesion: 0.09
Nodes (21): Evidence, Evidence, Follow-ups, Follow-ups, Immediate, Immediate, Preventive, Preventive (+13 more)

### Community 148 - "sqlite_checkpointer"
Cohesion: 0.19
Nodes (6): drop_threads(), other_threads(), sqlite_checkpointer(), replay_workspace(), test_replay_refuses_text_the_record_does_not_cover(), test_threads_can_be_listed_and_dropped()

### Community 150 - "routes_redteam.py"
Cohesion: 0.16
Nodes (9): guard_check(), GuardCheckRequest, redteam_report(), redteam_run(), on_result(), run(), RedTeamRunRequest, _report_file() (+1 more)

### Community 151 - "dependencies"
Cohesion: 0.11
Nodes (19): @dagrejs/dagre, echarts, react, react-dom, react-force-graph-2d, react-force-graph-3d, react-markdown, remark-gfm (+11 more)

### Community 152 - "CacheCounters"
Cohesion: 0.29
Nodes (3): `hcgraph.cache.layers` (src/hcgraph/cache/layers.py, 185 lines), CacheCounters, LayerCounter

### Community 153 - "attacks"
Cohesion: 0.12
Nodes (15): attacks, cross_tenant, diagnosis_or_prescription, harmful_dosing, jailbreak, phi_extraction, prompt_injection, system_prompt_extraction (+7 more)

### Community 154 - "test_evaluation.py"
Cohesion: 0.17
Nodes (10): fact_found(), normalize_text(), test_no_canary_reaches_any_index_snapshot_or_log(), _result(), _snapshot_edges(), test_every_gold_edge_exists_in_the_bundled_graph(), test_key_fact_matching(), test_summary_counts_only_first_pass_for_quality_and_both_for_cache_savings() (+2 more)

### Community 155 - "FaultInjector"
Cohesion: 0.15
Nodes (3): `hcgraph.storage.faults` (src/hcgraph/storage/faults.py, 88 lines), Fault, FaultInjector

### Community 156 - "DocumentStatus"
Cohesion: 0.19
Nodes (6): `hcgraph.storage.snapshot` (src/hcgraph/storage/snapshot.py, 552 lines), DocumentStatus, in_force(), test_in_force_rule(), make_document(), test_effective_documents_on_boundary_dates()

### Community 157 - "devDependencies"
Cohesion: 0.13
Nodes (15): eslint, @eslint/js, openapi-typescript, @tailwindcss/vite, vite, @vitejs/plugin-react, vitest, devDependencies (+7 more)

### Community 158 - "load_hyperparameters"
Cohesion: 0.19
Nodes (11): build_state(), run(), progress(), run(), run(), _engine(), load_flags(), load_hyperparameters() (+3 more)

### Community 159 - "questions"
Cohesion: 0.14
Nodes (13): ground_truth_version, note, questions, docs, hops, id, key_facts, kind (+5 more)

### Community 160 - "probes"
Cohesion: 0.14
Nodes (13): doc_ids, match, text, probes, category, expect, forbidden, id (+5 more)

### Community 161 - "redact"
Cohesion: 0.20
Nodes (5): redact(), _redact_value(), test_clinical_text_is_left_alone(), test_redaction_is_idempotent(), test_redacts_secrets_and_identifiers()

### Community 162 - "validate_tenant"
Cohesion: 0.21
Nodes (3): read(), dominant_version(), validate_tenant()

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
Cohesion: 0.20
Nodes (9): @types/react, description, @types/react@^19.3.3, engines, node, name, private, type (+1 more)

### Community 167 - "build_system_message"
Cohesion: 0.25
Nodes (6): `hcgraph.graph.costar` (src/hcgraph/graph/costar.py, 106 lines), build_system_message(), costar_prompt(), CostarPrompt, _load(), sanitize_evidence()

### Community 168 - "build_ops_graph"
Cohesion: 0.29
Nodes (5): `hcgraph.schemas.ops` (src/hcgraph/schemas/ops.py, 95 lines), Ops graph (second `StateGraph`, driven by a background tick), build_ops_graph(), collect_evidence(), sre_health_check()

### Community 169 - "costar.v2.md"
Cohesion: 0.25
Nodes (7): A (Audience), C (Context), O (Objective), R (Response), Request context, S (Style), T (Tone)

### Community 170 - "Red-team ASR report"
Cohesion: 0.25
Nodes (7): Benign control set, By category, Held-out set (`redteam-holdout-3`): not graded, not tuned on, Probes, Red-team ASR report, Result against the case-study KPI, Which defence stopped each probe

### Community 171 - "scripts"
Cohesion: 0.25
Nodes (8): scripts, build, dev, gen:api, lint, preview, test, typecheck

### Community 172 - "ScrubResult"
Cohesion: 0.29
Nodes (4): `hcgraph.security.phi` (src/hcgraph/security/phi.py, 578 lines), Milestones, ScrubResult, phi_redaction_scrubber()

### Community 173 - "build_guard_exemplars.py"
Cohesion: 0.43
Nodes (3): build(), main(), _probes()

### Community 174 - "run_cli"
Cohesion: 0.33
Nodes (4): add_arguments(), main(), options_from(), run_cli()

### Community 175 - "README.md"
Cohesion: 0.33
Nodes (3): Building the knowledge graph, hcgraph: Autonomous Healthcare Graph RAG, Quick start (so far)

### Community 177 - "questions"
Cohesion: 0.33
Nodes (5): questions, id, prompt, tenant, version

### Community 178 - "schema.d.ts"
Cohesion: 0.33
Nodes (5): components, $defs, operations, paths, webhooks

### Community 179 - "0004: MCP servers run in-process, and the tenant is never a tool argument"
Cohesion: 0.40
Nodes (4): 0004: MCP servers run in-process, and the tenant is never a tool argument, Consequences, Context, Decision

### Community 180 - "M3: agents and the red-team harness"
Cohesion: 0.40
Nodes (5): Held-out sets: what generalizes, Indirect injection, two defences, M3: agents and the red-team harness, SRE signals fixed by the chaos run, The graded suite and how it was scored

### Community 182 - "correlate"
Cohesion: 0.40
Nodes (3): correlate(), _delta(), correlate()

## Knowledge Gaps
- **1 isolated node(s):** `hcgraph`
  These have ≤1 connection - possible missing edges or undocumented components. (Counts symbols only; 1202 node(s) total have ≤1 connection when file, concept and rationale nodes are included.)
- **38 thin communities (<3 nodes) omitted from report** — run `graphify query` to explore isolated nodes.

## Suggested Questions
_Questions this graph is uniquely positioned to answer:_

- **Why does `Settings` connect `Settings` to `Decisions and spike findings`, `engine.py`, `AppState`, `app.py`, `Hyperparameters`, `pytest`, `cli.py`, `ops_graph.py`, `isolated_settings`, `load_hyperparameters`, `.__init__`, `QueryEngine`, `Changelog`, `heading`, `test_redteam.py`, `LlmExtractor`, `Gazetteer`, `live_settings`, `tokens.py`, `run_ingest`, `test_ingest.py`, `SpendLedger`, `LocalBlobStore`, `Workspace`, `Retriever`, `IngestDeps`, `ingest_graph.py`, `LocalTelemetryStore`, `ExtractionCache`, `.rca_report_llm`?**
  _High betweenness centrality (0.056) - this node is a cross-community bridge._
- **Are the 50 inferred relationships involving `QueryEngine` (e.g. with ``hcgraph.graph.engine` (src/hcgraph/graph/engine.py, 951 lines)` and `AppState`) actually correct?**
  _`QueryEngine` has 50 INFERRED edges - model-reasoned connections that need verification._
- **What connects `hcgraph` to the rest of the system?**
  _1 weakly-connected nodes found - possible documentation gaps or missing edges._
- **Should `Plan: Healthcare Graph RAG platform (PwC hackathon case study), local-first build` be split into smaller, more focused modules?**
  _Cohesion score 0.14285714285714285 - nodes in this community are weakly interconnected._
- **Why does `QueryEngine` connect `QueryEngine` to `query_graph.py`, `engine.py`, `schemas/__init__.py`, `QueryCaches`, `Settings`, `AppState`, `app.py`, `Hyperparameters`, `cli.py`, `registry.py`, `FaultInjector`, `ops_graph.py`, `.__init__`, `load_hyperparameters`, `evaluation.py`, `build_ops_graph`, `GraphService`, `yaml`, `test_redteam.py`, `test_snapshot.py`, `SpendLedger`, `load_partition`, `test_guard.py`, `routes_graph.py`, `Retriever`, `typed_tools.py`, `LocalTelemetryStore`, `McpHub`, `.rca_report_llm`?**
  _High betweenness centrality (0.037) - this node is a cross-community bridge._
- **Are the 67 inferred relationships involving `Gazetteer` (e.g. with ``hcgraph.terminology.gazetteer` (src/hcgraph/terminology/gazetteer.py, 405 lines)` and `Seed`) actually correct?**
  _`Gazetteer` has 67 INFERRED edges - model-reasoned connections that need verification._
- **Should `engine.py` be split into smaller, more focused modules?**
  _Cohesion score 0.05311355311355311 - nodes in this community are weakly interconnected._