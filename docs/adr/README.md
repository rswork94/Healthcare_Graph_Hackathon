# Architecture decision records

One short file per decision that would be expensive to reverse. Format: context, decision, consequences. Measurements behind them are in [../DECISIONS.md](../DECISIONS.md).

| ADR | Decision |
|---|---|
| [0001](0001-local-first-with-emulators.md) | Real Azure SDK code behind storage protocols; local runs use plain files (amended: no emulators, no Docker) |
| [0002](0002-claude-models-and-temperature.md) | Opus 5.5 primary, Sonnet 5.5 fallback (model choice superseded by 0012), temperature logged as requested versus applied |
| [0003](0003-in-memory-hot-path.md) | Serve from an in-memory snapshot; Cosmos DB is the durable store |
| [0004](0004-mcp-tenant-from-context.md) | MCP servers run in-process, and the tenant never is a tool argument |
| [0005](0005-version-everything.md) | Everything that can change an answer carries a version |
| [0006](0006-latency-budget.md) | A deadline with an extractive fallback and cache backfill |
| [0007](0007-tenant-partitions-and-shared-library.md) | One partition per tenant; the shared library is one more partition, merged on the server |
| [0008](0008-recorded-extraction-answers.md) | The model's extraction answers are recorded and committed |
| [0009](0009-graph-version-registry.md) | A per-tenant pointer chooses the served graph version; curator decisions are overrides on top |
| [0010](0010-answer-fingerprint-and-replay.md) | Every trace stores a fingerprint, and replay rebuilds the identical context and prompt |
| [0011](0011-breakers-burn-rates-and-approved-remediation.md) | One breaker and pool per dependency, SLO burn rates feed the SRE agent, risky remediation needs a human |
| [0012](0012-selectable-model-openrouter-and-streamed-answers.md) | Sonnet 5.5 by default and selectable, Haiku 5.5 fallback, OpenRouter (default) or Anthropic key from `.env` or the console, answers streamed as drafts |
| [0013](0013-admin-reads-every-hospital.md) | An admin reads every hospital's documents; each hospital's rules stay attributed; other roles are isolated as before |
| [0014](0014-edge-path-and-shared-redis.md) | Exact cache hits run the graph's own nodes without the scheduler; replicas share one Redis, with vector sets where RediSearch is missing |
