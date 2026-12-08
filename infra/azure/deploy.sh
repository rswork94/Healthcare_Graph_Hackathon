#!/usr/bin/env bash
# Deploy hcgraph to Azure Container Apps.
#
# WRITTEN, NOT RUN. Nothing in this repository has been deployed: the project owner develops locally
# and decides later whether to use Azure. Read the plan first with --dry-run, which prints every
# command and runs none. Full guide, settings mapping and costs: docs/DEPLOY_AZURE.md.
#
# What it creates (every name and the region are parameters; see infra/azure/lib.sh and --help):
#   1. resource group
#   2. Log Analytics workspace and a Container Apps environment that sends logs to it
#   3. Azure Container Registry; the image is built locally with `docker buildx --platform linux/amd64`
#      and pushed (BUILD_MODE=local), or built by ACR Tasks in Azure (BUILD_MODE=acr)
#   4. Cosmos DB for NoSQL, serverless, with vector search: database and container partitioned by
#      /hospital_tenant_id, one 768-d cosine DiskANN vector index per embedding level. The policies are
#      generated from hcgraph.storage.cosmos, the same functions the application uses.
#   5. Storage account (Blob) for raw documents and graph snapshots
#   6. Azure Managed Redis with RediSearch (REDIS_MODE=managed) for the shared caches
#   7. Key Vault (RBAC). Azure-generated keys go straight into it; the Anthropic key is put there by you
#   8. the Container App: system-assigned managed identity, image pulled with --registry-identity system,
#      every secret a Key Vault reference read by that identity and handed to the process as a secret
#      reference (secretref), external HTTPS ingress on port 8100, an HTTP-concurrency scale rule with
#      min/max replicas, startup/liveness probes on /healthz and a readiness probe on /readyz
#
# Secrets: values that Azure generates (Cosmos key, Storage connection string, Redis access key) move
# from `az` into Key Vault through a private temporary file. They are never printed and never appear
# on a command line. This script never reads .env and never handles the Anthropic key.
#
# Requirements: az CLI logged in with Owner (or Contributor + User Access Administrator) on the
# subscription; uv and the project environment (`make install`); curl; python3; Docker with buildx
# for BUILD_MODE=local. The script never prunes Docker images or caches.
set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
REPO_ROOT="$(cd "${SCRIPT_DIR}/../.." && pwd)"
# shellcheck source=SCRIPTDIR/lib.sh
source "${SCRIPT_DIR}/lib.sh"

LIVE_LLM=false
SKIP_IMAGE=0

usage() {
  cat <<'EOF'
Usage: infra/azure/deploy.sh [--dry-run] [--live] [--skip-image] [--help]

  --dry-run     print every command, run none (no Azure call, no Docker)
  --live        answer with Claude (HCGRAPH_MOCK_LLM=false). Needs the Key Vault secret
                "anthropic-api-key", which you add yourself (docs/DEPLOY_AZURE.md, step 3)
  --skip-image  reuse IMAGE_TAG in the registry instead of building and pushing it
  --help        this text

Parameters are environment variables; defaults are in infra/azure/lib.sh. Common ones:
  SUBSCRIPTION LOCATION PREFIX SUFFIX RESOURCE_GROUP IMAGE_TAG BUILD_MODE (local|acr)
  REDIS_MODE (managed|none) MIN_REPLICAS MAX_REPLICAS HTTP_CONCURRENCY CPU MEMORY
  LLM_BUDGET_USD_PER_HOUR (per replica) API_KEYS_FILE
EOF
}

while (($#)); do
  case "$1" in
    --dry-run) DRY_RUN=1 ;;
    --live) LIVE_LLM=true ;;
    --skip-image) SKIP_IMAGE=1 ;;
    -h | --help) usage; exit 0 ;;
    *) usage >&2; die "unknown argument: $1" ;;
  esac
  shift
done

cd "$REPO_ROOT"
check_names
[[ "$BUILD_MODE" == local || "$BUILD_MODE" == acr ]] || die "BUILD_MODE must be local or acr"
[[ "$REDIS_MODE" == managed || "$REDIS_MODE" == none ]] || die "REDIS_MODE must be managed or none"

