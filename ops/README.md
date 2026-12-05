# Local Prometheus and Grafana

Optional. The service does not need either: its own SRE agent evaluates the same
signals, the SLO burn rates and the dependency breakers every `sre_tick_s`
seconds, and shows them in the UI and at `/api/v1/sre`, `/api/v1/slo` and
`/api/v1/dependencies`. Prometheus and Grafana add history and a dashboard.

Both run as native binaries. There is no Docker and no compose file (the
project owner does not want Docker in the run path).

| File | What it is |
|---|---|
| `prometheus.yml` | scrape config: `/metrics` on `127.0.0.1:8100` every 15 s; loads the alert rules |
| `alert_rules.yml` | alert rules; each names its runbook in `docs/runbooks/` |
| `grafana/dashboard.json` | the dashboard: ladder, SLO budgets and burn rates, breakers, shedding, caches, cost, security, backups |

## Run

```bash
uv run hcgraph serve                         # the API on 127.0.0.1:8100
brew install prometheus grafana              # once
prometheus --config.file=ops/prometheus.yml --storage.tsdb.path=var/prometheus \
  --web.listen-address=127.0.0.1:9090
brew services start grafana                  # Grafana on http://127.0.0.1:3000
```

In Grafana: add a Prometheus data source at `http://127.0.0.1:9090`, then
Dashboards, Import, upload `ops/grafana/dashboard.json` and pick that data
source. Firing alerts are listed at `http://127.0.0.1:9090/alerts`.

Check the rules with `promtool check rules ops/alert_rules.yml` when promtool
is installed; `tests/unit/test_ops_files.py` checks their structure and that
every runbook exists without it.

## What `/metrics` exposes

Service-wide aggregates only: no tenant label, no key, no query text. It is on
by default (feature flag `prometheus_metrics`) and unauthenticated, like
`/healthz`; a deployment keeps it on the internal network (the ingress does
not route it). The families:

- rolling 5-minute gauges: requests, P95, cache-hit P95, error rate, model 429s,
  graph-store throttles, MCP timeouts, faithfulness, token reduction, answers
  by mode, the ladder level, model spend in the last hour;
- `hcgraph_dependency_*`: breaker state, calls, failures, timeouts, fallbacks,
  short circuits, pool use and rejections, per dependency (`llm`, `cache`,
  `graph_store`, `embedding`, `mcp:<server>`, `telemetry_sink`, `webhook`);
- `hcgraph_shed_total` and `hcgraph_admitted_total` by priority, in flight and capacity;
- `hcgraph_slo_*`: objective, error budget remaining, burn rate per window, burn alerts firing;
- caches by layer, stale-while-revalidate, single-flight, cancelled requests;
- rate-limit refusals by scope, flagged keys, tenants over budget, the telemetry
  spool, the webhook, open incidents, pending remediations, readiness,
  draining and the newest backup's age.
