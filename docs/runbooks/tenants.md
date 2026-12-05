# Tenant onboarding, export and offboarding

## Onboard

```bash
uv run hcgraph tenant create hosp_gamma --name "Gamma General" \
  --budget 10 --quota 20000 --rate-limit 300 --roles viewer,operator
```

Registers the tenant (`var/tenants/registry.yaml`) and prints its first keys
once (only hashes are stored). The running server re-reads the registry and the
key file, so no restart is needed. A budget of 0 means extractive answers only.
Then put the hospital's documents under `data/raw/hosp_gamma/`, run
`make ingest-estimate` (no cost) to see what extraction would cost, and
`make ingest`, which prints its estimate before it calls the model.

## Export (access or portability request)

```bash
uv run hcgraph tenant export hosp_gamma            # var/exports/hosp_gamma-<time>.tar.gz
```

One archive with a checksummed manifest: the tenant's graph partitions (store
and serving snapshot), its traces (scrubbed questions and IDs), feedback,
metering, key metadata (never hashes), its registry entry and the audit entries
about it. Exports are deleted after `HCGRAPH_RETENTION_EXPORTS_DAYS` (30).

## Offboard and purge

Stop the server first (the running server holds the tenant's partition and
usage counters in memory and would write the counters back).

```bash
uv run hcgraph tenant purge hosp_gamma --confirm hosp_gamma
```

Takes an export first (skip with `--no-export`), revokes every key of the
tenant, deletes its graph partitions, removes its trace and feedback rows,
forgets its metering and marks it offboarded in the registry. It refuses the
`shared` library. The audit log is not rewritten (it is an append-only chain of
IDs); the purge itself is recorded there. Backups taken before the purge still
hold the tenant's data until they age out (`HCGRAPH_BACKUP_KEEP`); delete them
explicitly if the request requires it.
