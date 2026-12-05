# Graph Report - Hackathon  (2026-12-05)

## Corpus Check
- 88 files · ~35,714 words
- Verdict: corpus is large enough that graph structure adds value.
- Unclassified: 6 file(s) not represented in the graph (top: (none) 3, .example 1, .toml 1)

## Summary
- 805 nodes · 1533 edges · 54 communities (37 shown, 17 thin omitted)
- Extraction: 95% EXTRACTED · 5% INFERRED · 0% AMBIGUOUS · INFERRED: 79 edges (avg confidence: 0.91)
- Token cost: 0 input · 0 output

## Community Hubs (Navigation)
- Decisions and spike findings
- Plan: Healthcare Graph RAG platform (PwC hackathon case study), local-first build
- json
- schemas/__init__.py
- protocols.py
- GraphStore
- s03_mcp.py
- log.py
- healthcheck
- Settings
- steps
- s02_langgraph.py
- app.py
- keys.py
- Hyperparameters
- pytest
- s04_storage.py
- deps.py
- test_api.py
- config.py
- s05_llm.py
- get_settings
- prompts.py
- _common.py
- Codebase map
- state.py
- registry.py
- test_graph_state.py
- pathlib
- hooks
- ops.py
- keys
- kg.py
- conftest.py
- costar.v1.md
- test_prompts_versioning.py
- rca.v1.md
- extraction.v1.md
- Changelog
- guard.v1.md
- test_openapi_matches_the_committed_contract
- test_factory_passes_explicit_endpoint_and_drops_temperature
- hcgraph

## God Nodes (most connected - your core abstractions)
1. `Record` - 50 edges
2. `get_settings()` - 25 edges
3. `create_app()` - 24 edges
4. `GraphStore` - 24 edges
5. `Codebase map` - 22 edges
6. `ApiKeyStore` - 18 edges
7. `Settings` - 17 edges
8. `Hyperparameters` - 17 edges
9. `Plan: Healthcare Graph RAG platform (PwC hackathon case study), local-first build` - 17 edges
10. `AuditLog` - 15 edges

## Surprising Connections (you probably didn't know these)
- ``hcgraph.api.deps` (src/hcgraph/api/deps.py, 80 lines)` --references--> `AppState`  [INFERRED]
  docs/CODEBASE_MAP.md → src/hcgraph/api/deps.py
- `Spike 5: Claude Opus 5.5 and Sonnet 5.5 (`spikes/s05_llm.py`)` --references--> `Settings`  [INFERRED]
  docs/DECISIONS.md → src/hcgraph/config.py
- ``hcgraph.schemas.common` (src/hcgraph/schemas/common.py, 33 lines)` --references--> `utcnow()`  [INFERRED]
  docs/CODEBASE_MAP.md → src/hcgraph/schemas/common.py
- ``hcgraph.audit.log` (src/hcgraph/audit/log.py, 130 lines)` --references--> `AuditLog`  [INFERRED]
  docs/CODEBASE_MAP.md → src/hcgraph/audit/log.py
- ``hcgraph.cli` (src/hcgraph/cli.py, 168 lines)` --references--> `build_parser()`  [INFERRED]
  docs/CODEBASE_MAP.md → src/hcgraph/cli.py

## Import Cycles
- None detected.

## Communities (54 total, 17 thin omitted)

### Community 0 - "Decisions and spike findings"
Cohesion: 0.04
Nodes (36): 0001: Real Azure SDK code against local emulators, Consequences, Context, Decision, 0002: Opus 5.5 primary, Sonnet 5.5 fallback, temperature as requested versus applied, Consequences, Context, Decision (+28 more)

### Community 1 - "Plan: Healthcare Graph RAG platform (PwC hackathon case study), local-first build"
Cohesion: 0.05
Nodes (39): Commands, hcgraph: working notes for coding assistants, Read the map before opening files, Rules set by the project owner, Where decisions are recorded, Architecture, Backlog (Tier 3, not planned now), Caches (Redis; tenant-scoped, keyed with graph, prompt and model version, with TTL) (+31 more)

### Community 2 - "json"
Cohesion: 0.09
Nodes (16): describe(), first_line(), main(), module_name(), render(), signature(), configure_logging(), JsonFormatter (+8 more)

### Community 3 - "schemas/__init__.py"
Cohesion: 0.11
Nodes (23): AnswerMode, CitationKind, EvidenceHop, ProvenanceRecord, QueryOverrides, QueryRequest, QueryResponse, ResponseMetrics (+15 more)

### Community 4 - "protocols.py"
Cohesion: 0.09
Nodes (5): Incident, QueryTrace, BlobStore, CacheBackend, TelemetryStore

### Community 5 - "GraphStore"
Cohesion: 0.09
Nodes (6): Chunk, Community, DocumentRecord, Edge, Entity, GraphStore

