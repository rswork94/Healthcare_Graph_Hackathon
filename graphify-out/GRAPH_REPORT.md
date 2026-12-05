# Graph Report - Hackathon  (2026-12-05)

## Corpus Check
- 145 files · ~163,261 words
- Verdict: corpus is large enough that graph structure adds value.
- Unclassified: 15 file(s) not represented in the graph (top: .gz 4, .npz 4, (none) 3)

## Summary
- 2383 nodes · 6402 edges · 139 communities (113 shown, 26 thin omitted)
- Extraction: 88% EXTRACTED · 12% INFERRED · 0% AMBIGUOUS · INFERRED: 785 edges (avg confidence: 0.9)
- Token cost: 0 input · 0 output

## Graph Freshness
- Built from commit: `46919ec0`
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
- Gazetteer
- Block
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
- test_graph_state.py
- collections_abc
- hooks
- ops.py
- keys
- config.py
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
- heading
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
- ingest.py
- test_quality.py
- Entity
- gazetteer.py
- test_ingest.py
- test_normalization.py
- SpendLedger
- find_phi
- RawTriple
- PartitionRecords
- snapshot.py
- BlobStore
- NodeType
- test_phi_injection.py
- HnswIndex
- LocalBlobStore
- drugs
- EmbeddingLevel
- Workspace
- deps.py
- scrub_phi
- manifest.json
- ast_map.py
- keys.py
- verify_terminology.py
- adr/README.md
- writers.py
- find_injections
- Edge
- tenants
- Production-grade and showcase enhancements (beyond the case study)
- _text
- local.py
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
- Any
- counts
- _assemble_pdf
- ExtractionCache
- ._dir
- _Unit
- chunking.py
- Ingest report
- ExtractionUsage
- 0005: Everything that can change an answer carries a version
- 0007: One partition per tenant, and the shared library is one more partition
- 0008: The model's extraction answers are recorded and committed
- test_security.py
- ._resolve
- PreconditionError

## God Nodes (most connected - your core abstractions)
1. `GraphStore` - 57 edges
2. `LocalGraphStore` - 52 edges
3. `Settings` - 51 edges
4. `Seed` - 51 edges
5. `get_settings()` - 50 edges
6. `Record` - 50 edges
7. `build_ingest_graph()` - 50 edges
8. `Block` - 49 edges
9. `Codebase map` - 45 edges
10. `run_ingest()` - 44 edges

## Surprising Connections (you probably didn't know these)
- `Spike 5: Claude Opus 5.5 and Sonnet 5.5 (`spikes/s05_llm.py`)` --references--> `Settings`  [INFERRED]
  docs/DECISIONS.md → src/hcgraph/config.py
- `Rules set by the project owner` --references--> `get_settings()`  [INFERRED]
  CLAUDE.md → src/hcgraph/config.py
- ``hcgraph.config` (src/hcgraph/config.py, 282 lines)` --references--> `get_settings()`  [INFERRED]
  docs/CODEBASE_MAP.md → src/hcgraph/config.py
- `Fixed (M1, found by the unit tests before the milestone was committed)` --references--> `LoaderError`  [INFERRED]
  CHANGELOG.md → src/hcgraph/pipelines/loaders.py
- ``hcgraph.pipelines.blocks` (src/hcgraph/pipelines/blocks.py, 133 lines)` --references--> `blocks_to_markdown()`  [INFERRED]
  docs/CODEBASE_MAP.md → src/hcgraph/pipelines/blocks.py

## Import Cycles
- None detected.

## Communities (139 total, 26 thin omitted)

### Community 0 - "Decisions and spike findings"
Cohesion: 0.13
Nodes (12): Decisions and spike findings, Environment notes, Gate result, Spike 1: embeddings and HNSW (`spikes/s01_embeddings_hnsw.py`), Spike 2: LangGraph (`spikes/s02_langgraph.py`), Spike 3: MCP (`spikes/s03_mcp.py`), Spike 4: storage (`spikes/s04_storage.py`), Spike 5: Claude Opus 5.5 and Sonnet 5.5 (`spikes/s05_llm.py`) (+4 more)

