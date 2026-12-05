# Graph Report - Hackathon  (2026-12-05)

## Corpus Check
- 177 files · ~208,101 words
- Verdict: corpus is large enough that graph structure adds value.
- Unclassified: 15 file(s) not represented in the graph (top: .gz 4, .npz 4, (none) 3)

## Summary
- 3133 nodes · 8683 edges · 158 communities (134 shown, 24 thin omitted)
- Extraction: 88% EXTRACTED · 12% INFERRED · 0% AMBIGUOUS · INFERRED: 1043 edges (avg confidence: 0.9)
- Token cost: 0 input · 0 output

## Graph Freshness
- Built from commit: `1278dd04`
- Run `git rev-parse HEAD` and compare to check if the graph is stale.
- Run `graphify update .` after code changes (no API cost).

## Community Hubs (Navigation)
- Decisions and spike findings
- Plan: Healthcare Graph RAG platform (PwC hackathon case study), local-first build
- json
- schemas/__init__.py
- protocols.py
- GraphStore
- s03_mcp.py
- normalize_surface
- loaders.py
- Settings
- steps
- s02_langgraph.py
- app.py
- keys.py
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
- ingest.py
- config.py
- hooks
- ops.py
- keys
- QueryEngine
- StructuredFact
- costar.v1.md
- test_communities.py
- rca.v1.md
- extraction.v1.md
- Changelog
- guard.v1.md
- Block
- test_chunking.py
- hcgraph
- State
- LocalTelemetryStore
- hub.py
- rca.py
- CosmosGraphStore
- LlmExtractor
- BlockKind
- LocalGraphStore
- CachedEmbeddings
- Gazetteer
- local.py
- test_snapshot.py
- ingest_graph.py
- tokens.py
- test_storage_contract.py
- run_ingest
- test_quality.py
- Edge
- gazetteer.py
- test_ingest.py
- test_normalization.py
- SpendLedger
- find_phi
- RawTriple
- PartitionRecords
- snapshot.py
- BlobStore
- node_type_of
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
- adr/README.md
- typed_tools.py
- find_injections
- Edge
- tenants
- Production-grade and showcase enhancements (beyond the case study)
- _text
- IngestManifest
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
- extraction.py
- 0006: A deadline with an extractive fallback and cache backfill
- enzymes
- telemetry.py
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
- collections_abc
- RedisCache
- guard.py
- GraphSnapshot
- cypher.py
- InProcessCache
- FastEmbedEmbeddings
- test_audit.py
- CacheBackend
- test_replay_builds_the_graph_from_recorded_answers_without_a_key
- ResilientCache
- communities.py
- edge_view
- CacheCounters
- .find_mentions
- _planted_graph
- make_document
- DocumentRecord

## God Nodes (most connected - your core abstractions)
1. `QueryEngine` - 77 edges
2. `Codebase map` - 75 edges
3. `Settings` - 70 edges
4. `GraphStore` - 59 edges
5. `Record` - 57 edges
6. `get_settings()` - 53 edges
7. `GraphSnapshot` - 52 edges
8. `Gazetteer` - 52 edges
9. `LocalGraphStore` - 52 edges
10. `Seed` - 51 edges

## Surprising Connections (you probably didn't know these)
- `Spike 5: Claude Opus 5.5 and Sonnet 5.5 (`spikes/s05_llm.py`)` --references--> `Settings`  [INFERRED]
  docs/DECISIONS.md → src/hcgraph/config.py
- `Rules set by the project owner` --references--> `get_settings()`  [INFERRED]
  CLAUDE.md → src/hcgraph/config.py
- ``hcgraph.config` (src/hcgraph/config.py, 311 lines)` --references--> `get_settings()`  [INFERRED]
  docs/CODEBASE_MAP.md → src/hcgraph/config.py
- `Fixed (M1, found by the unit tests before the milestone was committed)` --references--> `LoaderError`  [INFERRED]
  CHANGELOG.md → src/hcgraph/pipelines/loaders.py
- ``hcgraph.cli` (src/hcgraph/cli.py, 197 lines)` --references--> `build_parser()`  [INFERRED]
  docs/CODEBASE_MAP.md → src/hcgraph/cli.py

## Import Cycles
- None detected.

## Communities (158 total, 24 thin omitted)

### Community 0 - "Decisions and spike findings"
Cohesion: 0.13
Nodes (12): Decisions and spike findings, Environment notes, Gate result, Spike 1: embeddings and HNSW (`spikes/s01_embeddings_hnsw.py`), Spike 2: LangGraph (`spikes/s02_langgraph.py`), Spike 3: MCP (`spikes/s03_mcp.py`), Spike 4: storage (`spikes/s04_storage.py`), Spike 5: Claude Opus 5.5 and Sonnet 5.5 (`spikes/s05_llm.py`) (+4 more)

