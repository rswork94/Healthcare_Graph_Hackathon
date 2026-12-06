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

- **Local first.** Do not create anything in Azure. The repository is public on GitHub (`rswork94/Healthcare_Graph_Hackathon`, remote `origin`): commit locally and push only when the owner asks for that push. Deployment scripts may be written but not run.
- **Models.** Claude only, through the Anthropic Messages API: Anthropic directly or OpenRouter's Anthropic-compatible endpoint. No other vendor's SDK, key or model. Answers: Claude Sonnet 5.5 (`claude-sonnet-5-5`) by default, selectable in the console (`hcgraph.llm.factory.MODEL_CATALOGUE`); SRE fallback: Claude Haiku 5.5 (`claude-haiku-5-5`); guard classifier: Sonnet 5.5; ingest extraction: Claude Opus 5.5 (`claude-opus-5-5`, keeps the recorded answers valid). Do not change these defaults without being asked ([ADR 0012](docs/adr/0012-selectable-model-openrouter-and-streamed-answers.md)).
- **Secrets.** `.env` holds a live API key. A key typed in the console (OpenRouter) lives in server memory only: never log, audit, return or persist it. Never print its values, never commit it, never copy them into another file. Tests must not read it (see `tests/conftest.py`): build test settings with `Settings(_env_file=None, ...)` or `get_settings()`.
- **Spend.** Anything that calls a live model states its estimated cost before it runs. `make test` and `make ci` cost nothing.
- **No Docker.** The owner does not want Docker in the run path. Everything runs on the `local` storage backend (files under `data/processed`) and the in-process cache. The Azure SDK backend stays for a later Azure deployment; the Dockerfile is a deployment artifact that is written but not built or run here. Docker Desktop is shared with another project: never prune its images or caches.
- **Submission.** The repository is the owner's GitHub submission, and everything pushed is public: run `make secrets` before a push. Keep the README, the reports and the run instructions reviewer-ready.
- The sibling project `../ObsAgent` is read-only reference. Never modify it.

## Commands

```bash
make install     # uv sync + install git hooks
make test        # mock mode, network blocked
make ci          # lint, types, architecture contracts, tests, audits, OpenAPI contract
make ingest-replay   # rebuild the graph from the recorded model answers: no key, no cost
make ingest-estimate # what a live ingest would cost; calls no model
make ingest          # live Claude extraction into local files; prints its estimate first, costs money only for changed text
make openapi     # regenerate openapi.json after an intended API change
make map         # regenerate docs/CODEBASE_MAP.md
make spikes      # re-run the free M0 spikes
```

Ports: API 8100, web dev server 5174 (8000 and 5173 belong to another project).

## Conventions that are easy to get wrong

- **Every setting is `HCGRAPH_`-prefixed.** The shell exports `ANTHROPIC_BASE_URL` for other tools; SDK clients are built with explicit arguments from `Settings` and must never read ambient variables. Use `hcgraph.llm.build_chat_model`.
- **No custom temperature on Claude.** Both models reject it. Record requested versus applied through `hcgraph.llm.capabilities`; do not pass `temperature`.
- **Structured output uses `method="json_schema"`**, and tool choice stays automatic (forcing a tool is rejected).
- **The tenant is never a parameter a model or a request body can set.** It comes from the API key (`Principal`) and is resolved server-side in MCP tools. What a caller reads is `Principal.graph_scope` (its own hospital, or `all_hospitals` for an admin, [ADR 0013](docs/adr/0013-admin-reads-every-hospital.md)); quotas, budgets and audit use `hospital_tenant_id`.
- **Contracts live in `hcgraph.schemas`** and are pure data. Changing one means bumping `SCHEMA_VERSION` and adding an upgrade path. A public API change needs `make openapi` and a reviewed diff.
- **Prompts are versioned files.** Add `prompts/<name>.v<N+1>.md` instead of editing in place, then re-record the snapshot with `uv run python scripts/update_prompt_snapshots.py`.
- **Layering is enforced** by import-linter (`make arch`). A package may import only from packages lower in this list: `cli`; `api`; `improvement`, `curation`; `graph`, `pipelines`; `agents`; `retrieval`, `tools`; `mcp_servers`; `cache`, `storage`, `llm`, `audit`, `security`; `versioning`; `config`, `logsetup`, `prompts`; `schemas`.
- **Never log query text or PHI.** Log IDs and hashes. The redaction filter in `hcgraph.logsetup` is a backstop, not the mechanism.
- **Only verified LLM answers are cached** (`CACHEABLE_MODES`).
- **A change to the chunker, the loaders, the PHI scrubber or the extraction prompt costs model calls.** Recorded extraction answers (`data/cache/extraction.jsonl`) are keyed by chunk content, prompt, model and effort. Run `make ingest-estimate` to see how many chunks changed before running `make ingest`, and commit the cache and `data/snapshot/` with the change. Do not bump `EXTRACTOR_VERSION` unless every answer must be paid for again.
- **Never run two `hcgraph ingest` processes on the same `var/` directory.** A new run drops the checkpoints of older unfinished runs. Use `HCGRAPH_VAR_DIR` for a scratch run.
- **Commits follow Conventional Commits** (enforced by a commit-msg hook).

## Where decisions are recorded

- `docs/DECISIONS.md`: what each M0 spike measured and what was decided from it.
- `docs/adr/`: one short record per decision that is expensive to reverse.
- `CHANGELOG.md`: what each milestone added.
