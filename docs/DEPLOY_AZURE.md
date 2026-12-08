# Deploying hcgraph to Azure

> **Status: written, not run.** These scripts and this guide have not been executed. Nothing has been created in Azure, no image has been built on the development laptop, and nothing has been pushed. The project runs locally on files (`HCGRAPH_STORAGE_BACKEND=local`) and the in-process cache; Azure is the target for a later deployment that the owner decides on. Section 11 lists exactly what was and was not checked.

The scripts are in [`infra/azure/`](../infra/azure/README.md):

| File | Role |
|---|---|
| `infra/azure/deploy.sh` | Creates or updates every resource and the Container App. Safe to re-run. `--dry-run` prints every command and runs none. |
| `infra/azure/teardown.sh` | Deletes the resource group after you type its name. |
| `infra/azure/lib.sh` | Names, region, sizes and helpers shared by both scripts. |
| `Dockerfile`, `.dockerignore` | The image: Python 3.12, the built web UI, the bundled graph snapshot, the bge embedding model and tokenizers baked in, non-root user `10001`. |

## 1. What gets created

```mermaid
flowchart LR
  user([Browser or API client]) -- HTTPS --> ingress
  subgraph rg["Resource group rg-hcgraph"]
    subgraph cae["Container Apps environment cae-hcgraph"]
      ingress[External ingress] --> app["Container App hcgraph<br/>1 to 3 replicas, 2 vCPU / 4 GiB<br/>system-assigned identity"]
    end
    acr[(Container Registry<br/>Basic, admin off)]
    kv[(Key Vault<br/>RBAC)]
    cosmos[(Cosmos DB for NoSQL<br/>serverless, vector search<br/>db hcgraph / container kg)]
    blob[(Storage account<br/>raw-docs, graph-snapshots)]
    redis[(Azure Managed Redis<br/>Balanced_B0 + RediSearch)]
    law[(Log Analytics)]
  end
  app -- AcrPull, managed identity --> acr
  app -- Key Vault Secrets User --> kv
  app -- key from Key Vault --> cosmos
  app -- connection string from Key Vault --> blob
  app -- rediss:// URL from Key Vault --> redis
  cae -- stdout JSON logs --> law
  app -. live mode only .-> claude[Anthropic API<br/>claude-opus-5-5, fallback claude-sonnet-5-5]
```

| Resource | Default name (`lib.sh`) | Settings it feeds |
|---|---|---|
| Resource group | `rg-hcgraph` | |
| Log Analytics workspace | `log-hcgraph` | Container Apps sends stdout there; the app logs JSON (`HCGRAPH_LOG_JSON=true`) |
| Container Apps environment | `cae-hcgraph` | |
| Container Registry (Basic) | `hcgraphacr<suffix>` | The image `hcgraph:<git sha>` |
| Cosmos DB for NoSQL, serverless, `EnableNoSQLVectorSearch` | `hcgraph-cosmos-<suffix>` | `HCGRAPH_COSMOS_ENDPOINT`, `HCGRAPH_COSMOS_KEY`, `HCGRAPH_COSMOS_DATABASE`, `HCGRAPH_COSMOS_CONTAINER_GRAPH` |
| Storage account (StorageV2, LRS, HTTPS only, TLS 1.2, no public blobs) | `hcgraphst<suffix>` | `HCGRAPH_BLOB_CONNECTION_STRING`, `HCGRAPH_BLOB_CONTAINER_RAW`, `HCGRAPH_BLOB_CONTAINER_SNAPSHOTS` |
| Azure Managed Redis, `Balanced_B0`, RediSearch module | `hcgraph-redis-<suffix>` | `HCGRAPH_REDIS_URL` |
| Key Vault (RBAC, 7-day soft delete) | `hcgraph-kv-<suffix>` | Holds every secret above, the API key registry and (live mode) the Anthropic key |
| Container App | `hcgraph` | Everything; see section 5 |

`<suffix>` is a stable six-digit checksum of the prefix, region and local user name, so the globally unique names do not collide. Override any name with an environment variable (`PREFIX`, `SUFFIX`, `LOCATION`, `RESOURCE_GROUP`, ...).

Design choices worth knowing before you run it:

- **Cosmos DB container** is partitioned by `/hospital_tenant_id` and has three 768-dimension cosine DiskANN vector indexes (`/embedding_entity`, `/embedding_community`, `/embedding_chunk`). `deploy.sh` generates the indexing and vector policies by calling `hcgraph.storage.cosmos.indexing_policy()` and `vector_embedding_policy(768)`, the same functions `CosmosGraphStore` uses, so the container is exactly what the application would create itself.
- **Redis with RediSearch.** The semantic answer cache (L2) uses `FT.CREATE` and `FT.SEARCH` where the server has RediSearch, else Redis 8's built-in vector sets (`RedisCache` in `hcgraph.cache.backend`, `HCGRAPH_REDIS_VECTOR_BACKEND=auto`; the local runs use vector sets). Azure Cache for Redis Basic and Standard offer neither, so the script uses Azure Managed Redis with `--modules name=RediSearch`, the Enterprise clustering policy and no eviction. `REDIS_MODE=none` skips Redis entirely; each replica then keeps its own in-process cache (the same `ResilientCache` fallback the laptop uses).
- **No secret is passed on a command line or printed.** Values Azure generates (Cosmos key, storage connection string, Redis access key) go from `az` into Key Vault through a private temporary file (`umask 077`, removed on exit). The Container App reads them as Key Vault references with its system-assigned identity, and hands them to the process as secret references.
- **The app is defined in one YAML file.** Probes and volumes can only be set through YAML, so after a short bootstrap `az containerapp create` (which creates the identity and the AcrPull grant), `deploy.sh` renders the full definition and applies it with `az containerapp update --yaml`. `--dry-run` prints that file.

## 2. Prerequisites

- An Azure subscription where you are **Owner**, or **Contributor plus User Access Administrator** (the script assigns two Key Vault roles).
- `az` CLI, logged in (`az login`). The script adds the `containerapp` and `redisenterprise` extensions and registers the resource providers it needs.
- The project environment: `make install` (the script imports `hcgraph.storage.cosmos` locally to generate the Cosmos DB policies, and you need the CLI for API keys and seeding).
- `curl` and `python3`.
- To build the image: either Docker with buildx on the machine you deploy from (`BUILD_MODE=local`, the default), or nothing local at all (`BUILD_MODE=acr`, the image is built by ACR Tasks in Azure). The owner's laptop does not use Docker; use `BUILD_MODE=acr` there.
- `make ci` passes on the commit you deploy. The image tag is the short git SHA, so commit first.
- A region that offers Container Apps, Cosmos DB vector search and Azure Managed Redis. The default is `eastus2`; check availability before choosing another.

## 3. Step by step

Run every command from the repository root. Steps 0 to 2 touch nothing in Azure.

### Step 0. Read the plan

```bash
infra/azure/deploy.sh --dry-run
```

This prints the names it will use, every `az` and `docker` command in order, the generated Cosmos DB policies and the rendered Container App YAML. It calls nothing in Azure. To see the names only:

```bash
bash -c 'source infra/azure/lib.sh && print_parameters'
```

### Step 1. Choose names, region and size

Set any of these in your shell; both scripts read the same values, so export them once and keep them for teardown:

```bash
export SUBSCRIPTION=<subscription id>     # empty: the az CLI's current subscription
export LOCATION=eastus2
export PREFIX=hcgraph                     # SUFFIX defaults to a stable checksum
export RESOURCE_GROUP=rg-$PREFIX          # the default; the commands below use it
export BUILD_MODE=acr                     # no local Docker
export MIN_REPLICAS=1 MAX_REPLICAS=3      # see sections 6 and 8 before raising MAX_REPLICAS
```

All parameters and defaults are in [`infra/azure/README.md`](../infra/azure/README.md).

### Step 2. Create the API keys the deployment will accept

The image contains no keys, and the deployment does not use demo keys (`HCGRAPH_DEMO_MODE=false`; `/api/v1/demo/keys` answers only in demo mode and only to a localhost client). Create a hashed key registry for Azure, separate from your local one:

```bash
export HCGRAPH_ENV_FILE= HCGRAPH_VAR_DIR=var/deploy HCGRAPH_API_KEYS_FILE=var/deploy/api_keys.yaml
uv run hcgraph key create --tenant hosp_alpha --role operator --label azure-operator
uv run hcgraph key create --tenant hosp_alpha --role viewer   --label azure-alpha-viewer
uv run hcgraph key create --tenant hosp_beta  --role viewer   --label azure-beta-viewer
```

Each key is printed once and only its SHA-256 hash is written to `var/deploy/api_keys.yaml` (git-ignored, mode 0600). Keep the printed keys in your password manager. `deploy.sh` stores the registry file (hashes only) in Key Vault as `api-keys-yaml`, and the Container App mounts it read-only at `/app/secrets/api_keys.yaml`. If the file does not exist, an empty registry is stored and only `/healthz` and `/readyz` answer until you add keys and re-run.