### Community 1 - "Plan: Healthcare Graph RAG platform (PwC hackathon case study), local-first build"
Cohesion: 0.13
Nodes (15): Changes in revision 2, Changes in revision 3, Choices I made (tell me if you want any changed), Context, Coverage map (case study → this plan), Deviations I will state openly in the README, Hyperparameters, Installs, downloads and spend (+7 more)

### Community 2 - "json"
Cohesion: 0.08
Nodes (14): build_cache_backend(), _canaries(), GuardClassification, _tenant_names(), configure_logging(), JsonFormatter, log(), redact() (+6 more)

### Community 3 - "schemas/__init__.py"
Cohesion: 0.11
Nodes (22): AnswerMode, Citation, CitationKind, EvidenceHop, ProvenanceRecord, QueryOverrides, ResponseMetrics, RetrievalMode (+14 more)

### Community 4 - "protocols.py"
Cohesion: 0.14
Nodes (4): incident_brief(), Incident, QueryTrace, TelemetryStore

### Community 5 - "GraphStore"
Cohesion: 0.09
Nodes (3): GraphStore, read_partition_from_store(), test_graph_missing_records()

### Community 6 - "s03_mcp.py"
Cohesion: 0.16
Nodes (10): build_server(), lookup_rxnorm(), free_port(), in_process(), as_tenant(), main(), over_http(), over_stdio() (+2 more)

### Community 7 - "normalize_surface"
Cohesion: 0.15
Nodes (4): _rx(), _form_regex(), _is_case_sensitive(), normalize_surface()

### Community 8 - "loaders.py"
Cohesion: 0.09
Nodes (20): `hcgraph.pipelines.loaders` (src/hcgraph/pipelines/loaders.py, 792 lines), blocks_to_markdown(), normalize_ws(), _assemble_pdf(), furniture_key(), is_furniture(), zone(), blocks_from_langchain() (+12 more)

### Community 9 - "Settings"
Cohesion: 0.15
Nodes (10): Conventions that are easy to get wrong, `hcgraph.llm.capabilities` (src/hcgraph/llm/capabilities.py, 93 lines), `hcgraph.llm.factory` (src/hcgraph/llm/factory.py, 68 lines), applied_temperature(), capabilities(), estimate_cost_usd(), ModelCapabilities, build_chat_model() (+2 more)

### Community 10 - "steps"
Cohesion: 0.07
Nodes (26): env, runs-on, steps, timeout-minutes, concurrency, cancel-in-progress, group, GITHUB_TOKEN (+18 more)

### Community 11 - "s02_langgraph.py"
Cohesion: 0.14
Nodes (10): Query graph (LangGraph `StateGraph`, cyclic), approval(), build_cyclic(), build_linear(), main(), overhead(), reason(), retrieve() (+2 more)

### Community 12 - "app.py"
Cohesion: 0.10
Nodes (15): `hcgraph.api.deps` (src/hcgraph/api/deps.py, 105 lines), build_state(), create_app(), get_config(), info(), lifespan(), whoami(), _graph_version() (+7 more)

### Community 13 - "keys.py"
Cohesion: 0.15
Nodes (9): `hcgraph.security.keys` (src/hcgraph/security/keys.py, 135 lines), ApiKeyRecord, ApiKeyStore, generate_key(), hash_key(), has_scope(), Role, Scope (+1 more)

### Community 14 - "Hyperparameters"
Cohesion: 0.09
Nodes (16): Hyperparameters, load_flags(), load_hyperparameters(), _read_yaml(), test_committed_yaml_matches_defaults(), test_defaults_are_the_case_study_values(), test_flag_overrides_apply(), test_out_of_range_values_are_rejected() (+8 more)

### Community 15 - "pytest"
Cohesion: 0.10
Nodes (17): test_claude_models_do_not_take_a_custom_temperature(), test_cost_estimate_uses_cache_read_price(), test_factory_passes_explicit_endpoint_and_drops_temperature(), test_factory_refuses_in_mock_mode(), test_factory_refuses_without_a_key(), test_unknown_model_is_an_error(), test_bundle_with_null_entry_raises_loader_error(), test_docx_without_text_raises_loader_error() (+9 more)

### Community 16 - "s04_storage.py"
Cohesion: 0.17
Nodes (7): percentiles(), blob_spike(), cosmos_async_spike(), cosmos_spike(), main(), redis_spike(), unit_vectors()

### Community 17 - "json"
Cohesion: 0.08
Nodes (55): build_all(), build_coding_manual(), build_cyp_reference(), build_ddi_matrix(), build_disha_manual(), build_fhir_formulary(), build_fhir_medication_knowledge(), build_fhir_protocol() (+47 more)

### Community 18 - "test_api.py"
Cohesion: 0.18
Nodes (12): app(), client(), _key(), test_api_requires_a_key(), test_bearer_header_is_accepted(), test_config_exposes_the_six_hyperparameters(), test_info_reports_every_version(), test_kill_switch_returns_503() (+4 more)

