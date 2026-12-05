#!/usr/bin/env bash
# shellcheck disable=SC2034  # the parameters are read by the scripts that source this file
# Shared parameters and helpers for deploy.sh and teardown.sh. Sourced, not executed.
#
# Every name and the region are environment variables with a default, so both scripts always agree
# on what they create and remove. Override any of them on the command line, for example:
#   LOCATION=westeurope PREFIX=hcg SUFFIX=a1b2c3 infra/azure/deploy.sh --dry-run

# ---- parameters -------------------------------------------------------------------------------------
# Subscription: empty means the az CLI's current subscription (`az account show`).
SUBSCRIPTION="${SUBSCRIPTION:-}"
LOCATION="${LOCATION:-eastus2}"
PREFIX="${PREFIX:-hcgraph}"
# Several Azure names are global (registry, Cosmos DB, storage, Redis, Key Vault). The suffix keeps
# them unique; the default is a stable 6-digit checksum of the prefix, the region and the local user.
SUFFIX="${SUFFIX:-$(printf '%s' "${PREFIX}-${LOCATION}-${USER:-deployer}" | cksum | cut -c1-6)}"

RESOURCE_GROUP="${RESOURCE_GROUP:-rg-${PREFIX}}"
LOG_WORKSPACE="${LOG_WORKSPACE:-log-${PREFIX}}"
CONTAINERAPPS_ENV="${CONTAINERAPPS_ENV:-cae-${PREFIX}}"
ACR_NAME="${ACR_NAME:-${PREFIX//-/}acr${SUFFIX}}"
COSMOS_ACCOUNT="${COSMOS_ACCOUNT:-${PREFIX}-cosmos-${SUFFIX}}"
STORAGE_ACCOUNT="${STORAGE_ACCOUNT:-${PREFIX//-/}st${SUFFIX}}"
REDIS_NAME="${REDIS_NAME:-${PREFIX}-redis-${SUFFIX}}"
KEY_VAULT="${KEY_VAULT:-${PREFIX}-kv-${SUFFIX}}"
APP_NAME="${APP_NAME:-${PREFIX}}"

# Image
IMAGE_NAME="${IMAGE_NAME:-hcgraph}"
IMAGE_TAG="${IMAGE_TAG:-$(git rev-parse --short=12 HEAD 2>/dev/null || date -u +%Y%m%d%H%M)}"
# local: docker buildx on this machine, linux/amd64, pushed with your Azure identity.
# acr:   ACR Tasks builds the image in Azure (no local Docker needed).
BUILD_MODE="${BUILD_MODE:-local}"

# Data stores. These defaults are the ones in hcgraph.config.Settings; keep them in step.
COSMOS_DATABASE="${COSMOS_DATABASE:-hcgraph}"
COSMOS_CONTAINER="${COSMOS_CONTAINER:-kg}"
EMBEDDING_DIM="${EMBEDDING_DIM:-768}"
BLOB_CONTAINER_RAW="${BLOB_CONTAINER_RAW:-raw-docs}"
BLOB_CONTAINER_SNAPSHOTS="${BLOB_CONTAINER_SNAPSHOTS:-graph-snapshots}"
# managed: Azure Managed Redis with the RediSearch module (the semantic cache needs FT.SEARCH).
# none:    no Redis; every replica keeps its own in-process cache.
REDIS_MODE="${REDIS_MODE:-managed}"
REDIS_SKU="${REDIS_SKU:-Balanced_B0}"
REDIS_HIGH_AVAILABILITY="${REDIS_HIGH_AVAILABILITY:-Disabled}"

# Container App: size, scale rule and probes (probes are fixed in deploy.sh)
CPU="${CPU:-2.0}"
MEMORY="${MEMORY:-4Gi}"
MIN_REPLICAS="${MIN_REPLICAS:-1}"
MAX_REPLICAS="${MAX_REPLICAS:-3}"
HTTP_CONCURRENCY="${HTTP_CONCURRENCY:-40}"
TARGET_PORT=8100

# Language model. Live mode is off unless --live is given. The spend cap is enforced per replica
# (the ledger lives in each replica's /app/var), so the worst case is MAX_REPLICAS times this.
LLM_PRIMARY_MODEL="${LLM_PRIMARY_MODEL:-claude-opus-5-5}"
LLM_FALLBACK_MODEL="${LLM_FALLBACK_MODEL:-claude-sonnet-5-5}"
LLM_BUDGET_USD_PER_HOUR="${LLM_BUDGET_USD_PER_HOUR:-1}"

# Hashed API-key registry written by `hcgraph key create` (see docs/DEPLOY_AZURE.md). Never committed.
API_KEYS_FILE="${API_KEYS_FILE:-var/deploy/api_keys.yaml}"
# Seconds to wait for a new role assignment to reach Key Vault before the app reads its secrets.
RBAC_WAIT_S="${RBAC_WAIT_S:-60}"

