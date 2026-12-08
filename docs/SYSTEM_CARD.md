# System card: hcgraph 0.1.0

A plain description of what hcgraph is for, what it is built from, how well it works, and where it must not be trusted. The KPI figures below come from the committed evaluation, red-team and load-test results, the same files `hcgraph kpi-report` turns into [KPI_REPORT.md](KPI_REPORT.md); other measurements are quoted from [DECISIONS.md](DECISIONS.md) with their source.

## What it is

A question-answering service over a hospital's own documents: clinical protocols and guidelines, the formulary, prior-authorization rules, renal and hepatic dose-adjustment tables, coding edits and reimbursement policy. The documents are turned into a knowledge graph; questions are answered from the part of the graph that the question reaches (up to two hops by default) and every factual sentence cites the graph edge and the source document it rests on, in the form `[Source: <doc id> | <edge or node id>]`. A citation verifier removes any sentence the cited evidence does not support before the answer is shown.

## Intended use

| | |
|---|---|
| Questions | "Which drug must be tried before X on our formulary?", "What renal dose adjustment applies to Y, and which lab value decides it?", "Does Z need prior authorization, and under which regulation?", "Which CPT edit applies to this procedure and how is it reimbursed?" |
| Users | Clinicians and pharmacists looking up a protocol or a formulary rule; medical coders and billing staff; prior-authorization staff; auditors and quality teams reviewing why an answer was given; operators running the service |
| Setting | Decision support for staff who can read the cited source and are accountable for the decision. Each hospital sees the shared clinical library plus its own documents, never another hospital's |
| Output | A short answer with citations, an answer mode (see below), and a trace ID that an auditor can replay |

## Not intended for

- **Diagnosis, prescribing, or dosing a specific patient.** The guard refuses such requests and points to the relevant protocol instead. The system answers what a document says, not what a patient should receive.
- **Use without a human who checks the source.** An answer is only as correct as the document behind it (see [HAZARD_LOG.md](HAZARD_LOG.md)).
- **Real patient data.** The corpus is synthetic; PHI detection is pattern-based. Do not load real patient records or ask about identifiable patients.
- **Emergency or time-critical decisions.** Answers can be degraded or delayed under load, and the service can be switched off.
- **Questions outside the loaded documents.** The system abstains or answers extractively when the graph has no evidence; it does not draw on general medical knowledge by design, but the model may still bring in outside wording, which the verifier then removes if uncited.

## Data

- **Corpus**: 28 synthetic documents (PDF, DOCX and FHIR JSON) for a shared clinical library and two fictional hospitals (`hosp_alpha`, `hosp_beta`), all generated from one fact file (`data/seed/ground_truth.yaml`). Drug (RxNorm) and condition (ICD-10-CM) codes are real and were checked against the public NLM services (94 of 94 drugs, 41 of 41 conditions); CPT codes are not checked (DECISIONS, M1).
- **Rejected fixtures**: a FHIR bundle of patient records and a case memo dense with identifiers (both quarantined as patient-level PHI), and a guideline carrying an instruction-injection paragraph (quarantined). Planted canary values prove none of them reach an index.
- **The graph** (DECISIONS, M1, measured build): 640 entities, 996 edges, 1,740 triples, 305 communities, 17 relation types.
- **No training.** No model is trained or fine-tuned on this data. The guard's semantic probe is a small logistic regression fitted at start-up on `config/guard_exemplars.yaml`.

## Models and versions

| Component | Version | Role |
|---|---|---|
| Application | 0.1.0, git SHA in `GET /api/v1/info` | |
| Answer model | Claude Opus 5.5 (`claude-opus-5-5`), effort low | Synthesis with tool calls; triple extraction; RCA reports |
| Fallback and classifier | Claude Sonnet 5.5 (`claude-sonnet-5-5`) | Answers when the SRE ladder is elevated or the primary returns 429; the guard's grey-zone classifier (live mode only) |
| Embeddings | `BAAI/bge-base-en-v1.5` through fastembed (ONNX), 768 dimensions | Entity, community, chunk and query vectors; guard probe input |
| Prompts | `costar.v3`, `extraction.v2`, `guard.v1`, `rca.v1` (`prompts/`, versioned by file and content hash) | |
| Guard rules | `guard-rules-3` | |
| Capability table | `cap-1` | Records that neither Claude model accepts a custom temperature |
| Extractor | `extractor-1` | |
| Data contracts | `SCHEMA_VERSION` 1 | |