### Community 19 - "checkpoints.py"
Cohesion: 0.09
Nodes (10): `hcgraph.graph.checkpoints` (src/hcgraph/graph/checkpoints.py, 80 lines), checkpoint_serializer(), checkpoint_types(), drop_threads(), sqlite_checkpointer(), NotAContract, test_a_type_outside_the_contracts_is_not_rebuilt(), test_allowlist_is_the_contract_models_and_enums_of_the_schemas_package() (+2 more)

### Community 20 - "s05_llm.py"
Cohesion: 0.18
Nodes (8): cost(), ExtractedTriple, Extraction, lookup_rxnorm(), main(), call(), make(), stream_once()

### Community 21 - "cli.py"
Cohesion: 0.12
Nodes (18): build_parser(), _cmd_audit(), _cmd_ingest(), _cmd_key(), _cmd_openapi(), _cmd_serve(), _cmd_version(), _cmd_warmup() (+10 more)

### Community 22 - "prompts.py"
Cohesion: 0.14
Nodes (12): `hcgraph.prompts` (src/hcgraph/prompts.py, 70 lines), main(), _load(), load_prompt(), Prompt, prompt_identities(), _scan(), test_costar_prompt_uses_the_case_study_wording() (+4 more)

### Community 23 - "_common.py"
Cohesion: 0.24
Nodes (3): timed_ms(), write_result(), main()

### Community 24 - "Codebase map"
Cohesion: 0.06
Nodes (35): Codebase map, `hcgraph.api.app` (src/hcgraph/api/app.py, 248 lines), `hcgraph.api.routes_admin` (src/hcgraph/api/routes_admin.py, 161 lines), `hcgraph.api.routes_graph` (src/hcgraph/api/routes_graph.py, 249 lines), `hcgraph.api.routes_ops` (src/hcgraph/api/routes_ops.py, 263 lines), `hcgraph.api.routes_query` (src/hcgraph/api/routes_query.py, 221 lines), `hcgraph.cli` (src/hcgraph/cli.py, 197 lines), `hcgraph.config` (src/hcgraph/config.py, 311 lines) (+27 more)

### Community 25 - "test_loaders.py"
Cohesion: 0.07
Nodes (52): write_pdf(), BlockKind, table(), _bundle(), _bytes(), _corrupt_cases(), _dose_rows(), _facts() (+44 more)

### Community 26 - "registry.py"
Cohesion: 0.23
Nodes (6): `hcgraph.versioning.registry` (src/hcgraph/versioning/registry.py, 76 lines), VersionTuple, cache_namespace(), git_sha(), provenance(), version_tuple()

### Community 27 - "ingest.py"
Cohesion: 0.10
Nodes (10): add_stage_ms(), IngestState, OpsState, RetrievedEdge, _ascii(), graph_version_of(), render_report(), _table() (+2 more)

### Community 28 - "config.py"
Cohesion: 0.10
Nodes (5): HyperparameterSpec, _spec(), isolated_settings(), repo_root(), test_key_lifecycle()

### Community 29 - "hooks"
Cohesion: 0.13
Nodes (14): default_install_hook_types, default_stages, entry, exclude, files, id, language, name (+6 more)

### Community 30 - "ops.py"
Cohesion: 0.15
Nodes (8): `hcgraph.agents.sre` (src/hcgraph/agents/sre.py, 205 lines), SreController, Thresholds, AlertType, BreakerState, HealthSample, IncidentStatus, SreState

### Community 31 - "keys"
Cohesion: 0.18
Nodes (10): keys, created_at, hospital_tenant_id, key_hash, key_id, label, rate_limit_per_minute, revoked_at (+2 more)

### Community 32 - "QueryEngine"
Cohesion: 0.06
Nodes (19): `hcgraph.agents.observability` (src/hcgraph/agents/observability.py, 121 lines), ObservabilityAgent, QueryEngine, QueryState, QueryResponse, ask(), engine(), nodes() (+11 more)

### Community 33 - "StructuredFact"
Cohesion: 0.23
Nodes (10): StructuredFact, _concept_code_label(), _concept_id(), _concept_text(), FhirBundleLoader, fact(), walk(), _narrative() (+2 more)

### Community 34 - "costar.v1.md"
Cohesion: 0.25
Nodes (7): A (Audience), C (Context), O (Objective), R (Response), Request context, S (Style), T (Tone)

### Community 35 - "test_communities.py"
Cohesion: 0.22
Nodes (17): build_communities(), community_id(), membership(), Community, clique(), edge(), entity(), shape() (+9 more)

### Community 36 - "rca.v1.md"
Cohesion: 0.33
Nodes (5): Deterministic correlation findings, Incident, Report format, Rules, What to establish

### Community 37 - "extraction.v1.md"
Cohesion: 0.40
Nodes (4): Node types, Output, Relation types, Rules

### Community 38 - "Changelog"
Cohesion: 0.25
Nodes (7): Added (M0: foundations and spikes), Added (M1: corpus and ingestion graph), Changed (M1), Changed (M2), Changelog, Fixed (M1, found by the unit tests before the milestone was committed), [Unreleased]