# Key Vault secret names (Container Apps secret names are the same)
KV_COSMOS_KEY=cosmos-key
KV_BLOB_CONNECTION=blob-connection-string
KV_REDIS_URL=redis-url
KV_ANTHROPIC_KEY=anthropic-api-key
KV_API_KEYS=api-keys-yaml

# ---- helpers ----------------------------------------------------------------------------------------
DRY_RUN="${DRY_RUN:-0}"

say() { printf '\n==> %s\n' "$*"; }
note() { printf '    %s\n' "$*"; }
die() { printf 'error: %s\n' "$*" >&2; exit 1; }

quote_cmd() {
  local out="" arg
  for arg in "$@"; do out+=" $(printf '%q' "$arg")"; done
  printf '%s' "${out# }"
}

# run CMD...: run it, or print it in a dry run.
run() {
  if [[ "$DRY_RUN" == 1 ]]; then
    printf '    $ %s\n' "$(quote_cmd "$@")"
  else
    "$@"
  fi
}

# capture PLACEHOLDER CMD...: the command's output, or PLACEHOLDER in a dry run (the command is shown).
capture() {
  local placeholder="$1"
  shift
  if [[ "$DRY_RUN" == 1 ]]; then
    printf '    $ %s\n' "$(quote_cmd "$@")" >&2
    printf '%s' "$placeholder"
  else
    "$@"
  fi
}

# exists CMD...: true when the command succeeds. A dry run assumes nothing exists yet.
exists() {
  if [[ "$DRY_RUN" == 1 ]]; then
    printf '    $ %s   # exists?\n' "$(quote_cmd "$@")"
    return 1
  fi
  "$@" >/dev/null 2>&1
}

# retry ATTEMPTS DELAY_S CMD...: for calls that wait on a role assignment or a new resource.
retry() {
  local attempts="$1" delay="$2" i
  shift 2
  for ((i = 1; i <= attempts; i++)); do
    if "$@"; then return 0; fi
    if ((i < attempts)); then
      note "not ready yet (attempt ${i} of ${attempts}); retrying in ${delay} s"
      sleep "$delay"
    fi
  done
  return 1
}

# check_name LABEL VALUE REGEX: fail early on a name Azure would reject.
check_name() {
  [[ "$2" =~ $3 ]] || die "$1 '$2' is not a valid name (must match $3); set it explicitly"
}

check_names() {
  check_name RESOURCE_GROUP "$RESOURCE_GROUP" '^[-A-Za-z0-9._()]{1,90}$'
  check_name ACR_NAME "$ACR_NAME" '^[A-Za-z0-9]{5,50}$'
  check_name COSMOS_ACCOUNT "$COSMOS_ACCOUNT" '^[a-z0-9][-a-z0-9]{1,42}[a-z0-9]$'
  check_name STORAGE_ACCOUNT "$STORAGE_ACCOUNT" '^[a-z0-9]{3,24}$'
  check_name KEY_VAULT "$KEY_VAULT" '^[A-Za-z][-A-Za-z0-9]{1,22}[A-Za-z0-9]$'
  check_name REDIS_NAME "$REDIS_NAME" '^[A-Za-z0-9][-A-Za-z0-9]{0,58}[A-Za-z0-9]$'
  check_name APP_NAME "$APP_NAME" '^[a-z][-a-z0-9]{0,30}[a-z0-9]$'
  check_name CONTAINERAPPS_ENV "$CONTAINERAPPS_ENV" '^[a-z][-a-z0-9]{0,30}[a-z0-9]$'
}

print_parameters() {
  cat <<EOF
    subscription        ${SUBSCRIPTION:-<az CLI default>}
    location            ${LOCATION}
    resource group      ${RESOURCE_GROUP}
    log analytics       ${LOG_WORKSPACE}
    container apps env  ${CONTAINERAPPS_ENV}
    container app       ${APP_NAME}
    registry            ${ACR_NAME}  (image ${IMAGE_NAME}:${IMAGE_TAG}, build ${BUILD_MODE})
    cosmos db           ${COSMOS_ACCOUNT}  (database ${COSMOS_DATABASE}, container ${COSMOS_CONTAINER})
    storage account     ${STORAGE_ACCOUNT}
    redis               ${REDIS_NAME}  (mode ${REDIS_MODE}, sku ${REDIS_SKU})
    key vault           ${KEY_VAULT}
    replicas            ${MIN_REPLICAS} to ${MAX_REPLICAS}, ${HTTP_CONCURRENCY} concurrent requests each, ${CPU} vCPU / ${MEMORY}
EOF
}

use_subscription() {
  if [[ -n "$SUBSCRIPTION" ]]; then
    run az account set --subscription "$SUBSCRIPTION"
  fi
}
