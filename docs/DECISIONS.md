# Decisions and spike findings

Milestone M0 ran five spikes before any feature code, to test the assumptions the plan rests on. Each spike is a script in `spikes/` that writes its raw result to `spikes/results/<name>.json`. Re-run them with `make spikes` (free) and `make spikes-paid` (about USD 0.30).

All numbers below were measured on 2026-12-05 on the development laptop (Apple silicon, 8 cores, 16 GB; Docker Desktop with 8 GB). They are single-machine measurements, not benchmarks.

## Gate result

Every spike passed or has a documented fallback. Two findings change how later milestones are built: live LLM latency (spike 5) and Cosmos vector-query latency (spike 4).

## Spike 1: embeddings and HNSW (`spikes/s01_embeddings_hnsw.py`)

| Question | Finding |
|---|---|
| Does fastembed serve `BAAI/bge-base-en-v1.5`? | Yes: 768 dimensions, unit-normalized. The artifact is `Qdrant/bge-base-en-v1.5-onnx-Q`, file `model_optimized.onnx`, about 0.21 GB |
| Single-query latency | p50 12.1 ms, p95 12.7 ms (4 threads) |
| Batch throughput | 37 passages per second |
| Does `query_embed` add the bge retrieval instruction? | No. Query and passage embeddings are identical for the same text |
| Can WordPieces be counted for the 512 limit? | Yes, but the model's own tokenizer truncates at 512, so counting needs an untruncated copy of it |
| faiss `IndexHNSWFlat` from a wheel | Works (faiss 1.16.1), with IDs through `IndexIDMap2` and save/load |
| HNSW recall@10 against exact search, 5,000 random unit vectors | 0.85 at `efSearch` 64, 0.9965 at 256, 1.0 at 1024; search p50 0.8 ms at 256 |

Decisions:
- Embedding stays off the hot path where possible (guard rules, PHI scrub, gazetteer resolution and the exact cache run first), and query embeddings are cached. At 12 ms it is affordable on a cache miss.
- `efSearch` defaults to 256. Random vectors are the worst case for HNSW; recall on real embeddings is checked in the M1 audit.
- Whether to prepend the bge query instruction ourselves is decided by the M4 ablation, not assumed.
- The chunker counts WordPieces with a separate, untruncated tokenizer instance.

## Spike 2: LangGraph (`spikes/s02_langgraph.py`)

| Question | Finding |
|---|---|
| Cyclic `StateGraph` with conditional edges | Works; the loop ran twice and stopped on the state condition |
| Streaming | `stream_mode=["updates", "custom"]` delivers node updates and custom events from `get_stream_writer()` |
| `interrupt()` and `Command(resume=...)` | Works with a checkpointer; the run paused with its payload and resumed |
| State history | 8 checkpoints for one run, each with its next node |
| Durable checkpoints | `AsyncSqliteSaver` works |
| Subgraph as a node | Works (ops graph with an RCA subgraph) |
| Mermaid export | `get_graph(xray=True).draw_mermaid()` works |
| Framework overhead, 12 no-op nodes | p50 2.2 ms without a checkpointer, 2.7 ms with the in-memory one |
| Per-node timeout | Enforced (`NodeTimeoutError`) |

Decisions:
- Graph overhead fits the 400 ms cache-hit budget. The query graph runs without a checkpointer by default; checkpoints are switched on for replay, for the DAG scrubber and for ingest.
- Human approval of risky remediation uses `interrupt()`.
- The DAG view is driven by the `updates` and `custom` streams.

## Spike 3: MCP (`spikes/s03_mcp.py`)

| Question | Finding |
|---|---|
| In-process FastMCP through `langchain.mcp.MCPAdapter` | Works (fastmcp 4.2.7); one tool call costs p50 0.85 ms, p95 1.0 ms |
| Tenant without a tool argument, in-process | A `contextvars.ContextVar` set by the caller is visible inside the server tool, and stayed correct in 200 of 200 concurrent calls with mixed tenants |
| Tenant over HTTP | Read from the bearer token's claims (`get_access_token()`); p50 1.8 ms per call; a missing or wrong token is rejected |
| stdio | A standalone server script launched from a `Path` works; 1.9 s round trip including process start |
| Model-driven path | MCP tools run inside a LangGraph `ToolNode` |
| Server-side errors | The adapter returns them as tool output, not as an exception |

Decisions:
- The three MCP servers run in-process on the hot path, are mounted over HTTP at `/mcp/<name>/` behind bearer tokens, and can run standalone over stdio.
- The tenant is resolved on the server: token claims over HTTP, context variable in-process. It is never a tool parameter, so a model cannot choose it. A call with no tenant is refused.
- Fixed-path callers check tool output for an error instead of relying on an exception. Servers mask internal error detail.
- `langchain.mcp` is marked beta. The fallback is to call the same service functions directly on the hot path while keeping the MCP servers exposed.

## Spike 4: storage (`spikes/s04_storage.py`)

