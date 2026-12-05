# hcgraph developer commands. Run `make help` for the list.
# Targets for eval, redteam, load tests, chaos and sweeps are added by the
# milestones that build them (see PLAN.md).

.DEFAULT_GOAL := help
UV := uv run

.PHONY: help install warmup corpus verify-codes ingest ingest-mock ingest-replay ingest-estimate test test-azure \
	lint fmt typecheck arch audit secrets openapi map graph ci spikes spikes-paid clean

help: ## list the targets
	@grep -E '^[a-zA-Z_-]+:.*?## ' $(MAKEFILE_LIST) | awk 'BEGIN {FS = ":.*?## "}; {printf "  %-14s %s\n", $$1, $$2}'

install: ## create the virtualenv and install dependencies (locked)
	uv sync --python 3.12
	$(UV) pre-commit install

warmup: ## download the tokenizers and the embedding model (about 210 MB, once)
	$(UV) hcgraph warmup

corpus: ## regenerate the synthetic corpus and the gold triples from data/seed
	$(UV) python scripts/generate_corpus.py

verify-codes: ## check RxNorm and ICD-10 codes against the public NLM services (needs network)
	$(UV) python scripts/verify_terminology.py

INGEST_ARGS := --source data/raw --gold tests/eval/gold/gold_triples.json --canaries tests/eval/gold/canaries.json

ingest-estimate: ## print what the LLM extraction would cost; calls no model
	$(UV) hcgraph ingest $(INGEST_ARGS) --extractor llm --estimate-only

ingest: ## build the knowledge graph with live Claude extraction into local files; prints the cost estimate first
	HCGRAPH_STORAGE_BACKEND=local $(UV) hcgraph ingest --extractor llm $(INGEST_ARGS) --export-snapshot data/snapshot --report docs/INGEST_REPORT.md

ingest-replay: ## rebuild the model-extracted graph from the recorded answers and local files: no API key, no Docker, no cost
	HCGRAPH_ENV_FILE= HCGRAPH_MOCK_LLM=true HCGRAPH_STORAGE_BACKEND=local \
		$(UV) hcgraph ingest $(INGEST_ARGS) --extractor replay --export-snapshot data/snapshot

ingest-mock: ## build the graph with the rule-based extractor and local files: no model, no Docker, no cost
	HCGRAPH_ENV_FILE= HCGRAPH_MOCK_LLM=true HCGRAPH_STORAGE_BACKEND=local \
		$(UV) hcgraph ingest $(INGEST_ARGS) --extractor rules

test: ## unit and integration tests: mock mode, network blocked
	$(UV) pytest -m "not live"

test-azure: ## the storage contract against real Azure Blob and Cosmos DB endpoints set in .env (optional)
	HCGRAPH_TEST_EMULATORS=1 $(UV) pytest -m emulator

lint: ## ruff lint and format check
	$(UV) ruff check .
	$(UV) ruff format --check .

fmt: ## apply ruff fixes and formatting
	$(UV) ruff check --fix .
	$(UV) ruff format .

typecheck: ## mypy, strict
	$(UV) mypy

arch: ## architecture contracts (import-linter)
	$(UV) lint-imports

audit: ## known vulnerabilities in locked dependencies
	$(UV) pip-audit --progress-spinner off

secrets: ## scan the working tree and git history for secrets
	gitleaks dir --no-banner --redact .
	gitleaks git --no-banner --redact .

openapi: ## regenerate the committed OpenAPI contract
	HCGRAPH_ENV_FILE= HCGRAPH_MOCK_LLM=true $(UV) hcgraph openapi

map: ## regenerate the codebase map (docs/CODEBASE_MAP.md)
	$(UV) python scripts/ast_map.py

graph: ## rebuild the Graphify code graph (AST only, no LLM); needs the graphify CLI
	graphify update .

ci: lint typecheck arch test audit secrets ## everything a change must pass; costs no LLM spend
	HCGRAPH_ENV_FILE= HCGRAPH_MOCK_LLM=true $(UV) hcgraph openapi --check
	$(UV) python scripts/generate_corpus.py --check
	@echo "ci: all gates passed"

spikes: ## re-run the free M0 spikes (spike 4 needs the Azure emulators; history only)
	$(UV) python spikes/s01_embeddings_hnsw.py
	$(UV) python spikes/s02_langgraph.py
	$(UV) python spikes/s03_mcp.py
	$(UV) python spikes/s04_storage.py

spikes-paid: ## re-run the Claude spike (about USD 0.30 of API spend)
	$(UV) python spikes/s05_llm.py

clean: ## remove caches
	rm -rf .pytest_cache .mypy_cache .ruff_cache .import_linter_cache .hypothesis