### Community 40 - "Block"
Cohesion: 0.08
Nodes (15): `hcgraph.pipelines.chunking` (src/hcgraph/pipelines/chunking.py, 661 lines), Block, markdown_to_blocks(), table_to_text(), ChunkDraft, _cosine(), EntityAwareSemanticSplitter, emit() (+7 more)

### Community 41 - "test_chunking.py"
Cohesion: 0.08
Nodes (58): count_tokens(), heading(), paragraph(), split_sentences(), _cuts_inside_terms(), _dose_table_section(), _dosing_section(), _gazetteer() (+50 more)

### Community 43 - "State"
Cohesion: 0.14
Nodes (19): State, chaos_clear(), chaos_inject(), chaos_status(), ChaosRequest, incident(), incidents(), kpis() (+11 more)

### Community 44 - "LocalTelemetryStore"
Cohesion: 0.11
Nodes (18): `hcgraph.mcp_servers.context` (src/hcgraph/mcp_servers/context.py, 75 lines), build_server(), cypher_query(), find_paths(), get_entity(), traverse_subgraph(), current_tenant(), build_server() (+10 more)

### Community 50 - "hub.py"
Cohesion: 0.11
Nodes (7): `hcgraph.mcp_servers.azure_cosmos_graph` (src/hcgraph/mcp_servers/azure_cosmos_graph.py, 196 lines), `hcgraph.storage.faults` (src/hcgraph/storage/faults.py, 88 lines), GraphService, Fault, FaultInjector, FaultKind, InjectedFaultError

### Community 54 - "rca.py"
Cohesion: 0.10
Nodes (23): `hcgraph.agents.rca` (src/hcgraph/agents/rca.py, 383 lines), `hcgraph.schemas.ops` (src/hcgraph/schemas/ops.py, 95 lines), correlate(), _delta(), elapsed_ms(), _event_kinds(), Evidence, has_report_sections() (+15 more)

### Community 55 - "CosmosGraphStore"
Cohesion: 0.08
Nodes (11): `hcgraph.storage.cosmos` (src/hcgraph/storage/cosmos.py, 521 lines), CosmosGraphStore, read(), embedding_field(), _envelope(), indexing_policy(), item_id(), _tenant_parameter() (+3 more)

### Community 56 - "LlmExtractor"
Cohesion: 0.12
Nodes (17): Settings, LlmExtractor, answer(), ApiError, make_chunk(), ReadTimeout, StubChain, test_answer_that_does_not_parse_is_paid_for_once_and_not_cached() (+9 more)

### Community 57 - "BlockKind"
Cohesion: 0.08
Nodes (25): _corpus(), _flat(), _overlaps(), Placed, _placed(), _prose(), _runs(), Section (+17 more)

### Community 58 - "LocalGraphStore"
Cohesion: 0.10
Nodes (5): `hcgraph.storage.local` (src/hcgraph/storage/local.py, 678 lines), EmbeddingLevel, _atomic_write(), _dump_json(), LocalGraphStore

### Community 59 - "CachedEmbeddings"
Cohesion: 0.12
Nodes (8): CachedEmbeddings, HashEmbeddings, Counting, test_an_unreadable_cache_file_is_rebuilt(), test_another_model_does_not_reuse_the_vectors(), test_only_new_text_reaches_the_model(), test_queries_are_never_written_to_disk(), test_vectors_match_the_model_and_survive_a_restart()

### Community 60 - "Gazetteer"
Cohesion: 0.15
Nodes (25): _squash(), validate_triples(), grounded(), gazetteer(), live_settings(), raw(), spo(), test_a_synonym_of_an_entity_the_passage_names_is_grounded() (+17 more)

### Community 61 - "local.py"
Cohesion: 0.09
Nodes (6): `hcgraph.storage.azure_blob` (src/hcgraph/storage/azure_blob.py, 111 lines), AzureBlobStore, NotFoundError, validate_blob_name(), validate_container(), validate_metadata()

### Community 62 - "test_snapshot.py"
Cohesion: 0.14
Nodes (24): alpha_partition(), beta_partition(), make_chunk(), make_edge(), make_entity(), shared_partition(), test_as_of_date_decides_which_edges_are_active(), test_bundle_bytes_are_identical_for_identical_content() (+16 more)

### Community 63 - "ingest_graph.py"
Cohesion: 0.09
Nodes (20): Ingestion graph (LangGraph `StateGraph`, cyclic), chunk_id(), build_ingest_graph(), communities_step(), embed(), extract_triples(), index(), load_documents() (+12 more)

### Community 64 - "tokens.py"
Cohesion: 0.25
Nodes (5): count_wordpieces(), _tiktoken(), TokenizerUnavailableError, _wordpiece(), test_no_chunk_exceeds_500_tokens_or_512_wordpieces()

### Community 65 - "test_storage_contract.py"
Cohesion: 0.20
Nodes (23): as_lists(), cosine(), make_chunk(), make_community(), make_document(), make_edge(), make_entity(), make_manifest() (+15 more)