### Community 1 - "Plan: Healthcare Graph RAG platform (PwC hackathon case study), local-first build"
Cohesion: 0.13
Nodes (15): Changes in revision 2, Changes in revision 3, Choices I made (tell me if you want any changed), Context, Coverage map (case study → this plan), Deviations I will state openly in the README, Hyperparameters, Installs, downloads and spend (+7 more)

### Community 2 - "json"
Cohesion: 0.16
Nodes (9): configure_logging(), JsonFormatter, redact(), _redact_value(), RedactionFilter, test_clinical_text_is_left_alone(), test_json_log_line_is_valid_json_without_the_secret(), test_redaction_is_idempotent() (+1 more)

### Community 3 - "schemas/__init__.py"
Cohesion: 0.12
Nodes (23): AnswerMode, CitationKind, EvidenceHop, ProvenanceRecord, QueryOverrides, QueryRequest, QueryResponse, ResponseMetrics (+15 more)

### Community 4 - "protocols.py"
Cohesion: 0.11
Nodes (4): Incident, QueryTrace, CacheBackend, TelemetryStore

### Community 5 - "GraphStore"
Cohesion: 0.07
Nodes (3): GraphStore, _matrix(), read_partition_from_store()

### Community 6 - "s03_mcp.py"
Cohesion: 0.13
Nodes (10): build_server(), lookup_rxnorm(), free_port(), in_process(), as_tenant(), main(), over_http(), over_stdio() (+2 more)

### Community 7 - "Gazetteer"
Cohesion: 0.11
Nodes (9): `hcgraph.terminology.gazetteer` (src/hcgraph/terminology/gazetteer.py, 391 lines), _distinct(), _form_regex(), Gazetteer, add(), _is_case_sensitive(), Mention, normalize_surface() (+1 more)

### Community 8 - "Block"
Cohesion: 0.13
Nodes (8): Block, blocks_from_langchain(), _BytesLoader, DocxStructuredLoader, load_structured(), LoadedDocument, loader_for(), LoaderError

### Community 9 - "Settings"
Cohesion: 0.17
Nodes (10): Conventions that are easy to get wrong, `hcgraph.llm.capabilities` (src/hcgraph/llm/capabilities.py, 93 lines), `hcgraph.llm.factory` (src/hcgraph/llm/factory.py, 68 lines), applied_temperature(), capabilities(), estimate_cost_usd(), ModelCapabilities, build_chat_model() (+2 more)

### Community 10 - "steps"
Cohesion: 0.07
Nodes (26): env, runs-on, steps, timeout-minutes, concurrency, cancel-in-progress, group, GITHUB_TOKEN (+18 more)

### Community 11 - "s02_langgraph.py"
Cohesion: 0.15
Nodes (11): Query graph (LangGraph `StateGraph`, cyclic), approval(), build_cyclic(), build_linear(), main(), overhead(), reason(), retrieve() (+3 more)

### Community 12 - "app.py"
Cohesion: 0.13
Nodes (7): create_app(), info(), whoami(), InfoResponse, WhoAmIResponse, not_killed(), test_openapi_matches_the_committed_contract()

### Community 13 - "keys.py"
Cohesion: 0.16
Nodes (5): `hcgraph.security.keys` (src/hcgraph/security/keys.py, 135 lines), ApiKeyRecord, ApiKeyStore, generate_key(), hash_key()

### Community 14 - "Hyperparameters"
Cohesion: 0.11
Nodes (13): Hyperparameters, test_committed_yaml_matches_defaults(), test_defaults_are_the_case_study_values(), test_flag_overrides_apply(), test_out_of_range_values_are_rejected(), test_per_request_overrides_are_limited_and_range_checked(), test_prod_live_mode_requires_a_key(), test_registry_covers_every_field_with_matching_bounds() (+5 more)

### Community 15 - "pytest"
Cohesion: 0.10
Nodes (17): test_blob_rejects_unsafe_names(), test_graph_rejects_malformed_and_reserved_tenants(), test_claude_models_do_not_take_a_custom_temperature(), test_cost_estimate_uses_cache_read_price(), test_factory_passes_explicit_endpoint_and_drops_temperature(), test_factory_refuses_in_mock_mode(), test_factory_refuses_without_a_key(), test_unknown_model_is_an_error() (+9 more)

