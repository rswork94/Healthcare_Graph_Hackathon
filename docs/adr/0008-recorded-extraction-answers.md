# 0008: The model's extraction answers are recorded and committed

Status: accepted, 2026-12-05

## Context
Extracting triples from the corpus with Claude Opus 5.5 costs about USD 5 and takes minutes (measured figures are in `docs/INGEST_REPORT.md`). Tests, CI, a reviewer's fresh clone and every later ingest need the same graph, and the model's wording is not reproducible from one call to the next.

## Decision
- Each answer is appended to `data/cache/extraction.jsonl`, keyed by a hash of the chunk's content, the prompt version, the model, the effort setting and the validator's feedback. The file is committed with the corpus.
- An ingest replays what is recorded and calls the model only for text that is new or changed. The cost estimate printed before a paid run counts only those calls.
- `hcgraph ingest --extractor replay` (`make ingest-replay`) uses the record alone: it builds no model client, needs no key, and refuses to run when a passage has no recorded answer. It carries the live extractor's name, so it gives the same graph version.
- The graph version includes the extractor and prompt versions, so a new prompt gives a new graph version and its own recorded answers.

## Consequences
- A fresh clone rebuilds the graph without an API key, and gets the same triples.
- A retry that got no answer in the recording run (the model failed and the rule-based extractor answered) has no record. A replay answers it the same way and counts it in the report.
- Editing one document re-extracts only its changed chunks.
- The file holds text derived from the corpus. Documents are scrubbed and quarantined before extraction, the validator rejects any triple that holds PHI, and the ingest audit checks every indexed text for the planted canary values.
- A change to the chunker changes chunk text and therefore costs model calls; the estimate shows how many before anything is spent.