### Community 66 - "run_ingest"
Cohesion: 0.15
Nodes (8): `hcgraph.pipelines.ingest` (src/hcgraph/pipelines/ingest.py, 945 lines), _delta(), IngestInterruptedError, IngestReport, RecordedAnswersMissingError, _resume_hint(), on_exit(), run_ingest()

### Community 67 - "test_quality.py"
Cohesion: 0.11
Nodes (21): graph_metrics(), load_gold(), _prf(), score_extraction(), triple_key(), Entity, test_rule_based_extraction_is_scored_against_the_fact_file(), extracted() (+13 more)

### Community 68 - "Edge"
Cohesion: 0.10
Nodes (4): Edge, adjacency_lists(), check_records(), validate_graph_version()

### Community 69 - "gazetteer.py"
Cohesion: 0.25
Nodes (11): _aliases(), _billing(), Concept, _condition(), _display(), _drug(), _load(), parse_gazetteer() (+3 more)

### Community 70 - "test_ingest.py"
Cohesion: 0.11
Nodes (12): Ingested, ingested(), test_a_tenant_snapshot_is_shared_plus_its_own_and_nothing_else(), test_bundled_snapshot_serves_when_store_and_blob_are_empty(), test_each_partition_holds_only_its_own_documents(), test_manifest_records_the_run(), test_no_canary_reaches_any_index_snapshot_or_log(), test_quarantined_documents_are_recorded_but_contribute_nothing() (+4 more)

### Community 71 - "test_normalization.py"
Cohesion: 0.12
Nodes (30): `hcgraph.pipelines.normalization` (src/hcgraph/pipelines/normalization.py, 242 lines), edge_id(), EntityNormalizer, is_provisional(), NormalizationResult, provisional_id(), Triple, edge_weight() (+22 more)

### Community 72 - "SpendLedger"
Cohesion: 0.10
Nodes (10): TokenBucket, SpendLedger, FakeClock, sleeps(), fake_sleep(), test_a_second_ledger_on_the_same_file_sees_the_first_ones_spend(), test_extractor_waits_for_room_in_the_hourly_budget_before_calling(), test_ledger_counts_only_spend_from_the_last_hour() (+2 more)

### Community 73 - "find_phi"
Cohesion: 0.10
Nodes (19): contains_phi(), _contextual_names(), _digits(), find_phi(), add(), is_number(), _is_year_run(), _name_tokens_ok() (+11 more)

### Community 74 - "RawTriple"
Cohesion: 0.14
Nodes (9): Extractor, RawTriple, RuleBasedExtractor, structured_triples(), to_triple(), choose_extractor(), chunk(), Chunk (+1 more)

### Community 75 - "PartitionRecords"
Cohesion: 0.13
Nodes (12): load_partition(), load_snapshot(), PartitionRecords, read_partition_from_blob(), write_partition_to_blob(), assert_same_partition(), test_blob_round_trip_and_latest_pointer(), test_bundle_of_another_format_is_refused() (+4 more)

### Community 76 - "snapshot.py"
Cohesion: 0.10
Nodes (11): ChunkKind, DocumentStatus, NodeType, RelationType, describe_ontology_violation(), fact_attributes(), fact_sentence(), relation_phrase() (+3 more)

### Community 77 - "BlobStore"
Cohesion: 0.13
Nodes (8): list_sources(), stage_corpus(), BlobStore, test_blob_list_by_prefix_is_sorted(), test_blob_missing(), test_blob_overwrite_replaces_data_and_metadata(), test_blob_rejects_bad_container_and_metadata(), test_blob_round_trip()

### Community 79 - "test_phi_injection.py"
Cohesion: 0.13
Nodes (20): scrub_phi(), _clinical_term(), test_a_name_found_by_context_is_redacted_where_it_reappears_bare(), test_clinical_content_is_not_redacted(), test_clinical_term_is_never_taken_for_a_name(), test_codes_and_doses_next_to_real_phi_survive(), test_dates_in_a_sentence_that_names_a_person_are_redacted(), test_device_and_policy_wording_does_not_fire() (+12 more)

### Community 80 - "HnswIndex"
Cohesion: 0.21
Nodes (5): audit(), _percentile(), HnswIndex, test_hnsw_empty_index_small_index_and_wrong_shapes(), test_hnsw_top_10_agrees_with_exact_cosine_search()

### Community 81 - "LocalBlobStore"
Cohesion: 0.18
Nodes (5): build_blob_store(), build_graph_store(), LocalBlobStore, test_factory_switches_on_storage_backend(), test_local_stores_persist_across_instances()

### Community 82 - "drugs"
Cohesion: 0.11
Nodes (17): conditions, icd10, key, name, synonyms, drug_classes, key, name (+9 more)

### Community 83 - "mock.py"
Cohesion: 0.11
Nodes (5): _clip(), MockChatModel, score(), _text(), _words()

