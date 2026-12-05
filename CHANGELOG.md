# Changelog

All notable changes to this project are recorded here. The format follows [Keep a Changelog](https://keepachangelog.com/en/1.1.0/) and the project uses [Semantic Versioning](https://semver.org/). Commits follow [Conventional Commits](https://www.conventionalcommits.org/).

## [Unreleased]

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
