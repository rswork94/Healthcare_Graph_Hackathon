# hcgraph developer commands. Run `make help` for the list.
# Targets for ingest, eval, redteam, load tests, chaos and sweeps are added by
# the milestones that build them (see PLAN.md).

.DEFAULT_GOAL := help
UV := uv run

.PHONY: help install up down ps logs test lint fmt typecheck arch audit secrets openapi map graph ci spikes spikes-paid clean

help: ## list the targets
	@grep -E '^[a-zA-Z_-]+:.*?## ' $(MAKEFILE_LIST) | awk 'BEGIN {FS = ":.*?## "}; {printf "  %-14s %s\n", $$1, $$2}'

install: ## create the virtualenv and install dependencies (locked)
	uv sync --python 3.12
	$(UV) pre-commit install

up: ## start Redis, Azurite and the Cosmos DB emulator
	docker compose up -d

down: ## stop the emulators (data volumes are kept)
	docker compose down

ps: ## show emulator status
	docker compose ps

logs: ## follow emulator logs
	docker compose logs -f --tail=50

test: ## unit and integration tests: mock mode, network blocked
	$(UV) pytest -m "not live"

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
	@echo "ci: all gates passed"

spikes: ## re-run the free M0 spikes (needs `make up`)
	$(UV) python spikes/s01_embeddings_hnsw.py
	$(UV) python spikes/s02_langgraph.py
	$(UV) python spikes/s03_mcp.py
	$(UV) python spikes/s04_storage.py

spikes-paid: ## re-run the Claude spike (about USD 0.30 of API spend)
	$(UV) python spikes/s05_llm.py

clean: ## remove caches
	rm -rf .pytest_cache .mypy_cache .ruff_cache .import_linter_cache .hypothesis
