# telemetry_spool

**Fires when** spool files have been waiting for 5 minutes, or the
`telemetry_sink` breaker is open.

The Observability agent writes traces in batches. When a write fails (or the
sink's breaker is open) the batch is written to
`var/telemetry/spool/spool-<time>-<seq>.jsonl` instead, and replayed oldest
first after the next successful write, and at start-up. The rolling health
numbers never depend on the sink, so the SRE agent keeps seeing traffic.

**Users see** nothing. Trace views (`/traces`, replay) miss the spooled
requests until they are replayed.

## Check

`GET /telemetry/summary` `engine.observability`: `spooled`, `replayed`,
`spool_files`. `GET /dependencies` `telemetry_sink`. Disk space under `var/`.

## Mitigate

Fix the sink (locally, the disk; on Azure, the storage account). Replay happens
on its own; restarting the server also replays. Spool files older than
`HCGRAPH_RETENTION_SPOOL_DAYS` (7) are deleted by retention, so a sink that is
down for longer loses those traces.