MOCK_LLM=true
[[ "$LIVE_LLM" == true ]] && MOCK_LLM=false
ACR_SERVER="${ACR_NAME}.azurecr.io"
IMAGE="${ACR_SERVER}/${IMAGE_NAME}:${IMAGE_TAG}"

# Private scratch space: generated policies, the rendered app definition, and one secret at a time.
umask 077
WORK_DIR="$(mktemp -d "${TMPDIR:-/tmp}/hcgraph-deploy.XXXXXX")"
SECRET_FILE="${WORK_DIR}/secret"
cleanup() { rm -rf "$WORK_DIR"; }
trap cleanup EXIT

# kv_put_from NAME CMD...: store CMD's output as Key Vault secret NAME without printing it.
kv_put_from() {
  local name="$1"
  shift
  if [[ "$DRY_RUN" == 1 ]]; then
    printf '    $ %s > <private temp file>\n' "$(quote_cmd "$@")"
    printf '    $ %s\n' "$(quote_cmd az keyvault secret set --vault-name "$KEY_VAULT" --name "$name" \
      --file '<private temp file>' --encoding utf-8 -o none)"
    return 0
  fi
  local value
  value="$("$@")"
  [[ -n "$value" ]] || die "no value for Key Vault secret ${name}"
  printf '%s' "$value" >"$SECRET_FILE"
  unset value
  retry 6 20 az keyvault secret set --vault-name "$KEY_VAULT" --name "$name" \
    --file "$SECRET_FILE" --encoding utf-8 -o none
  : >"$SECRET_FILE"
}

# kv_put_file NAME PATH: store a file's content as Key Vault secret NAME.
kv_put_file() {
  if [[ "$DRY_RUN" == 1 ]]; then
    run az keyvault secret set --vault-name "$KEY_VAULT" --name "$1" --file "$2" --encoding utf-8 -o none
    return 0
  fi
  retry 6 20 az keyvault secret set --vault-name "$KEY_VAULT" --name "$1" --file "$2" --encoding utf-8 -o none
}

# ensure_role ASSIGNEE_OBJECT_ID PRINCIPAL_TYPE ROLE SCOPE
ensure_role() {
  if [[ "$DRY_RUN" != 1 ]]; then
    local count
    count="$(az role assignment list --assignee "$1" --role "$3" --scope "$4" --query 'length(@)' -o tsv)"
    if [[ "$count" != 0 ]]; then
      note "role '$3' is already assigned"
      return 0
    fi
  fi
  run az role assignment create --assignee-object-id "$1" --assignee-principal-type "$2" \
    --role "$3" --scope "$4" -o none
}

cosmos_key() { az cosmosdb keys list --name "$COSMOS_ACCOUNT" --resource-group "$RESOURCE_GROUP" \
  --type keys --query primaryMasterKey -o tsv; }

blob_connection_string() { az storage account show-connection-string --name "$STORAGE_ACCOUNT" \
  --resource-group "$RESOURCE_GROUP" --query connectionString -o tsv; }

# The Redis URL the app reads (HCGRAPH_REDIS_URL): TLS, access key URL-encoded as the password.
redis_url() {
  local host port
  host="$(az redisenterprise show --cluster-name "$REDIS_NAME" --resource-group "$RESOURCE_GROUP" \
    --query hostName -o tsv)"
  port="$(az redisenterprise database show --cluster-name "$REDIS_NAME" --resource-group "$RESOURCE_GROUP" \
    --query port -o tsv)"
  az redisenterprise database list-keys --cluster-name "$REDIS_NAME" --resource-group "$RESOURCE_GROUP" \
    --query primaryKey -o tsv |
    python3 -c 'import sys, urllib.parse as u; sys.stdout.write(u.quote(sys.stdin.read().strip(), safe=""))' |
    { IFS= read -r key || true; printf 'rediss://:%s@%s:%s/0' "$key" "$host" "$port"; }
}

# ---------------------------------------------------------------------------------------------------
say "hcgraph deployment plan$([[ "$DRY_RUN" == 1 ]] && printf ' (dry run: nothing is executed)')"
print_parameters
note "language model         $([[ "$MOCK_LLM" == true ]] && printf 'mock mode (no key, no spend)' ||
  printf 'live: %s, fallback %s, cap USD %s per hour per replica' "$LLM_PRIMARY_MODEL" "$LLM_FALLBACK_MODEL" "$LLM_BUDGET_USD_PER_HOUR")"

