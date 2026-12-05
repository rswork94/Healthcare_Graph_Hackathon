# hcgraph: working notes for coding assistants

Healthcare Graph RAG platform for the PwC hackathon case study: LangChain + LangGraph + MCP, with Observability, SRE, RCA and Red Team agents. The build plan is [PLAN.md](PLAN.md); it is built milestone by milestone (M0 to M11) and each milestone ends with a gate and a local commit.

## Read the map before opening files

Two structural indexes are kept so that an assistant reads a map instead of whole files. This is the "codebase graph indexing" token-saving mechanism the case study asks for.

- `docs/CODEBASE_MAP.md` (from `make map`): every module, what it defines and what it imports. Read it first.
- `graphify-out/` (from `make graph`, AST only, no LLM): a symbol-level graph. Query it instead of grepping:
  - `graphify explain "QueryTrace"` describes a node and its neighbours.
  - `graphify path "create_app" "AuditLog"` shows how two symbols connect.
  - `graphify-out/GRAPH_REPORT.md` lists the hubs and communities.

Then open only the files the task needs. Both are refreshed at the end of every milestone.

## Rules set by the project owner

- **Local only.** Do not create anything in Azure and do not push to GitHub. Commits are local. Deployment scripts may be written but not run.
- **Models.** Claude Opus 5.5 (`claude-opus-5-5`) for every LLM call, Claude Sonnet 5.5 (`claude-sonnet-5-5`) as the SRE fallback. Do not switch models without being asked.
- **Secrets.** `.env` holds a live API key. Never print its values, never commit it, never copy them into another file. Tests must not read it (see `tests/conftest.py`).
- **Spend.** Anything that calls a live model states its estimated cost before it runs. `make test` and `make ci` cost nothing.
- **Docker.** The disk is capped at 8 GiB and shared with another project. Do not prune images or caches without asking.
- The sibling project `../ObsAgent` is read-only reference. Never modify it.

## Commands

```bash
make install     # uv sync + install git hooks
make up          # Redis, Azurite, Cosmos DB emulator
make test        # mock mode, network blocked
make ci          # lint, types, architecture contracts, tests, audits, OpenAPI contract
make openapi     # regenerate openapi.json after an intended API change
make map         # regenerate docs/CODEBASE_MAP.md
make spikes      # re-run the free M0 spikes
```

Ports: API 8100, web dev server 5174 (8000 and 5173 belong to another project).

## Conventions that are easy to get wrong

- **Every setting is `HCGRAPH_`-prefixed.** The shell exports `ANTHROPIC_BASE_URL` for other tools; SDK clients are built with explicit arguments from `Settings` and must never read ambient variables. Use `hcgraph.llm.build_chat_model`.
- **No custom temperature on Claude.** Both models reject it. Record requested versus applied through `hcgraph.llm.capabilities`; do not pass `temperature`.
- **Structured output uses `method="json_schema"`**, and tool choice stays automatic (forcing a tool is rejected).
- **The tenant is never a parameter a model or a request body can set.** It comes from the API key (`Principal`) and is resolved server-side in MCP tools.
- **Contracts live in `hcgraph.schemas`** and are pure data. Changing one means bumping `SCHEMA_VERSION` and adding an upgrade path. A public API change needs `make openapi` and a reviewed diff.
- **Prompts are versioned files.** Add `prompts/<name>.v<N+1>.md` instead of editing in place, then re-record the snapshot with `uv run python scripts/update_prompt_snapshots.py`.
- **Layering is enforced** by import-linter (`make arch`). A package may import only from packages lower in this list: `cli`; `api`; `improvement`, `curation`; `graph`, `pipelines`; `agents`; `retrieval`, `tools`; `mcp_servers`; `cache`, `storage`, `llm`, `audit`, `security`; `versioning`; `config`, `logsetup`, `prompts`; `schemas`.
- **Never log query text or PHI.** Log IDs and hashes. The redaction filter in `hcgraph.logsetup` is a backstop, not the mechanism.
- **Only verified LLM answers are cached** (`CACHEABLE_MODES`).
- **Commits follow Conventional Commits** (enforced by a commit-msg hook).

## Where decisions are recorded

- `docs/DECISIONS.md`: what each M0 spike measured and what was decided from it.
- `docs/adr/`: one short record per decision that is expensive to reverse.
- `CHANGELOG.md`: what each milestone added.
