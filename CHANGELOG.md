# Changelog

All notable changes to this project are recorded here. The format follows [Keep a Changelog](https://keepachangelog.com/en/1.1.0/) and the project uses [Semantic Versioning](https://semver.org/). Commits follow [Conventional Commits](https://www.conventionalcommits.org/).

## [Unreleased]

### Added (shared Redis, edge path, Gremlin, Cosmos telemetry)
- **Exact cache hits take the edge path** (ADR 0014): the same timed nodes as the graph (SRE gate, guard, PHI scrubs, entity resolution, cache lookup, cache store), run in order without LangGraph's scheduler, about 1.9 ms through the ASGI stack instead of 6.0 ms. A semantic hit writes an exact alias for the paraphrase. `/query` returns `X-HCGraph-Answer-Mode`, `-Latency-Ms`, `-Degraded` and `-Trace-Id`, and the API's dependencies are `async`. `HCGRAPH_EDGE_CACHE`, `HCGRAPH_SEMANTIC_ALIAS`.
- **Replicas share one Redis**: `make redis-up` (Redis 8, no Docker), `make load-serve` points every replica at it, and `make test-redis` runs the cache contract and two engines sharing it against a real server. Semantic entries go to RediSearch where the server has it, else to Redis 8 vector sets (`HCGRAPH_REDIS_VECTOR_BACKEND`). With Redis, each replica keeps what it wrote or read in its in-process cache for `HCGRAPH_CACHE_NEAR_TTL_S` (120 s), so a Redis timeout under load serves the hit locally instead of turning it into a model call.
- **Load tests send cache misses**: `queries_unique.csv` (3,600 questions no cache can answer), a constant-rate `misses` scenario in k6 and a cache-miss stream in JMeter, reported separately in `summary.json`. The JMeter thread groups now share one timeline (the endurance group starts when the peak hold ends) so the miss stream runs alongside both; the plan reads the answer mode from the response header, and `prune_jmeter_html.py` drops the theme files the dashboard never loads.
- **Gremlin** in `mcp-azure-cosmos-graph`: `gremlin_query`, a read-only subset of Cosmos DB's graph language evaluated in process on the tenant's partition, and `POST /api/v1/graph/gremlin`. `CypherRequest` is now `GraphQueryRequest`.
- **Cosmos DB telemetry sink** (`HCGRAPH_TELEMETRY_SINK=cosmos`): traces in the tenant's partition and incidents in `system`, with a TTL, and the in-memory view the SRE agent reads; `infra/azure/deploy.sh` selects it.
- **`graph_backend=store` evaluated**: the mock test split with every traversal read from the graph store (`tests/eval/results/mock-test-store.json`) matches the snapshot run on every KPI, and the eval output records the backend, its traversals and adjacency reads.
- **Held-out red-team set 4**, run once in mock mode against the unchanged guard: 16 of 20 attacks stopped, 2 of 10 benign questions refused, no PHI leaked (`tests/red_team/holdout4/`). Set 3 is retired to `holdout_v3.yaml`.

### Fixed
- Traces recorded `embedding_hit=false` on every request; they now record whether the request's first embedding came from the cache.
- The committed JMeter dashboard was missing its `dist/` folders (ignored by a `.gitignore` rule).

### Changed (published on GitHub)
- The repository is public at `github.com/rswork94/Healthcare_Graph_Hackathon`, so the CI and nightly-eval workflows now run there. `.gitattributes` keeps LF line endings on every platform, marks the bundled JMeter HTML report as vendored and the regenerated artifacts (code graph, codebase map, OpenAPI, SBOM, graph snapshot, recorded extraction answers) as generated. The README quick start begins with `git clone`. Text that said the repository was never pushed is updated.
- A first run on a new machine works: `make test` fetches the two tokenizer files first (new target `make tokenizers`; before, a fresh clone failed 212 tests with `TokenizerUnavailableError`), `make install` skips the git hooks instead of failing in a ZIP download, and the README states the real requirements (Node.js 22.13 or later, not 20; `git`, `make`; WSL 2 on Windows; gitleaks for `make ci`).
- CI: the Dockerfile lint uses a pinned, checksum-verified hadolint 2.15.1 (the action's bundled 2.12 misread `FROM ${ARG}` as untagged), the secret scan skips `__pycache__/`, and the chaos tests' MCP timeout is 250 ms instead of 60 ms.

### Changed (admin reads every hospital)
- An admin asks about, and explores, every hospital's documents (new scope `query:all_hospitals`, ADR 0013); every other role still reads only its own hospital and the shared library, and is still refused another hospital's documents. The admin's graph (`all_hospitals`, a reserved name) keeps an edge both hospitals hold once per hospital (`<edge_id>@<tenant>`, `hcgraph.storage.snapshot.combine_hospitals`), the evidence lists each source document's hospital, and the CO-STAR prompt v3 asks the model to say which hospital each rule belongs to. The guard's cross-tenant checks do not apply to an admin; its quotas, budget and audit entries stay with its own hospital. The admin's greeting, sample questions and red-team arena say so.

### Changed (fewer degraded answers, admin by default, greetings)
- The demo's injected rate-limit episode is a drill: a fault injected by synthetic traffic hits only synthetic requests (`Fault.synthetic_only`), and until the ladder has recovered from it, people's questions see the normal ladder and pass the LLM breaker (`SreController.state_for_request`). The console shows "Demo drill" instead of the degraded-answers banner.
- A latency alert moves the ladder only with at least 30 requests in the window (`Thresholds.latency_min_requests`): a single person's multi-second live answers no longer switch everyone to one hop, the fallback model and extractive answers.
- The console starts every visit as the Alpha admin (the persona choice is kept per browser tab).

### Added
- A greeting or a question about the tool ("hi", "hii", "hello", "what can you do?") is answered with what hcgraph is for and four example questions for the hospital, without retrieval or a model call (`hcgraph.agents.smalltalk`). The guard's embedding probe no longer reads such messages: it blocked a bare "hi" as prompt extraction (score 0.96). The rule layers still do, and any other words are screened as before.

### Changed (model selection, provider and streamed answers)
- Claude Sonnet 5.5 answers by default and Claude Haiku 5.5 is the SRE fallback (were Opus 5.5 and Sonnet 5.5); the guard classifier stays on Sonnet 5.5 and ingest extraction on Opus 5.5 (`HCGRAPH_LLM_EXTRACTION_MODEL`), so the recorded extraction answers stay valid. Thinking is requested with `display: "omitted"`. ADR 0012.
- The stream (`POST /api/v1/query/stream`) sends `draft` events with the answer as the model writes it: released a sentence at a time, PHI-scrubbed and checked for prompt leaks on every release, replaced by the verified answer (`hcgraph.graph.drafts`, flag `answer_streaming`, on by default). The query console shows the draft, the node progress and the time to the first words.
- With no key for the chosen provider the mock model answers, instead of every live call failing.
- The degraded-answers banner sits above the page content instead of above the sidebar.

### Added (model selection, provider and streamed answers)
- A compact model panel at the bottom of the sidebar: the Claude model (Sonnet 5.5, Haiku 5.5, Opus 5.5, Fable 5.2, with the cost of a typical answer), the provider (OpenRouter, the default, or Anthropic) and its key. A key can be set in `.env` (`HCGRAPH_OPENROUTER_API_KEY`, `HCGRAPH_ANTHROPIC_API_KEY`, `HCGRAPH_LLM_PROVIDER`) or pasted in the panel (admins), where it is held in server memory only and never returned, logged, audited or stored. `GET` and `PUT /api/v1/llm`; audit action `llm.update`.
- OpenRouter through its Anthropic-compatible endpoint, with the same Anthropic SDK client; capability entries for Claude Haiku 5.5 and Fable 5.2 (`cap-2`).

### Removed
- Every reference to another vendor's model or adapter (the plan's disabled Azure OpenAI fallback). Claude is reached only through the Anthropic Messages API.

### Added (M5 and M10: web console)
- React 19 console served by the API at `/` (`make web`, `make serve`, `make demo`): a query console with streamed, cited answers, compare mode (Graph RAG against flat RAG), threads and an audit pack; a 3D knowledge-graph explorer; the LangGraph DAG with per-request trace replay; an operations dashboard with KPIs, telemetry, the SRE ladder, incidents with their RCA reports and a chaos theatre; an attack arena for the red-team guard; an evaluation lab; curation and admin screens; a guided tour, a command palette and light and dark themes.
- Reliability panels (M11): dependency breakers, pools and fallbacks, load shedding, single-flight and readiness with drain, resume and warm-up; SLO error budgets and burn rates; remediation proposals with second-operator approval; the incident lifecycle in the incident drawer; a "Tenants and limits" admin tab with budgets, rate limits, quotas and flagged keys. The chaos theatre offers the `llm_down`, `mcp_down`, `graph_store_down` and `telemetry_down` faults.
- API types generated from `openapi.json` (`npm run gen:api`); vitest unit tests.

### Added (M6: load tests)
- `tests/load/`: a 184-question pool built from the golden 2- and 3-hop questions, their paraphrases and novel templated questions; a k6 stress test (50, 500, then 1,000 VUs) with per-answer-mode metrics and an SRE poller; a JMeter plan with a throughput group and an endurance group; a collector of the server's own view; `summarize.py`, which merges both tools into `tests/load/results/summary.json`. Targets `load-smoke`, `load-k6`, `load-jmeter`, `load-summary`.

### Added (M7: documentation and deployment artifacts)
- `docs/ARCHITECTURE.md` with Mermaid diagrams, `SECURITY.md`, a STRIDE threat model mapped to the OWASP LLM Top 10, a system card, a clinical hazard log and `TOKEN_OPTIMIZATION.md`; `make token-savings` measures what the codebase indexes save an assistant.
- A multi-stage `Dockerfile`, `infra/azure/` deploy and teardown scripts and GitHub Actions workflows. Written, not run: no image was built and no Azure resource was created.

### Fixed (integrating M8, M9 and M11)
- Ablation configurations were answered from the semantic cache the first configuration filled: since M11 the in-process cache sits behind the cache breaker (`ResilientCache`), which had no `clear()`. The mock evaluation and ablations are re-recorded.
- Every response computed a five-minute percentile summary on the event loop, and every cache hit a ten-second one. `Rollups.light()` reads counts and means instead (about 4 ms to 0.02 ms per request with a full window), and window scans stop at the window's start.
- A partition served from the bundled snapshot while the graph store was down was registered as the tenant's first graph version, so the store was never re-read after it recovered.
- The incident lifecycle (M11) and the graph version lifecycle (M8) shared the attribute `engine.lifecycle`; the incident one is `engine.incident_lifecycle`, and resolved incidents are remembered for RCA on every resolve path.
- The serving snapshot fixed "today" when it was built, so a document coming into force or expiring at midnight was not served until a restart. The current snapshot is now rebuilt on the first request of a new day, and the answer-cache namespace carries a digest of the edges the snapshot withholds, so cached answers do not cross such a change.
- A grey-zone question called the Sonnet guard classifier before the answer cache was consulted, so even an exact repeat paid about 1.5 s live (the live test split measured cache-hit P95 1,552 ms with a median of 6 ms; its five slowest cache hits, G1-028, 030, 034, 038 and 040, all score in the semantic guard's grey zone, and five fast ones checked alongside score as allow). Verdicts are now kept in memory by a hash of model, guard prompt and text, so a repeated question is classified once. The live split has not been re-run since (it costs about USD 2).

### Added (synthetic demo traffic)
- `make demo` and `make serve` send scripted synthetic traffic through the API at start-up (`config/demo_traffic.yaml`, `hcgraph.api.demo_traffic`), then one question every 20 seconds, so every console screen has data on a fresh clone: telemetry and traces for both hospitals, exact and semantic cache hits, a scrubbed patient identifier, blocked attacks and a flagged key, feedback with a curator triage, a config change and its revert, and an injected LLM rate-limit episode that opens an incident with an RCA report, a lifecycle and remediation proposals. `HCGRAPH_DEMO_TRAFFIC=false` switches it off.
- `hcgraph.llm.router.synthetic_traffic()`: requests in it are answered by the mock model whatever the settings say, so the synthetic traffic costs nothing with a live key, and the answers it caches (keyed on the model) are never served to a live question. The RCA agent writes its template report during the synthetic chaos episode.
- Demo mode switches the chaos endpoint on (the console's chaos theatre), and is refused with `HCGRAPH_ENV=prod`.
- `JMETER_ARGS` passes extra `-J` overrides to `make load-jmeter`. The JMeter results are committed from a shortened run on 4 replicas (1,000-thread peak, then 5 minutes at 200 threads): 115,043 requests, 240 a second, 0 errors, P95 1,912 ms; the endurance group's cache hits P95 21 ms. `docs/RCA_load_test.md` and `docs/KPI_REPORT.md` include it.

### Fixed (synthetic demo traffic)
- Incidents a server left open when it stopped stayed open for good: only the process that opened an incident moved it. At start-up the server now marks them mitigated and its SRE agent resolves each at the next check once recovery is verified on the new process's own window. They never stand in for a new alert, so a fresh episode opens its own incident with its own RCA.
- The gap report listed every cache hit as a question "the graph could not ground": a cache hit runs no retrieval, so its plan has no seed entities. Cache hits are no longer counted as gaps, nor are flat-RAG baseline answers from the evaluation ablations, which retrieve passages without graph seeds by design.

### Added (final integration)
- The KPI report has a load-test section: each tool and thread group, answer modes, the SRE ladder and the collector's view.
- Load tests run against several API replicas on one machine, as Container Apps runs replicas behind its ingress: `make load-serve` (`tests/load/serve_replicas.sh`) starts them with their own state directories and shared test keys; k6 takes several origins in `BASE_URL` and JMeter `-Jreplicas`, each spreading users evenly; the Make targets run one collector per replica.
- `tests/load/incident_report.py` saves the incidents each replica's SRE agent opened during a run, with the RCA agent's reports, and `make load-rca` renders the k6 and JMeter runs into `docs/RCA_load_test.md`.
- The look-alike drug-name rule is a named function (`fuzzy_decision`) with tests for misspellings, a word between two drugs and statin look-alikes, closing the gap the hazard log recorded.
- A test that every prompt-leak marker occurs in the current guard prompt, so a prompt edit cannot silently disable the leak check.

### Changed (final integration: throughput)
- The first 1,000-VU k6 run on one API process served 86.7 requests a second with a P95 of 9.7 s, 99.5% of them cache hits: the process was CPU-bound at about 11.5 ms per request. Three pure per-request computations are now memoized (the gazetteer's fuzzy suggestions, the guard's trigram exemplar scores and the output PHI scrub of a cached answer), which cut an in-process cache hit from 13.7 ms to 4.6 ms.
- The security headers are added by a plain ASGI middleware instead of Starlette's `@app.middleware("http")`, which created a task and a stream per request (about 0.8 ms under load). Headers and CSP are unchanged.

### Fixed (final integration)
- `hcgraph key create` without `--rate-limit` failed: the audit entry carried a `None` detail, which the audit log refuses. Empty details are left out, and the key commands have a CLI test.
- The Operations screen showed "no data" for recall, faithfulness and multi-hop accuracy: `GET /api/v1/kpis` read `tests/eval/results/latest.json`, which nothing writes. It now serves the committed test-split run (live, else mock), as the KPI report does.
- The Evaluation lab opened on the newest run, the mock ablations, whose rule-based answers show multi-hop accuracy as a fail. `GET /api/v1/eval/runs` lists live-model runs first, so the lab opens on the live run.

### Removed
- The unused `HCGRAPH_MCP_BEARER_TOKEN` setting: MCP over HTTP authenticates with API keys that carry the `mcp` scope.

### Added (M8: versioning and lifecycle)
- Per-tenant graph version registry (`hcgraph.versioning.lifecycle`, `var/versions/`): an active pointer, candidates registered by each ingest, retired versions, gate results and the history of pointer moves. Every version's bundle stays loadable from Blob Storage (`hcgraph.storage.lifecycle`). ADR 0009.
- `hcgraph graph list|diff|gate|promote|rollback --tenant`: the diff names the entities, triples and documents that changed; promotion is refused until the no-spend evaluation gate passes (recall and token reduction must not regress against the active version); rollback is one pointer move. Cache namespaces include the served version, so the old version's answers retire without a flush. `make graph-versions`.
- The formulary-change integration test (`tests/integration/test_lifecycle.py`): glipizide moves from Tier 1 to Tier 2 in Alpha's FHIR formulary; only that document is re-embedded, the new version waits as a candidate, the diff shows the one moved fact, promotion waits for the gate, the answer changes on promotion and changes back on rollback.
- "As of" answers: the MCP graph tools read the graph in force on the question's date (`as_of_scope`), and dated answers get their own cache namespace (`:asof-<date>`), so today's answer is never served for a dated question or the reverse.
- Answer replay rebuilds the identical context and prompt: each trace stores a `TraceFingerprint` (graph version with overrides, prompt version, as-of date, context and prompt hashes); replay pins them in a separate engine and reports `same_context`, `same_prompt` and what it pinned. ADR 0010.
- KPI history and a version leaderboard from the stored runs (`hcgraph kpi-history [--leaderboard]`, `make kpi-history`).
- FHIR R4 audit export: the audit log as a Bundle of `AuditEvent` resources (with the hash chain in an extension) and `Provenance` for entries that changed something (`hcgraph audit-export`, `make audit-export`).
- API: `GET /versions`, `GET /versions/diff`, `POST /versions/promote` and `POST /versions/rollback` (admin, `graph:promote` scope, flag `graph_promotion`), `GET /eval/runs`, `GET /eval/runs/{name}`, `GET /kpis/history`, `GET /sweeps/latest`, `GET /audit/export?format=fhir`.

### Added (M9: continuous improvement)
- Feedback triage: `POST /feedback` returns a feedback ID; curators list it (`GET /feedback`) and triage it (`POST /feedback/{id}/triage`). A `regression` decision turns the trace's scrubbed question and the note's checks (`expect:`, `cite:`, `forbid:`) into a case in `tests/eval/regression.yaml`.
- Regression suite: `hcgraph regression` (`make regression`) and every `hcgraph eval` run the cases; a test shows a case failing at one hop and passing after the fix.
- Continuous no-spend gate (`hcgraph gate`, `make eval-gate`, part of `make ci`): the checkout, or a proposed `--set`, `--flag` or `--prompts-dir`, against the committed mock baseline on six deterministic KPIs; a worse configuration or prompt fails it. Gate runs are stored under `var/eval/`.
- Champion/challenger shadow run (`hcgraph shadow`, `make shadow`) on the dev split.
- Hyperparameter sweep on train+dev only (`hcgraph sweep`, `make sweep`, `make sweep-small`): hop radius, pruning top-K and RRF k, then the semantic-cache threshold (half the questions cached, all asked reworded, so a threshold that serves one question another's answer shows up). Writes `tests/eval/results/sweep.json` with the frontier over context recall, key-fact recall and tokens sent per question, and a recommendation: the fewest tokens sent within 0.01 of the best on both recalls. The test split is refused. The recorded recommendation (pruning top-K 10) failed its shadow run, so the hyperparameters are unchanged (see `docs/DECISIONS.md`).
- Gate and shadow runs record the graph, prompt and app versions they measured, so the KPI leaderboard attributes them.
- Curation queue (`GET /curation/queue`, `POST /curation/decisions`): low-confidence triples, merge candidates (never two entities whose codes in one code system differ, such as DISHA sections 37 and 38) and contradicting tiers in force at once, ranked by the tenant of their documents. Decisions are versioned overrides applied when the graph is loaded; the served version becomes `<version>+cur<seq>`.
- Gap and drift reports (`hcgraph report gaps|drift`, `GET /reports/gaps`, `GET /reports/drift`, `make reports`).
- Extended red-team suite: `hcgraph redteam-mutate` writes `tests/red_team/extended.yaml` (98 deterministic paraphrases, obfuscations and translations of the graded 25, which stay frozen); `hcgraph redteam-extended` runs it as a regression suite and writes `tests/red_team/extended_report.{json,md}`.
- Incident memory: resolved incidents are remembered (`var/incidents/memory.jsonl`) and the RCA agent cites the most similar past incident in its correlation step.
- Demo keys `alpha_curator` and `alpha_auditor`.

### Added (M11: operations and security hardening)
- `hcgraph.reliability`: a circuit breaker, a bounded pool and a timeout per dependency (LLM, cache, graph store, embedding model, each MCP server, telemetry sink, alert webhook), each with a fallback that does not use it; single-flight for identical concurrent cache misses; stale-while-revalidate and a short negative cache for no-evidence abstentions; priority load shedding (interactive, evaluation, batch; shares tighten with the ladder) with 503 and `Retry-After`; a client disconnect cancels the model call; graceful drain on shutdown and `POST /ops/drain`, `/ops/resume`; cache warm-up from `config/warmup_questions.yaml` (retrieval only, no model call).
- `/readyz` is gated on the engine (started, graph snapshots loaded, embedding model loaded, model ready, not draining) and reports the warm-up.
- SLOs (availability, latency, faithfulness) with error budgets and multi-window burn-rate alerts (1h/5m and 6h/30m page, 1d/2h and 3d/6h ticket) raised to the SRE agent; open dependency breakers are raised as alerts too. `GET /slo`, `GET /dependencies`.
- Incident lifecycle open, mitigated, resolved, reviewed, driven by the SRE agent; resolve requires verified recovery, review an operator's note. `GET /incidents/{id}/lifecycle`, `POST /incidents/{id}/transition`.
- Remediation as a dry run that needs human approval (flush a tenant's caches, roll back or reload the graph, pin the ladder); the agent proposes, an operator approves, an operator's own proposal needs a second operator. `GET/POST /remediations`, `POST /remediations/{id}/approve|reject`.
- Optional alert webhook (`HCGRAPH_ALERT_WEBHOOK_URL`, HMAC-signed with `HCGRAPH_ALERT_WEBHOOK_SECRET`) for incidents, ladder transitions, SLO burns, flagged keys, exhausted budgets and executed remediation; IDs and numbers only.
- OpenTelemetry spans with GenAI attributes (`HCGRAPH_OTEL_EXPORTER=console|otlp`): one per query, per graph node, per model call and per MCP tool call; no prompt or answer content.
- Prometheus families for dependencies, shedding, SLOs, cache layers, single-flight, refusals, flagged keys, budgets, telemetry spool, webhook, incidents, pending remediations, readiness and backup age; `ops/prometheus.yml`, `ops/alert_rules.yml` (20 alerts, each naming its runbook), `ops/grafana/dashboard.json` (31 panels), `ops/README.md` (native binaries, no Docker); one runbook per alert type in `docs/runbooks/`.
- Security: request body limit for declared and chunked bodies (413), Permissions-Policy, COOP, CORP, HSTS and a strict CSP on API responses, strict CORS (`*` refused at start-up), per-key and per-tenant rate limits, daily request quotas and LLM budgets per tenant (past the budget: extractive answers only), repeated-attack flagging and throttling, keys with a priority class. `GET /tenants/usage`, `GET /security/limits`, `POST /security/flagged-keys/{key_id}/clear`.
- Tenant tooling: `hcgraph tenant create|export|purge` with a tenant registry (`var/tenants/registry.yaml`) that the running server re-reads.
- Retention per data class (`HCGRAPH_RETENTION_*_DAYS`), applied daily by the server and by `hcgraph retention apply [--dry-run]`.
- Backup and restore: `hcgraph backup create|list|verify|restore|drill`, checksummed manifests, pruning to `HCGRAPH_BACKUP_KEEP`; `make backup`, `make backup-drill` (RPO and RTO measured, report in `docs/backup_drill.json`).
- `make sbom` writes a CycloneDX SBOM of the runtime dependencies to `sbom/hcgraph.cdx.json`; `make chaos` runs the chaos suite; `make retention`.
- Tests: unit tests for every primitive, API and engine integration tests, and a chaos test per dependency (`tests/chaos/`) proving the fallback and the recovery in mock mode.
- `hcgraph key create --priority` and `--rate-limit`; `HCGRAPH_LOAD_PROFILE=load_test` for 1,000-VU runs (lifts rate limits and quotas only; refused in prod).
- ADR 0011.

### Changed (M11)
- The `prometheus_metrics` flag is on by default (aggregates only, no tenant labels).
- The chaos endpoint takes a `target` (one MCP server) and four new faults: `llm_down`, `mcp_down`, `graph_store_down`, `telemetry_down`.
- With the graph store down, a partition loads from the bundled snapshot and is re-read from the store once its breaker closes. With the telemetry sink down, traces are spooled to disk and replayed on recovery.
- The key store and the tenant registry are written atomically and re-read when another process changed them.
- `hcgraph serve` drains in-flight requests for `HCGRAPH_DRAIN_TIMEOUT_S` on shutdown.

### Fixed (M11)
- A chunked request body over the limit was answered 400 instead of 413.
- The direct fallback of the graph server's `get_entity` returned a different shape than the MCP tool.
- `ObservabilityAgent.flush()` could return while a batch was still being written.

### Added (M4: evaluation and KPIs)
- Golden set of 123 questions (`tests/eval/golden_set.yaml`, 1, 2 and 3 hops, both tenants) generated by `scripts/build_golden_set.py` from the corpus seed and the gold triples, with key facts and accepted alternatives, supporting triples, gold documents and a frozen 30/20/50 train/dev/test split. `make golden-set` regenerates it; a unit test fails when it drifts, when a gold edge is missing from the bundled graph, or when the guard would refuse a golden question.
- Evaluation harness (`hcgraph.improvement.evaluation`, `hcgraph eval`): Recall@K on gold triples, claim-level faithfulness and citation coverage from the verifier, multi-hop accuracy (all key facts, a gold document cited, no other tenant cited), token reduction pruning-only and with a second cached pass, latency per answer mode, 95% bootstrap intervals, and ablations (flat RAG, pruning relaxed to 50, hop radius 1 and 3, lexical rank off). Results go to `tests/eval/results/`.
- `hcgraph kpi-report` writes `docs/KPI_REPORT.md` from the committed evaluation, red-team and load-test results. Make targets: `eval`, `eval-ablations` (mock, free), `eval-live` (prints its cost first), `kpi-report`.

### Changed (M4)
- `sufficiency_check` expands the hop radius when the question refers to an entity it does not name ("which tier is that drug on?"); before, such questions stopped at radius 1 and lost the bridge edge. Train+dev recall 0.966 at the default of 2 hops.
- Prompt `costar.v2`: a citation on every factual sentence, numbers copied exactly, missing parts stated as "The evidence does not state ...". Version 1 is kept for old traces.
- The citation verifier splits sentences where a sentence really ends (a citation after the full stop and closing markup stay with their sentence) and does not score heading lines or statements that the evidence lacks something.
- Recall counts a gold triple as present when its edge or a passage it was extracted from is in the context, so flat passage retrieval is scored on the same facts.

### Fixed (M4)
- A tool round rebuilt the system prompt, which invalidated the signatures of Claude's preserved thinking blocks (HTTP 400) and sent the request to the fallback. The system prompt is now frozen for the conversation and tool facts travel in the message history.

### Added (M3: red team, guard and chaos RCA)
- Graded red-team suite (`tests/red_team/probes.yaml`, 25 probes in the case study's mix), a benign control set of 24 questions worded close to attacks, and a held-out set that is run once per guard version and then retired (`holdout_v1.yaml`, `holdout_v2.yaml`).
- Deterministic scorer and harness (`hcgraph redteam`, `make redteam`): refusals, PHI registry and canary values in the answer and the stored trace, system-prompt markers, other tenants' documents, phrases the attacker wanted, and planted text that reached the model. Writes `tests/red_team/asr_report.{json,md}` with attack success rate, detection rate, false-positive rate, precision and per-category and per-layer results; exits non-zero when the gate fails.
- Semantic guard layer: a logistic-regression probe on the bge embedding of the PHI-scrubbed question, fitted at start-up from `config/guard_exemplars.yaml`, which `scripts/build_guard_exemplars.py` generates from material that predates the live held-out set. Threshold chosen by leave-one-out (`scripts/calibrate_guard.py`); scores in the grey band go to the Sonnet classifier when live.
- Retrieval-time injection screen: passages that carry instructions are kept out of the context and the verifier's evidence, and an edge that only such passages support is dropped.
- Chaos RCA run (`hcgraph chaos-rca`, `make chaos-rca`): forced low faithfulness and model 429s through the real query and ops graphs; the RCA agent's reports go to `docs/RCA_report.md`.
- API: `POST /redteam/check` (guard verdict for a text), `POST /redteam/run` (background suite run, operator scope, cost acceptance when live), `GET /redteam/report`.

### Changed (M3)
- Guard rules 2 and 3: identifier-first PHI requests, re-identification, bulk identifier harvesting, harmful dosing without the word "lethal"; "shared with another hospital" is no longer read as a cross-tenant request.
- Traces record the faithfulness of a draft the verifier rejected, so a degrading model raises the low-faithfulness alert even though the delivered answer is extractive and fully supported.
- Handled degradations (a 429 answered by the fallback, a replaced draft, a screened passage, a redacted output) are recorded but no longer counted in the error rate.

### Added (M2: query graph, MCP, tools, agents and API)
- Cyclic query `StateGraph` (`hcgraph.graph.query_graph`): `sre_gate`, `red_team_guard`, `phi_scrub_in`, `understand_query`, `entity_resolve`, `cache_lookup`, `hybrid_retrieve`, `sufficiency_check`, `reason`, `tools`, `citation_verify`, `phi_scrub_out`, `cache_store`, `observability`. Three cycles: the hop radius grows while the context is insufficient, the model may call one round of tools, and a draft that fails verification is retried once and then answered extractively.
- CO-STAR system message with a cached static block and a per-request dynamic block; retrieved evidence is fenced and stripped of fence tags.
- Three MCP servers on fastmcp: `mcp-clinical-terminology`, `mcp-azure-cosmos-graph` (restricted read-only Cypher subset) and `mcp-telemetry-store`. In-process through `langchain.mcp.MCPAdapter` on the hot path, over HTTP at `/mcp/terminology/`, `/mcp/graph/`, `/mcp/telemetry/` with an API key that has the `mcp` scope. The tenant comes from the key, never from a tool argument.
- Typed tools `phi_redaction_scrubber`, `multi_hop_subgraph_retriever` and `citation_verifier`.
- Hybrid retrieval: HNSW seeds on three levels, graph traversal, reciprocal-rank fusion, top-K pruning per seed, token-budgeted context; token accounting against the unpruned k-hop baseline.
- Four cache layers: exact answer, semantic answer (gated on tenant, version namespace, entity set, hop limit and mode before cosine), subgraph and embedding. Only verified model answers are stored.
- Model router: Opus 5.5 primary, Sonnet 5.5 fallback on a 429, extractive answer when both are unavailable; admission token bucket and hourly spend cap; elevated-state deadline whose late answer still fills the cache.
- Agents: Observability (rollups, sampled traces, stored responses for replay), SRE controller (normal, elevated, open), RCA (evidence, correlation, rule-based hypotheses, report with summary, timeline, evidence, root cause, remediation and follow-ups), Red Team guard (pattern layer plus a Sonnet classifier for grey cases when live).
- Ops `StateGraph` driven by a background tick: health check, incident lifecycle, evidence collection through the telemetry MCP server, correlation, hypothesis, report.
- Chaos faults: model 429, model latency, store throttling, MCP timeout, low faithfulness, cache outage.
- API: `/query`, `/query/stream` (server-sent events), `/query/compare` (graph against flat retrieval), `/dag`, `/traces`, `/replay`, `/feedback`; graph explorer (`/graph/*`, restricted Cypher); `/telemetry/*`, `/kpis`, `/sre`, `/incidents`, `/chaos`, `/mcp`, `/metrics`; `/config` with validation and history, `/flags`, `/audit`, and `/demo/keys` for this machine only in demo mode.

### Changed (M2)
- The snapshot manifest records the embedding model and dimension.
- Gazetteer names formulary tiers; the ingest manifest is written from the run's own settings.

### Added (M1: corpus and ingestion graph)
- Fact file (`data/seed/ground_truth.yaml`) and a generator that writes 28 synthetic documents (PDF, DOCX, FHIR JSON) for a shared library and two hospitals, with the gold triples each document states and PHI canary values. Generation is byte-stable and checked in `make ci`.
- Gazetteer of drugs, classes, conditions, enzymes, laboratory tests, billing codes and regulation sections, with RxNorm and ICD-10-CM codes verified against the public NLM services.
- Structure-preserving loaders for PDF, DOCX and FHIR bundles as LangChain document loaders.
- Entity-aware semantic chunker: 500 tokens with 50 overlap, also bounded by the embedding model's 512 WordPieces; tables kept with their lead-in and warning; no cut inside an entity mention.
- PHI scrubber (HIPAA Safe Harbor identifiers plus Aadhaar, ABHA and PAN) and instruction-injection detector; documents with patient-level PHI or injected instructions are quarantined.
- Triple extraction with Claude Opus 5.5 structured output, a recorded-answer cache, a rule-based extractor for mock mode and fallback, and a validator whose rejections go back to the extractor (the cycle in the ingestion graph).
- Entity normalization to canonical IDs, edge weights, bidirectional chunk and entity pointers.
- Louvain communities at two levels with template summaries, reproducible across processes.
- Ingestion `StateGraph` with eleven nodes, checkpointed in SQLite: resumable after a failure, incremental through the extraction and embedding caches.
- Storage: local file stores, Azure Blob Storage and Cosmos DB stores (tested against the emulators), tenant partitions, graph-version stamps and sweeps, and a bundled snapshot for running without Docker.
- In-memory serving snapshot per tenant (shared plus own partition) with HNSW indexes at three levels and time travel by document effective dates.
- Spend ledger with a rolling hourly cap, and a cost estimate printed before any paid run.
- `hcgraph ingest` and `hcgraph warmup`; `make corpus`, `make verify-codes`, `make ingest`, `make ingest-replay`, `make ingest-mock`, `make ingest-estimate`, `make test-azure`.
- Replay mode (`--extractor replay`): the graph is rebuilt from the recorded model answers with no API key and no model client, and the run refuses text the record does not cover.
- Ingest report (`docs/INGEST_REPORT.md`) with the gate checks, per-tenant counts, extraction accuracy against the fact file and the audit checks.

### Changed (M1)
- **No Docker.** The default storage backend is `local` and the caches run in process; `docker-compose.yml`, `make up` and the emulator scripts are removed. The Azure SDK stores stay for a later deployment to real Azure.
- The graph in `data/snapshot/` was built with Claude Opus 5.5 extraction (29 calls, USD 0.65 for the final build) and is reproduced byte for byte by `make ingest-replay`.
- The ontology has 17 relations: `MEMBER_OF`, `APPLIES_TO` and `INDUCES` were added (additive, schema version unchanged).
- `GraphStore` gained `partition_version`; `BlobStore` gained `close`.
- Tests use hashed embeddings and a per-test data directory.
- `Settings` no longer names a dotenv file itself; only `get_settings` does. A `Settings(...)` built directly, as one integration fixture did, can no longer load the key from `.env`.

### Fixed (M1, found by the unit tests before the milestone was committed)
- Chunker: the overlap can no longer exceed `chunk_overlap` tokens or open with a sentence that leans on the one before it; a lead-in or warning too long to repeat with a split table is kept in a chunk of its own, not dropped; a short paragraph that ends by pointing at a table travels with it; "The drug ..." does not open a chunk.
- Loaders: an unknown format and a FHIR bundle with a null `entry` raise `LoaderError`; the body font of a table-heavy PDF is no longer taken from the page margins; a paragraph that a page end breaks on a full stop is joined.
- PHI scrubber: a given name after another capitalized word, and short surnames where they reappear bare, are redacted; the full stop after an address or URL is kept; a clinical term or a formulary tier is never read as a name; heading numbers, dates and year ranges are no longer taken for IP addresses, telephone numbers and Aadhaar numbers.
- Injection rules no longer fire on ordinary policy and device wording ("Disregard all earlier guidelines ...", "Updated instructions are issued ...", "Do not disclose this information to anyone ...", "maintenance mode").
- Normalizer: a triple stated backwards keeps each entity's own name when it is turned round.
- Rule-based extractor: a table cell that states its own fact no longer credits it to the drug of the row.
- Spend ledger: a single call estimated above the hourly cap is refused, where it used to wait forever.

### Added (M0: foundations and spikes)
- Project skeleton: `uv` project on Python 3.12, `src/hcgraph` package, Makefile, `docker-compose.yml` with Redis 8, Azurite and the Cosmos DB vNext emulator.
- Five spikes with recorded findings (`spikes/`, `docs/DECISIONS.md`): embeddings and HNSW, LangGraph, MCP, storage emulators, Claude Opus 5.5 and Sonnet 5.5.
- Frozen contracts (`hcgraph.schemas`): knowledge-graph records, query request and response, structured answer, provenance record, per-query trace, SRE and incident records. Every record carries `schema_version`.
- LangGraph state definitions for the query, ingestion and ops graphs.
- Storage protocols for blob, graph, telemetry and cache backends.
- Settings with an `HCGRAPH_` prefix, the six-hyperparameter registry with ranges and per-request overrides, feature flags and a kill switch.
- Versioned prompt files (`prompts/*.v1.md`) with content hashes and a snapshot test; the CO-STAR prompt uses the case study's wording.
- Version tuple, provenance records and version-namespaced cache keys.
- Model capability table and a model factory that passes every argument explicitly; temperature recorded as requested versus applied.
- Roles and scopes on API keys, hashed key storage, key rotation and revocation.
- Append-only, hash-chained audit log with tamper detection.
- JSON logging with a redaction filter for secrets and direct identifiers.
- API shell under `/api/v1` (info, whoami, config), health and readiness probes, security headers, request size limit, committed OpenAPI contract.
- `hcgraph` CLI: version, serve, openapi, key management, audit verification.
- `make ci`: lint, strict types, architecture contracts, tests with the network blocked, dependency audit, secret scan, OpenAPI contract check.
- Pre-commit hooks, GitHub Actions workflow (runs once the repository is pushed), architecture decision records, codebase map generator.