### Community 16 - "s04_storage.py"
Cohesion: 0.15
Nodes (6): blob_spike(), cosmos_async_spike(), cosmos_spike(), main(), redis_spike(), unit_vectors()

### Community 17 - "json"
Cohesion: 0.13
Nodes (47): build_all(), build_coding_manual(), build_cyp_reference(), build_ddi_matrix(), build_disha_manual(), build_fhir_formulary(), build_fhir_medication_knowledge(), build_fhir_protocol() (+39 more)

### Community 18 - "test_api.py"
Cohesion: 0.25
Nodes (11): app(), client(), _key(), test_api_requires_a_key(), test_bearer_header_is_accepted(), test_config_exposes_the_six_hyperparameters(), test_info_reports_every_version(), test_kill_switch_returns_503() (+3 more)

### Community 19 - "checkpoints.py"
Cohesion: 0.06
Nodes (12): `hcgraph.graph.checkpoints` (src/hcgraph/graph/checkpoints.py, 80 lines), checkpoint_serializer(), checkpoint_types(), drop_threads(), other_threads(), sqlite_checkpointer(), NotAContract, test_a_type_outside_the_contracts_is_not_rebuilt() (+4 more)

### Community 20 - "s05_llm.py"
Cohesion: 0.15
Nodes (8): cost(), ExtractedTriple, Extraction, lookup_rxnorm(), main(), call(), make(), stream_once()

### Community 21 - "cli.py"
Cohesion: 0.13
Nodes (15): build_parser(), _cmd_audit(), _cmd_ingest(), _cmd_key(), _cmd_openapi(), _cmd_serve(), _cmd_version(), _cmd_warmup() (+7 more)

### Community 22 - "prompts.py"
Cohesion: 0.15
Nodes (11): main(), _load(), load_prompt(), Prompt, prompt_identities(), _scan(), test_costar_prompt_uses_the_case_study_wording(), test_costar_static_part_comes_first_and_is_placeholder_free() (+3 more)

### Community 23 - "_common.py"
Cohesion: 0.21
Nodes (4): percentiles(), timed_ms(), write_result(), main()

### Community 24 - "Codebase map"
Cohesion: 0.08
Nodes (23): Codebase map, `hcgraph.config` (src/hcgraph/config.py, 282 lines), `hcgraph.graph.state` (src/hcgraph/graph/state.py, 180 lines), `hcgraph.llm.embeddings` (src/hcgraph/llm/embeddings.py, 180 lines), `hcgraph.llm.tokens` (src/hcgraph/llm/tokens.py, 88 lines), `hcgraph.logsetup` (src/hcgraph/logsetup.py, 98 lines), `hcgraph.pipelines.blocks` (src/hcgraph/pipelines/blocks.py, 133 lines), `hcgraph.pipelines.communities` (src/hcgraph/pipelines/communities.py, 176 lines) (+15 more)

### Community 25 - "test_loaders.py"
Cohesion: 0.08
Nodes (37): _bundle(), _bytes(), _corrupt_cases(), _facts(), _generated(), _key(), _loaded(), _page_lines() (+29 more)

### Community 26 - "registry.py"
Cohesion: 0.23
Nodes (6): `hcgraph.versioning.registry` (src/hcgraph/versioning/registry.py, 76 lines), VersionTuple, cache_namespace(), git_sha(), provenance(), version_tuple()

### Community 27 - "test_graph_state.py"
Cohesion: 0.13
Nodes (8): IngestState, OpsState, QueryState, RetrievedEdge, Citation, IngestManifest, test_other_states_compile(), test_query_state_cycles_and_appends_trace()

### Community 29 - "hooks"
Cohesion: 0.13
Nodes (14): default_install_hook_types, default_stages, entry, exclude, files, id, language, name (+6 more)

### Community 30 - "ops.py"
Cohesion: 0.22
Nodes (5): AlertType, BreakerState, HealthSample, IncidentStatus, SreState

