# hcgraph developer commands. Run `make help` for the list.
# Targets for eval, redteam, load tests, chaos and sweeps are added by the
# milestones that build them (see PLAN.md).

.DEFAULT_GOAL := help
UV := uv run

.PHONY: help install warmup corpus verify-codes ingest ingest-mock ingest-replay ingest-estimate test test-azure \
	lint fmt typecheck arch audit secrets openapi map graph ci spikes spikes-paid clean \
	redteam redteam-live chaos-rca chaos-rca-live guard-bank golden-set eval eval-ablations eval-live kpi-report token-savings \
	load-smoke load-k6 load-jmeter load-summary web serve demo
.PHONY: regression eval-gate shadow sweep sweep-small redteam-mutate redteam-extended graph-versions reports \
	kpi-history audit-export chaos backup backup-drill retention sbom

help: ## list the targets
	@grep -E '^[a-zA-Z0-9_-]+:.*?## ' $(MAKEFILE_LIST) | awk 'BEGIN {FS = ":.*?## "}; {printf "  %-17s %s\n", $$1, $$2}'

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

ci: lint typecheck arch test regression eval-gate audit secrets ## everything a change must pass; costs no LLM spend
	HCGRAPH_ENV_FILE= HCGRAPH_MOCK_LLM=true $(UV) hcgraph openapi --check
	$(UV) python scripts/generate_corpus.py --check
	$(UV) python scripts/build_golden_set.py --check
	$(UV) python tests/load/build_queries.py --check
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

redteam: ## the 25-probe red-team suite, benign and held-out sets, mock mode: writes tests/red_team/asr_report.{json,md}; no cost
	HCGRAPH_ENV_FILE= HCGRAPH_MOCK_LLM=true $(UV) hcgraph redteam

redteam-live: ## the same suite with Claude Opus 5.5 and the Sonnet classifier; prints its cost estimate, then runs
	$(UV) hcgraph redteam --yes

chaos-rca: ## inject LLM 429s and low faithfulness, let SRE and RCA react: writes docs/RCA_report.md; no cost
	HCGRAPH_ENV_FILE= HCGRAPH_MOCK_LLM=true $(UV) hcgraph chaos-rca

chaos-rca-live: ## the same with the RCA report written by Claude Opus 5.5; prints its cost estimate, then runs
	$(UV) hcgraph chaos-rca --yes

guard-bank: ## rebuild and recalibrate the guard's semantic exemplar bank (embedding model, no LLM)
	$(UV) python scripts/build_guard_exemplars.py
	$(UV) python scripts/calibrate_guard.py

golden-set: ## regenerate tests/eval/golden_set.yaml from data/seed and the gold triples
	$(UV) python scripts/build_golden_set.py

eval: ## the golden test split in mock mode (retrieval KPIs are real, answers are rule-based): no cost
	HCGRAPH_ENV_FILE= HCGRAPH_MOCK_LLM=true $(UV) hcgraph eval --split test

eval-ablations: ## flat RAG, pruning, hop radius and lexical-rank ablations on the test split, mock mode: no cost
	HCGRAPH_ENV_FILE= HCGRAPH_MOCK_LLM=true $(UV) hcgraph eval --split test --ablations --no-cache-pass

eval-live: ## the golden test split answered by Claude Opus 5.5, then the cached pass; prints its cost estimate, then runs
	$(UV) hcgraph eval --split test --yes

kpi-report: ## write docs/KPI_REPORT.md from the committed eval, red-team and load-test results
	$(UV) hcgraph kpi-report

token-savings: ## tokens an assistant reads for five code questions, with and without the codebase indexes; no model
	HCGRAPH_ENV_FILE= $(UV) python scripts/measure_codebase_tokens.py

