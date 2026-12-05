# 0005: Everything that can change an answer carries a version

Status: accepted, 2026-12-05

## Context
An auditor will ask why the system gave a particular answer last week. Answering needs the exact application, prompt, model, graph, configuration and guard rules in force at the time.

## Decision
- Every stored record has `schema_version`. The API is served under `/api/v1` and its OpenAPI document is committed; a test fails when the two differ.
- Prompts are files named `prompts/<name>.v<N>.md`, identified by version and content hash. A snapshot test fails when a prompt changes without the snapshot being re-recorded.
- Hyperparameters have a snapshot ID derived from their values.
- Each answer carries a provenance record with the whole version tuple, and cache keys are namespaced by graph, model and prompt version.
- An append-only, hash-chained audit log records who did what to which target under which versions.

## Consequences
- A change to a prompt, model or graph retires cached answers automatically.
- Replay can rebuild the retrieval, context and prompt exactly; the model's wording can still differ (ADR 0002).