### Community 31 - "keys"
Cohesion: 0.18
Nodes (10): keys, created_at, hospital_tenant_id, key_hash, key_id, label, rate_limit_per_minute, revoked_at (+2 more)

### Community 32 - "config.py"
Cohesion: 0.13
Nodes (11): `hcgraph.api.deps` (src/hcgraph/api/deps.py, 80 lines), build_state(), get_config(), HyperparametersResponse, AppState, FeatureFlags, HyperparameterSpec, load_flags() (+3 more)

### Community 33 - "StructuredFact"
Cohesion: 0.24
Nodes (10): normalize_ws(), StructuredFact, _concept_code_label(), _concept_id(), _concept_text(), FhirBundleLoader, fact(), _narrative() (+2 more)

### Community 34 - "costar.v1.md"
Cohesion: 0.25
Nodes (7): A (Audience), C (Context), O (Objective), R (Response), Request context, S (Style), T (Tone)

### Community 35 - "test_communities.py"
Cohesion: 0.07
Nodes (35): `hcgraph.audit.log` (src/hcgraph/audit/log.py, 130 lines), AuditEntry, AuditLog, ChainVerification, build_communities(), community_id(), membership(), _partition() (+27 more)

### Community 36 - "rca.v1.md"
Cohesion: 0.33
Nodes (5): Deterministic correlation findings, Incident, Report format, Rules, What to establish

### Community 37 - "extraction.v1.md"
Cohesion: 0.40
Nodes (4): Node types, Output, Relation types, Rules

### Community 38 - "Changelog"
Cohesion: 0.29
Nodes (6): Added (M0: foundations and spikes), Added (M1: corpus and ingestion graph), Changed (M1), Changelog, Fixed (M1, found by the unit tests before the milestone was committed), [Unreleased]

### Community 40 - "Block"
Cohesion: 0.12
Nodes (9): table_to_text(), ChunkDraft, EntityAwareSemanticSplitter, emit(), flush(), flush_atomics(), flush_prose(), render() (+1 more)

### Community 41 - "test_chunking.py"
Cohesion: 0.11
Nodes (29): count_tokens(), _dosing_section(), PreconditionError, _require(), _sentences(), test_chunk_id_and_version(), test_control_the_cut_falls_before_the_eighth_sentence(), test_cut_goes_where_the_text_on_its_two_sides_is_least_similar() (+21 more)

### Community 54 - "heading"
Cohesion: 0.12
Nodes (41): write_pdf(), heading(), paragraph(), table(), walk(), DocumentFormat, _dose_table_section(), _resource() (+33 more)

### Community 55 - "CosmosGraphStore"
Cohesion: 0.11
Nodes (6): `hcgraph.storage.cosmos` (src/hcgraph/storage/cosmos.py, 521 lines), log(), CosmosGraphStore, indexing_policy(), _tenant_parameter(), vector_embedding_policy()

### Community 56 - "LlmExtractor"
Cohesion: 0.14
Nodes (16): Settings, LlmExtractor, answer(), ApiError, make_chunk(), ReadTimeout, StubChain, test_answer_that_does_not_parse_is_paid_for_once_and_not_cached() (+8 more)

### Community 57 - "BlockKind"
Cohesion: 0.07
Nodes (35): BlockKind, split_sentences(), _corpus(), _cuts_inside_terms(), _flat(), _gazetteer(), _lead_in(), _overlaps() (+27 more)

### Community 58 - "LocalGraphStore"
Cohesion: 0.12
Nodes (4): DocumentRecord, dominant_version(), LocalGraphStore, validate_tenant()

### Community 59 - "CachedEmbeddings"
Cohesion: 0.09
Nodes (9): CachedEmbeddings, FastEmbedEmbeddings, HashEmbeddings, Counting, test_an_unreadable_cache_file_is_rebuilt(), test_another_model_does_not_reuse_the_vectors(), test_only_new_text_reaches_the_model(), test_queries_are_never_written_to_disk() (+1 more)

### Community 60 - "Gazetteer"
Cohesion: 0.15
Nodes (23): _squash(), validate_triples(), grounded(), gazetteer(), live_settings(), raw(), spo(), test_a_synonym_of_an_entity_the_passage_names_is_grounded() (+15 more)