if [[ "$DRY_RUN" != 1 ]]; then
  for tool in az curl python3 uv; do
    command -v "$tool" >/dev/null || die "$tool is required"
  done
  if [[ "$BUILD_MODE" == local && "$SKIP_IMAGE" == 0 ]]; then
    command -v docker >/dev/null || die "docker with buildx is required for BUILD_MODE=local (or use BUILD_MODE=acr)"
  fi
  az account show -o none 2>/dev/null || die "run 'az login' first"
fi

say "subscription, resource providers and CLI extensions"
use_subscription
for namespace in Microsoft.App Microsoft.OperationalInsights Microsoft.ContainerRegistry \
  Microsoft.DocumentDB Microsoft.Storage Microsoft.Cache Microsoft.KeyVault; do
  run az provider register --namespace "$namespace" --wait
done
run az extension add --name containerapp --upgrade --only-show-errors
if [[ "$REDIS_MODE" == managed ]]; then
  run az extension add --name redisenterprise --upgrade --only-show-errors
fi

say "resource group ${RESOURCE_GROUP}"
run az group create --name "$RESOURCE_GROUP" --location "$LOCATION" -o none

say "Log Analytics workspace ${LOG_WORKSPACE}"
if ! exists az monitor log-analytics workspace show -g "$RESOURCE_GROUP" -n "$LOG_WORKSPACE"; then
  run az monitor log-analytics workspace create -g "$RESOURCE_GROUP" -n "$LOG_WORKSPACE" \
    -l "$LOCATION" --retention-time 30 -o none
fi

say "container registry ${ACR_NAME} (admin user off; pulls use the app's managed identity)"
if ! exists az acr show -n "$ACR_NAME"; then
  run az acr create -g "$RESOURCE_GROUP" -n "$ACR_NAME" -l "$LOCATION" --sku Basic \
    --admin-enabled false -o none
fi

if [[ "$SKIP_IMAGE" == 1 ]]; then
  say "image ${IMAGE} (reused: --skip-image)"
elif [[ "$BUILD_MODE" == local ]]; then
  say "image ${IMAGE}: local docker buildx for linux/amd64, pushed with your Azure identity"
  note ".dockerignore is an allow-list: .env, var/, .venv and node_modules never enter the build context"
  run az acr login -n "$ACR_NAME"
  run docker buildx build --platform linux/amd64 --build-arg "GIT_SHA=${IMAGE_TAG}" \
    -t "$IMAGE" --push "$REPO_ROOT"
else
  say "image ${IMAGE}: built by ACR Tasks in Azure"
  run az acr build -r "$ACR_NAME" -t "${IMAGE_NAME}:${IMAGE_TAG}" --platform linux/amd64 \
    --build-arg "GIT_SHA=${IMAGE_TAG}" "$REPO_ROOT"
fi

say "Cosmos DB ${COSMOS_ACCOUNT}: serverless, vector search, partition key /hospital_tenant_id"
if ! exists az cosmosdb show -n "$COSMOS_ACCOUNT" -g "$RESOURCE_GROUP"; then
  run az cosmosdb create -n "$COSMOS_ACCOUNT" -g "$RESOURCE_GROUP" \
    --locations "regionName=${LOCATION}" failoverPriority=0 isZoneRedundant=False \
    --capabilities EnableServerless EnableNoSQLVectorSearch \
    --default-consistency-level Session -o none
fi
if ! exists az cosmosdb sql database show -a "$COSMOS_ACCOUNT" -g "$RESOURCE_GROUP" -n "$COSMOS_DATABASE"; then
  run az cosmosdb sql database create -a "$COSMOS_ACCOUNT" -g "$RESOURCE_GROUP" -n "$COSMOS_DATABASE" -o none
fi
# The indexing and vector-embedding policies come from the application code, so the container
# deploy.sh creates is exactly the one CosmosGraphStore would create on first use.
note "policies from hcgraph.storage.cosmos (indexing_policy, vector_embedding_policy(${EMBEDDING_DIM}))"
# Local only: imports the project code, reads no settings file, calls nothing in Azure.
if HCGRAPH_ENV_FILE="" uv run --no-sync python - "$WORK_DIR" "$EMBEDDING_DIM" <<'PY'
import json
import pathlib
import sys

