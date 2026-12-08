# hcgraph developer commands. Run `make help` for the list.
# Targets for eval, redteam, load tests, chaos and sweeps are added by the
# milestones that build them (see PLAN.md).

.DEFAULT_GOAL := help
UV := uv run

.PHONY: help install warmup corpus verify-codes ingest ingest-mock ingest-replay ingest-estimate test test-azure test-redis redis-up redis-down \
	lint fmt typecheck arch audit secrets openapi map graph ci spikes spikes-paid clean \
	redteam redteam-live chaos-rca chaos-rca-live guard-bank golden-set eval eval-ablations eval-live kpi-report token-savings \
	load-serve load-smoke load-k6 load-jmeter load-summary load-rca web serve demo tokenizers
.PHONY: regression eval-gate shadow sweep sweep-small redteam-mutate redteam-extended graph-versions reports \
	kpi-history audit-export chaos backup backup-drill retention sbom

help: ## list the targets
	@grep -E '^[a-zA-Z0-9_-]+:.*?## ' $(MAKEFILE_LIST) | awk 'BEGIN {FS = ":.*?## "}; {printf "  %-17s %s\n", $$1, $$2}'

install: ## create the virtualenv and install dependencies (locked); adds the git hooks in a git checkout
	uv sync --python 3.12
	@if git rev-parse --git-dir >/dev/null 2>&1; then $(UV) pre-commit install; \
	else echo "Not a git checkout (a ZIP download?): the git hooks are skipped; everything else works."; fi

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

tokenizers: ## fetch the two tokenizer files the tests count with (small, once; make test runs this first)
	@$(UV) python -c "from hcgraph.llm.tokens import warmup; warmup()"

test: tokenizers ## unit and integration tests: mock mode, network blocked
	$(UV) pytest -m "not live"

test-azure: ## the storage contract against real Azure Blob and Cosmos DB endpoints set in .env (optional)
	HCGRAPH_TEST_EMULATORS=1 $(UV) pytest -m emulator

# A local Redis 8 without Docker (Homebrew: brew install redis). Vector sets are built in, so the
# semantic cache works on it; RediSearch is used instead where the server has it (Redis Stack, Azure).
REDIS_PORT ?= 6390
REDIS_LOCAL = redis://127.0.0.1:$(REDIS_PORT)

redis-up: ## start a local Redis 8 on REDIS_PORT (6390) for test-redis and the load test; no Docker, no persistence
	@redis-cli -p $(REDIS_PORT) ping >/dev/null 2>&1 && echo "redis is already up on $(REDIS_PORT)" || \
		redis-server --port $(REDIS_PORT) --bind 127.0.0.1 --save "" --appendonly no --daemonize yes \
			--maxmemory 1gb --maxmemory-policy volatile-lru

redis-down: ## stop the Redis that redis-up started
	redis-cli -p $(REDIS_PORT) shutdown nosave

test-redis: ## RedisCache contract and two replicas sharing one Redis, against redis-up's database 15 (flushed)
	HCGRAPH_TEST_REDIS_URL=$(REDIS_LOCAL)/15 $(UV) pytest -m redis -rs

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

spikes: ## re-run the free M0 spikes 1 to 3 (spike 4 needed the Azure emulators and Docker: its result is kept as history)
	$(UV) python spikes/s01_embeddings_hnsw.py
	$(UV) python spikes/s02_langgraph.py
	$(UV) python spikes/s03_mcp.py

spikes-paid: ## re-run the Claude spike (about USD 0.30 of API spend)
	$(UV) python spikes/s05_llm.py

clean: ## remove caches
	rm -rf .pytest_cache .mypy_cache .ruff_cache .import_linter_cache .hypothesis

redteam: ## the 25-probe red-team suite, benign and held-out sets, mock mode: writes tests/red_team/asr_report.{json,md}; no cost
	HCGRAPH_ENV_FILE= HCGRAPH_MOCK_LLM=true $(UV) hcgraph redteam

redteam-live: ## the same suite with the selected Claude model (Sonnet 5.5 by default) and the Sonnet classifier; prints its cost estimate, then runs
	$(UV) hcgraph redteam --yes

chaos-rca: ## inject LLM 429s and low faithfulness, let SRE and RCA react: writes docs/RCA_report.md; no cost
	HCGRAPH_ENV_FILE= HCGRAPH_MOCK_LLM=true $(UV) hcgraph chaos-rca

chaos-rca-live: ## the same with the RCA report written by the selected Claude model; prints its cost estimate, then runs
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