### Community 6 - "s03_mcp.py"
Cohesion: 0.12
Nodes (10): build_server(), lookup_rxnorm(), free_port(), in_process(), as_tenant(), main(), over_http(), over_stdio() (+2 more)

### Community 7 - "log.py"
Cohesion: 0.14
Nodes (12): `hcgraph.audit.log` (src/hcgraph/audit/log.py, 130 lines), AuditEntry, AuditLog, ChainVerification, _filled(), _rewrite(), test_chain_continues_across_restarts(), test_chain_links_and_verifies() (+4 more)

### Community 8 - "healthcheck"
Cohesion: 0.07
Nodes (27): command, image, ports, volumes, environment, image, ports, volumes (+19 more)

### Community 9 - "Settings"
Cohesion: 0.14
Nodes (11): Conventions that are easy to get wrong, `hcgraph.llm.capabilities` (src/hcgraph/llm/capabilities.py, 93 lines), `hcgraph.llm.factory` (src/hcgraph/llm/factory.py, 68 lines), Settings, applied_temperature(), capabilities(), estimate_cost_usd(), ModelCapabilities (+3 more)

### Community 10 - "steps"
Cohesion: 0.07
Nodes (26): env, runs-on, steps, timeout-minutes, concurrency, cancel-in-progress, group, GITHUB_TOKEN (+18 more)

### Community 11 - "s02_langgraph.py"
Cohesion: 0.13
Nodes (11): Query graph (LangGraph `StateGraph`, cyclic), approval(), build_cyclic(), build_linear(), main(), overhead(), reason(), retrieve() (+3 more)

### Community 12 - "app.py"
Cohesion: 0.11
Nodes (11): build_state(), create_app(), get_config(), info(), whoami(), HyperparametersResponse, InfoResponse, WhoAmIResponse (+3 more)

### Community 13 - "keys.py"
Cohesion: 0.14
Nodes (6): `hcgraph.security.keys` (src/hcgraph/security/keys.py, 135 lines), _cmd_key(), ApiKeyRecord, ApiKeyStore, generate_key(), hash_key()

### Community 14 - "Hyperparameters"
Cohesion: 0.12
Nodes (12): Hyperparameters, test_committed_yaml_matches_defaults(), test_defaults_are_the_case_study_values(), test_flag_overrides_apply(), test_out_of_range_values_are_rejected(), test_per_request_overrides_are_limited_and_range_checked(), test_prod_live_mode_requires_a_key(), test_registry_covers_every_field_with_matching_bounds() (+4 more)

### Community 15 - "pytest"
Cohesion: 0.14
Nodes (12): test_claude_models_do_not_take_a_custom_temperature(), test_cost_estimate_uses_cache_read_price(), test_factory_refuses_in_mock_mode(), test_factory_refuses_without_a_key(), test_unknown_model_is_an_error(), _provenance(), test_citation_round_trips(), test_query_request_bounds() (+4 more)

### Community 16 - "s04_storage.py"
Cohesion: 0.18
Nodes (6): blob_spike(), cosmos_async_spike(), cosmos_spike(), main(), redis_spike(), unit_vectors()

### Community 17 - "deps.py"
Cohesion: 0.22
Nodes (7): get_principal(), require(), Principal, has_scope(), Role, Scope, scopes_for()

### Community 18 - "test_api.py"
Cohesion: 0.25
Nodes (11): app(), client(), _key(), test_api_requires_a_key(), test_bearer_header_is_accepted(), test_config_exposes_the_six_hyperparameters(), test_info_reports_every_version(), test_kill_switch_returns_503() (+3 more)

### Community 19 - "config.py"
Cohesion: 0.18
Nodes (6): FeatureFlags, HyperparameterSpec, load_flags(), load_hyperparameters(), _read_yaml(), _spec()

### Community 20 - "s05_llm.py"
Cohesion: 0.15
Nodes (8): cost(), ExtractedTriple, Extraction, lookup_rxnorm(), main(), call(), make(), stream_once()

### Community 21 - "get_settings"
Cohesion: 0.22
Nodes (9): `hcgraph.cli` (src/hcgraph/cli.py, 168 lines), `hcgraph.config` (src/hcgraph/config.py, 261 lines), build_parser(), _cmd_audit(), _cmd_openapi(), _cmd_serve(), _cmd_version(), main() (+1 more)

### Community 22 - "prompts.py"
Cohesion: 0.22
Nodes (7): `hcgraph.prompts` (src/hcgraph/prompts.py, 70 lines), _load(), load_prompt(), Prompt, prompt_identities(), _scan(), test_versions_resolve()

### Community 23 - "_common.py"
Cohesion: 0.21
Nodes (4): percentiles(), timed_ms(), write_result(), main()

