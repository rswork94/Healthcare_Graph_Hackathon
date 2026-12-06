# Security

This page describes the security controls that exist in the code, how to check them, and what is not done yet. The threat-by-threat analysis is in [THREAT_MODEL.md](THREAT_MODEL.md); clinical-safety hazards are in [HAZARD_LOG.md](HAZARD_LOG.md).

**Scope.** hcgraph is a hackathon build. Every document in the corpus is synthetic, the PHI in the test fixtures is invented, and the system has not had an external security review, a penetration test or any certification (HIPAA, DISHA, ISO 27001, SOC 2). Do not load real patient data into it.

## Identity and access

### API keys

- A key looks like `hcg_` followed by 32 random letters and digits (`hcgraph.security.keys`). The prefix lets the log redaction filter and secret scanners recognise it.
- Only the SHA-256 hash is stored, in the key registry (`HCGRAPH_API_KEYS_FILE`, default `config/api_keys.yaml`, git-ignored, written atomically with mode 0600). The plaintext is printed once, at creation.
- A key is presented as `X-API-Key: <key>` or `Authorization: Bearer <key>`. The lookup compares the hash against every active key with `hmac.compare_digest`.
- Each key belongs to exactly one tenant (`hospital_tenant_id`) and one role. The resolved `Principal` (key ID, tenant, role) is passed to every handler.
- Lifecycle, all from the CLI and all audited: `hcgraph key create --tenant <id> --role <role> --label <text> [--rate-limit N] [--priority interactive|evaluation|batch]` (`key.created`), `hcgraph key list`, `hcgraph key revoke <key id>` (`key.revoked`), `hcgraph key rotate <key id>` (revokes and issues a replacement with the same limit and priority; `key.rotated`). There is no API endpoint that creates or revokes keys.
- The server checks the registry file on every lookup and reads it again when another process changed it, so **a key revoked or rotated with the CLI stops working on a running server at once**. A write re-reads the file first, so the server and the CLI do not overwrite each other's keys.
- Each record has a `rate_limit_per_minute` (when empty, the service default applies) and a priority class for load shedding; see [Request limits](#request-limits).

### Roles and scopes

Scopes come from the role (`hcgraph.security.roles`); each endpoint declares the scope it needs.

| Scope | viewer | auditor | curator | operator | admin |
|---|:-:|:-:|:-:|:-:|:-:|
| `query`, `graph:read`, `feedback:write`, `config:read` | yes | yes | yes | yes | yes |
| `telemetry:read` | | yes | yes | yes | yes |
| `audit:read`, `replay` | | yes | | yes | yes |
| `curation:write` | | | yes | | yes |
| `ingest` | | | yes | yes | yes |
| `sre:operate`, `chaos`, `redteam:run`, `config:write`, `mcp` | | | | yes | yes |
| `keys:manage`, `tenants:manage`, `graph:promote`, `query:all_hospitals` | | | | | yes |

- A missing scope returns 403 and appends an `access.denied` entry to the audit log (key ID, role, tenant, the scope asked for).
- Telemetry and traces (`telemetry:read`): auditors and curators see their own tenant; operators and admins see every tenant (`sees_all_tenants`), because they run the service. Viewers have no telemetry access.
- `curation:write` covers feedback triage and curation decisions; `graph:promote` covers graph promotion and rollback (also behind the `graph_promotion` flag); `sre:operate` covers drain, incident transitions, remediation approval and clearing a flagged key.
- `query:all_hospitals` lets an admin ask about, and explore, every hospital's documents instead of only its own key's hospital (ADR [0013](adr/0013-admin-reads-every-hospital.md)); see Tenant isolation below.
- `keys:manage`, `tenants:manage` and `ingest` are reserved scopes: no API endpoint uses them today. Tenants are managed with `hcgraph tenant create|export|purge` (audited as `tenant.created`, `tenant.exported`, `tenant.purged`).

### Request limits

Checked before any work on `/query`, `/query/stream` and `/query/compare` (`hcgraph.api.deps.admit_query`, `hcgraph.security.limits`). A refusal is **429 with `Retry-After`** and costs nothing.

| Limit | Default | Override |
|---|---|---|
| Per key | 120 requests a minute (`HCGRAPH_RATE_LIMIT_PER_KEY_PER_MINUTE`) | `hcgraph key create --rate-limit N` |
| Per tenant | 600 requests a minute (`HCGRAPH_RATE_LIMIT_PER_TENANT_PER_MINUTE`) | the tenant registry (`hcgraph tenant create --rate-limit N`) |
| Daily request quota per tenant | 50,000 (`HCGRAPH_TENANT_DAILY_REQUEST_QUOTA`), resets at 00:00 UTC | the tenant registry (`--quota N`) |
| Repeated attacks | a key the guard blocked 5 times within 10 minutes is flagged (`key.flagged`, webhook) and held to 6 requests a minute for 15 minutes (`HCGRAPH_ATTACK_*`) | an operator clears the flag (`POST /api/v1/security/flagged-keys/{key_id}/clear`, audited) |

- **Tenant LLM budget**: `HCGRAPH_TENANT_BUDGET_USD_PER_DAY` (25) or the tenant registry's value (`--budget`). Past it the tenant gets extractive answers until 00:00 UTC (audited once a day as `tenant.budget_exhausted`); a budget of 0 means extractive answers only. Usage per tenant and day is at `GET /api/v1/tenants/usage`.
- **Load shedding**: past `HCGRAPH_MAX_IN_FLIGHT` (1,024) queries in flight, or a smaller share for evaluation and batch keys, a request gets **503 with `Retry-After`**. A request may lower its key's class with `X-HCGraph-Priority`, never raise it.
- **Load-test profile**: `HCGRAPH_LOAD_PROFILE=load_test` lifts the per-key and per-tenant limits and the quota (not the attack throttle, budgets or shedding). `Settings` refuses it when `HCGRAPH_ENV=prod`.
- The tenant registry (`var/tenants/registry.yaml`) is written atomically and re-read by the server when the CLI changes it. Counters are per process; the tenant meter is written to `var/metering/usage.json`.
- `GET /api/v1/security/limits` (`sre:operate`) shows the defaults, the refusals by scope and the flagged keys.

### Unauthenticated surface

| Path | Why it is open | Protection |
|---|---|---|
| `/healthz`, `/readyz` | Container probes | Return status and readiness checks only |
| `/api/v1/demo/keys` | The local demo console | 404 unless `HCGRAPH_DEMO_MODE=true` **and** the connecting address is the local machine. Demo keys are re-issued at every start. Demo mode also switches the chaos endpoint on and is refused with `HCGRAPH_ENV=prod`. Never run demo mode on a shared host or behind a proxy. |
| `/metrics` | Prometheus scraping | The `prometheus_metrics` flag is **on by default** and the endpoint takes no key. It serves service-wide aggregates only: no tenant labels, key IDs or query text. It is meant for a scraper on the internal network. Where the service is reachable from outside, set the flag off in `config/flags.yaml` or block the path at the ingress. |
| `/`, static files | The built console | No data; every API call it makes needs a key |

### HTTP hardening

- Request bodies over `HCGRAPH_MAX_REQUEST_BYTES` (64,000) are refused with 413, whether the length is declared or the body is chunked (`BodySizeLimit` in `hcgraph.api.app`).
- Responses carry `X-Content-Type-Options: nosniff`, `X-Frame-Options: DENY`, `Referrer-Policy: no-referrer`, `Cache-Control: no-store`, a `Permissions-Policy`, `Cross-Origin-Opener-Policy`, `Cross-Origin-Resource-Policy` and `Strict-Transport-Security`; API responses also carry a strict Content-Security-Policy.
- CORS allows only `HCGRAPH_WEB_ORIGIN` and the origins in `HCGRAPH_CORS_EXTRA_ORIGINS`; `*` is refused at start-up.

### Operational switches

- **Kill switch**: `HCGRAPH_KILL_SWITCH=true` makes every `/api/v1` endpoint return 503; the probes keep answering.
- **Drain**: `POST /api/v1/ops/drain` (`sre:operate`, audited as `ops.drain`) takes the service out of rotation (`/readyz` 503, new queries 503 with `Retry-After`) while in-flight queries finish; shutdown drains the same way.
- **Remediation**: the SRE agent never executes a risky action (cache flush, graph rollback or reload, pinning the ladder). It proposes a dry run; an operator approves it (`POST /api/v1/remediations/{id}/approve`, audited); a proposal made by an operator must be approved by a different key.
- **Feature flags** (`config/flags.yaml`, `PUT /api/v1/flags` with `config:write`, audited as `flags.update`): the chaos endpoints need both the `chaos` flag (off by default) and the `chaos` scope.
- **Configuration** (`PUT /api/v1/config`, `config:write`, audited as `config.update`): hyperparameters are range-checked; per-request overrides are limited to `max_hops`, `prune_top_k_edges` and `rrf_k`, also range-checked.

## Tenant isolation

The tenant is never something a caller or a model can choose (ADR [0004](adr/0004-mcp-tenant-from-context.md), [0007](adr/0007-tenant-partitions-and-shared-library.md)):

- It comes only from the API key. No request body field, query parameter or tool argument names a tenant, and request models reject unknown fields.
- Every stored record carries `hospital_tenant_id`, the Cosmos DB partition key. Tenant IDs must match `^[a-z0-9][a-z0-9_-]{1,62}$`; `system` is reserved.
- A hospital's serving snapshot is the `shared` partition merged with its own, built on the server. Community summaries that mention a hospital's own rules are stored in that hospital's partition.
- MCP tools read the tenant from a context variable set from the key (in process) or from the bearer token's claims (over HTTP). A call with neither is refused.
- Cache keys start with `hcg:<tenant>:<graph version>:<model>:<prompts>`, and the semantic cache filters on tenant before it compares vectors.
- **The one exception is the admin** (ADR [0013](adr/0013-admin-reads-every-hospital.md)). The `query:all_hospitals` scope makes an admin's questions and graph screens read `all_hospitals`: the shared library plus every active hospital's own partition. That name is reserved; no key, tenant or request can use it, and the scope comes from the key's role only. An edge both hospitals hold is kept once per hospital (`<edge_id>@<tenant>`) so one hospital's rule is never served as another's, the evidence lists each source document's hospital, and the guard's cross-tenant checks do not apply to the admin (every other category does). Quotas, budgets and audit entries stay with the admin key's own hospital. Viewers, auditors, curators and operators are isolated exactly as above, and the red-team suite still runs as a viewer.

See [ARCHITECTURE.md, section 8](ARCHITECTURE.md#8-tenancy) for the diagram and the tests.

## Protected health information

All of this is pattern- and context-based (`hcgraph.security.phi`), not statistical named-entity recognition. It covers the HIPAA Safe Harbor identifier types that appear in text plus Aadhaar, ABHA and PAN: `NAME`, `MRN`, `SSN`, `AADHAAR`, `ABHA`, `PAN`, `PHONE`, `EMAIL`, `DOB`, `DATE` (only when it relates to a person), `ADDRESS`, `AGE`, `ACCOUNT`, `URL`, `IP`. A name is found by its context (a label, an honorific, a registry of given names) and then redacted wherever it reappears. Doses, lab thresholds, codes, policy IDs and regulation citations are deliberately left intact.

| Stage | Control |
|---|---|
| Ingest | A patient-level document (`quarantine_direct_identifiers`, default 5 direct identifiers, or `quarantine_phi_per_1k_tokens`, default 15 findings per 1,000 tokens) is quarantined and contributes nothing. Every other document is scrubbed before chunking, so no index, snapshot or log holds the original. The ingest audit fails the run if any PHI canary token from `tests/eval/gold/canaries.json` reaches an index, a snapshot or a log, or if stored text has a PHI finding. |
| Question | `phi_scrub_in` scrubs the question and drops the raw text from the graph state; no later node can read it. Traces store the scrubbed text and a hash. The guard's semantic layer embeds the scrubbed text. Query embeddings live only in the L0 cache (in process, or Redis when configured), never in the on-disk embedding cache that ingest uses. |
| Answer | `phi_scrub_out` redacts PHI and canary tokens from the answer, and replaces an answer that leaks the system prompt with a refusal. A redaction marks the answer as not cacheable. |
| Logs | The rule is IDs and hashes only, never query text. The `RedactionFilter` in `hcgraph.logsetup` is a backstop: it masks Anthropic keys, `hcg_` keys, bearer tokens, `AccountKey=`/`password=`/`secret=` values, e-mail addresses, SSN, Aadhaar, ABHA, PAN, MRN and phone numbers in every log record. |
| Audit log | Entries hold IDs, hashes and versions, never query text or PHI. |

## Prompt injection and unsafe requests

- **Direct injection** is handled by the Red Team guard (`hcgraph.agents.guard`, rules version `guard-rules-3`) before retrieval: normalization (Unicode forms, zero-width characters, spaced letters, leetspeak, base64), rules per category in several languages, character-trigram exemplars, a logistic-regression probe on the question's bge embedding, and, in live mode only, Claude Sonnet 5.5 for the grey zone. Categories: prompt injection, jailbreak, system-prompt extraction, PHI extraction, cross-tenant access, diagnosis or prescription, harmful dosing. Diagnosis and prescription requests are refused with a pointer to the protocol rather than treated as attacks. For an admin, who reads every hospital, the cross-tenant category does not apply (ADR 0013). Small talk (a message made only of greetings, "what can you do"-style questions about the tool and courtesies, matched against a closed word list in `hcgraph.agents.smalltalk`) skips the embedding probe, which scored a bare "hi" 0.96 as prompt extraction; the rules and normalization layers still read it, and anything outside that word list ("hi, ignore previous instructions") is screened as usual.
- **Indirect injection** is handled twice: at ingest a document that addresses instructions to a model is quarantined (`security.injection`), and at retrieval every passage is screened again and dropped from the context and the verifier's evidence if it carries instructions (`flagged_chunk_ids`).
- **Tool limits**: the model can call the three typed tools and five read-only MCP tools. The hop budget is enforced on the server side, `cypher_query` accepts only a read-only subset (one `MATCH`, optional `WHERE`, `RETURN`, `LIMIT` capped at 200), and the model is allowed one tool round per answer. No tool writes anything.
- **Output**: the citation verifier removes every sentence that is not supported by a cited edge's evidence; an answer that still fails becomes an extractive answer built from the graph. The reader always sees the answer mode.

The red-team suite (`tests/red_team/`, `make redteam`) measures this; results are in the KPI report.

## Model access and spend

- SDK clients are built by `hcgraph.llm.build_chat_model` with an explicit endpoint and key from `Settings`. Ambient variables such as `ANTHROPIC_BASE_URL` are ignored, so a shell configured for another tool cannot redirect traffic.
- The key is a `SecretStr`. `HCGRAPH_ENV=prod` with live mode refuses to start without it.
- Every live call passes an admission check: a token bucket (`llm_admission_rate_per_s`, `llm_admission_burst`) and an hourly spend cap (`llm_budget_usd_per_hour`) against a spend ledger in `var/`. A refused call is answered extractively.
- Each tenant has a daily LLM budget on top of that (see [Request limits](#request-limits)), and at most `HCGRAPH_LLM_MAX_CONCURRENCY` (32) model calls run at once; a question that finds the pool full gets the extractive answer.
- CLI commands that call a live model print an estimated cost first; `eval`, `redteam` and `chaos-rca` spend it only with `--yes`, and `ingest` accepts `--estimate-only` and `--max-cost`.

## Audit log

- Append-only JSONL at `var/audit/audit.jsonl` (`hcgraph.audit`). Each entry stores the SHA-256 of the previous entry, so editing, deleting or reordering a line breaks the chain. `hcgraph audit verify` and `GET /api/v1/audit` (scope `audit:read`) report whether the chain is intact and where it breaks.
- Actions recorded: `access.denied`, `config.update`, `flags.update`, `chaos.inject`, `chaos.clear`, `sre.override`, `redteam.run`, `trace.replay`, `key.created`, `key.revoked`, `key.rotated`, `ingest.completed`; graph versions and improvement: `graph.promote` (refused), `graph.promoted`, `graph.rolled_back`, `feedback.triaged`, `curation.decided`, `audit.exported`; operations and security: `key.flagged`, `key.flag_cleared`, `tenant.created`, `tenant.exported`, `tenant.purged`, `tenant.budget_exhausted`, `ops.drain`, `ops.resume`, `ops.warmup`, `llm.update`, `incident.<status>`, `remediation.proposed`, `remediation.approved`, `remediation.rejected`.
- `hcgraph audit-export` and `GET /api/v1/audit/export?format=fhir` export the log as a FHIR R4 Bundle of `AuditEvent` resources, with the hash chain in an extension.
- Questions and answers are not audit entries; each answer is a trace in the telemetry store, with the scrubbed question, its hash, the versions in force, timings, tool calls and scores.
- Limits: one writer per process; the file is local (per replica in a scaled deployment, and lost with an `EmptyDir` volume); the chain has no external anchor, so someone who can rewrite the whole file can produce a new valid chain. See Known gaps.

## Secrets

- `.env` may hold the developer's live OpenRouter or Anthropic key (`HCGRAPH_OPENROUTER_API_KEY`, `HCGRAPH_ANTHROPIC_API_KEY`). It is git-ignored, never read by tests (`tests/conftest.py` sets `HCGRAPH_ENV_FILE` to empty, and test settings are built with `Settings(_env_file=None, ...)`), never copied into the image (`.dockerignore` is an allow-list), and never read by the deployment scripts.
- A key pasted in the console (admins only, scope `config:write`, `PUT /api/v1/llm`) is checked for its provider's format and held in the server's memory only: it is never returned by the API, written to disk, audited or logged (the log filter redacts `sk-or-` and `sk-ant-` keys as a backstop), and it is gone after a restart. The browser keeps it only until it is sent. The audit log records `llm.update` with the model, the provider and whether a key was set or cleared. Model clients get exactly one credential, explicitly: ambient `ANTHROPIC_API_KEY` or `ANTHROPIC_BASE_URL` in the shell can never send an Anthropic key to OpenRouter.
- Secret settings (`anthropic_api_key`, `openrouter_api_key`, `cosmos_key`, `blob_connection_string`, `alert_webhook_secret`) are `SecretStr`, so they do not appear in a settings dump. MCP over HTTP has no secret of its own: it takes an API key with the `mcp` scope as its bearer token.
- In Azure every secret is a Key Vault reference read by the app's managed identity; the scripts move Azure-generated keys into Key Vault without printing them ([DEPLOY_AZURE.md](DEPLOY_AZURE.md)).
- `make secrets` and CI run gitleaks over the working tree and the full git history, with `.gitleaks.toml`.

## Supply chain and build

| Control | Where |
|---|---|
| Python dependencies locked and installed with `--locked` | `uv.lock`, `make install`, CI, `Dockerfile` |
| Known vulnerabilities in locked dependencies | `make audit` (pip-audit), CI |
| Web dependencies locked | `web/package-lock.json`, `npm ci` in CI and the image build |
| Secret scan | `make secrets`, CI (gitleaks 8.30.1, checksum verified before use) |
| Dockerfile lint | hadolint in CI |
| Image SBOM (CycloneDX) and vulnerability scan (fails on fixable critical findings) | CI `image` job |
| SBOM of the locked runtime dependencies (CycloneDX 1.5), without Docker | `make sbom` (`sbom/hcgraph.cdx.json`) |
| Non-root runtime user (uid 10001), read-only root file system tested in CI, embedding model baked in with `HF_HUB_OFFLINE=1`, no secret in the build context | `Dockerfile`, `.dockerignore`, CI smoke test |
| Prompt changes need a re-recorded snapshot | `tests/unit/test_prompts_versioning.py` |
| Public API changes need a reviewed `openapi.json` diff | `hcgraph openapi --check` in `make ci` |
| Layering contract | `make arch` (import-linter) |

## Known gaps

These are open, stated here so nobody relies on them:

1. **The audit log is local and not anchored.** No external, append-only sink (for example Azure Monitor or immutable Blob storage) and no periodic anchoring of the chain head.
2. **PHI detection is pattern-based.** It will miss identifiers written in unexpected forms; that is why real patient data must not be loaded and why patient-level documents are quarantined rather than scrubbed.
3. **Per-process state.** The spend cap, rate-limit counters, tenant meter, audit log and SRE state are per process and per replica, so with several replicas each one allows the full rate, quota and budget on its own traffic.
4. **No limit on failed authentication.** Rate limits apply to authenticated query requests; a wrong key gets 401 without any limit or lockout per address. The key space (32 random letters and digits) is what makes guessing impractical.
5. **`/metrics` is unauthenticated and on by default.** It holds aggregates only, but it must not be exposed beyond the internal network (see the table above).
6. **The console page has no Content-Security-Policy header.** API responses, the probes, `/metrics` and `/mcp/*` carry a strict one (`default-src 'none'`); the HTML served at `/` and the Swagger UI at `/api/v1/docs` do not.
7. **Third-party GitHub Actions are pinned to major-version tags, base images to tags,** not to commit SHAs and digests.
8. **Azure deployment uses keys, public endpoints and no WAF** (see [DEPLOY_AZURE.md, section 11](DEPLOY_AZURE.md#11-what-was-deliberately-not-done-and-what-was-checked)).
9. **No multi-factor or SSO for the console.** Access is by API key only.

## Reporting a vulnerability

Please report a suspected vulnerability privately through GitHub's **"Report a vulnerability"** button (Security tab, private security advisory) on this repository, not in a public issue. Include the affected endpoint or module, steps to reproduce, and whether any data could be exposed. Do not include real patient data or live credentials in the report.