from hcgraph.storage.cosmos import indexing_policy, vector_embedding_policy

out, dim = pathlib.Path(sys.argv[1]), int(sys.argv[2])
(out / "cosmos-indexing.json").write_text(json.dumps(indexing_policy(), indent=2))
(out / "cosmos-vectors.json").write_text(json.dumps(vector_embedding_policy(dim), indent=2))
PY
then
  if [[ "$DRY_RUN" == 1 ]]; then
    note "indexing policy:"
    sed 's/^/      /' "${WORK_DIR}/cosmos-indexing.json"
    note "vector embedding policy:"
    sed 's/^/      /' "${WORK_DIR}/cosmos-vectors.json"
  fi
elif [[ "$DRY_RUN" == 1 ]]; then
  note "(could not import hcgraph here; run 'make install' to see the generated policies)"
else
  die "could not generate the Cosmos DB policies; run 'make install' first"
fi
if ! exists az cosmosdb sql container show -a "$COSMOS_ACCOUNT" -g "$RESOURCE_GROUP" \
  -d "$COSMOS_DATABASE" -n "$COSMOS_CONTAINER"; then
  run az cosmosdb sql container create -a "$COSMOS_ACCOUNT" -g "$RESOURCE_GROUP" \
    -d "$COSMOS_DATABASE" -n "$COSMOS_CONTAINER" --partition-key-path /hospital_tenant_id \
    --idx "@${WORK_DIR}/cosmos-indexing.json" --vector-embeddings "@${WORK_DIR}/cosmos-vectors.json" -o none
fi
COSMOS_ENDPOINT="$(capture "https://${COSMOS_ACCOUNT}.documents.azure.com:443/" \
  az cosmosdb show -n "$COSMOS_ACCOUNT" -g "$RESOURCE_GROUP" --query documentEndpoint -o tsv)"

say "storage account ${STORAGE_ACCOUNT} (Blob; containers are created by the app on first write)"
if ! exists az storage account show -n "$STORAGE_ACCOUNT" -g "$RESOURCE_GROUP"; then
  run az storage account create -n "$STORAGE_ACCOUNT" -g "$RESOURCE_GROUP" -l "$LOCATION" \
    --sku Standard_LRS --kind StorageV2 --https-only true --min-tls-version TLS1_2 \
    --allow-blob-public-access false -o none
fi

if [[ "$REDIS_MODE" == managed ]]; then
  say "Azure Managed Redis ${REDIS_NAME} (${REDIS_SKU}, RediSearch, TLS only)"
  note "RediSearch needs the Enterprise clustering policy and no eviction; Azure Cache for Redis"
  note "Basic/Standard has no RediSearch, so the semantic cache could not run there"
  if ! exists az redisenterprise show --cluster-name "$REDIS_NAME" -g "$RESOURCE_GROUP"; then
    run az redisenterprise create --cluster-name "$REDIS_NAME" -g "$RESOURCE_GROUP" -l "$LOCATION" \
      --sku "$REDIS_SKU" --modules name=RediSearch --clustering-policy EnterpriseCluster \
      --eviction-policy NoEviction --client-protocol Encrypted --minimum-tls-version 1.2 \
      --access-keys-auth Enabled --high-availability "$REDIS_HIGH_AVAILABILITY" \
      --public-network-access Enabled -o none
  fi
else
  say "Redis: none (REDIS_MODE=none); each replica uses its own in-process cache"
fi

say "Key Vault ${KEY_VAULT} (RBAC authorization)"
if ! exists az keyvault show -n "$KEY_VAULT" -g "$RESOURCE_GROUP"; then
  run az keyvault create -n "$KEY_VAULT" -g "$RESOURCE_GROUP" -l "$LOCATION" \
    --enable-rbac-authorization true --retention-days 7 -o none
fi
KEY_VAULT_ID="$(capture "/subscriptions/<subscription>/resourceGroups/${RESOURCE_GROUP}/providers/Microsoft.KeyVault/vaults/${KEY_VAULT}" \
  az keyvault show -n "$KEY_VAULT" -g "$RESOURCE_GROUP" --query id -o tsv)"