Roles and what they may do are in [SECURITY.md](SECURITY.md#roles-and-scopes). The `key.created` audit entries go to `var/deploy/audit/audit.jsonl` on your machine.

### Step 3. The Anthropic key (live mode only)

Skip this for a mock-mode deployment (the default: rule-based answers, no key, no model spend). For live answers:

- Use a **dedicated key** for this deployment, created in the Anthropic console with its own spend limit. Never reuse the key in your local `.env`, and never copy a value out of `.env`.
- The Key Vault exists after the first run of step 4 (a mock-mode deployment). Then store the key yourself; the scripts never handle it. Either use the Azure portal (Key Vault, Secrets, Generate/Import, name `anthropic-api-key`), or the CLI with the value read from the terminal into a private file:

  ```bash
  KEY_VAULT=$(bash -c 'source infra/azure/lib.sh && printf %s "$KEY_VAULT"')
  (
    umask 077
    f=$(mktemp)
    trap 'rm -f "$f"' EXIT
    printf 'Anthropic API key (input hidden): '
    IFS= read -rs k && printf '%s' "$k" >"$f" && unset k && echo
    az keyvault secret set --vault-name "$KEY_VAULT" --name anthropic-api-key \
      --file "$f" --encoding utf-8 -o none
  )
  ```

- Then follow step 7.

### Step 4. Deploy (mock mode)

```bash
infra/azure/deploy.sh
```

What it does, in order (each step skips resources that already exist):

1. Checks the tools and your `az login`, sets the subscription, registers the providers (`Microsoft.App`, `Microsoft.OperationalInsights`, `Microsoft.ContainerRegistry`, `Microsoft.DocumentDB`, `Microsoft.Storage`, `Microsoft.Cache`, `Microsoft.KeyVault`) and adds the CLI extensions.
2. Resource group, Log Analytics workspace (30-day retention), container registry (Basic, admin user off).
3. The image `hcgraph:<git sha>`: `docker buildx build --platform linux/amd64 --push` (`BUILD_MODE=local`) or `az acr build` (`BUILD_MODE=acr`). The build bakes the embedding model and tokenizers into the image (`hcgraph warmup`) so replicas start without downloading anything.
4. Cosmos DB account (serverless, vector search), database `hcgraph`, container `kg` with the generated policies.
5. Storage account. The two Blob containers are created by the app on first write.
6. Azure Managed Redis (unless `REDIS_MODE=none`).
7. Key Vault, the Key Vault Secrets Officer role for you, then the secrets: `cosmos-key`, `blob-connection-string`, `redis-url` (`rediss://:<url-encoded key>@<host>:<port>/0`, TLS) and `api-keys-yaml`.
8. Container Apps environment wired to Log Analytics.
9. Bootstrap Container App: system-assigned identity, image pulled with that identity (`--registry-identity system` grants AcrPull), external HTTPS ingress on port 8100. This revision runs the image as built: mock mode, bundled graph, local backend.
10. Key Vault Secrets User for the app's identity, then a wait (`RBAC_WAIT_S`, 60 s) for the role to propagate.
11. The full definition through `az containerapp update --yaml`: Azure backends, Key Vault secret references, the key registry as a secret volume, an `EmptyDir` volume at `/app/var`, the probes (startup and liveness on `/healthz`, readiness on `/readyz`) and the HTTP-concurrency scale rule.
12. Polls `https://<fqdn>/readyz` for up to three minutes and prints the URL.

A first deployment takes roughly 15 to 30 minutes; Cosmos DB and Azure Managed Redis are the slow ones.

### Step 5. Verify

```bash
APP=https://<fqdn printed by deploy.sh>
KEY=<an operator key from step 2>      # better: read it from your password manager into the variable

curl -fsS "$APP/healthz"                                   # {"status":"ok"}
curl -fsS "$APP/readyz"                                    # {"ready":true,"kill_switch":false,"checks":{...},...}
curl -fsS -H "X-API-Key: $KEY" "$APP/api/v1/whoami"        # your key id, tenant and role
curl -fsS -H "X-API-Key: $KEY" "$APP/api/v1/info"          # versions, models, mock_llm, storage_backend "azure"
curl -fsS -H "X-API-Key: $KEY" -H 'Content-Type: application/json' \
  -d '{"query": "Which drug must be tried before dapagliflozin on our formulary?"}' \
  "$APP/api/v1/query"
```

Check in `/api/v1/info`: `git_sha` is the tag you deployed, `storage_backend` is `azure`, `mock_llm` is `true` (until step 7), `primary_model` is `claude-opus-5-5` and `fallback_model` is `claude-sonnet-5-5`.

Then check the negative cases:

```bash
curl -s -o /dev/null -w '%{http_code}\n' "$APP/api/v1/whoami"                          # 401, no key
curl -s -o /dev/null -w '%{http_code}\n' -H "X-API-Key: <viewer key>" "$APP/api/v1/audit"  # 403, audited
curl -s -o /dev/null -w '%{http_code}\n' "$APP/metrics"                                # 200: see below
```

`/readyz` answers 503 until the replica has loaded the embedding model and both hospitals' graphs and its model client is ready, and while it drains; its `checks` say which one is missing. `/metrics` needs no key and the `prometheus_metrics` flag is on in the image, so with the external ingress it is reachable from the internet. It holds service-wide aggregates only (no tenant labels, key IDs or query text), but if nothing scrapes it, set `prometheus_metrics: false` in `config/flags.yaml` before building the image.

The web console is served by the same app at `https://<fqdn>/`. It shows a key prompt (there are no demo keys in Azure); a pasted key stays in the browser's memory and is not stored.

Logs:

```bash
az containerapp logs show -g "$RESOURCE_GROUP" -n hcgraph --follow     # live stdout
az containerapp revision list -g "$RESOURCE_GROUP" -n hcgraph -o table
```

Log lines carry IDs and hashes, never query text; the redaction filter in `hcgraph.logsetup` is a second line of defence.

### Step 6. Seed Cosmos DB and Blob Storage, then restart

Until this step the app serves the graph snapshot bundled in the image (`data/snapshot`): `load_partition` tries the graph store first, finds it empty, and falls back to the bundled files. Seeding writes the same graph into Cosmos DB and the raw documents and snapshots into Blob Storage, from the recorded extraction answers, with **no model call and no cost**. It runs on your machine against the Azure resources.

`make ingest-replay` cannot be used here: it forces `HCGRAPH_STORAGE_BACKEND=local`. Run the CLI directly with the Azure settings in your environment only for this command. Read the two secrets from Key Vault into variables without printing them:

```bash
eval "$(bash -c 'source infra/azure/lib.sh
  printf "RESOURCE_GROUP=%q COSMOS_ACCOUNT=%q KEY_VAULT=%q\n" "$RESOURCE_GROUP" "$COSMOS_ACCOUNT" "$KEY_VAULT"')"
export HCGRAPH_COSMOS_ENDPOINT=$(az cosmosdb show -n "$COSMOS_ACCOUNT" -g "$RESOURCE_GROUP" --query documentEndpoint -o tsv)
export HCGRAPH_COSMOS_KEY=$(az keyvault secret show --vault-name "$KEY_VAULT" -n cosmos-key --query value -o tsv)
export HCGRAPH_BLOB_CONNECTION_STRING=$(az keyvault secret show --vault-name "$KEY_VAULT" -n blob-connection-string --query value -o tsv)

HCGRAPH_ENV_FILE= HCGRAPH_MOCK_LLM=true HCGRAPH_STORAGE_BACKEND=azure HCGRAPH_VAR_DIR=var/azure-seed \
  uv run hcgraph ingest --source data/raw --extractor replay \
    --gold tests/eval/gold/gold_triples.json --canaries tests/eval/gold/canaries.json

unset HCGRAPH_COSMOS_KEY HCGRAPH_BLOB_CONNECTION_STRING
```

Notes:

- Your user needs the Key Vault Secrets Officer role (step 4 assigned it) to read those two secrets.
- `--extractor replay` builds no model client and uses only `data/cache/extraction.jsonl`. If a chunk has no recorded answer (the corpus, chunker or prompt changed since the answers were recorded), the run stops before the graph is written rather than calling a model. It ends with the canary and PHI audit and appends `ingest.completed` to the audit log in `var/azure-seed`.
- A separate `HCGRAPH_VAR_DIR` keeps this run's checkpoints away from your local `var/` (never run two ingests on the same `var/` directory).

Then restart the revision so each replica reloads its partitions from Cosmos DB:

```bash
REV=$(az containerapp revision list -g "$RESOURCE_GROUP" -n hcgraph --query "[?properties.active].name | [0]" -o tsv)
az containerapp revision restart -g "$RESOURCE_GROUP" -n hcgraph --revision "$REV"
```

Verify with `GET /api/v1/telemetry/summary` (a key with `telemetry:read`: auditor, curator, operator or admin): under `engine.graph`, each tenant's `source` must now be `store` (or `version registry`, once a snapshot has been rebuilt from the registry) rather than `bundled`, and `graph_version` matches the ingest run. The version registry lives in `/app/var/versions` on the `EmptyDir` volume, so each restarted replica registers what it loads from Cosmos DB as the active version; see section 6.

### Step 7. Turn on live answers (optional, costs money)

After step 3 has stored `anthropic-api-key`:

```bash
LLM_BUDGET_USD_PER_HOUR=1 infra/azure/deploy.sh --live --skip-image
```

`--live` checks that the secret exists (it does not read the value), sets `HCGRAPH_MOCK_LLM=false` and adds `HCGRAPH_ANTHROPIC_API_KEY` as a secret reference. `--skip-image` reuses the image already in the registry. `HCGRAPH_ENV=prod` with live mode refuses to start without the key (a validator in `hcgraph.config.Settings`), so a missing secret shows up as a failed revision rather than as silent mock answers.

Spend controls, all in the code:

- `HCGRAPH_LLM_BUDGET_USD_PER_HOUR` (default here: 1) is the hourly cap the admission check enforces before every live call, using the spend ledger in `/app/var/spend_ledger.jsonl`. **The ledger is per replica and starts empty when a replica starts**, so the worst case is `MAX_REPLICAS` times the cap, plus whatever replicas that restart within the hour spend again.
- `HCGRAPH_LLM_ADMISSION_RATE_PER_S` and `HCGRAPH_LLM_ADMISSION_BURST` (defaults 2 and 6) bound the call rate per replica.
- `HCGRAPH_TENANT_BUDGET_USD_PER_DAY` (default 25) caps each hospital's model spend per UTC day; past it that hospital gets extractive answers until midnight UTC. The meter is in `/app/var/metering/usage.json`, so this budget is per replica too and starts again when a replica's volume is new.
- When a call is refused, the answer is extractive (quoted evidence, no model) and is labelled as such.
- Set a spend limit on the Anthropic key itself as the outer bound.

To go back to mock mode, run `infra/azure/deploy.sh --skip-image` without `--live`.

## 4. Day-two operations

| Task | How |
|---|---|
| Deploy a new commit | Commit, then `infra/azure/deploy.sh` (the tag is the new short SHA). `activeRevisionsMode: Single` replaces the old revision once the new one is ready. |
| Roll back | `IMAGE_TAG=<previous sha> infra/azure/deploy.sh --skip-image`. The registry keeps earlier tags. |
| Add, revoke or rotate an API key | With the same three variables as step 2: `uv run hcgraph key create ...`, `uv run hcgraph key revoke <key id>` or `uv run hcgraph key rotate <key id>`. Then `infra/azure/deploy.sh --skip-image` to store the new registry and restart the revision as in step 6. The server reads the registry file again whenever the file changes, so a revoked key stops working as soon as a replica's mounted copy is updated; Container Apps refreshes Key Vault references periodically rather than instantly, and the restart makes sure every replica has the new registry. Confirm with `curl -H "X-API-Key: <revoked key>" $APP/api/v1/whoami`, which must return 401. |
| Stop serving answers now | `az containerapp update -g "$RESOURCE_GROUP" -n hcgraph --set-env-vars HCGRAPH_KILL_SWITCH=true`. Every `/api/v1` endpoint returns 503; the probes keep answering. Re-run `deploy.sh --skip-image` to turn it off again. |
| Scale | `MIN_REPLICAS`, `MAX_REPLICAS`, `HTTP_CONCURRENCY`, then `deploy.sh --skip-image`. Read sections 6 and 8 first. |
| Re-seed after a corpus change | Commit the new `data/cache/extraction.jsonl` and `data/snapshot`, deploy the new image, then step 6 again (add `--force` to rebuild a graph version that is already stored). |

## 5. Settings mapping: laptop versus Azure

Every setting is an `HCGRAPH_` environment variable read by `hcgraph.config.Settings`. In the image `HCGRAPH_ENV_FILE` is empty, so no dotenv file is ever read.

| Concern | Laptop (`uv run hcgraph serve`, files) | Azure (set by `deploy.sh`) | Where the value comes from |
|---|---|---|---|
| Environment | `HCGRAPH_ENV=dev` | `HCGRAPH_ENV=prod` | literal |
| Model mode | `HCGRAPH_MOCK_LLM=true` unless you opt in | `true`; `false` with `--live` | flag |
| Anthropic key | `.env` (never copied) | `HCGRAPH_ANTHROPIC_API_KEY` | Key Vault `anthropic-api-key` (live only) |
| Models | `claude-opus-5-5`, fallback `claude-sonnet-5-5`, guard `claude-sonnet-5-5` | same: `HCGRAPH_LLM_PRIMARY_MODEL`, `HCGRAPH_LLM_FALLBACK_MODEL`, `HCGRAPH_LLM_GUARD_MODEL` | `lib.sh` |
| Spend cap | `HCGRAPH_LLM_BUDGET_USD_PER_HOUR=5` (default) | `1` per replica | `LLM_BUDGET_USD_PER_HOUR` |
| Storage backend | `HCGRAPH_STORAGE_BACKEND=local`: `data/processed/graph`, `data/processed/blob` | `azure` | literal |
| Graph store | `LocalGraphStore` (JSON files) | `CosmosGraphStore`: `HCGRAPH_COSMOS_ENDPOINT`, `HCGRAPH_COSMOS_DATABASE=hcgraph`, `HCGRAPH_COSMOS_CONTAINER_GRAPH=kg`, `HCGRAPH_COSMOS_KEY` | endpoint from `az cosmosdb show`; key from Key Vault `cosmos-key` |
| Vector dimension | `HCGRAPH_EMBEDDING_DIM=768` | same, and the Cosmos DB vector policy is generated with it | `EMBEDDING_DIM` |
| Blob store | `LocalBlobStore` (`data/processed/blob`) | `AzureBlobStore`: `HCGRAPH_BLOB_CONNECTION_STRING`, `HCGRAPH_BLOB_CONTAINER_RAW=raw-docs`, `HCGRAPH_BLOB_CONTAINER_SNAPSHOTS=graph-snapshots` | Key Vault `blob-connection-string` |
| Answer, embedding and subgraph caches | no `HCGRAPH_REDIS_URL`: in-process (behind the same cache breaker) | `HCGRAPH_REDIS_URL=rediss://...` (Redis first with a 150 ms timeout; a failed call is served in-process, and once the cache breaker opens Redis is skipped until a trial call succeeds) | Key Vault `redis-url`; unset with `REDIS_MODE=none` |
| Traversal | `HCGRAPH_GRAPH_BACKEND=snapshot` (in memory) | same; `store` point-reads adjacency from Cosmos DB on every traversal (measured in [DECISIONS.md](DECISIONS.md)) | literal |
| Traces and incidents | `HCGRAPH_TELEMETRY_SINK=local`: files under `var/telemetry` | `cosmos`: container `HCGRAPH_COSMOS_CONTAINER_TELEMETRY=telemetry` in the same account, partition key `/hospital_tenant_id`, `HCGRAPH_TELEMETRY_TTL_DAYS=30`; shared by every replica | literal |
| Serving snapshot | graph store, else bundled `data/snapshot` | Cosmos DB, else bundled `/app/data/snapshot` | the image |
| API keys | `config/api_keys.yaml` (git-ignored) | `HCGRAPH_API_KEYS_FILE=/app/secrets/api_keys.yaml` (secret volume) | Key Vault `api-keys-yaml`, from `var/deploy/api_keys.yaml` |
| Demo keys | `HCGRAPH_DEMO_MODE=true` for the local demo (keys served to localhost only) | `false` | literal |
| CORS origin | `HCGRAPH_WEB_ORIGIN=http://127.0.0.1:5174` | `https://<fqdn>` (the UI is served by the app itself) | ingress FQDN |
| Bind address and port | `127.0.0.1:8100` | `HCGRAPH_API_HOST=0.0.0.0`, `HCGRAPH_API_PORT=8100` | Dockerfile |
| Writable state | `var/` | `HCGRAPH_VAR_DIR=/app/var` (EmptyDir, lost on restart) | Dockerfile and YAML |
| Model and tokenizer caches | `.cache/fastembed`, `.cache/tiktoken` | `HCGRAPH_EMBEDDING_CACHE_DIR=/app/.cache/fastembed`, `HCGRAPH_TIKTOKEN_CACHE_DIR=/app/.cache/tiktoken`, baked into the image, `HF_HUB_OFFLINE=1` | Dockerfile |
| Logs | text on stderr | `HCGRAPH_LOG_JSON=true`, `HCGRAPH_LOG_LEVEL=INFO`, to Log Analytics | YAML |
| Version shown in `/api/v1/info` | `git rev-parse` | `HCGRAPH_GIT_SHA=<image tag>` | build arg and YAML |
| Kill switch | `HCGRAPH_KILL_SWITCH=false` | same; flip it with `az containerapp update --set-env-vars` | literal |
| Request limits | defaults (`HCGRAPH_LOAD_PROFILE=standard`); local load runs set `load_test` | defaults; `load_test` is refused because `HCGRAPH_ENV=prod` | `hcgraph.config.Settings` |

Settings not listed keep their defaults in `hcgraph.config.Settings` (hop budget, token budget, timeouts, SRE thresholds, breakers, rate limits, quotas and tenant budgets, retention; the alert webhook and OpenTelemetry export stay off); `config/hyperparameters.yaml` and `config/flags.yaml` are baked into the image.

## 6. What is shared and what is per replica

With more than one replica, some state lives in each replica's process or in its `EmptyDir` volume, not in a shared store. This is the honest limit of the current code, not something the deployment can fix:

| State | Where it lives in Azure | Effect with several replicas |
|---|---|---|
| Graph, raw documents, snapshots | Cosmos DB and Blob Storage | shared |
| Answer, semantic, embedding and subgraph caches | Redis (in-process if Redis is down or `REDIS_MODE=none`) | shared while Redis is up |
| Serving snapshot | memory, loaded at start | each replica loads its own copy; restart after re-seeding |
| SRE degrade ladder and incidents | memory | each replica degrades and recovers on its own telemetry |
| Traces and telemetry (`/app/var/telemetry`) | EmptyDir | the console shows the replica that answered; lost on restart |
| Audit log (`/app/var/audit/audit.jsonl`) | EmptyDir | one hash chain per replica; **lost on restart** (see SECURITY.md) |
| Spend ledger | EmptyDir | the hourly cap is per replica and resets on restart |
| Rate-limit counters, attack flags, tenant meter (`/app/var/metering`), tenant registry (`/app/var/tenants`) | memory and EmptyDir | each replica applies the full per-key and per-tenant rates, the daily quota and the tenant budget to its own traffic; the meter resets on restart |
| Circuit breakers, load shedder, single-flight | memory | each replica protects itself; a dependency can be open on one replica and closed on another |
| Graph version registry (`/app/var/versions`), curator overrides | EmptyDir | per replica, lost on restart: a restarted replica serves what it loads from Cosmos DB; promotions and curation decisions made through the API reach only the replica that took them |
| Incident lifecycle, remediation proposals, SLO counters (`/app/var/ops`) | EmptyDir | per replica, lost on restart |
| Conversation thread memory | memory | a follow-up question routed to another replica loses its context |
| Configuration history, feedback | EmptyDir | per replica, lost on restart |
| API key registry | Key Vault secret mounted as a file, re-read when it changes | shared; restart after a change so every replica has it |

For a demonstration, `MIN_REPLICAS=1 MAX_REPLICAS=1` keeps the console, traces, audit, spend cap, request limits, budgets and graph versions coherent. Making them shared (audit and traces to Blob or Log Analytics, the ladder and ledger to Redis) is listed as future work in [ARCHITECTURE.md](ARCHITECTURE.md#known-gaps).

## 7. Costs to expect

These are **rough list-price estimates for `eastus2`, not quotes**, checked against no bill because nothing has been deployed. Prices change; confirm them with the [Azure pricing calculator](https://azure.microsoft.com/pricing/calculator/) before you deploy.

| Item | Assumption | Rough monthly cost (USD) |
|---|---|---|
| Container Apps (consumption) | 1 replica, 2 vCPU / 4 GiB, always active | about 150 (about 50 if it is mostly idle); each extra active replica about 150 more |
| Container Registry | Basic | about 5 |
| Cosmos DB | serverless; a few thousand documents, demo traffic | under 5 |
| Storage account | a few MB of documents and snapshots | under 1 |
| Azure Managed Redis | Balanced_B0, no high availability | the largest uncertain item; check the calculator. `REDIS_MODE=none` removes it |
| Log Analytics | pay as you go, 30-day retention | about 2.30 to 2.80 per GB ingested; a quiet demo writes well under 1 GB |
| Key Vault | standard operations | under 1 |
| **Claude, live mode only** | about 4,000 input and 600 output tokens per answer, times 1.5 for tool rounds and retries (the CLI's own estimate) | about 0.042 per Opus 5.5 answer and 0.021 per Sonnet 5.5 answer; capped at `LLM_BUDGET_USD_PER_HOUR` per replica |

Ways to spend less: `MIN_REPLICAS=0` (scale to zero; the first request after idle waits for a cold start while the embedding model, the guard and the snapshot load; the startup probe allows up to about two minutes), `REDIS_MODE=none`, `CPU=1.0 MEMORY=2Gi` (check the p95 latency first), and tearing the deployment down when it is not in use.

## 8. Scaling notes

- One `uvicorn` worker per replica (`hcgraph serve --workers 1`): the audit log has a single writer per process and the SRE agent runs inside the process. Scale with replicas, not workers.
- On shutdown (SIGTERM, for example when a revision is replaced or scaled in) a replica drains: `/readyz` turns 503, new queries get 503 with `Retry-After`, and in-flight queries get up to `HCGRAPH_DRAIN_TIMEOUT_S` (20 s) to finish.
- Within a replica, queries beyond `HCGRAPH_MAX_IN_FLIGHT` (1,024) in flight are shed with 503 and `Retry-After` (evaluation and batch keys earlier), and at most `HCGRAPH_LLM_MAX_CONCURRENCY` (32) model calls run at once; a question that finds the model pool full gets the extractive answer.
- The HTTP scale rule adds a replica per `HTTP_CONCURRENCY` (default 40) concurrent requests. Read section 6 before setting `MAX_REPLICAS` above 1.
- Memory: 4 GiB per replica is a starting point sized for the bge-base ONNX model, the in-memory snapshot and its HNSW indexes at this corpus size. It has not been measured in a container; check the replica's memory metric before lowering it.

## 9. Teardown

```bash
infra/azure/teardown.sh --dry-run          # what would be deleted
infra/azure/teardown.sh                    # lists the resources, asks you to type the group name
infra/azure/teardown.sh --purge-key-vault  # also purges the soft-deleted vault so its name can be reused
```

Use the same `SUBSCRIPTION`, `PREFIX`, `SUFFIX`, `LOCATION` and `RESOURCE_GROUP` values as the deployment. Deleting the group removes everything in section 1, including the Cosmos DB graph, the Blob data, the registry images and the logs; it cannot be undone. Key Vault stays soft-deleted for 7 days unless purged. Local files, including `var/deploy/api_keys.yaml`, are not touched; delete them yourself if those keys should not be reused. Revoke the dedicated Anthropic key in the Anthropic console.

## 10. When something fails

| Symptom | Likely cause and fix |
|---|---|
| `deploy.sh` stops at a name check | A global name is taken or invalid. Set `SUFFIX` (or the specific name) and re-run. |
| `az keyvault secret set` returns 403 | Your Key Vault Secrets Officer role has not propagated yet. The script retries for two minutes; re-run if it still fails. |
| The revision fails with a Key Vault reference error | The app's Key Vault Secrets User role had not propagated. Raise `RBAC_WAIT_S` and re-run with `--skip-image`. |
| `az containerapp update --yaml` rejects the file | Run `--dry-run` and read the printed YAML. The CLI's YAML schema changes between versions; update the `containerapp` extension. |
| The app never becomes ready | `curl $APP/readyz`: the `checks` name what is not ready (engine started, graph snapshot loaded, embedding model loaded, model ready, not draining). Then `az containerapp logs show ... --follow`. With `HCGRAPH_ENV=prod` and `--live`, a missing `anthropic-api-key` stops startup on purpose. |
| Clients get 429 with `Retry-After` | A per-key or per-tenant rate limit, the daily quota or the attack throttle. `GET /api/v1/security/limits` (operator) shows the refusals by scope and any flagged key. Spread traffic over more keys or raise the limit with `hcgraph key create --rate-limit`. |
| Clients get 503 with `Retry-After` | Load shedding (more than `HCGRAPH_MAX_IN_FLIGHT` queries in flight on that replica) or a drain. `GET /api/v1/dependencies` shows the shedder and the breakers. |
| Ready, but every `/api/v1` call is 401 | The key registry is empty (no `var/deploy/api_keys.yaml` at deploy time). Do step 2 and re-run with `--skip-image`, then restart. |
| Answers come from the bundled snapshot after seeding | The replica loaded its partitions before the seed. Restart the revision (step 6). |
| Redis errors in the logs, answers still served | `ResilientCache` served the calls from the in-process cache; once the cache breaker opens it skips Redis for `HCGRAPH_BREAKER_OPEN_S` (10 s), then lets one trial call through. Check `GET /api/v1/dependencies`, `az redisenterprise show` and that RediSearch is listed in the modules. |
| Many extractive answers in live mode | The hourly cap or the admission bucket refused calls, a hospital used up its daily budget, the LLM breaker is open or the model pool was full. Check `/api/v1/sre`, `/api/v1/tenants/usage`, `/api/v1/dependencies` and the spend in the traces; raise `LLM_BUDGET_USD_PER_HOUR` deliberately. |

## 11. What was deliberately not done, and what was checked

Not done, by the owner's rules (local only, no Docker in the run path, no Azure resources):

- No `az` command was run, not even `--dry-run` of `deploy.sh` or `teardown.sh`. Nothing exists in Azure.
- The image was never built or run on the development laptop. Docker Desktop there is shared with another project; nothing was pruned. The image is built by the `image` job in `.github/workflows/ci.yml` on every push to `main`: it builds, smoke-tests with a read-only root file system, writes an SBOM and scans it.
- No live model was called for this work.

Checked locally:

- `bash -n` and `shellcheck -x` on `deploy.sh`, `teardown.sh` and `lib.sh`: clean. `hadolint Dockerfile`: clean (two documented `DL3064` exceptions, which flag the path settings `HCGRAPH_TIKTOKEN_CACHE_DIR` and `HCGRAPH_API_KEYS_FILE` as if they were secrets). `actionlint` on both workflows: clean.
- The Container App YAML rendering, copied into a scratch harness with placeholder values, parsed as YAML, and every environment variable in it matched a field of `hcgraph.config.Settings` (plus `HCGRAPH_GIT_SHA`, read by `hcgraph.versioning`).
- The Cosmos DB policy generation, run against the project code.

Deliberate simplifications to revisit before real use:

- Public endpoints. There is no virtual network, no private endpoints, no Front Door or WAF and no custom domain. Cosmos DB, Storage and Redis are reachable from the internet and protected by keys.
- Keys rather than Entra ID for Cosmos DB, Blob and Redis, because the application takes a key or connection string (`CosmosGraphStore`, `AzureBlobStore`, `HCGRAPH_REDIS_URL`). The keys never leave Key Vault except into the app's environment.
- The audit log, traces, spend ledger, tenant meter and graph version registry are not durable (section 6).
- No Azure Monitor or OpenTelemetry exporter is configured: the app can send spans over OTLP (`HCGRAPH_OTEL_EXPORTER=otlp`, `HCGRAPH_OTEL_ENDPOINT`), but `deploy.sh` sets neither, and logs go to Log Analytics through stdout only.
- Rate limits, quotas and tenant budgets are enforced per replica, not across replicas (section 6).
- `/metrics` is on and needs no key, so it is reachable through the external ingress (step 5; see [SECURITY.md](SECURITY.md#unauthenticated-surface)).