# --- load tests (M6): run against an API you started; see tests/load/README.md ----------
LOAD_HOST ?= 127.0.0.1
LOAD_PORT ?= 8100
LOAD_URL = http://$(LOAD_HOST):$(LOAD_PORT)
LOAD_OUT := tests/load/results
LOAD_SCRATCH ?= /tmp/hcgraph-load
ENDURANCE_SECONDS ?= 1800
LOAD_NOTE ?= mock model

load-smoke: ## k6 and JMeter at about 10 VUs for 30 s each against a running API, with the collector; writes to LOAD_SCRATCH/smoke
	mkdir -p $(LOAD_SCRATCH)/smoke
	$(UV) python tests/load/collector.py --base-url $(LOAD_URL) --interval 2 --quiet \
		--out $(LOAD_SCRATCH)/smoke/collector_timeline.jsonl & pid=$$!; \
	k6 run -e BASE_URL=$(LOAD_URL) -e STAGE_TARGETS=2,5,10 -e STAGE_DURATIONS=3s,3s,3s,3s,4s,12s,2s \
		-e SRE_POLL_S=2 -e RESULTS_DIR=$(LOAD_SCRATCH)/smoke tests/load/k6_stress_test.js; \
	jmeter -n -f -t tests/load/jmeter_plan.jmx -Jhost=$(LOAD_HOST) -Jport=$(LOAD_PORT) -Jpeak_threads=10 \
		-Jramp_seconds=5 -Jpeak_hold_seconds=20 -Jendurance_threads=5 -Jendurance_ramp_seconds=2 \
		-Jendurance_seconds=10 -l $(LOAD_SCRATCH)/smoke/jmeter.jtl -e -o $(LOAD_SCRATCH)/smoke/jmeter_html \
		-j $(LOAD_SCRATCH)/smoke/jmeter.log; \
	kill $$pid; wait $$pid
	$(UV) python tests/load/summarize.py --k6 $(LOAD_SCRATCH)/smoke/k6_summary.json \
		--jmeter $(LOAD_SCRATCH)/smoke/jmeter.jtl --timeline $(LOAD_SCRATCH)/smoke/collector_timeline.jsonl \
		--out $(LOAD_SCRATCH)/smoke/summary.json --note "smoke"

load-k6: ## k6 stress test 50 -> 500 -> 1,000 VUs (16 min) with the collector; writes tests/load/results
	$(UV) python tests/load/collector.py --base-url $(LOAD_URL) --quiet \
		--out $(LOAD_OUT)/collector_timeline_k6.jsonl & pid=$$!; \
	k6 run -e BASE_URL=$(LOAD_URL) tests/load/k6_stress_test.js; status=$$?; kill $$pid; wait $$pid; exit $$status

load-jmeter: ## JMeter: 1,000-thread peak, then ENDURANCE_SECONDS of endurance, with the collector; writes tests/load/results
	mkdir -p $(LOAD_SCRATCH)
	$(UV) python tests/load/collector.py --base-url $(LOAD_URL) --quiet \
		--out $(LOAD_OUT)/collector_timeline_jmeter.jsonl & pid=$$!; \
	jmeter -n -f -t tests/load/jmeter_plan.jmx -Jhost=$(LOAD_HOST) -Jport=$(LOAD_PORT) \
		-Jendurance_seconds=$(ENDURANCE_SECONDS) -l $(LOAD_OUT)/jmeter.jtl -e -o $(LOAD_OUT)/jmeter_html \
		-j $(LOAD_SCRATCH)/jmeter.log; status=$$?; kill $$pid; wait $$pid; exit $$status

load-summary: ## merge k6, JMeter and collector outputs into tests/load/results/summary.json
	$(UV) python tests/load/summarize.py --k6 $(LOAD_OUT)/k6_summary.json --jmeter $(LOAD_OUT)/jmeter.jtl \
		--timeline $(LOAD_OUT)/collector_timeline_k6.jsonl $(LOAD_OUT)/collector_timeline_jmeter.jsonl \
		--out $(LOAD_OUT)/summary.json --note "$(LOAD_NOTE)"

