#!/usr/bin/env bash
# Remove everything infra/azure/deploy.sh created, by deleting its resource group.
#
# WRITTEN, NOT RUN. Deleting the group deletes the Container App, the registry and its images,
# Cosmos DB with the graph, the storage account with the raw documents and snapshots, Redis, the
# Log Analytics workspace with the logs, and Key Vault (soft-deleted for 7 days; --purge-key-vault
# removes it for good so its name can be reused). None of this can be undone.
#
# The names come from infra/azure/lib.sh, so run it with the same SUBSCRIPTION, PREFIX, SUFFIX,
# LOCATION and RESOURCE_GROUP values that deploy.sh used. --dry-run prints the commands only.
# Local files are not touched: var/deploy/api_keys.yaml stays where it is.
set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
# shellcheck source=SCRIPTDIR/lib.sh
source "${SCRIPT_DIR}/lib.sh"

ASSUME_YES=0
PURGE_KEY_VAULT=0
NO_WAIT=0

usage() {
  cat <<'EOF'
Usage: infra/azure/teardown.sh [--dry-run] [--yes] [--purge-key-vault] [--no-wait] [--help]

  --dry-run          print the commands, run none
  --yes              do not ask for the resource group name before deleting
  --purge-key-vault  also purge the soft-deleted Key Vault (permanent; frees its name)
  --no-wait          return as soon as Azure accepts the deletion (cannot be combined with
                     --purge-key-vault, which needs the deletion to have finished)
  --help             this text
EOF
}

while (($#)); do
  case "$1" in
    --dry-run) DRY_RUN=1 ;;
    --yes) ASSUME_YES=1 ;;
    --purge-key-vault) PURGE_KEY_VAULT=1 ;;
    --no-wait) NO_WAIT=1 ;;
    -h | --help) usage; exit 0 ;;
    *) usage >&2; die "unknown argument: $1" ;;
  esac
  shift
done

if [[ "$PURGE_KEY_VAULT" == 1 && "$NO_WAIT" == 1 ]]; then
  die "--purge-key-vault needs the group deletion to finish; drop --no-wait"
fi
check_names

say "hcgraph teardown$([[ "$DRY_RUN" == 1 ]] && printf ' (dry run: nothing is executed)')"
print_parameters

if [[ "$DRY_RUN" != 1 ]]; then
  command -v az >/dev/null || die "the az CLI is required"
  az account show -o none 2>/dev/null || die "run 'az login' first"
fi
use_subscription

if ! exists az group show --name "$RESOURCE_GROUP"; then
  if [[ "$DRY_RUN" != 1 ]]; then
    note "resource group ${RESOURCE_GROUP} does not exist; nothing to delete"
    exit 0
  fi
fi

if [[ "$DRY_RUN" != 1 ]]; then
  say "resources in ${RESOURCE_GROUP} that will be deleted"
  az resource list --resource-group "$RESOURCE_GROUP" --query '[].{name:name, type:type}' -o table
fi

if [[ "$DRY_RUN" != 1 && "$ASSUME_YES" != 1 ]]; then
  printf '\nThis permanently deletes every resource above, including the data in Cosmos DB and Blob Storage.\n'
  printf 'Type the resource group name to confirm: '
  IFS= read -r answer
  [[ "$answer" == "$RESOURCE_GROUP" ]] || die "confirmation did not match; nothing was deleted"
fi

say "deleting resource group ${RESOURCE_GROUP}"
delete_args=(az group delete --name "$RESOURCE_GROUP" --yes)
[[ "$NO_WAIT" == 1 ]] && delete_args+=(--no-wait)
run "${delete_args[@]}"

if [[ "$PURGE_KEY_VAULT" == 1 ]]; then
  say "purging the soft-deleted Key Vault ${KEY_VAULT}"
  run az keyvault purge --name "$KEY_VAULT" --location "$LOCATION"
else
  note "Key Vault ${KEY_VAULT} stays soft-deleted for 7 days; its name cannot be reused until then"
  note "(run again with --purge-key-vault, or: az keyvault purge --name ${KEY_VAULT} --location ${LOCATION})"
fi

say "done"
note "local files are untouched; delete ${API_KEYS_FILE} yourself if those keys should not be reused"