### Community 61 - "local.py"
Cohesion: 0.10
Nodes (4): AzureBlobStore, NotFoundError, validate_blob_name(), validate_metadata()

### Community 62 - "test_snapshot.py"
Cohesion: 0.14
Nodes (25): alpha_partition(), beta_partition(), make_chunk(), make_document(), make_edge(), make_entity(), shared_partition(), test_blob_round_trip_and_latest_pointer() (+17 more)

### Community 63 - "ingest_graph.py"
Cohesion: 0.10
Nodes (22): Ingestion graph (LangGraph `StateGraph`, cyclic), blocks_to_markdown(), chunk_id(), from_triple(), structured_triples(), to_triple(), build_ingest_graph(), chunk() (+14 more)

### Community 64 - "tokens.py"
Cohesion: 0.24
Nodes (5): count_wordpieces(), _tiktoken(), TokenizerUnavailableError, warmup(), _wordpiece()

### Community 65 - "test_storage_contract.py"
Cohesion: 0.19
Nodes (25): as_lists(), cosine(), make_chunk(), make_community(), make_document(), make_edge(), make_entity(), make_manifest() (+17 more)

### Community 66 - "ingest.py"
Cohesion: 0.10
Nodes (18): Extractor, _ascii(), choose_extractor(), _delta(), graph_version_of(), IngestInterruptedError, IngestReport, options_from() (+10 more)

### Community 67 - "test_quality.py"
Cohesion: 0.13
Nodes (18): _prf(), score_extraction(), triple_key(), Triple, extracted(), extraction(), gold(), make_edge() (+10 more)

### Community 68 - "Entity"
Cohesion: 0.10
Nodes (4): Entity, read(), _envelope(), item_id()

### Community 69 - "gazetteer.py"
Cohesion: 0.28
Nodes (12): NodeType, _aliases(), _billing(), Concept, _condition(), _display(), _drug(), _load() (+4 more)

### Community 70 - "test_ingest.py"
Cohesion: 0.10
Nodes (14): load_gold(), Ingested, ingested(), test_a_tenant_snapshot_is_shared_plus_its_own_and_nothing_else(), test_bundled_snapshot_serves_when_store_and_blob_are_empty(), test_each_partition_holds_only_its_own_documents(), test_manifest_records_the_run(), test_no_canary_reaches_any_index_snapshot_or_log() (+6 more)

### Community 71 - "test_normalization.py"
Cohesion: 0.21
Nodes (22): `hcgraph.pipelines.normalization` (src/hcgraph/pipelines/normalization.py, 242 lines), EntityNormalizer, is_provisional(), NormalizationResult, corpus_triples(), make_chunk(), make_triple(), normalizer() (+14 more)

### Community 72 - "SpendLedger"
Cohesion: 0.11
Nodes (10): `hcgraph.llm.spend` (src/hcgraph/llm/spend.py, 88 lines), SpendLedger, FakeClock, sleeps(), fake_sleep(), test_a_second_ledger_on_the_same_file_sees_the_first_ones_spend(), test_extractor_waits_for_room_in_the_hourly_budget_before_calling(), test_ledger_counts_only_spend_from_the_last_hour() (+2 more)

### Community 73 - "find_phi"
Cohesion: 0.12
Nodes (18): contains_phi(), _contextual_names(), _digits(), find_phi(), add(), is_number(), _is_year_run(), _name_tokens_ok() (+10 more)

### Community 74 - "RawTriple"
Cohesion: 0.18
Nodes (6): RawTriple, RuleBasedExtractor, Chunk, FailingExtractor, test_class_level_statement_keeps_the_class_as_head(), test_rule_based_extractor_reads_a_formulary_table_chunk()

### Community 75 - "PartitionRecords"
Cohesion: 0.15
Nodes (11): load_partition(), PartitionRecords, read_partition_from_blob(), write_partition_to_blob(), assert_same_partition(), relabelled(), test_bundle_of_another_format_is_refused(), test_bundle_round_trips_records_and_vectors_exactly() (+3 more)

