# 0002: Opus 5.5 primary, Sonnet 5.5 fallback, temperature as requested versus applied

Status: accepted, 2026-12-05. The model choice is superseded by [0012](0012-selectable-model-openrouter-and-streamed-answers.md) (Sonnet 5.5 by default and selectable, Haiku 5.5 fallback, Opus 5.5 kept for ingest extraction); the temperature decision stands.

## Context
The project owner chose Claude Opus 5.5 for every LLM call and Claude Sonnet 5.5 as the SRE fallback model. The case study fixes temperature at 0.0 for synthesis and 0.1 for extraction. Both models reject a custom temperature (DECISIONS, spike 5).

## Decision
- A capability table (`hcgraph/llm/capabilities.py`) records what each model accepts. The model factory consults it.
- The temperature hyperparameter keeps the case study's values, is validated and exposed, and every trace records the requested value and the applied value (none for these models).
- Depth is controlled with the effort setting, low by default. Retries are disabled in the client; failure handling belongs to the SRE degrade ladder.
- An adapter for a model that does accept temperature can be added by adding a capability entry.

## Consequences
- The deviation is stated in the README rather than hidden behind a parameter that silently does nothing.
- Repeatability comes from the answer cache and citation verification, and replay is exact only up to the model call.