KEY_VAULT_URI="$(capture "https://${KEY_VAULT}.vault.azure.net/" \
  az keyvault show -n "$KEY_VAULT" -g "$RESOURCE_GROUP" --query properties.vaultUri -o tsv)"
KEY_VAULT_URI="${KEY_VAULT_URI%/}"
DEPLOYER_OBJECT_ID="${DEPLOYER_OBJECT_ID:-$(capture "<your-object-id>" az ad signed-in-user show --query id -o tsv)}"
DEPLOYER_PRINCIPAL_TYPE="${DEPLOYER_PRINCIPAL_TYPE:-User}"
note "you (the deployer) get Key Vault Secrets Officer to write the secrets"
ensure_role "$DEPLOYER_OBJECT_ID" "$DEPLOYER_PRINCIPAL_TYPE" "Key Vault Secrets Officer" "$KEY_VAULT_ID"

say "secrets into Key Vault (values are never printed)"
kv_put_from "$KV_COSMOS_KEY" cosmos_key
kv_put_from "$KV_BLOB_CONNECTION" blob_connection_string
if [[ "$REDIS_MODE" == managed ]]; then
  kv_put_from "$KV_REDIS_URL" redis_url
fi
if [[ -f "$API_KEYS_FILE" ]]; then
  note "API key registry: ${API_KEYS_FILE} (hashes only)"
  kv_put_file "$KV_API_KEYS" "$API_KEYS_FILE"
else
  note "no API key registry at ${API_KEYS_FILE}: an empty one is stored, so only the probes answer"
  note "until you create keys and re-run with --skip-image (docs/DEPLOY_AZURE.md, step 2)"
  printf 'keys: []\n' >"${WORK_DIR}/api_keys.yaml"
  kv_put_file "$KV_API_KEYS" "${WORK_DIR}/api_keys.yaml"
fi
if [[ "$LIVE_LLM" == true ]]; then
  note "live mode: checking that you have stored '${KV_ANTHROPIC_KEY}' (its value is not read)"
  if ! exists az keyvault secret show --vault-name "$KEY_VAULT" --name "$KV_ANTHROPIC_KEY" --query id -o tsv; then
    [[ "$DRY_RUN" == 1 ]] || die "Key Vault secret '${KV_ANTHROPIC_KEY}' is missing; add it as described in docs/DEPLOY_AZURE.md, step 3"
  fi
fi

say "Container Apps environment ${CONTAINERAPPS_ENV} (logs to ${LOG_WORKSPACE})"
if ! exists az containerapp env show -g "$RESOURCE_GROUP" -n "$CONTAINERAPPS_ENV"; then
  LOG_ID="$(capture "<log-analytics-customer-id>" az monitor log-analytics workspace show \
    -g "$RESOURCE_GROUP" -n "$LOG_WORKSPACE" --query customerId -o tsv)"
  # The CLI takes the workspace key only as an argument; it is not printed here.
  LOG_KEY="$(capture "<log-analytics-shared-key>" az monitor log-analytics workspace get-shared-keys \
    -g "$RESOURCE_GROUP" -n "$LOG_WORKSPACE" --query primarySharedKey -o tsv)"
  run az containerapp env create -g "$RESOURCE_GROUP" -n "$CONTAINERAPPS_ENV" -l "$LOCATION" \
    --logs-workspace-id "$LOG_ID" --logs-workspace-key "$LOG_KEY" -o none
  unset LOG_KEY
fi
ENV_ID="$(capture "/subscriptions/<subscription>/resourceGroups/${RESOURCE_GROUP}/providers/Microsoft.App/managedEnvironments/${CONTAINERAPPS_ENV}" \
  az containerapp env show -g "$RESOURCE_GROUP" -n "$CONTAINERAPPS_ENV" --query id -o tsv)"

say "container app ${APP_NAME}, step 1 of 2: identity and registry pull"
note "--registry-identity system creates the app's system-assigned identity and grants it AcrPull"
note "this first revision runs the image as built: mock mode, bundled graph, no secrets"
if ! exists az containerapp show -g "$RESOURCE_GROUP" -n "$APP_NAME"; then
  run az containerapp create -g "$RESOURCE_GROUP" -n "$APP_NAME" --environment "$CONTAINERAPPS_ENV" \
    --image "$IMAGE" --registry-server "$ACR_SERVER" --registry-identity system --system-assigned \
    --ingress external --target-port "$TARGET_PORT" --transport auto \
    --cpu "$CPU" --memory "$MEMORY" --min-replicas "$MIN_REPLICAS" --max-replicas "$MAX_REPLICAS" -o none