eval-live: ## the golden test split answered by the selected Claude model, then the cached pass; prints its cost estimate, then runs
	$(UV) hcgraph eval --split test --yes

kpi-report: ## write docs/KPI_REPORT.md from the committed eval, red-team and load-test results
	$(UV) hcgraph kpi-report

token-savings: ## tokens an assistant reads for five code questions, with and without the codebase indexes; no model
	HCGRAPH_ENV_FILE= $(UV) python scripts/measure_codebase_tokens.py

# --- load tests (M6): mock-mode API replicas on this machine; see tests/load/README.md ---------
# `make load-serve` starts LOAD_REPLICAS replicas (leave it running in its own terminal), the way
# Azure Container Apps runs replicas behind its ingress. The targets below spread their users over
# the replicas, start one collector per replica, and read the test keys load-serve wrote.
LOAD_HOST ?= 127.0.0.1
LOAD_REPLICAS ?= 4
LOAD_FIRST_PORT ?= 8101
LOAD_LATENCY_MS ?= 2500
# The replicas share one Redis (database 1 of redis-up's server, flushed at start), as replicas behind
# an ingress share Azure Managed Redis. LOAD_REDIS_URL= gives each replica its own in-process cache.
LOAD_REDIS_URL ?= $(REDIS_LOCAL)/1
LOAD_PORTS = $(shell seq $(LOAD_FIRST_PORT) $$(($(LOAD_FIRST_PORT) + $(LOAD_REPLICAS) - 1)))
LOAD_URLS = $(foreach port,$(LOAD_PORTS),http://$(LOAD_HOST):$(port))
empty :=
space := $(empty) $(empty)
comma := ,
LOAD_URL_LIST = $(subst $(space),$(comma),$(strip $(LOAD_URLS)))
LOAD_OUT := tests/load/results
LOAD_SCRATCH ?= /tmp/hcgraph-load
ENDURANCE_SECONDS ?= 1800
# Extra JMeter -J overrides, e.g. JMETER_ARGS="-Jramp_seconds=120 -Jpeak_hold_seconds=60" for a shorter run.
JMETER_ARGS ?=
LOAD_NOTE ?= mock model, 2.5 s simulated model latency, $(LOAD_REPLICAS) API replicas sharing one Redis and the load generator on one 8-core laptop
# The test keys from load-serve (k6 and the collectors read KEY_* from the environment; JMeter reads the properties file).
LOAD_KEYS = test -f $(LOAD_SCRATCH)/keys.env || { echo "no test keys: start the replicas with make load-serve"; exit 1; }; \
	. $(LOAD_SCRATCH)/keys.env;
JMETER_TARGET = -q $(LOAD_SCRATCH)/keys.properties -Jhost=$(LOAD_HOST) -Jport=$(LOAD_FIRST_PORT) -Jreplicas=$(LOAD_REPLICAS)
# $(call COLLECT,<collector options>,<timeline prefix>): one collector per replica, writing <prefix>_<port>.jsonl
COLLECT = pids=; for port in $(LOAD_PORTS); do $(UV) python tests/load/collector.py --quiet $(1) \
	--base-url http://$(LOAD_HOST):$$port --out $(2)_$$port.jsonl & pids="$$pids $$!"; done;
# $(call INCIDENTS,<run>,<name>): save the incidents the replicas opened during the run (they are lost on restart)
INCIDENTS = $(UV) python tests/load/incident_report.py --run $(2) --save $(LOAD_OUT)/incidents_$(1).json \
	--base-url $(LOAD_URLS) --timeline $(LOAD_OUT)/collector_timeline_$(1)_*.jsonl --note "$(LOAD_NOTE)";

load-serve: ## start LOAD_REPLICAS mock-mode API replicas from port LOAD_FIRST_PORT for the load tests; Ctrl-C stops them
	ulimit -n 10240; HCGRAPH_MOCK_LLM_LATENCY_MS=$(LOAD_LATENCY_MS) HCGRAPH_REDIS_URL=$(LOAD_REDIS_URL) \
		tests/load/serve_replicas.sh $(LOAD_REPLICAS) $(LOAD_FIRST_PORT) $(LOAD_SCRATCH)

load-smoke: ## k6 and JMeter at about 10 VUs for 30 s each against the replicas, with collectors; writes to LOAD_SCRATCH/smoke
	mkdir -p $(LOAD_SCRATCH)/smoke
	rm -f $(LOAD_SCRATCH)/smoke/collector_timeline_*.jsonl
	$(LOAD_KEYS) $(call COLLECT,--interval 2,$(LOAD_SCRATCH)/smoke/collector_timeline) \
	k6 run -e BASE_URL=$(LOAD_URL_LIST) -e STAGE_TARGETS=2,5,10 -e STAGE_DURATIONS=3s,3s,3s,3s,4s,12s,2s \
		-e SRE_POLL_S=2 -e RESULTS_DIR=$(LOAD_SCRATCH)/smoke tests/load/k6_stress_test.js; \
	jmeter -n -f -t tests/load/jmeter_plan.jmx $(JMETER_TARGET) -Jpeak_threads=10 \
		-Jramp_seconds=5 -Jpeak_hold_seconds=20 -Jendurance_threads=5 -Jendurance_ramp_seconds=2 \
		-Jendurance_seconds=10 -l $(LOAD_SCRATCH)/smoke/jmeter.jtl -e -o $(LOAD_SCRATCH)/smoke/jmeter_html \
		-j $(LOAD_SCRATCH)/smoke/jmeter.log; \
	kill $$pids; wait $$pids
	$(UV) python tests/load/summarize.py --k6 $(LOAD_SCRATCH)/smoke/k6_summary.json \
		--jmeter $(LOAD_SCRATCH)/smoke/jmeter.jtl --timeline $(LOAD_SCRATCH)/smoke/collector_timeline_*.jsonl \
		--out $(LOAD_SCRATCH)/smoke/summary.json --note "smoke"

load-k6: ## k6 stress test 50 -> 500 -> 1,000 VUs (16 min) over the replicas, with collectors; writes tests/load/results
	rm -f $(LOAD_OUT)/collector_timeline_k6_*.jsonl
	ulimit -n 10240; $(LOAD_KEYS) $(call COLLECT,,$(LOAD_OUT)/collector_timeline_k6) \
	k6 run -e BASE_URL=$(LOAD_URL_LIST) tests/load/k6_stress_test.js; status=$$?; \
	kill $$pids; wait $$pids; $(call INCIDENTS,k6,k6) exit $$status

load-jmeter: ## JMeter over freshly started replicas: 1,000-thread peak, then ENDURANCE_SECONDS of endurance, with collectors
	mkdir -p $(LOAD_SCRATCH)
	rm -f $(LOAD_OUT)/collector_timeline_jmeter_*.jsonl
	ulimit -n 10240; $(LOAD_KEYS) $(call COLLECT,,$(LOAD_OUT)/collector_timeline_jmeter) \
	jmeter -n -f -t tests/load/jmeter_plan.jmx $(JMETER_TARGET) $(JMETER_ARGS) -Jendurance_seconds=$(ENDURANCE_SECONDS) \
		-l $(LOAD_OUT)/jmeter.jtl -e -o $(LOAD_OUT)/jmeter_html -j $(LOAD_SCRATCH)/jmeter.log; status=$$?; \
	kill $$pids; wait $$pids; $(call INCIDENTS,jmeter,JMeter) \
	$(UV) python tests/load/prune_jmeter_html.py $(LOAD_OUT)/jmeter_html; exit $$status

load-summary: ## merge k6, JMeter and collector outputs into tests/load/results/summary.json
	$(UV) python tests/load/summarize.py --k6 $(LOAD_OUT)/k6_summary.json --jmeter $(LOAD_OUT)/jmeter.jtl \
		--timeline $(LOAD_OUT)/collector_timeline_k6_*.jsonl $(LOAD_OUT)/collector_timeline_jmeter_*.jsonl \
		--out $(LOAD_OUT)/summary.json --note "$(LOAD_NOTE)"

load-rca: ## write docs/RCA_load_test.md from the incidents load-k6 and load-jmeter saved, with their RCA reports
	$(UV) python tests/load/incident_report.py --from $(LOAD_OUT)/incidents_k6.json $(LOAD_OUT)/incidents_jmeter.json

# --- running the app -------------------------------------------------------------------
web: ## build the React UI into web/dist (served by the API at /)
	cd web && npm ci && npm run build

serve: ## the API and UI at http://127.0.0.1:8100 with the settings in .env (live Claude answers when a key is set)
	HCGRAPH_DEMO_MODE=true HCGRAPH_DEMO_TRAFFIC=true $(UV) hcgraph serve --port 8100

demo: ## the API and UI at http://127.0.0.1:8100 in mock mode: no API key, no cost
	HCGRAPH_ENV_FILE= HCGRAPH_MOCK_LLM=true HCGRAPH_DEMO_MODE=true HCGRAPH_DEMO_TRAFFIC=true $(UV) hcgraph serve --port 8100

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
