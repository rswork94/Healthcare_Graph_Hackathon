# Token optimization

Two different things are optimized, and they are measured separately:

1. **What the platform sends to Claude** for each question (the case study's KPI 5: at least 40% fewer context tokens than the unpruned k-hop neighbourhood).
2. **What a coding assistant reads** to work on this repository (the case study's "codebase graph indexing" mechanism).

Every number below is measured by a script in the repository and can be reproduced at no model cost unless stated otherwise.

## 1. Tokens sent to the model per question

### The mechanisms

| Mechanism | Where | What it saves |
|---|---|---|
| Graph retrieval instead of passage stuffing | `hcgraph.retrieval.retriever` | Only facts on paths from the question's entities, as one-line triples, instead of whole passages |
| Subgraph pruning (`prune_top_k_edges`, default 15 per seed) | `Retriever.retrieve` | Edges ranked by reciprocal rank fusion of dense similarity, personalized PageRank and BM25; the rest are dropped |
| Hop radius that grows only when needed | `sufficiency_check` in `hcgraph.graph.query_graph` | Radius 1 first; one more hop only when an entity is unlinked or the question refers to an unnamed bridge entity |
| A fixed context budget (`HCGRAPH_CONTEXT_TOKEN_BUDGET`, 2,200 tokens) | `Retriever._build_context` | 62% for facts, the rest for at most `HCGRAPH_CONTEXT_MAX_PASSAGES` (4) trimmed passages around the question's terms |
| Five cache layers keyed by tenant, graph, prompt and model version | `hcgraph.cache` | Embeddings, subgraphs, exact and semantic answers (verified answers only), recorded extraction answers; a cache hit sends 0 tokens. A semantic hit is stored as an exact alias for the paraphrase, so its next ask skips the vector search; replicas share the caches through Redis, so one replica's answer saves every other replica a model call ([ADR 0014](adr/0014-edge-path-and-shared-redis.md)) |
| Provider prompt caching | `hcgraph.graph.costar` | The static CO-STAR block is sent with `cache_control`, so repeated calls read it from Anthropic's cache at a tenth of the input price |
| Recorded extraction answers | `data/cache/extraction.jsonl` | Re-ingesting unchanged text costs nothing (`make ingest-replay`); only changed chunks are paid for |
| SRE degrade ladder | `hcgraph.agents.sre` | Under load the radius drops to 1 and answers come from the cache or extractively, with no model call |

### Measured reduction

Token reduction is `1 - context tokens sent / tokens of the unpruned k-hop neighbourhood`, summed over the frozen test split of the golden set (`tests/eval/golden_set.yaml`), with a 95% bootstrap interval. See `docs/KPI_REPORT.md` for the run it comes from.

Live run on the 62 test questions (Claude Opus 5.5, `tests/eval/results/live-test.json`):

| Measure | Value |
|---|---|
| Unpruned k-hop context, summed | 588,938 tokens |
| Context actually sent, summed | 112,968 tokens |
| **Reduction, pruning only** | **80.8%** (95% interval 75.8% to 84.2%) |
| **Reduction, pruning plus cache** (every question asked twice) | **90.3%**: 61 of 62 repeats were cache hits that sent 0 tokens |
| Provider prompt cache | 233,440 of 483,859 input tokens (48%) were read from Anthropic's cache at a tenth of the price |
| Model spend for the run (124 requests, two passes) | USD 2.00 |

The one repeat that was not a cache hit is the one question answered extractively: only verified model answers are cached.

Ablations on the same split (mock answers, retrieval measured; `tests/eval/results/mock-test-ablations.json`): hop radius 1 sends fewer tokens but loses recall on 3-hop questions (0.86); relaxing pruning to 50 edges per seed adds tokens for no recall gain; flat passage retrieval sends about as many tokens as Graph RAG but its recall on 3-hop questions drops to 0.79.

## 2. Tokens an assistant reads to work on the code

Two structural indexes are kept so that an assistant reads a map instead of whole files (see `CLAUDE.md`):

- `docs/CODEBASE_MAP.md` (`make map`, from `scripts/ast_map.py`): every module, what it defines and imports.
- `graphify-out/` (`make graph`, AST only, no model): a symbol-level graph; `graphify explain "X"` gives a symbol's file, line and neighbours, and `graphify path "A" "B"` how two symbols connect.

`make token-savings` (`scripts/measure_codebase_tokens.py`) answers five code questions three ways and counts the tokens read with the same tokenizer the platform uses for its budgets. It also checks that the definition the index points to really contains the answer, so a saving cannot come from reading the wrong thing.

- **Grep and read them all**: search `src/` for the question's words and read every matching file whole.
- **Read the right file whole**: the best an assistant can do without an index, and only if it already knows where to look.
- **With the indexes**: the module's map entry, `graphify explain` on the symbol, then only that symbol's definition.

Tokens read per question (measured 2026-12-06):

| Question | Files grep finds | Grep and read them all | Read the right file whole | With the indexes | Saving vs grep | Saving vs right file |
|---|---|---|---|---|---|---|
| How does the query graph decide to widen the hop radius? | 22 | 87,301 | 11,824 | 834 | 99.0% | 93.0% |
| When is a sentence in an answer counted as unsupported? | 40 | 144,863 | 2,392 | 1,824 | 98.7% | 23.8% |
| Which fields record the token savings of a query? | 48 | 173,222 | 1,410 | 524 | 99.7% | 62.8% |
| Which demo keys does the API issue, and with which roles? | 22 | 66,177 | 3,927 | 605 | 99.1% | 84.6% |
| How does an MCP tool call get its tenant without the model setting it? | 88 | 249,906 | 3,121 | 3,046 | 98.8% | 2.4% |
| **All five** | | **721,469** | **22,674** | **6,833** | **99.1%** | **69.9%** |

The saving against a blind search is large on every question. Against an assistant that already knows the right file it is smaller and depends on the file: for the MCP hub the file is short and the symbol is a large class, so the index saves only 2.4%. The indexes matter most when the right file is not known, which is the common case in a 100-module codebase.