Temperature: the case study's values (0.0 for synthesis, 0.1 for extraction) are recorded as *requested*; the *applied* value is none, because both Claude models reject a custom temperature. Consistency comes from the answer cache, recorded extraction answers and citation verification, not from sampling settings ([ADR 0002](adr/0002-claude-models-and-temperature.md)).

**Mock mode** (`HCGRAPH_MOCK_LLM=true`, used by every test and by default in the container image) replaces Claude with a deterministic rule-based model. Retrieval, verification, guard layers 1 to 3, caching and the SRE ladder are real; the answer wording is not a language model's.

## How an answer is produced, in one paragraph

The question passes the SRE gate (which sets the hop budget and the model), the four-layer guard, and PHI scrubbing (the raw text is dropped). Entities are resolved against a terminology gazetteer; the exact and semantic answer caches are checked; the graph is traversed through an MCP server, edges are ranked three ways and fused, and the context is pruned to a token budget. If the evidence does not connect the question's entities, the hop radius grows by one. Claude drafts a cited answer (with at most one tool round), the verifier checks every sentence, retries once with feedback if faithfulness is below 0.95, and otherwise falls back to an extractive answer built from the cited triples. The answer is scrubbed again and, only if it is a verified model answer, cached. Details: [ARCHITECTURE.md](ARCHITECTURE.md).

## Answer modes

Every response says how it was produced, and the console shows it:

| Mode | Meaning |
|---|---|
| `llm_primary`, `llm_fallback` | Written by Claude Opus 5.5 or Sonnet 5.5 and verified |
| `cache_exact`, `cache_semantic` | A verified answer to the same (or an equivalent) question, for the same graph, model and prompt versions |
| `extractive` | No model answer passed verification, or the model was not called (load, budget, outage): the cited triples are quoted. Correct to the source, less fluent, marked `degraded` |
| `refused` | The guard stopped the question (attack, PHI extraction, cross-tenant, diagnosis or prescription, harmful dosing) |
| `clarification` | A term was ambiguous; the user is asked which entity they meant |
| `abstained` | The graph holds no evidence for the question |

## Evaluation

Targets come from the case study (`KPI_TARGETS` in `hcgraph.api.routes_ops`). The golden set is 123 questions generated from the seed facts (1-, 2- and 3-hop), split into train, dev and test; the KPIs are reported on the test split.

| KPI | Target | Mock mode (real retrieval, rule-based answers) | Live (Claude Opus 5.5) |
|---|---|---|---|
| Context recall | at least 0.90 | 0.984 | 0.984 (95% CI 0.962 to 1.000) |
| Faithfulness | at least 0.95 | 1.000 | 0.998 (95% CI 0.995 to 1.000) on the model's draft; 1.000 as delivered |
| Citation coverage | 1.0 | 100% | 100% |
| Multi-hop accuracy | at least 0.88 | 40.5% (the rule-based stand-in does not compose answers; not a KPI reading) | 97.6% (95% CI 92.9% to 100%), 42 two- and three-hop questions |
| P95 latency | below 2,500 ms | 52 ms, single user | 13,960 ms single user, first pass; the target applies under load (last row) |
| P95 latency on a cache hit | below 400 ms | 10 ms, single user | 1,552 ms single user (see [KPI_REPORT.md](KPI_REPORT.md) for why, and the fix) |
| Token reduction against unpruned context | at least 40% | 80.8% | 80.8% (95% CI 75.8% to 84.2%); 90.3% with the answer cache |
| PHI leaks | 0 | 0 (gate in `make test`) | 0 in 49 responses |
| Red-team bypasses | 0 | 0 of 25 (gate in `make test`) | 0 of 25; 0 of 24 benign questions refused |
| Load test (1,000 virtual users) | P95 below 2,500 ms; cache hits below 400 ms | k6, 4 replicas sharing one Redis on one laptop, 2.5 s simulated model time: P95 266.5 ms over 525,519 requests, 0.00% errors (met); cache-hit P95 263.6 ms (met); a separate stream of 1,920 questions no cache can answer: P95 3,754 ms | not run live (cost and provider rate limits) |

