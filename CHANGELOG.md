# Changelog

All notable changes to this project are recorded here. The format follows [Keep a Changelog](https://keepachangelog.com/en/1.1.0/) and the project uses [Semantic Versioning](https://semver.org/). Commits follow [Conventional Commits](https://www.conventionalcommits.org/).

## [Unreleased]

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