fi
PRINCIPAL_ID="$(capture "<app-principal-id>" az containerapp show -g "$RESOURCE_GROUP" -n "$APP_NAME" \
  --query identity.principalId -o tsv)"
[[ -n "$PRINCIPAL_ID" ]] || die "the container app has no system-assigned identity"
FQDN="$(capture "${APP_NAME}.<environment-domain>.${LOCATION}.azurecontainerapps.io" \
  az containerapp show -g "$RESOURCE_GROUP" -n "$APP_NAME" --query properties.configuration.ingress.fqdn -o tsv)"

say "the app's identity may read Key Vault secrets (Key Vault Secrets User)"
ensure_role "$PRINCIPAL_ID" ServicePrincipal "Key Vault Secrets User" "$KEY_VAULT_ID"
if [[ "$DRY_RUN" != 1 ]]; then
  note "waiting ${RBAC_WAIT_S} s for the role assignment to propagate"
  sleep "$RBAC_WAIT_S"
fi

# ---- step 2 of 2: the full definition ---------------------------------------------------------------
# Probes and volumes can only be set through a YAML definition, so the final state of the app is one
# reviewable file. Each `secretRef` below is the YAML form of `secretref:` in `--env-vars`: the value
# is a Container Apps secret that is itself a Key Vault reference read with the system identity.
APP_YAML="${WORK_DIR}/containerapp.yaml"

secret_entries() {
  local name names=("$KV_COSMOS_KEY" "$KV_BLOB_CONNECTION" "$KV_API_KEYS")
  [[ "$REDIS_MODE" == managed ]] && names+=("$KV_REDIS_URL")
  [[ "$LIVE_LLM" == true ]] && names+=("$KV_ANTHROPIC_KEY")
  for name in "${names[@]}"; do
    printf '      - name: %s\n        keyVaultUrl: %s/secrets/%s\n        identity: system\n' \
      "$name" "$KEY_VAULT_URI" "$name"
  done
}

env_entry() { printf '          - name: %s\n            value: "%s"\n' "$1" "$2"; }
env_secret() { printf '          - name: %s\n            secretRef: %s\n' "$1" "$2"; }

env_entries() {
  env_entry HCGRAPH_ENV prod
  env_entry HCGRAPH_MOCK_LLM "$MOCK_LLM"
  env_entry HCGRAPH_DEMO_MODE false
  env_entry HCGRAPH_KILL_SWITCH false
  env_entry HCGRAPH_LOG_LEVEL INFO
  env_entry HCGRAPH_LOG_JSON true
  env_entry HCGRAPH_GIT_SHA "$IMAGE_TAG"
  env_entry HCGRAPH_WEB_ORIGIN "https://${FQDN}"
  env_entry HCGRAPH_VAR_DIR /app/var
  env_entry HCGRAPH_API_KEYS_FILE /app/secrets/api_keys.yaml
  env_entry HCGRAPH_STORAGE_BACKEND azure
  env_entry HCGRAPH_GRAPH_BACKEND snapshot
  env_entry HCGRAPH_COSMOS_ENDPOINT "$COSMOS_ENDPOINT"
  env_entry HCGRAPH_COSMOS_DATABASE "$COSMOS_DATABASE"
  env_entry HCGRAPH_COSMOS_CONTAINER_GRAPH "$COSMOS_CONTAINER"
  # Traces and incidents in one Cosmos container every replica writes to (created on first use).
  env_entry HCGRAPH_TELEMETRY_SINK cosmos
  env_entry HCGRAPH_COSMOS_CONTAINER_TELEMETRY telemetry
  env_entry HCGRAPH_EMBEDDING_DIM "$EMBEDDING_DIM"
  env_secret HCGRAPH_COSMOS_KEY "$KV_COSMOS_KEY"
  env_entry HCGRAPH_BLOB_CONTAINER_RAW "$BLOB_CONTAINER_RAW"
  env_entry HCGRAPH_BLOB_CONTAINER_SNAPSHOTS "$BLOB_CONTAINER_SNAPSHOTS"
  env_secret HCGRAPH_BLOB_CONNECTION_STRING "$KV_BLOB_CONNECTION"
  if [[ "$REDIS_MODE" == managed ]]; then
    env_secret HCGRAPH_REDIS_URL "$KV_REDIS_URL"
  fi
  env_entry HCGRAPH_LLM_PRIMARY_MODEL "$LLM_PRIMARY_MODEL"
  env_entry HCGRAPH_LLM_FALLBACK_MODEL "$LLM_FALLBACK_MODEL"
  env_entry HCGRAPH_LLM_GUARD_MODEL "$LLM_FALLBACK_MODEL"
  env_entry HCGRAPH_LLM_BUDGET_USD_PER_HOUR "$LLM_BUDGET_USD_PER_HOUR"
  if [[ "$LIVE_LLM" == true ]]; then
    env_secret HCGRAPH_ANTHROPIC_API_KEY "$KV_ANTHROPIC_KEY"
  fi
}