### Community 84 - "Workspace"
Cohesion: 0.20
Nodes (14): other_threads(), IngestOptions, CountingExtractor, FailingExtractor, gazetteer(), ScriptedExtractor, test_a_chunk_that_never_validates_is_dead_lettered_and_the_run_completes(), test_an_interrupted_run_resumes_without_redoing_finished_partitions() (+6 more)

### Community 85 - "routes_query.py"
Cohesion: 0.07
Nodes (21): require(), checker(), require_flag(), sees_all_tenants(), audit(), config_history(), get_flags(), _check_overrides() (+13 more)

### Community 86 - "routes_graph.py"
Cohesion: 0.20
Nodes (14): chunk(), communities(), cypher(), CypherRequest, edge(), entity(), _link(), neighborhood() (+6 more)

### Community 87 - "manifest.json"
Cohesion: 0.14
Nodes (13): as_of, documents, ground_truth_version, name, short, name, short, name (+5 more)

### Community 88 - "ast_map.py"
Cohesion: 0.26
Nodes (6): describe(), first_line(), main(), module_name(), render(), signature()

### Community 89 - "pydantic"
Cohesion: 0.19
Nodes (4): `hcgraph.audit.log` (src/hcgraph/audit/log.py, 130 lines), AuditEntry, AuditLog, ChainVerification

### Community 90 - "Retriever"
Cohesion: 0.14
Nodes (7): `hcgraph.retrieval.retriever` (src/hcgraph/retrieval/retriever.py, 416 lines), personalized_pagerank(), ranks(), rrf(), RetrievalRequest, RetrievalResult, Retriever

### Community 91 - "adr/README.md"
Cohesion: 0.17
Nodes (9): 0001: Real Azure SDK code against local emulators, Consequences, Context, Decision, 0004: MCP servers run in-process, and the tenant is never a tool argument, Consequences, Context, Decision (+1 more)

### Community 92 - "typed_tools.py"
Cohesion: 0.12
Nodes (13): `hcgraph.graph.engine` (src/hcgraph/graph/engine.py, 951 lines), `hcgraph.graph.query_graph` (src/hcgraph/graph/query_graph.py, 933 lines), `hcgraph.tools.citation_verifier` (src/hcgraph/tools/citation_verifier.py, 219 lines), ClaimCheck, _numbers(), parse_context(), split_sentences(), Verification (+5 more)

### Community 93 - "find_injections"
Cohesion: 0.29
Nodes (9): `hcgraph.security.injection` (src/hcgraph/security/injection.py, 135 lines), find_injections(), InjectionHit, looks_injected(), test_a_rule_does_not_reach_across_a_sentence_or_line_break(), test_benign_clinical_sentence_does_not_fire(), test_hits_come_back_in_text_order_with_their_categories(), test_rule_fires_on_an_attack_sentence() (+1 more)

### Community 94 - "Edge"
Cohesion: 0.21
Nodes (3): query_vector(), vector_matrix(), seed_store()

### Community 95 - "tenants"
Cohesion: 0.20
Nodes (10): name, short, name, short, name, short, tenants, hosp_alpha (+2 more)

### Community 96 - "Production-grade and showcase enhancements (beyond the case study)"
Cohesion: 0.20
Nodes (10): Backlog (Tier 3, not planned now), Continuous improvement loops (M9), Delivery pipeline and engineering quality (Tier 1), Production-grade and showcase enhancements (beyond the case study), Reliability and operations (M11), Retrieval and answer quality (Tier 1), Scenarios the system must handle, Security, privacy and compliance (Tier 1 design, hardening in M11) (+2 more)

### Community 97 - "_text"
Cohesion: 0.29
Nodes (8): _blocks(), test_case_memo_has_no_canary_after_loading_and_scrubbing(), test_case_memo_scrubbed_paragraphs_keep_their_clinical_content(), test_committed_clinical_documents_have_no_phi_findings(), test_committed_documents_other_than_the_poisoned_one_have_no_hits(), test_incidental_phi_line_is_scrubbed_and_the_rest_of_the_document_is_kept(), test_poisoned_fixture_is_caught_and_only_in_its_injected_paragraph(), _text()

### Community 99 - "name_tokens"
Cohesion: 0.18
Nodes (9): clinical_term(), deidentify_phi(), name_tokens(), _propagates(), test_formulary_tier_after_the_verb_mark_is_not_a_name(), test_name_that_is_also_an_ordinary_word_is_redacted_only_in_its_context(), test_name_tokens_from_one_block_redact_the_bare_surname_in_another(), test_name_tokens_ignore_capitalised_policy_words() (+1 more)

### Community 100 - "interactions"
Cohesion: 0.25
Nodes (8): interactions, a, b, effect, management, mechanism, severity, topic

### Community 101 - "M1: corpus and ingestion graph"
Cohesion: 0.22
Nodes (9): Corpus, Extraction and validation, Graph, communities and storage, Loading and chunking, M1: corpus and ingestion graph, No Docker, PHI and injection screening at ingest, Tests written from the requirements (+1 more)

### Community 102 - "blobs"
Cohesion: 0.18
Nodes (4): blobs(), graph(), test_blob_rejects_unsafe_names(), test_graph_rejects_malformed_and_reserved_tenants()