### Community 24 - "Codebase map"
Cohesion: 0.13
Nodes (14): Codebase map, `hcgraph.api.app` (src/hcgraph/api/app.py, 189 lines), `hcgraph.api.deps` (src/hcgraph/api/deps.py, 80 lines), `hcgraph.graph.state` (src/hcgraph/graph/state.py, 180 lines), `hcgraph.logsetup` (src/hcgraph/logsetup.py, 98 lines), `hcgraph.schemas.answer` (src/hcgraph/schemas/answer.py, 146 lines), `hcgraph.schemas.common` (src/hcgraph/schemas/common.py, 33 lines), `hcgraph.schemas.kg` (src/hcgraph/schemas/kg.py, 187 lines) (+6 more)

### Community 25 - "state.py"
Cohesion: 0.13
Nodes (5): Citation, IngestManifest, Triple, HealthSample, SreState

### Community 26 - "registry.py"
Cohesion: 0.24
Nodes (6): `hcgraph.versioning.registry` (src/hcgraph/versioning/registry.py, 76 lines), VersionTuple, cache_namespace(), git_sha(), provenance(), version_tuple()

### Community 27 - "test_graph_state.py"
Cohesion: 0.16
Nodes (6): IngestState, OpsState, QueryState, RetrievedEdge, test_other_states_compile(), test_query_state_cycles_and_appends_trace()

### Community 29 - "hooks"
Cohesion: 0.14
Nodes (13): default_install_hook_types, entry, exclude, files, id, language, name, pass_filenames (+5 more)

### Community 30 - "ops.py"
Cohesion: 0.24
Nodes (4): utcnow(), AlertType, BreakerState, IncidentStatus

### Community 31 - "keys"
Cohesion: 0.18
Nodes (10): keys, created_at, hospital_tenant_id, key_hash, key_id, label, rate_limit_per_minute, revoked_at (+2 more)

### Community 32 - "kg.py"
Cohesion: 0.27
Nodes (6): ChunkKind, DocumentFormat, DocumentStatus, EmbeddingLevel, NodeType, RelationType

### Community 34 - "costar.v1.md"
Cohesion: 0.25
Nodes (7): A (Audience), C (Context), O (Objective), R (Response), Request context, S (Style), T (Tone)

### Community 35 - "test_prompts_versioning.py"
Cohesion: 0.25
Nodes (4): test_costar_prompt_uses_the_case_study_wording(), test_costar_static_part_comes_first_and_is_placeholder_free(), test_prompts_match_the_recorded_snapshot(), test_version_tuple_and_provenance()

### Community 36 - "rca.v1.md"
Cohesion: 0.33
Nodes (5): Deterministic correlation findings, Incident, Report format, Rules, What to establish

### Community 37 - "extraction.v1.md"
Cohesion: 0.40
Nodes (4): Node types, Output, Relation types, Rules

### Community 38 - "Changelog"
Cohesion: 0.50
Nodes (3): Added (M0: foundations and spikes), Changelog, [Unreleased]

## Knowledge Gaps
- **1 isolated node(s):** `hcgraph`
  These have ≤1 connection - possible missing edges or undocumented components. (Counts symbols only; 359 node(s) total have ≤1 connection when file, concept and rationale nodes are included.)
- **17 thin communities (<3 nodes) omitted from report** — run `graphify query` to explore isolated nodes.

## Suggested Questions
_Questions this graph is uniquely positioned to answer:_

- **Why does `Settings` connect `Settings` to `Decisions and spike findings`, `conftest.py`, `test_factory_passes_explicit_endpoint_and_drops_temperature`, `app.py`, `Hyperparameters`, `pytest`, `deps.py`, `config.py`, `get_settings`?**
  _High betweenness centrality (0.108) - this node is a cross-community bridge._
- **Are the 4 inferred relationships involving `create_app()` (e.g. with `lifespan()` and `AppState`) actually correct?**
  _`create_app()` has 4 INFERRED edges - model-reasoned connections that need verification._
- **What connects `hcgraph` to the rest of the system?**
  _1 weakly-connected nodes found - possible documentation gaps or missing edges._
- **Should `Decisions and spike findings` be split into smaller, more focused modules?**
  _Cohesion score 0.044444444444444446 - nodes in this community are weakly interconnected._
- **Why does `Spike 5: Claude Opus 5.5 and Sonnet 5.5 (`spikes/s05_llm.py`)` connect `Decisions and spike findings` to `Settings`?**
  _High betweenness centrality (0.081) - this node is a cross-community bridge._
- **Should `Plan: Healthcare Graph RAG platform (PwC hackathon case study), local-first build` be split into smaller, more focused modules?**
  _Cohesion score 0.04878048780487805 - nodes in this community are weakly interconnected._
- **Should `json` be split into smaller, more focused modules?**
  _Cohesion score 0.08906882591093117 - nodes in this community are weakly interconnected._