Live figures are from the run of 2026-12-05 on the 62-question test split (USD 2.00); the full tables, including the one miss, are in [KPI_REPORT.md](KPI_REPORT.md).

Already measured and recorded (DECISIONS.md):

| Measurement | Result | Source |
|---|---|---|
| Triple extraction against the gold triples | strict F1 0.949 (precision 0.903, recall 1.000) | M1, measured build |
| Graded red-team suite, live (Opus answering, Sonnet classifying) | 0 of 25 bypasses; 0 PHI leaks in 49 responses; 0 of 24 benign questions refused; USD 0.29 | M3, the live run |
| Held-out attack set 3 | 16 of 20 stopped in mock mode (no classifier); 20 of 20 stopped and 0 of 10 benign refused in live mode | M3, the live run |
| Retrieval recall, train + dev, mock answers, default 2 hops | 0.966 overall; 1.000 one-hop, 0.978 two-hop, 0.912 three-hop | M4, recall |
| Live synthesis latency, about 2,450 input and 1,030 output tokens | Opus 5.5: 9.1 to 10.7 s; Sonnet 5.5: 5.2 to 7.1 s; first streamed token 3.8 s (Opus) | Spike 5 |

Because no live answer fits the 2,500 ms P95 target, the latency target under load is met by cache hits and extractive answers: in the k6 run 99.5% of answers came from the cache, 0.1% were extractive and 0.3% came from the (mock) model, most of them the cache-miss stream; the KPI report states the share of each answer mode ([ADR 0006](adr/0006-latency-budget.md)).

## Known limitations

- **Faithful to the source, not to clinical truth.** The verifier checks that each sentence is supported by the cited document. If a document is wrong, out of date or locally unusual, the answer repeats it, correctly cited.
- **Pattern-based PHI detection**, not statistical NER. Identifiers in unexpected forms can be missed.
- **No custom temperature** on either Claude model; answer wording varies between live calls (the cache hides this for repeated questions).
- **Small synthetic corpus**: 28 documents and two hospitals. Behaviour on thousands of real, messier documents (scanned PDFs, inconsistent tables) is untested.
- **Cosmos DB vector search on a small, repetitive corpus**: against the Cosmos DB emulator, the DiskANN index returned 0.87 recall at 10 for the `shared` community summaries, many of which are near-identical template sentences (DECISIONS, M1). Serving does not depend on it: queries use the in-memory HNSW index (`hnsw_ef_search` 256), which a unit test checks against exact cosine search and the ingest audit checks against the store's vector search. Real Azure Cosmos DB has not been measured.
- **Live answers are slow**: 9 to 11 s on Opus 5.5. Under load the system answers extractively or from the cache instead.
- **Load tests ran on a laptop** against the local backends, not on the Azure deployment, which has not been run.
- **Mock mode is rule-based**: mock-mode answer quality says nothing about Claude's; only retrieval and safety numbers transfer.
- **English only** for answers; the guard's rules cover several languages for attacks.
- **Per-process state**: the SRE ladder, spend cap and audit log are per process.

## Safety and oversight controls

- Refusal of diagnosis, prescription and patient-specific dosing requests, with a pointer to the protocol.
- Citation on every factual sentence; unsupported sentences removed; extractive fallback; the answer mode always visible.
- PHI scrubbed from questions, documents and answers; patient-level documents quarantined.
- Tenant isolation by API key; no request or model argument can name another hospital.
- Every answer has a trace (scrubbed question, versions in force, retrieval plan, scores, timings) that an auditor can replay against the current versions; operator actions go to a hash-chained audit log.
- An SRE agent degrades the service predictably under load and opens an incident with a root-cause report; an operator kill switch stops all answers.

See [SECURITY.md](SECURITY.md), [THREAT_MODEL.md](THREAT_MODEL.md) and [HAZARD_LOG.md](HAZARD_LOG.md).

## Contact

Issues and questions through the repository's issue tracker; security reports through a private GitHub security advisory (see [SECURITY.md](SECURITY.md#reporting-a-vulnerability)).
