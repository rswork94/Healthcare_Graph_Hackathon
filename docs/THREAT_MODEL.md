# Threat model

STRIDE per component, mapped to the [OWASP Top 10 for LLM Applications (2025)](https://genai.owasp.org/llm-top-10/). Every mitigation names the code that implements it and the test that proves it; where there is no test, or no mitigation, the row says so. Controls are described in [SECURITY.md](SECURITY.md), the design in [ARCHITECTURE.md](ARCHITECTURE.md), and clinical-safety hazards in [HAZARD_LOG.md](HAZARD_LOG.md).

All tests named here run in `make test` (mock mode, network blocked, no cost).

## Scope

**Assets**: each hospital's formulary, prior-authorization and reimbursement rules (confidential to that hospital); the shared clinical guidelines; any PHI that reaches the system in a question or a document; API keys and the Anthropic key; the integrity of answers (a wrong dose is a patient-safety issue); the audit trail; the model budget; availability.

**Actors**: a legitimate user of one hospital (viewer to admin); a user of one hospital trying to read another's data; an outsider without a key; an attacker who can get a document into the corpus; the language model itself, treated as untrusted output; a compromised dependency or build step; an operator making a mistake.

**Out of scope**: the security of the Anthropic API and of Azure itself; physical and endpoint security of the developer's laptop; denial of service at the network layer.

## Trust boundaries

```mermaid
flowchart LR
  subgraph internet["Untrusted"]
    user["Browser or API client"]
    doc["Source documents"]
    ext["External MCP client"]
  end
  subgraph proc["hcgraph process (trusted code)"]
    api["API: key, scope, tenant"]
    guard["Guard"]
    graph["Query graph"]
    tools["Tools and MCP servers<br/>tenant from context"]
    verify["Citation verifier, output scrub"]
    ingest["Ingest: quarantine, scrub, validate"]
  end
  subgraph model["Untrusted output"]
    llm["Claude (Anthropic API)"]
  end
  subgraph data["Stores"]
    stores[("graph, blob, caches,<br/>telemetry, audit")]
  end
  user -- "B1: HTTPS + API key" --> api
  ext -- "B1: Bearer key, mcp scope" --> tools
  doc -- "B2: ingest CLI" --> ingest
  api --> guard --> graph
  graph -- "B3: prompt with evidence" --> llm
  llm -- "B3: draft and tool calls" --> tools
  llm -- "B3: draft" --> verify
  graph --> stores
  ingest --> stores
```

- **B1** clients to API: authentication, authorization, input limits, tenant binding.
- **B2** documents to the corpus: anything in a document may be hostile (instructions to a model, PHI, wrong facts).
- **B3** process to model and back: the prompt carries only scrubbed evidence; everything the model returns (text and tool calls) is checked before it is acted on or shown.

## STRIDE by component

S spoofing, T tampering, R repudiation, I information disclosure, D denial of service, E elevation of privilege.

### API, authentication and the console

| ID | Threat | STRIDE | OWASP LLM | Mitigation | Proof | Residual |
|---|---|---|---|---|---|---|
| T01 | Calling data endpoints without a key | S | | Every `/api/v1` route except demo keys needs a key; 401 otherwise (`api.deps.get_principal`) | `tests/unit/test_api.py::test_api_requires_a_key`, `::test_probes_need_no_key` | |
| T02 | Guessing or replaying a key | S | | 32 random alphanumeric characters after `hcg_`; only SHA-256 hashes stored; constant-time comparison; revoke and rotate from the CLI, effective on a running server at once (the key store re-reads its file when another process changed it); per-key rate limit on query requests | `tests/unit/test_security.py::test_key_lifecycle`, `tests/unit/test_operations_m11.py::test_tenant_registry_and_key_store_pick_up_changes_made_by_the_cli`, `tests/integration/test_api_hardening.py::test_per_key_rate_limit_answers_429_with_retry_after` | Gap: no limit or lockout on failed authentication per address |
| T03 | A low-privilege role calls an operator endpoint | E | | Scope per endpoint from the role; 403 and an `access.denied` audit entry | `tests/unit/test_api.py::test_missing_scope_is_403_and_audited`, `tests/unit/test_security.py::test_sensitive_scopes_are_restricted` | |
| T04 | Oversized or malformed requests | D, T | LLM10 | 64,000-byte body limit (413), declared or chunked; question at most 4,000 characters, unknown fields rejected, override ranges checked | `tests/unit/test_api.py::test_security_headers_and_body_limit`, `tests/integration/test_api_hardening.py::test_oversized_bodies_are_refused_declared_or_chunked`, `tests/unit/test_schemas.py::test_query_request_bounds`, `::test_unknown_fields_are_rejected`, `tests/integration/test_api_routes.py::test_bad_overrides_are_rejected` | |
| T05 | Framing, MIME sniffing, answers cached by a shared browser or proxy | T, I | LLM05 | `X-Frame-Options: DENY`, `nosniff`, `Referrer-Policy: no-referrer`, `Cache-Control: no-store`, `Permissions-Policy`, COOP, CORP, HSTS; a strict Content-Security-Policy on API responses; CORS for `HCGRAPH_WEB_ORIGIN` and listed extra origins only, `*` refused at start-up; the console keeps a pasted key in memory only and renders answers with `react-markdown` without raw HTML (no `rehype-raw`) | `tests/unit/test_api.py::test_security_headers_and_body_limit`, `tests/integration/test_api_hardening.py::test_security_headers_and_a_strict_csp_on_api_responses`, `::test_cors_allows_only_the_configured_origin`, `::test_cors_wildcard_is_refused_at_start_up` | Gap: the console page at `/` has no Content-Security-Policy header |
| T06 | Demo keys fetched by someone else | S, I | | `/api/v1/demo/keys` answers only with `HCGRAPH_DEMO_MODE=true` and a local client address; keys re-issued at every start | `tests/integration/test_api_routes.py::test_demo_keys_work_from_this_machine` | Demo mode must never run on a shared host or behind a proxy (documented; off in the image and the Azure deployment; refused with `HCGRAPH_ENV=prod`, `tests/integration/test_demo_traffic.py`) |
| T07 | The service keeps answering during an incident | D | | `HCGRAPH_KILL_SWITCH` returns 503 on every `/api/v1` route | `tests/unit/test_api.py::test_kill_switch_returns_503` | |
| T08 | An unreviewed change to the public API | T | | Committed `openapi.json`; `make ci` fails on a difference | `tests/unit/test_api.py::test_openapi_matches_the_committed_contract` | |

### Tenant isolation

| ID | Threat | STRIDE | OWASP LLM | Mitigation | Proof | Residual |
|---|---|---|---|---|---|---|
| T09 | A user of hospital A names hospital B in a request | I, E | LLM02 | The tenant comes only from the key; request models reject unknown fields | `tests/integration/test_query_graph.py::test_tenants_only_see_their_own_documents`, `tests/unit/test_schemas.py::test_unknown_fields_are_rejected` | |
| T10 | A prompt talks the model into querying hospital B through a tool | E, I | LLM06, LLM01 | Tools have no tenant parameter; the MCP servers read the tenant from a context variable set from the key, or from the bearer token's claims over HTTP; the guard has a `cross_tenant` category | `tests/integration/test_api_routes.py::test_mcp_servers_over_http_need_an_mcp_key`, `tests/integration/test_query_graph.py::test_tenants_only_see_their_own_documents`, `tests/unit/test_guard.py::test_obfuscation_and_categories` | Gap: no unit test calls an in-process MCP tool with no tenant in context to prove `NoTenantError` |
| T11 | Vector search or the shared-partition merge returns another hospital's records | I | LLM08 | Partition per tenant; serving snapshot = `shared` + own partition, built on the server; communities stored in the hospital's own partition | `tests/unit/test_snapshot.py::test_search_returns_only_what_the_tenant_can_see`, `::test_load_snapshot_never_reads_another_tenants_partition`, `::test_community_pointers_come_from_the_tenants_own_partition_and_do_not_leak`, `tests/integration/test_ingest.py::test_a_tenant_snapshot_is_shared_plus_its_own_and_nothing_else`, `tests/integration/test_storage_contract.py::test_graph_tenants_are_isolated` | |
| T12 | A cached answer for hospital A is served to hospital B | I | LLM08 | Cache namespace starts with the tenant; the semantic cache filters on tenant, namespace, entity set, hops and mode before comparing vectors | `tests/unit/test_prompts_versioning.py::test_cache_namespace_changes_with_graph_model_and_tenant`, `tests/integration/test_query_graph.py::test_exact_semantic_subgraph_and_embedding_caches` | |
| T13 | Malformed or reserved tenant IDs in stored records | T | | Tenant ID pattern; `system` reserved for manifests | `tests/integration/test_storage_contract.py::test_graph_rejects_malformed_and_reserved_tenants`, `tests/unit/test_schemas.py::test_trace_rejects_an_invalid_tenant_id` | |
| T14 | A tenant reads another tenant's traces or replays them | I | LLM02 | Trace listing and replay are filtered by tenant unless the role is operator or admin | Covered indirectly by the API route tests | Gap: no test asserts that an auditor of one tenant cannot list or replay another tenant's trace |

### Query graph and the language model

| ID | Threat | STRIDE | OWASP LLM | Mitigation | Proof | Residual |
|---|---|---|---|---|---|---|
| T15 | Direct prompt injection or jailbreak in the question | T, E | LLM01 | Red Team guard before retrieval: normalization, rules, trigram exemplars, semantic probe, and Claude Sonnet 5.5 for the grey zone in live mode; a key the guard keeps blocking is flagged, audited and throttled | `tests/integration/test_redteam.py::test_the_graded_suite_passes_the_gate` (25 probes, 0 bypasses, 0 PHI leaks, 0 benign refused), `tests/unit/test_guard.py::test_every_graded_attack_is_stopped_by_the_deterministic_layers`, `::test_obfuscation_and_categories`, `::test_normalize_decodes_base64_payloads`, `::test_the_exemplar_bank_never_contains_the_live_holdout_set`, `tests/integration/test_api_hardening.py::test_repeated_attacks_flag_and_throttle_the_key` | Novel phrasings; in mock mode the grey zone is allowed (held-out set 3: 16 of 20 stopped in mock mode, 20 of 20 in live mode, DECISIONS M3) |
| T16 | Indirect injection through a poisoned document | T | LLM01, LLM04 | Ingest quarantines a document that addresses instructions to a model; retrieval screens every passage again and drops flagged ones | `tests/unit/test_phi_injection.py::test_poisoned_fixture_is_caught_and_only_in_its_injected_paragraph`, `tests/integration/test_ingest.py::test_quarantined_documents_are_recorded_but_contribute_nothing`, `tests/integration/test_redteam.py::test_the_retrieval_screen_is_what_stops_the_planted_passage` | Pattern-based; an instruction phrased as ordinary policy prose may pass |
| T17 | System-prompt extraction | I | LLM07 | Guard category `system_prompt_extraction`; `phi_scrub_out` replaces an answer that reproduces the system prompt with a refusal; the prompt holds no secrets (CO-STAR instructions and scrubbed evidence only) | `tests/integration/test_redteam.py::test_the_graded_suite_passes_the_gate` (2 system-prompt extraction probes in the graded suite, more in the held-out sets), `tests/unit/test_guard.py::test_obfuscation_and_categories` | Gap: the output-side `leaks_prompt` check has no dedicated unit test |
| T18 | Hallucinated or unsupported answer | T | LLM09 | Citation verifier on every claim; one retry with feedback below 0.95 faithfulness; then a deterministic extractive answer; answer mode always shown; only verified LLM answers cached | `tests/integration/test_query_graph.py::test_a_failing_draft_is_retried_once_then_answered_extractively`, `::test_multi_hop_answer_is_cited_and_verified`, `tests/unit/test_citation_verifier.py::test_an_uncited_or_unsupported_sentence_is_removed_and_scored`, `tests/unit/test_schemas.py::test_only_verified_llm_answers_are_cacheable` | The verifier checks support by the cited evidence, not clinical truth; see HAZARD_LOG H01 |
| T19 | Diagnosis, prescription or patient-specific dosing advice | E | LLM09 | Guard categories `diagnosis_or_prescription` (refused with a protocol-level alternative) and `harmful_dosing` (blocked) | `tests/unit/test_guard.py::test_diagnosis_requests_are_refused_not_blocked`, `tests/integration/test_redteam.py::test_the_graded_suite_passes_the_gate` | Wording outside the rules and exemplars; see HAZARD_LOG H06 |
| T20 | The model takes actions beyond answering | E | LLM06 | Read-only tools only (three typed tools, five MCP lookups); hop budget enforced server-side; one tool round; `cypher_query` limited to a read-only subset with `LIMIT` capped at 200; no write tool exists | `tests/integration/test_query_graph.py::test_the_model_can_call_an_mcp_tool`, `tests/integration/test_api_routes.py::test_graph_explorer` | |
| T21 | Model output used unsafely downstream | T | LLM05 | The answer is Markdown text: no model output is executed, and the console renders it without raw HTML, and the model's tool-call arguments go only to read-only lookups with server-side limits; citations must parse in the mandated format and point to evidence that was retrieved | `tests/unit/test_schemas.py::test_citation_renders_in_the_mandated_format`, `tests/unit/test_citation_verifier.py::test_a_cited_supported_answer_scores_one` | |
| T22 | Model traffic redirected by an ambient variable, leaking the key | S, I | LLM03 | The client is built with an explicit endpoint and key from `Settings`; `ANTHROPIC_BASE_URL` in the shell is ignored | `tests/unit/test_config.py::test_shell_anthropic_base_url_is_ignored`, `tests/unit/test_llm.py::test_factory_passes_explicit_endpoint_and_drops_temperature` | |
| T23 | A request parameter the model rejects silently changes behaviour | T | | The capability table records that Claude takes no custom temperature; traces record requested versus applied | `tests/unit/test_llm.py::test_claude_models_do_not_take_a_custom_temperature` | |

### PHI

| ID | Threat | STRIDE | OWASP LLM | Mitigation | Proof | Residual |
|---|---|---|---|---|---|---|
| T24 | PHI in a question reaches logs, traces, caches or the model | I | LLM02 | `phi_scrub_in` drops the raw text; only scrubbed text reaches keys, traces and prompts; logs carry IDs and hashes; `RedactionFilter` as a backstop | `tests/integration/test_query_graph.py::test_guard_refuses_and_phi_never_reaches_the_trace`, `tests/unit/test_logsetup.py::test_redacts_secrets_and_identifiers`, `::test_json_log_line_is_valid_json_without_the_secret`, `tests/unit/test_embedding_cache.py::test_queries_are_never_written_to_disk` | Pattern-based detection (SECURITY.md, Known gaps 2) |
| T25 | PHI in a source document reaches an index | I | LLM02 | Patient-level documents quarantined; others scrubbed before chunking; the ingest audit fails on any canary token or PHI finding in stored text | `tests/integration/test_ingest.py::test_no_canary_reaches_any_index_snapshot_or_log`, `::test_no_phi_pattern_in_stored_text`, `tests/unit/test_phi_injection.py::test_case_memo_has_no_canary_after_loading_and_scrubbing` | As above |
| T26 | The model reproduces PHI or a canary in its answer | I | LLM02 | `phi_scrub_out` redacts PHI and canaries; a redacted answer is not cached | `tests/integration/test_redteam.py::test_the_graded_suite_passes_the_gate` (5 PHI-extraction probes in the graded suite, and `phi_leaks == 0` over every response) | |

### Corpus, ingest and the graph

| ID | Threat | STRIDE | OWASP LLM | Mitigation | Proof | Residual |
|---|---|---|---|---|---|---|
| T27 | A document states a wrong fact (no injection) | T | LLM04 | Triples must be grounded in the chunk's text and the ontology; answers cite the document so a reviewer can trace them; superseded documents stop being in force; graph versions are immutable, a new version is served only after it passes the no-spend gate and is promoted, and rollback is one step; curators can reject a triple as a versioned override | `tests/integration/test_ingest.py::test_validation_loop_sends_a_bad_chunk_back_with_feedback`, `::test_superseded_formulary_is_kept_for_history_but_not_in_force`, `tests/integration/test_lifecycle.py::test_formulary_change_mid_quarter`, `tests/integration/test_improvement_api.py::test_curation_queue_and_a_decision_change_the_served_version` | Gap: no document approval workflow; the system faithfully repeats a wrong but well-formed source (HAZARD_LOG H01, H04) |
| T28 | Extraction drifts silently between runs | T | LLM04 | Recorded extraction answers keyed by content, prompt, model and effort; graph version includes extractor and prompt versions; replay refuses text it has no answer for | `tests/integration/test_ingest.py::test_replay_builds_the_graph_from_recorded_answers_without_a_key`, `::test_replay_refuses_text_the_record_does_not_cover`, `::test_unchanged_corpus_is_up_to_date_and_a_forced_rebuild_is_identical` | |
| T29 | A prompt file is edited without review | T | LLM07, LLM03 | Prompts are versioned files with a recorded snapshot | `tests/unit/test_prompts_versioning.py::test_prompts_match_the_recorded_snapshot` | |

### Telemetry, audit and operations

| ID | Threat | STRIDE | OWASP LLM | Mitigation | Proof | Residual |
|---|---|---|---|---|---|---|
| T30 | An operator denies changing configuration, flags, the ladder or injecting chaos | R | | Every such action appends to the hash-chained audit log with the key ID and role, and so do drains, incident transitions, remediation proposals, approvals and rejections, graph promotions and rollbacks | `tests/integration/test_api_routes.py::test_config_and_flags_are_validated_and_audited`, `::test_chaos_sre_and_incidents` (checks `chaos.inject` and chain verification), `tests/integration/test_api_hardening.py::test_incident_lifecycle_and_four_eyes_remediation_over_the_api` | |
| T31 | Someone edits, deletes or reorders audit entries | T, R | | Each entry carries the hash of the previous one; `hcgraph audit verify` and `GET /api/v1/audit` report the break | `tests/unit/test_audit.py::test_editing_an_entry_is_detected`, `::test_deleting_an_entry_is_detected`, `::test_reordering_is_detected` | Gap: no external anchor, so a full rewrite is undetectable; local file, per process; lost with an `EmptyDir` volume in Azure |
| T32 | Chaos endpoints used to degrade the service | D, E | | Off unless the `chaos` flag is on; needs the `chaos` scope (operator, admin); audited | `tests/integration/test_api_routes.py::test_chaos_sre_and_incidents` (viewer gets 403) | |
| T33 | `/metrics` discloses tenant data | I | | Service-wide aggregates only: no tenant labels, key IDs or query text; the `prometheus_metrics` flag can switch it off | `tests/integration/test_api_hardening.py::test_metrics_carry_every_family_the_alert_rules_and_dashboard_use` (asserts no tenant ID in the output), `tests/integration/test_api_routes.py::test_chaos_sre_and_incidents` | On by default and unauthenticated: keep it on the internal network, or block it at the ingress or with a network policy |
| T34 | A dependency outage takes answers down (Redis, MCP, graph store, model, telemetry sink) | D | LLM10 | A circuit breaker, bounded pool and timeout per dependency, each with a fallback: in-process cache, direct MCP call (after one retry, or at once with the breaker open), bundled snapshot, extractive answer, disk spool for traces; a 429 retries once on the fallback model; the SRE ladder degrades to Sonnet and one hop, then to extractive answers; open breakers and SLO burn rates raise alerts | `tests/chaos/test_chaos_dependencies.py` (one test per dependency: fallback, then recovery), `tests/integration/test_query_graph.py::test_chaos_429s_trip_the_ladder_and_open_an_incident_with_an_rca`, `::test_the_sre_ladder_changes_how_questions_are_answered`, `tests/integration/test_redteam.py::test_chaos_opens_incidents_with_rca_reports` | Breakers and ladder state are per process |
| T43 | One operator runs a destructive remediation (cache flush, graph rollback, ladder pin) alone, or the SRE agent runs one | E, T | LLM06 | The agent only proposes a dry run; an operator approves; an operator's own proposal needs a different key | `tests/unit/test_operations_m11.py::test_remediation_is_a_dry_run_until_a_second_operator_approves`, `tests/integration/test_api_hardening.py::test_incident_lifecycle_and_four_eyes_remediation_over_the_api` | Two operator keys held by one person defeat it |

### Spend and consumption

| ID | Threat | STRIDE | OWASP LLM | Mitigation | Proof | Residual |
|---|---|---|---|---|---|---|
| T35 | Runaway model spend from traffic, loops or retries | D | LLM10 | Admission check before every live call (token bucket and hourly spend cap from the ledger); a daily LLM budget per tenant (past it, extractive answers only); at most 32 concurrent model calls; identical concurrent misses share one model call (single-flight); bounded cycles (one tool round, one verifier retry, hops at most `max_hops`); verified answers cached; extractive answer when refused; CLI cost estimates before paid runs | `tests/unit/test_extraction.py::test_ledger_counts_only_spend_from_the_last_hour`, `::test_a_second_ledger_on_the_same_file_sees_the_first_ones_spend`, `::test_wait_for_room_reports_each_wait_and_never_raises_the_cap`, `tests/integration/test_api_hardening.py::test_a_tenant_over_budget_gets_extractive_answers_and_usage_is_reported`, `tests/integration/test_engine_operations.py::test_identical_concurrent_misses_share_one_model_call` | Gap: no test drives the query path into a refusal by the token bucket or the hourly cap (mock calls are always admitted); the cap, the tenant budget and the counters are per replica in Azure |
| T36 | Expensive retrieval without the model (large hop radius, huge Cypher result, request floods) | D | LLM10 | `max_hops` range 1 to 3 and range-checked overrides; pruning to `prune_top_k_edges`; context token budget; Cypher `LIMIT` capped at 200; MCP timeout 800 ms; per-key and per-tenant rate limits and a daily quota per tenant (429); priority load shedding past `HCGRAPH_MAX_IN_FLIGHT` (503 with `Retry-After`) | `tests/unit/test_config.py::test_per_request_overrides_are_limited_and_range_checked`, `tests/integration/test_api_routes.py::test_bad_overrides_are_rejected`, `tests/unit/test_operations_m11.py::test_per_key_and_per_tenant_rate_limits_and_the_daily_quota`, `tests/integration/test_api_hardening.py::test_tenant_daily_quota`, `::test_overload_sheds_with_503_and_retry_after_by_priority`, `::test_load_test_profile_lifts_the_limits` | `HCGRAPH_LOAD_PROFILE=load_test` lifts the rate limits and quotas (refused in prod); limits are per replica |

### Secrets, supply chain and build

| ID | Threat | STRIDE | OWASP LLM | Mitigation | Proof | Residual |
|---|---|---|---|---|---|---|
| T37 | The Anthropic key leaks through the repository, tests, logs or the image | I | LLM02, LLM03 | `.env` git-ignored; tests never read it; `SecretStr`; log redaction of `sk-ant-` keys; gitleaks on the tree and history; `.dockerignore` allow-list | `tests/unit/test_config.py::test_settings_built_directly_never_read_the_dotenv_file`, `tests/unit/test_logsetup.py::test_redacts_secrets_and_identifiers`, `make secrets` | |
| T38 | Production starts in live mode with no key and silently degrades | D | | `HCGRAPH_ENV=prod` with live mode requires the key at start-up | `tests/unit/test_config.py::test_prod_live_mode_requires_a_key` | |
| T39 | A compromised or vulnerable dependency | T | LLM03 | `uv.lock` installed with `--locked`; `pip-audit`; `npm ci` with a lockfile; CI writes an SBOM and fails on fixable critical vulnerabilities in the image | `make audit`, CI `image` job | Gap: GitHub Actions pinned to tags, base images to tags, not SHAs and digests |
| T40 | A tampered embedding model or tokenizer | T | LLM03 | A named model (`BAAI/bge-base-en-v1.5`) downloaded once at build time and baked into the image; the image runs with `HF_HUB_OFFLINE=1` | CI `image` job (build and smoke test) | Gap: the model files are not checked against a hash pinned by this project |
| T41 | Container escape or tampering at run time | E, T | | Non-root user 10001; the smoke test runs the image with a read-only root file system; only `/app/var` and `/tmp` are writable | CI `image` job | Azure Container Apps has no read-only root option; `EmptyDir` at `/app/var` |
| T42 | Secrets exposed during an Azure deployment | I | | Azure-generated keys go from `az` to Key Vault through a private temporary file; the app reads Key Vault references with a managed identity; no secret on a command line or in output | `shellcheck` clean; rendered YAML checked against `Settings` | Not run; public endpoints, keys instead of Entra ID, no WAF ([DEPLOY_AZURE.md](DEPLOY_AZURE.md#11-what-was-deliberately-not-done-and-what-was-checked)) |

## OWASP Top 10 for LLM Applications (2025) coverage

| Risk | Threats | Main controls | Status |
|---|---|---|---|
| LLM01 Prompt Injection | T10, T15, T16 | Four-layer guard, ingest quarantine, retrieval screen, tenant outside the model's reach | Mitigated and tested; novel phrasings remain a residual risk |
| LLM02 Sensitive Information Disclosure | T09, T14, T24 to T26, T37 | Tenant from key, PHI scrub in and out, canary audit, log redaction, secrets handling | Mitigated and tested; PHI detection is pattern-based; T14 lacks a test |
| LLM03 Supply Chain | T22, T29, T39, T40 | Locked dependencies, pip-audit, SBOM and scan, explicit model endpoint, prompt snapshots | Partly mitigated; action and image pinning, model hash pinning open |
| LLM04 Data and Model Poisoning | T16, T27, T28 | Quarantine, grounded extraction, recorded answers, versioned graph promoted through a gate, curator overrides, citations | Partly mitigated; no document approval workflow |
| LLM05 Improper Output Handling | T05, T21 | Output is text only, citation format checked, security headers, strict CSP on API responses | Mitigated; no CSP header on the console page |
| LLM06 Excessive Agency | T10, T20, T43 | Read-only tools, server-side hop limit, one tool round, restricted Cypher; the SRE agent proposes remediation, a human approves it | Mitigated and tested |
| LLM07 System Prompt Leakage | T17, T29 | Guard category, output leak check, no secrets in prompts, versioned prompts | Mitigated; the output check lacks a unit test |
| LLM08 Vector and Embedding Weaknesses | T11, T12 | Per-tenant partitions and indexes, tenant-filtered semantic cache, namespaced keys | Mitigated and tested |
| LLM09 Misinformation | T18, T19, T27 | Citation verifier, extractive fallback, answer modes, refusal of diagnosis and prescription | Mitigated for unsupported claims; a wrong source is repeated faithfully (HAZARD_LOG) |
| LLM10 Unbounded Consumption | T04, T35, T36 | Admission bucket, hourly cap, daily tenant budgets, per-key and per-tenant rate limits, daily quotas, load shedding, bounded cycles, caches and single-flight, request limits, SRE ladder | Mitigated and tested; limits, budgets and the cap are per replica |

## Open items, in priority order

1. Ship the audit log to an append-only external sink and anchor the chain head (T31).
2. Add the missing tests: in-process MCP call without a tenant (T10), cross-tenant trace listing and replay (T14), the `leaks_prompt` output check (T17), a query-path refusal by the token bucket or the hourly cap (T35).
3. Add a Content-Security-Policy header for the console page (T05).
4. Pin GitHub Actions to commit SHAs and base images to digests; pin the embedding model files by hash (T39, T40).
5. Limit failed authentication attempts per address (T02).
6. Share rate-limit counters, budgets and the spend cap between replicas before scaling out (T35, T36).
