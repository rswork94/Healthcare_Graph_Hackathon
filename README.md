# hcgraph: Autonomous Healthcare Graph RAG

Graph RAG over synthetic clinical guidelines, formularies, prior-authorization SOPs and compliance manuals, built on LangChain, LangGraph and MCP, with embedded Observability, SRE, RCA and Red Team agents.

**Status: milestone M1 (corpus and ingestion graph).** Everything runs on local files: no Docker, no cloud account. The full README (architecture diagrams, KPI table, run instructions) is written in M7. The build plan is in [PLAN.md](PLAN.md); what each milestone measured and decided is in [docs/DECISIONS.md](docs/DECISIONS.md); the last ingest run is reported in [docs/INGEST_REPORT.md](docs/INGEST_REPORT.md).

All documents in this repository are synthetic. Nothing here is medical advice.

## Quick start (so far)

```bash
make install     # uv sync
make test        # unit and integration tests, mock mode, network blocked
make ci          # lint, types, architecture contracts, tests, audits
```

## Building the knowledge graph

```bash
make ingest-replay     # no API key, no Docker: the recorded Claude answers, into local files
make ingest-mock       # no API key, no Docker: rule-based extraction, for tests of the pipeline itself
make ingest-estimate   # what a live run would cost; calls no model
make ingest            # replays the recorded answers and calls Claude only for changed text
```

The answers Claude Opus 5.5 gave for every passage of the corpus are committed in `data/cache/extraction.jsonl`. `make ingest-replay` rebuilds the same graph from them and refuses to run if the corpus no longer matches the record. `make ingest` prints its cost estimate before it spends anything and waits at the hourly cap (`HCGRAPH_LLM_BUDGET_USD_PER_HOUR`, default 5); on an unchanged corpus it costs nothing. `data/snapshot/` holds the built graph, so the application can start without running an ingest at all.