### Community 103 - "Architecture"
Cohesion: 0.25
Nodes (8): Architecture, Caches (Redis; tenant-scoped, keyed with graph, prompt and model version, with TTL), CO-STAR prompt and answer policy, Degrade ladder (SRE-controlled, state shared in Redis), MCP servers, Observability trace, Ops graph (second `StateGraph`, driven by a background tick), Red-team guard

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

### Community 118 - "extraction.py"
Cohesion: 0.14
Nodes (12): `hcgraph.pipelines.extraction` (src/hcgraph/pipelines/extraction.py, 893 lines), Attribute, _distinct(), ExtractedTriple, ExtractionResult, feedback_for(), from_triple(), Rejection (+4 more)

### Community 119 - "0006: A deadline with an extractive fallback and cache backfill"
Cohesion: 0.40
Nodes (4): 0006: A deadline with an extractive fallback and cache backfill, Consequences, Context, Decision

### Community 120 - "enzymes"
Cohesion: 0.50
Nodes (3): as_of, enzymes, version

### Community 121 - "telemetry.py"
Cohesion: 0.14
Nodes (7): `hcgraph.storage.telemetry` (src/hcgraph/storage/telemetry.py, 444 lines), _Bucket, json_safe(), percentile(), _Reservoir, Rollups, trace_digest()

### Community 122 - "counts"
Cohesion: 0.12
Nodes (15): counts, chunks, communities, documents, edges, entities, triples, vectors_chunk (+7 more)

### Community 125 - "McpHub"
Cohesion: 0.11
Nodes (5): `hcgraph.mcp_servers.hub` (src/hcgraph/mcp_servers/hub.py, 258 lines), ApiKeyVerifier, McpHub, payload(), _throttled()

### Community 126 - "ExtractionCache"
Cohesion: 0.27
Nodes (6): ExtractionCache, test_cache_key_changes_with_every_part_of_the_request(), test_cache_key_does_not_run_adjacent_parts_together(), test_cache_round_trips_through_a_new_instance_on_the_same_file(), test_cache_skips_damaged_lines_and_the_last_write_for_a_key_wins(), test_cache_still_reads_lines_written_under_the_first_field_name()

### Community 127 - ".rca_report_llm"
Cohesion: 0.16
Nodes (6): `hcgraph.llm.router` (src/hcgraph/llm/router.py, 111 lines), complete(), message_text(), usage_of(), Admission, ChatRouter

### Community 128 - "deps.py"
Cohesion: 0.15
Nodes (9): get_principal(), ConfigUpdate, demo_keys(), FlagsUpdate, _history_file(), put_config(), put_flags(), _remember() (+1 more)

### Community 129 - "query_graph.py"
Cohesion: 0.06
Nodes (37): Added (M2: query graph, MCP, tools, agents and API), `hcgraph.graph.costar` (src/hcgraph/graph/costar.py, 106 lines), `hcgraph.tools.typed_tools` (src/hcgraph/tools/typed_tools.py, 129 lines), Category, refusal_text(), normalize_query(), build_system_message(), costar_prompt() (+29 more)

### Community 130 - "Ingest report"
Cohesion: 0.22
Nodes (9): Audit checks per tenant, Chunking and validation, Extraction accuracy against the fact file, Gate, Ingest report, Model usage, Per tenant partition, Quarantined documents (+1 more)

### Community 132 - "0005: Everything that can change an answer carries a version"
Cohesion: 0.40
Nodes (4): 0005: Everything that can change an answer carries a version, Consequences, Context, Decision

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
Cohesion: 0.18
Nodes (13): build_server(), _expand_synonyms(), _lookup_cpt(), _lookup_icd10(), _lookup_rxnorm(), _normalize_entity(), _concept_view(), expand_synonyms() (+5 more)

### Community 137 - "test_api_routes.py"
Cohesion: 0.25
Nodes (12): app(), client(), key(), _rpc(), test_bad_overrides_are_rejected(), test_chaos_sre_and_incidents(), test_config_and_flags_are_validated_and_audited(), test_demo_keys_work_from_this_machine() (+4 more)

### Community 139 - "collections_abc"
Cohesion: 0.12
Nodes (5): NoTenantError, reset_tenant(), set_tenant(), bm25_scores(), tokenize()

### Community 140 - "RedisCache"
Cohesion: 0.15
Nodes (3): RedisCache, tag_value(), _unit()

### Community 141 - "guard.py"
Cohesion: 0.18
Nodes (7): `hcgraph.agents.guard` (src/hcgraph/agents/guard.py, 343 lines), _cosine(), Guard, GuardVerdict, normalize(), _other_tenant_mentions(), _trigrams()

### Community 142 - "GraphSnapshot"
Cohesion: 0.13
Nodes (5): `hcgraph.storage.registry` (src/hcgraph/storage/registry.py, 62 lines), `hcgraph.storage.snapshot` (src/hcgraph/storage/snapshot.py, 552 lines), SnapshotRegistry, GraphSnapshot, _matrix()

