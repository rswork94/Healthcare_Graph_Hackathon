# infra/azure

Scripts that deploy hcgraph to Azure Container Apps and remove it again. **They are written, not run**: nothing in this repository has been deployed, and nothing was created in Azure while it was built. The full guide (order of steps, settings mapping, costs, verification) is [docs/DEPLOY_AZURE.md](../../docs/DEPLOY_AZURE.md).

| File | What it does |
|---|---|
| `deploy.sh` | Creates or updates every resource and the Container App. `--dry-run` prints every command and runs none. `--live` turns on Claude (needs the Key Vault secret `anthropic-api-key`, which you add yourself). `--skip-image` reuses an image already in the registry. |
| `teardown.sh` | Deletes the resource group, after you type its name. `--dry-run`, `--yes`, `--purge-key-vault`, `--no-wait`. |
| `lib.sh` | Parameters with defaults, and the helpers both scripts share (dry run, retries, name checks). Sourced, never executed. |

## Parameters

Every name and the region are environment variables with a default in `lib.sh`, so `deploy.sh` and `teardown.sh` always agree. The ones you are most likely to set:

| Variable | Default | Notes |
|---|---|---|
| `SUBSCRIPTION` | the az CLI's current one | |
| `LOCATION` | `eastus2` | Must offer Container Apps, Cosmos DB vector search and Azure Managed Redis |
| `PREFIX`, `SUFFIX` | `hcgraph`, a 6-digit checksum | The suffix makes the global names (registry, Cosmos DB, storage, Redis, Key Vault) unique |
| `RESOURCE_GROUP` | `rg-${PREFIX}` | Teardown deletes this group |
| `BUILD_MODE` | `local` | `local`: `docker buildx --platform linux/amd64 --push` on your machine. `acr`: ACR Tasks builds it in Azure, no local Docker |
| `IMAGE_TAG` | short git SHA | Also baked into the image as `HCGRAPH_GIT_SHA` |
| `REDIS_MODE` | `managed` | `managed`: Azure Managed Redis with RediSearch. `none`: in-process caches per replica |
| `MIN_REPLICAS`, `MAX_REPLICAS`, `HTTP_CONCURRENCY` | 1, 3, 40 | HTTP scale rule |
| `CPU`, `MEMORY` | 2.0, 4Gi | Per replica |
| `LLM_BUDGET_USD_PER_HOUR` | 1 | Per replica; the worst case is `MAX_REPLICAS` times this |
| `API_KEYS_FILE` | `var/deploy/api_keys.yaml` | Hashed key registry from `hcgraph key create`; git-ignored, never in the image |

## Rules these scripts keep

- No secret is printed, passed on a command line, or written outside a private temporary directory that is removed on exit. Azure-generated keys go straight into Key Vault; the app reads them through Key Vault references with its system-assigned identity.
- The scripts never read `.env` and never handle the Anthropic key.
- The image is built from an allow-list `.dockerignore`: `.env`, `var/`, `.venv`, `node_modules` and caches never enter the build context.
- No Docker image, cache or volume is pruned.

Checks run on these files while they were written: `bash -n`, `shellcheck -x` (clean), and the rendered Container App definition parsed as YAML with every environment variable matched against `hcgraph.config.Settings`.