{
  cat <<EOF
# Rendered by infra/azure/deploy.sh. Applied with: az containerapp update --yaml
location: ${LOCATION}
identity:
  type: SystemAssigned
properties:
  managedEnvironmentId: ${ENV_ID}
  configuration:
    activeRevisionsMode: Single
    ingress:
      external: true
      targetPort: ${TARGET_PORT}
      transport: auto
      allowInsecure: false
    registries:
      - server: ${ACR_SERVER}
        identity: system
    secrets:
EOF
  secret_entries
  cat <<EOF
  template:
    containers:
      - name: hcgraph
        image: ${IMAGE}
        resources:
          cpu: ${CPU}
          memory: ${MEMORY}
        env:
EOF
  env_entries
  cat <<EOF
        probes:
          - type: Startup
            httpGet:
              path: /healthz
              port: ${TARGET_PORT}
            initialDelaySeconds: 10
            periodSeconds: 10
            timeoutSeconds: 5
            failureThreshold: 10
          - type: Liveness
            httpGet:
              path: /healthz
              port: ${TARGET_PORT}
            periodSeconds: 15
            timeoutSeconds: 5
            failureThreshold: 3
          - type: Readiness
            httpGet:
              path: /readyz
              port: ${TARGET_PORT}
            periodSeconds: 10
            timeoutSeconds: 5
            failureThreshold: 3
        volumeMounts:
          - volumeName: api-keys
            mountPath: /app/secrets
          - volumeName: var
            mountPath: /app/var
    volumes:
      - name: api-keys
        storageType: Secret
        secrets:
          - secretRef: ${KV_API_KEYS}
            path: api_keys.yaml
      - name: var
        storageType: EmptyDir
    scale:
      minReplicas: ${MIN_REPLICAS}
      maxReplicas: ${MAX_REPLICAS}
      rules:
        - name: http-concurrency
          http:
            metadata:
              concurrentRequests: "${HTTP_CONCURRENCY}"
EOF
} >"$APP_YAML"

say "container app ${APP_NAME}, step 2 of 2: Azure backends, Key Vault secrets, probes, scale rule"
if [[ "$DRY_RUN" == 1 ]]; then
  note "definition that would be applied:"
  sed 's/^/      /' "$APP_YAML"
fi
run az containerapp update -g "$RESOURCE_GROUP" -n "$APP_NAME" --yaml "$APP_YAML" -o none

say "verify"
if [[ "$DRY_RUN" == 1 ]]; then
  run curl -fsS "https://${FQDN}/healthz"
  run curl -fsS "https://${FQDN}/readyz"
else
  app_ready() { curl -fsS -o /dev/null "https://${FQDN}/readyz"; }
  retry 18 10 app_ready ||
    die "the app did not become ready; see docs/DEPLOY_AZURE.md, 'When something fails'"
  note "ready: https://${FQDN}"
fi
cat <<EOF

    App:      https://${FQDN}
    API docs: https://${FQDN}/api/v1/docs
    Next:     seed Cosmos DB and Blob Storage from the recorded answers (no model cost) and restart
              the revision: docs/DEPLOY_AZURE.md, step 6. Until then the app serves the graph
              snapshot bundled in the image.
EOF
