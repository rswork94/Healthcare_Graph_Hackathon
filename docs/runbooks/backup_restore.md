# backup_stale, backup and restore

## What a backup holds

`hcgraph backup create` (or `make backup`) writes
`var/backups/<backup_id>/state.tar.gz` and `manifest.json` (every file's size
and SHA-256, the archive's SHA-256, app version and git SHA):

- `data/processed/`: the stored graph and blobs (local backend);
- `data/snapshot/`: the serving graph partitions;
- `data/cache/extraction.jsonl`: the recorded model extraction answers (paid for once);
- `config/hyperparameters.yaml`, `config/flags.yaml`, `config/api_keys.yaml` (hashes only);
- `var/` except `backups/` and `cache/`: the audit log, traces, incidents, SLO
  state, incident lifecycle, remediations, metering, the tenant registry, feedback.

`.env` is never read or backed up. The newest `HCGRAPH_BACKUP_KEEP` (7) backups
are kept. On Azure the stores have their own backups (Cosmos DB continuous
backup, Blob versioning); this procedure covers the local deployment.

## Targets

RPO 1 hour (`HCGRAPH_RPO_TARGET_S`), RTO 5 minutes (`HCGRAPH_RTO_TARGET_S`).
The data a restore loses is what was written after the newest backup, so the
worst-case RPO is the backup interval: schedule `hcgraph backup create` at least
hourly (cron or launchd). `backup_stale` fires when the newest backup is older
than two hours.

## Verify

```bash
uv run hcgraph backup list
uv run hcgraph backup verify            # latest; or a backup ID
```

## Restore

1. Stop the server (`POST /ops/drain`, then stop it).
2. `uv run hcgraph backup verify <id>`: never restore an unverified backup
   (restore checks again and refuses on any mismatch).
3. `uv run hcgraph backup restore <id> --yes`. The files it replaces are moved to
   `var/backups/pre-restore-<time>/` first, so a wrong restore can be undone.
   To inspect a backup without touching anything: `--target /some/dir`.
4. `uv run hcgraph audit verify`: the audit chain must be intact.
5. Start the server; `/readyz` must report ready.

## The drill

`make backup-drill` proves the whole path on a scratch copy of the current
state (the real files are only read): back up, write more, delete everything,
verify, restore, check the audit chain and that every graph partition loads,
and measure RPO (what was lost) and RTO (verify plus restore plus checks).
It writes `docs/backup_drill.json` and fails if any check fails or the RTO
target is missed. The measured numbers are in `docs/DECISIONS.md` (M11).