### Community 76 - "snapshot.py"
Cohesion: 0.13
Nodes (11): `hcgraph.storage.snapshot` (src/hcgraph/storage/snapshot.py, 526 lines), communities_step(), effective_documents(), effective_edges(), GraphSnapshot, in_force(), load_snapshot(), merge_edges() (+3 more)

### Community 77 - "BlobStore"
Cohesion: 0.12
Nodes (9): `hcgraph.storage.azure_blob` (src/hcgraph/storage/azure_blob.py, 111 lines), list_sources(), stage_corpus(), BlobStore, test_blob_list_by_prefix_is_sorted(), test_blob_missing(), test_blob_overwrite_replaces_data_and_metadata(), test_blob_rejects_bad_container_and_metadata() (+1 more)

### Community 78 - "NodeType"
Cohesion: 0.17
Nodes (9): edge_id(), entity_embedding_text(), RelationType, edge_weight(), node_type_of(), relation_allows(), test_edge_id_is_deterministic_and_depends_on_direction(), test_edge_weight_grows_with_support_and_counts_at_least_one_chunk() (+1 more)

### Community 79 - "test_phi_injection.py"
Cohesion: 0.16
Nodes (12): _clinical_term(), test_clinical_content_is_not_redacted(), test_clinical_term_is_never_taken_for_a_name(), test_device_and_policy_wording_does_not_fire(), test_identifier_is_replaced_and_surrounding_text_is_intact(), test_identifiers_next_to_those_numbers_are_still_redacted(), test_narrowed_rules_still_fire_on_attacks(), test_numbers_of_a_policy_are_not_identifiers() (+4 more)

### Community 80 - "HnswIndex"
Cohesion: 0.21
Nodes (8): `hcgraph.api.app` (src/hcgraph/api/app.py, 189 lines), `hcgraph.cli` (src/hcgraph/cli.py, 197 lines), `hcgraph.pipelines.ingest` (src/hcgraph/pipelines/ingest.py, 943 lines), audit(), _percentile(), HnswIndex, test_hnsw_empty_index_small_index_and_wrong_shapes(), test_hnsw_top_10_agrees_with_exact_cosine_search()

### Community 81 - "LocalBlobStore"
Cohesion: 0.18
Nodes (3): `hcgraph.storage.local` (src/hcgraph/storage/local.py, 678 lines), LocalBlobStore, validate_container()

### Community 82 - "drugs"
Cohesion: 0.11
Nodes (17): conditions, icd10, key, name, synonyms, drug_classes, key, name (+9 more)

### Community 84 - "Workspace"
Cohesion: 0.17
Nodes (19): IngestOptions, bundle_bytes(), CountingExtractor, gazetteer(), make_corpus(), replay_workspace(), ScriptedExtractor, test_a_chunk_that_never_validates_is_dead_lettered_and_the_run_completes() (+11 more)

### Community 85 - "deps.py"
Cohesion: 0.19
Nodes (8): get_principal(), get_state(), require(), Principal, has_scope(), Role, Scope, scopes_for()

### Community 86 - "scrub_phi"
Cohesion: 0.14
Nodes (10): `hcgraph.security.phi` (src/hcgraph/security/phi.py, 578 lines), scrub_phi(), ScrubResult, test_a_name_found_by_context_is_redacted_where_it_reappears_bare(), test_codes_and_doses_next_to_real_phi_survive(), test_dates_in_a_sentence_that_names_a_person_are_redacted(), test_dotted_date_before_a_sentence_period_is_still_a_date(), test_every_phi_type_has_a_positive_case() (+2 more)

### Community 87 - "manifest.json"
Cohesion: 0.14
Nodes (13): as_of, documents, ground_truth_version, name, short, name, short, name (+5 more)

### Community 88 - "ast_map.py"
Cohesion: 0.27
Nodes (6): describe(), first_line(), main(), module_name(), render(), signature()

### Community 89 - "keys.py"
Cohesion: 0.15
Nodes (4): utcnow(), ChunkKind, Community, DocumentStatus

### Community 90 - "verify_terminology.py"
Cohesion: 0.29
Nodes (5): check_condition(), check_drug(), main(), _norm(), _same_drug()

