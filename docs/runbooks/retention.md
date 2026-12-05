# Retention

How long each class of runtime data under `var/` is kept. The server applies
the policy once a day (`HCGRAPH_RETENTION_INTERVAL_S`, 86,400; 0 turns it off);
`hcgraph retention apply --dry-run` (or `make retention ARGS=--dry-run`) shows
what would be deleted.

| Data class | Where | Kept (days) | Setting |
|---|---|---|---|
| traces | `var/telemetry/traces-YYYYMMDD.jsonl` | 30 | `HCGRAPH_RETENTION_TRACES_DAYS` |
| incidents | `var/telemetry/incidents/*.json`, resolved or reviewed only | 365 | `HCGRAPH_RETENTION_INCIDENTS_DAYS` |
| spend ledger | `var/spend_ledger.jsonl` rows | 90 | `HCGRAPH_RETENTION_SPEND_DAYS` |
| ingest runs | `var/ingest/ing-*/` workspaces | 14 | `HCGRAPH_RETENTION_INGEST_RUNS_DAYS` |
| tenant exports | `var/exports/*` | 30 | `HCGRAPH_RETENTION_EXPORTS_DAYS` |
| telemetry spool | `var/telemetry/spool/*.jsonl` | 7 | `HCGRAPH_RETENTION_SPOOL_DAYS` |
| red-team candidates | `var/redteam/candidates.jsonl` rows | 90 | `HCGRAPH_RETENTION_REDTEAM_CANDIDATES_DAYS` |
| metering | `var/metering/usage.json` days | 400 | `HCGRAPH_RETENTION_METERING_DAYS` |

Not deleted by retention:

- **the audit log**: an append-only hash chain of IDs and actions (no query text,
  no PHI). Deleting from it breaks the chain; its retention is a compliance
  decision (HIPAA asks for six years of security records), taken by archiving
  the whole file, not by this job;
- **backups**: kept by count (`HCGRAPH_BACKUP_KEEP`);
- **open incidents**.

Traces hold the PHI-scrubbed question and IDs only. A tenant's data is removed
on request with `hcgraph tenant purge` (see [tenants.md](tenants.md)).
