# hcgraph: Autonomous Healthcare Graph RAG

Graph RAG over synthetic clinical guidelines, formularies, prior-authorization SOPs and compliance manuals, built on LangChain, LangGraph and MCP, with embedded Observability, SRE, RCA and Red Team agents.

**Status: milestone M0 (foundations and spikes).** The full README (architecture diagrams, KPI table, run instructions) is written in M7. The build plan is in [PLAN.md](PLAN.md); spike findings are in [docs/DECISIONS.md](docs/DECISIONS.md).

All documents in this repository are synthetic. Nothing here is medical advice.

## Quick start (so far)

```bash
make install     # uv sync
make up          # Redis, Azurite and the Cosmos DB emulator in Docker
make test        # unit tests, mock mode, network blocked
make ci          # lint, types, architecture contracts, tests, audits
```