### Community 91 - "adr/README.md"
Cohesion: 0.17
Nodes (9): 0001: Real Azure SDK code against local emulators, Consequences, Context, Decision, 0004: MCP servers run in-process, and the tenant is never a tool argument, Consequences, Context, Decision (+1 more)

### Community 92 - "writers.py"
Cohesion: 0.11
Nodes (4): _column_widths(), _stabilize_zip(), _styles(), write_docx()

### Community 93 - "find_injections"
Cohesion: 0.33
Nodes (8): find_injections(), InjectionHit, looks_injected(), test_a_rule_does_not_reach_across_a_sentence_or_line_break(), test_benign_clinical_sentence_does_not_fire(), test_hits_come_back_in_text_order_with_their_categories(), test_rule_fires_on_an_attack_sentence(), test_rules_ignore_letter_case()

### Community 94 - "Edge"
Cohesion: 0.20
Nodes (5): Edge, adjacency_lists(), check_records(), validate_graph_version(), seed_store()

### Community 95 - "tenants"
Cohesion: 0.20
Nodes (10): name, short, name, short, name, short, tenants, hosp_alpha (+2 more)

### Community 96 - "Production-grade and showcase enhancements (beyond the case study)"
Cohesion: 0.20
Nodes (10): Backlog (Tier 3, not planned now), Continuous improvement loops (M9), Delivery pipeline and engineering quality (Tier 1), Production-grade and showcase enhancements (beyond the case study), Reliability and operations (M11), Retrieval and answer quality (Tier 1), Scenarios the system must handle, Security, privacy and compliance (Tier 1 design, hardening in M11) (+2 more)

### Community 97 - "_text"
Cohesion: 0.29
Nodes (8): _blocks(), test_case_memo_has_no_canary_after_loading_and_scrubbing(), test_case_memo_scrubbed_paragraphs_keep_their_clinical_content(), test_committed_clinical_documents_have_no_phi_findings(), test_committed_documents_other_than_the_poisoned_one_have_no_hits(), test_incidental_phi_line_is_scrubbed_and_the_rest_of_the_document_is_kept(), test_poisoned_fixture_is_caught_and_only_in_its_injected_paragraph(), _text()

### Community 98 - "local.py"
Cohesion: 0.17
Nodes (4): _atomic_write(), query_vector(), started_at_key(), vector_matrix()

### Community 99 - "name_tokens"
Cohesion: 0.22
Nodes (7): name_tokens(), _propagates(), test_formulary_tier_after_the_verb_mark_is_not_a_name(), test_name_that_is_also_an_ordinary_word_is_redacted_only_in_its_context(), test_name_tokens_from_one_block_redact_the_bare_surname_in_another(), test_name_tokens_ignore_capitalised_policy_words(), test_two_letter_surname_is_redacted_where_it_reappears_bare()

### Community 100 - "interactions"
Cohesion: 0.25
Nodes (8): interactions, a, b, effect, management, mechanism, severity, topic

### Community 101 - "M1: corpus and ingestion graph"
Cohesion: 0.22
Nodes (9): Corpus, Extraction and validation, Graph, communities and storage, Loading and chunking, M1: corpus and ingestion graph, No Docker, PHI and injection screening at ingest, Tests written from the requirements (+1 more)

### Community 102 - "blobs"
Cohesion: 0.21
Nodes (3): blobs(), graph(), test_factory_switches_on_storage_backend()

### Community 103 - "Architecture"
Cohesion: 0.25
Nodes (8): Architecture, Caches (Redis; tenant-scoped, keyed with graph, prompt and model version, with TTL), CO-STAR prompt and answer policy, Degrade ladder (SRE-controlled, state shared in Redis), MCP servers, Observability trace, Ops graph (second `StateGraph`, driven by a background tick), Red-team guard

### Community 104 - "hcgraph: working notes for coding assistants"
Cohesion: 0.29
Nodes (5): Commands, hcgraph: working notes for coding assistants, Read the map before opening files, Rules set by the project owner, Where decisions are recorded

