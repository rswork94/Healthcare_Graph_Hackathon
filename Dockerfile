# syntax=docker/dockerfile:1
#
# hcgraph production image: the API, the three MCP servers and the built web UI in one container.
#
# DEPLOYMENT ARTIFACT, NOT BUILT HERE. The project owner keeps Docker out of the local run path:
# on the development laptop the service runs with `uv run hcgraph serve` on local files. This file is
# built only by infra/azure/deploy.sh (docker buildx for linux/amd64, or ACR Tasks with BUILD_MODE=acr)
# when the owner decides to deploy to Azure Container Apps, and by the `image` job in
# .github/workflows/ci.yml once the repository is pushed. See docs/DEPLOY_AZURE.md.
#
# Design:
# - Three stages: the web UI (Node 24), the Python environment (uv, locked), and a slim runtime.
# - The code resolves its data files relative to the repository root (hcgraph.config.REPO_ROOT, which
#   is two levels above src/hcgraph), so the image keeps the repository layout under /app and the
#   project is installed in editable mode: REPO_ROOT is then /app.
# - The bge embedding model and both tokenizers are fetched at build time (`hcgraph warmup`), and the
#   runtime sets HF_HUB_OFFLINE so nothing is downloaded when a replica starts.
# - Read-only friendly: the process writes only under HCGRAPH_VAR_DIR (/app/var: audit log, traces,
#   spend ledger). Mount a writable volume there (deploy.sh mounts an EmptyDir) and the root file
#   system can stay read-only (`docker run --read-only --tmpfs /tmp -v hcgraph-var:/app/var ...`).
# - No secret is baked in. The image starts in mock mode with the bundled graph snapshot; the deploy
#   turns on the Azure backends and live mode through HCGRAPH_ settings that reference Key Vault.
# - Only HCGRAPH_ settings configure the application (hcgraph.config.Settings). HF_HUB_* and PYTHON*
#   below are third-party library and interpreter switches, not application settings.

ARG PYTHON_IMAGE=python:3.12-slim-bookworm
ARG NODE_IMAGE=node:24-bookworm-slim
ARG UV_IMAGE=ghcr.io/astral-sh/uv:0.13.10

FROM ${UV_IMAGE} AS uv

# ---- 1. web UI ------------------------------------------------------------------------------------
# Produces static files only; vite's output does not depend on the platform.
FROM ${NODE_IMAGE} AS web
WORKDIR /web
COPY web/package.json web/package-lock.json ./
RUN npm ci --no-audit --no-fund
COPY web/ ./
RUN npm run build

# ---- 2. Python environment ------------------------------------------------------------------------
FROM ${PYTHON_IMAGE} AS build
COPY --from=uv /uv /usr/local/bin/uv
ENV UV_LINK_MODE=copy \
    UV_COMPILE_BYTECODE=1 \
    UV_NO_CACHE=1 \
    UV_PYTHON_DOWNLOADS=never \
    UV_PYTHON=/usr/local/bin/python3.12 \
    UV_PROJECT_ENVIRONMENT=/app/.venv
WORKDIR /app

# Dependencies first (runtime group only, exactly as locked), so a source change reuses this layer.
COPY pyproject.toml uv.lock ./
RUN uv sync --locked --no-dev --no-install-project

# The project itself, editable, so hcgraph.config.REPO_ROOT resolves to /app.
COPY README.md ./
COPY src ./src
RUN uv sync --locked --no-dev \
 && /app/.venv/bin/python -m compileall -q /app/src

# Files the code reads at run time, relative to REPO_ROOT. .dockerignore lets in only what is listed
# there: prompts, configuration without the key registry, the seed facts, the terminology, the bundled
# graph snapshot, the canary list, the red-team suites and the committed evaluation summaries.
COPY prompts ./prompts
COPY config ./config
COPY data ./data
COPY tests ./tests

# Bake the embedding model (about 210 MB) and the tokenizers into the image. No dotenv file is read.
# DL3064 is a false positive: "TIKTOKEN" and "API_KEYS_FILE" name paths, not secret values.
# hadolint ignore=DL3064
ENV HCGRAPH_ENV_FILE="" \
    HCGRAPH_MOCK_LLM=true \
    HCGRAPH_EMBEDDING_CACHE_DIR=/app/.cache/fastembed \
    HCGRAPH_TIKTOKEN_CACHE_DIR=/app/.cache/tiktoken \
    HCGRAPH_VAR_DIR=/tmp/hcgraph-warmup
RUN /app/.venv/bin/hcgraph warmup \
 && rm -rf /tmp/hcgraph-warmup

# ---- 3. runtime -----------------------------------------------------------------------------------
FROM ${PYTHON_IMAGE} AS runtime
ARG GIT_SHA=unknown
LABEL org.opencontainers.image.title="hcgraph" \
      org.opencontainers.image.description="Healthcare Graph RAG: FastAPI + LangGraph + MCP" \
      org.opencontainers.image.revision="${GIT_SHA}"

RUN groupadd --system --gid 10001 hcgraph \
 && useradd --system --uid 10001 --gid 10001 --home-dir /app/var --no-create-home \
      --shell /usr/sbin/nologin hcgraph

WORKDIR /app
# Everything under /app is owned by root and read-only for the service user, except /app/var.
COPY --from=build /app /app
COPY --from=web /web/dist /app/web/dist
RUN install -d -o 10001 -g 10001 -m 0750 /app/var

# hadolint ignore=DL3064
ENV PATH=/app/.venv/bin:$PATH \
    PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    HF_HUB_OFFLINE=1 \
    HF_HUB_DISABLE_TELEMETRY=1 \
    HCGRAPH_ENV=prod \
    HCGRAPH_ENV_FILE="" \
    HCGRAPH_MOCK_LLM=true \
    HCGRAPH_DEMO_MODE=false \
    HCGRAPH_STORAGE_BACKEND=local \
    HCGRAPH_API_HOST=0.0.0.0 \
    HCGRAPH_API_PORT=8100 \
    HCGRAPH_VAR_DIR=/app/var \
    HCGRAPH_DATA_DIR=/app/data \
    HCGRAPH_EMBEDDING_CACHE_DIR=/app/.cache/fastembed \
    HCGRAPH_TIKTOKEN_CACHE_DIR=/app/.cache/tiktoken \
    HCGRAPH_API_KEYS_FILE=/app/secrets/api_keys.yaml \
    HCGRAPH_LOG_JSON=true \
    HCGRAPH_GIT_SHA=${GIT_SHA}

USER 10001:10001
EXPOSE 8100

# Docker and docker compose use this; Azure Container Apps ignores it and uses the probes that
# deploy.sh defines (startup and liveness on /healthz, readiness on /readyz).
HEALTHCHECK --interval=30s --timeout=5s --start-period=90s --retries=3 \
  CMD ["python", "-c", "import urllib.request; urllib.request.urlopen('http://127.0.0.1:8100/healthz', timeout=4)"]

# One worker per container: the graph snapshot, the embedding model and the in-process caches live in
# the worker, so the service scales out by replicas, not by workers.
CMD ["hcgraph", "serve", "--workers", "1"]