| Question | Finding |
|---|---|
| Cosmos vNext emulator: container partitioned by `/hospital_tenant_id` with a 768-d cosine `diskANN` index | Accepted; the vector index is stored on the container |
| `VectorDistance` query, filtered to one tenant | Returns the same top 5 as exact search, and only that tenant's records |
| Vector query latency (300 vectors in the partition) | p50 622 ms |
| Point read | Sync client p50 5.1 ms; async client p50 2.6 ms; 200 concurrent async reads in 0.21 s |
| Cross-tenant point read | Not found under another tenant's partition key |
| Request charge | The header is present but is the constant `1`, so it is not a real RU figure |
| Upsert | 600 items with vectors in 8.3 s |
| Azurite Blob with the current SDK | Upload, download, list and metadata work with `--skipApiVersionCheck` |
| Redis 8 | Version 8.12.1 ships the search module; KNN with tenant and entity-key `TAG` filters p50 0.8 ms; `GET` p50 0.3 ms |

Decisions:
- **Cosmos is the durable store, not the hot path.** At about 620 ms a vector query cannot sit inside a 2,500 ms budget next to an LLM call, let alone a 400 ms cache-hit budget. Serving uses an in-memory snapshot (NetworkX graph plus faiss HNSW indexes) loaded from Cosmos at start-up; Cosmos holds the adjacency lists and vectors and is checked against the in-memory index in the M1 audit. Traversal through Cosmos point reads stays available as a selectable backend, to show the Step 6 design working.
- The async Cosmos client is used (needs `aiohttp`).
- RU throttling is exercised through chaos injection, since the emulator reports no real request units.
- Redis is the semantic cache: a vector field with tenant and entity-set tags gives the gated lookup the plan describes in one command.

## Spike 5: Claude Opus 5.5 and Sonnet 5.5 (`spikes/s05_llm.py`)

Measured spend: USD 0.25.

| Question | Finding |
|---|---|
| Base URL | The developer shell exports `ANTHROPIC_BASE_URL`. A client built without an explicit base URL uses it; one built with `base_url=` does not |
| Custom temperature | Rejected by both models. Opus 5.5 returns HTTP 400 from the API; for Sonnet 5.5 the LangChain client refuses before sending |
| Synthesis latency at low effort, about 2,450 input and 1,030 output tokens | Opus 5.5: 9.1 to 10.7 s. Sonnet 5.5: 5.2 to 7.1 s |
| Time to first text token (streaming) | Opus 5.5 3.8 s, Sonnet 5.5 4.9 s |
| Structured output | `with_structured_output(..., method="json_schema")` returns a validated object (4.7 s); the `function_calling` method also worked (3.4 s) |
| Tool binding, automatic tool choice | The model called the bound tool; 1.7 s |
| Prompt caching | With `cache_control` on the static system block, the second request read 1,822 tokens from cache |
| Refusal handling | `response_metadata["stop_reason"]` and `stop_details` are present on every response |
| Citation format | Both models produced `[Source: Doc_ID | Node/Edge_ID]` citations from the evidence without being forced |

Decisions:
- Every SDK client is built with explicit arguments from `Settings`, whose variables are all prefixed `HCGRAPH_`. A unit test sets a hostile `ANTHROPIC_BASE_URL` and checks it is ignored.
- **Temperature (hyperparameter 5) is logged as requested versus applied.** The requested values stay 0.0 and 0.1; the applied value is none, because neither model accepts one. Determinism comes from the answer cache and from citation verification, not from sampling settings.
- Structured output uses the `json_schema` method.
- The static CO-STAR text comes first in the prompt and carries the cache marker; the per-request part follows it.
- **No live LLM answer fits the 2,500 ms P95 target.** Even streaming, the first token arrives after 3.8 s. So the P95 target under load can only be met by cache hits and the deterministic extractive answer, with LLM answers filling the cache behind them. This was the plan's expectation; it is now measured. See ADR 0006 for the latency-budget design. The load-test report states the share of requests served by each answer mode.
- Shorter answers are cheaper and faster, so the prompt asks for about 220 words. That should roughly halve synthesis time; it will not bring it under 2,500 ms.

## Tooling choices made in M0

| Purpose | Choice |
|---|---|
| Lint and format | ruff |
| Types | mypy, strict, with the pydantic plugin |
| Architecture contracts | import-linter (layer contract in `pyproject.toml`) |
| Tests | pytest, pytest-asyncio, pytest-socket (network blocked), hypothesis |
| Dependency audit | pip-audit |
| Secret scan | gitleaks (Homebrew), with the two published emulator keys allow-listed |
| Hooks | pre-commit with local hooks only, so nothing is fetched from the network |
| Image scan and SBOM | Chosen in M6, when there is an image |

## Environment notes

- Docker Desktop's disk is capped at 8 GiB. After pulling the three emulator images, images use 2.8 GB and an existing build cache (from another project) uses 3.1 GB. Building this project's image in M6 may need space freed; nothing is pruned without asking.
- API port 8100 and web port 5174 are used so the stack can run next to another local project on 8000 and 5173.