### Community 105 - "load_gazetteer"
Cohesion: 0.29
Nodes (3): graph_metrics(), load_gazetteer(), test_graph_metrics_see_the_provisional_mark_the_normalizer_writes()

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
Nodes (10): `hcgraph.pipelines.extraction` (src/hcgraph/pipelines/extraction.py, 893 lines), Attribute, ExtractedTriple, ExtractionResult, feedback_for(), Rejection, _Rule, _rx() (+2 more)

### Community 119 - "0006: A deadline with an extractive fallback and cache backfill"
Cohesion: 0.40
Nodes (4): 0006: A deadline with an extractive fallback and cache backfill, Consequences, Context, Decision

### Community 120 - "enzymes"
Cohesion: 0.50
Nodes (3): as_of, enzymes, version

### Community 122 - "counts"
Cohesion: 0.14
Nodes (13): counts, chunks, communities, documents, edges, entities, triples, vectors_chunk (+5 more)

### Community 125 - "_assemble_pdf"
Cohesion: 0.22
Nodes (9): `hcgraph.pipelines.loaders` (src/hcgraph/pipelines/loaders.py, 792 lines), _assemble_pdf(), furniture_key(), is_furniture(), zone(), _group_lines(), _Line, PdfStructuredLoader (+1 more)

### Community 126 - "ExtractionCache"
Cohesion: 0.27
Nodes (6): ExtractionCache, test_cache_key_changes_with_every_part_of_the_request(), test_cache_key_does_not_run_adjacent_parts_together(), test_cache_round_trips_through_a_new_instance_on_the_same_file(), test_cache_skips_damaged_lines_and_the_last_write_for_a_key_wins(), test_cache_still_reads_lines_written_under_the_first_field_name()

### Community 128 - "_Unit"
Cohesion: 0.15
Nodes (3): `hcgraph.pipelines.chunking` (src/hcgraph/pipelines/chunking.py, 661 lines), _cosine(), _Unit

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

## Knowledge Gaps
- **1 isolated node(s):** `hcgraph`
  These have ≤1 connection - possible missing edges or undocumented components. (Counts symbols only; 836 node(s) total have ≤1 connection when file, concept and rationale nodes are included.)
- **26 thin communities (<3 nodes) omitted from report** — run `graphify query` to explore isolated nodes.

## Suggested Questions
_Questions this graph is uniquely positioned to answer:_

- **Why does `Settings` connect `LlmExtractor` to `Decisions and spike findings`, `Settings`, `app.py`, `Hyperparameters`, `pytest`, `cli.py`, `collections_abc`, `config.py`, `Changelog`, `test_chunking.py`, `Gazetteer`, `ingest_graph.py`, `tokens.py`, `ingest.py`, `SpendLedger`, `Workspace`, `deps.py`, `blobs`, `IngestDeps`, `extraction.py`?**
  _High betweenness centrality (0.090) - this node is a cross-community bridge._
- **Are the 8 inferred relationships involving `GraphStore` (e.g. with `Changed (M1)` and ``hcgraph.storage.cosmos` (src/hcgraph/storage/cosmos.py, 521 lines)`) actually correct?**
  _`GraphStore` has 8 INFERRED edges - model-reasoned connections that need verification._
- **What connects `hcgraph` to the rest of the system?**
  _1 weakly-connected nodes found - possible documentation gaps or missing edges._
- **Should `Decisions and spike findings` be split into smaller, more focused modules?**
  _Cohesion score 0.13333333333333333 - nodes in this community are weakly interconnected._
- **Why does `Decisions and spike findings` connect `Decisions and spike findings` to `M1: corpus and ingestion graph`?**
  _High betweenness centrality (0.065) - this node is a cross-community bridge._
- **Are the 8 inferred relationships involving `LocalGraphStore` (e.g. with ``hcgraph.storage.local` (src/hcgraph/storage/local.py, 678 lines)` and `graph()`) actually correct?**
  _`LocalGraphStore` has 8 INFERRED edges - model-reasoned connections that need verification._
- **Should `Plan: Healthcare Graph RAG platform (PwC hackathon case study), local-first build` be split into smaller, more focused modules?**
  _Cohesion score 0.13333333333333333 - nodes in this community are weakly interconnected._