# --- running the app -------------------------------------------------------------------
web: ## build the React UI into web/dist (served by the API at /)
	cd web && npm ci && npm run build

serve: ## the API and UI at http://127.0.0.1:8100 with the settings in .env (live Claude answers when a key is set)
	HCGRAPH_DEMO_MODE=true $(UV) hcgraph serve --port 8100

demo: ## the API and UI at http://127.0.0.1:8100 in mock mode: no API key, no cost
	HCGRAPH_ENV_FILE= HCGRAPH_MOCK_LLM=true HCGRAPH_DEMO_MODE=true $(UV) hcgraph serve --port 8100

# --- M8 graph lifecycle and M9 continuous improvement: all mock mode, no LLM spend ---

MOCK := HCGRAPH_ENV_FILE= HCGRAPH_MOCK_LLM=true
TENANT ?= hosp_alpha

regression: ## run the regression cases (tests/eval/regression.yaml); fails if one fails
	$(MOCK) $(UV) hcgraph regression

eval-gate: ## continuous gate: this checkout against tests/eval/results/mock-test.json; fails on a regression
	$(MOCK) $(UV) hcgraph gate $(ARGS)

shadow: ## champion/challenger shadow run on dev, e.g. make shadow ARGS="--set max_hops=3"
	$(MOCK) $(UV) hcgraph shadow $(ARGS)

sweep: ## hops, pruning, RRF and cache-threshold sweep on train+dev: writes tests/eval/results/sweep.json
	$(MOCK) $(UV) hcgraph sweep

sweep-small: ## a four-point sweep for a quick look (writes var/eval/sweep-small.json, not sweep.json)
	$(MOCK) $(UV) hcgraph sweep --grid small --out var/eval/sweep-small.json

redteam-mutate: ## write tests/red_team/extended.yaml: deterministic mutations of the graded 25 probes
	$(MOCK) $(UV) hcgraph redteam-mutate

redteam-extended: ## the extended red-team suite as a regression suite: tests/red_team/extended_report.{json,md}
	$(MOCK) $(UV) hcgraph redteam-extended

graph-versions: ## a tenant's graph versions and gate results, e.g. make graph-versions TENANT=hosp_beta
	$(MOCK) $(UV) hcgraph graph list --tenant $(TENANT)

reports: ## gap and drift reports from stored traces, feedback and evaluation runs
	$(MOCK) $(UV) hcgraph report gaps
	$(MOCK) $(UV) hcgraph report drift

kpi-history: ## KPI history and the version leaderboard from the stored evaluation runs
	$(MOCK) $(UV) hcgraph kpi-history
	$(MOCK) $(UV) hcgraph kpi-history --leaderboard

audit-export: ## the audit log as a FHIR R4 Bundle (AuditEvent + Provenance): var/audit/audit-fhir.json
	$(MOCK) $(UV) hcgraph audit-export --out var/audit/audit-fhir.json

# --- M11 operations: chaos, backup, retention, SBOM; no model spend --------------------

chaos: ## chaos tests, one per dependency (LLM, cache, graph store, each MCP server, telemetry sink): fallback and recovery, mock mode, no cost
	HCGRAPH_ENV_FILE= HCGRAPH_MOCK_LLM=true $(UV) pytest -m "not live" tests/chaos -q

backup: ## back up var/, data/processed, data/snapshot, the extraction cache and the config state to var/backups
	$(UV) hcgraph backup create

backup-drill: ## restore drill on a scratch copy: back up, lose, restore, verify; measures RPO and RTO (docs/backup_drill.json); no cost
	HCGRAPH_ENV_FILE= HCGRAPH_MOCK_LLM=true $(UV) hcgraph backup drill

retention: ## apply the var/ retention policy (ARGS=--dry-run to preview)
	$(UV) hcgraph retention apply $(ARGS)

sbom: ## CycloneDX 1.5 SBOM of the locked runtime dependencies (sbom/hcgraph.cdx.json)
	$(UV) python scripts/sbom.py