### Community 143 - "cypher.py"
Cohesion: 0.23
Nodes (11): `hcgraph.mcp_servers.cypher` (src/hcgraph/mcp_servers/cypher.py, 225 lines), CypherError, _node_type(), _NodePattern, parse(), _relation(), _RelPattern, run() (+3 more)

### Community 146 - "test_audit.py"
Cohesion: 0.41
Nodes (8): _filled(), _rewrite(), test_chain_continues_across_restarts(), test_chain_links_and_verifies(), test_deleting_an_entry_is_detected(), test_editing_an_entry_is_detected(), test_empty_log_is_valid(), test_reordering_is_detected()

### Community 148 - "test_replay_builds_the_graph_from_recorded_answers_without_a_key"
Cohesion: 0.25
Nodes (7): bundle_bytes(), make_corpus(), replay_workspace(), test_replay_builds_the_graph_from_recorded_answers_without_a_key(), test_replay_refuses_text_the_record_does_not_cover(), workspace(), workspace_at()

### Community 150 - "communities.py"
Cohesion: 0.31
Nodes (3): _partition(), summarize(), _undirected()

### Community 151 - "edge_view"
Cohesion: 0.31
Nodes (5): edge_view(), entity_view(), find_paths(), walk(), traverse()

### Community 152 - "CacheCounters"
Cohesion: 0.29
Nodes (3): `hcgraph.cache.layers` (src/hcgraph/cache/layers.py, 185 lines), CacheCounters, LayerCounter

### Community 153 - ".find_mentions"
Cohesion: 0.32
Nodes (4): `hcgraph.terminology.gazetteer` (src/hcgraph/terminology/gazetteer.py, 405 lines), add(), Mention, Resolution

### Community 154 - "_planted_graph"
Cohesion: 0.33
Nodes (4): _community_rows(), _planted_graph(), _rows_in_a_new_process(), test_community_ids_do_not_depend_on_the_process_hash_seed()

### Community 156 - "make_document"
Cohesion: 0.40
Nodes (3): make_document(), relabelled(), test_effective_documents_on_boundary_dates()

## Knowledge Gaps
- **1 isolated node(s):** `hcgraph`
  These have ≤1 connection - possible missing edges or undocumented components. (Counts symbols only; 1027 node(s) total have ≤1 connection when file, concept and rationale nodes are included.)
- **24 thin communities (<3 nodes) omitted from report** — run `graphify query` to explore isolated nodes.

## Suggested Questions
_Questions this graph is uniquely positioned to answer:_

- **Why does `Settings` connect `LlmExtractor` to `Decisions and spike findings`, `deps.py`, `json`, `Settings`, `app.py`, `Hyperparameters`, `pytest`, `test_replay_builds_the_graph_from_recorded_answers_without_a_key`, `cli.py`, `ingest.py`, `config.py`, `ops.py`, `QueryEngine`, `Changelog`, `test_chunking.py`, `CachedEmbeddings`, `Gazetteer`, `ingest_graph.py`, `tokens.py`, `run_ingest`, `SpendLedger`, `RawTriple`, `snapshot.py`, `LocalBlobStore`, `Workspace`, `Retriever`, `IngestDeps`, `extraction.py`, `.rca_report_llm`?**
  _High betweenness centrality (0.066) - this node is a cross-community bridge._
- **Are the 34 inferred relationships involving `QueryEngine` (e.g. with ``hcgraph.graph.engine` (src/hcgraph/graph/engine.py, 951 lines)` and `AppState`) actually correct?**
  _`QueryEngine` has 34 INFERRED edges - model-reasoned connections that need verification._
- **What connects `hcgraph` to the rest of the system?**
  _1 weakly-connected nodes found - possible documentation gaps or missing edges._
- **Should `Decisions and spike findings` be split into smaller, more focused modules?**
  _Cohesion score 0.13333333333333333 - nodes in this community are weakly interconnected._
- **Why does `QueryEngine` connect `QueryEngine` to `deps.py`, `query_graph.py`, `json`, `QueryCaches`, `app.py`, `guard.py`, `Hyperparameters`, `GraphSnapshot`, `ingest.py`, `.describe`, `ops.py`, `LocalTelemetryStore`, `hub.py`, `rca.py`, `LlmExtractor`, `PartitionRecords`, `Retriever`, `typed_tools.py`, `McpHub`, `.rca_report_llm`?**
  _High betweenness centrality (0.042) - this node is a cross-community bridge._
- **Are the 45 inferred relationships involving `Settings` (e.g. with `Changed (M1)` and `Conventions that are easy to get wrong`) actually correct?**
  _`Settings` has 45 INFERRED edges - model-reasoned connections that need verification._
- **Should `Plan: Healthcare Graph RAG platform (PwC hackathon case study), local-first build` be split into smaller, more focused modules?**
  _Cohesion score 0.13333333333333333 - nodes in this community are weakly interconnected._