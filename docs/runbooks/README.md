# Runbooks

One runbook per alert type. Each says what fired, what users see, how to
check, how to mitigate, how recovery is verified and what to do afterwards.
The alert rules in [`ops/alert_rules.yml`](../../ops/alert_rules.yml) and the
SRE agent's incidents point here.

| Alert type | Raised by | Runbook |
|---|---|---|
| `latency_spike` | SRE agent, Prometheus, SLO burn (latency) | [latency_spike.md](latency_spike.md) |
| `error_rate` | SRE agent, Prometheus, SLO burn (availability), ladder open | [error_rate.md](error_rate.md) |
| `llm_rate_limit` | SRE agent, Prometheus, LLM breaker open | [llm_rate_limit.md](llm_rate_limit.md) |
| `cosmos_throttle` | SRE agent, Prometheus, graph-store breaker open | [cosmos_throttle.md](cosmos_throttle.md) |
| `mcp_timeout` | SRE agent, Prometheus, an MCP server's breaker open | [mcp_timeout.md](mcp_timeout.md) |
| `low_faithfulness` | SRE agent, Prometheus, SLO burn (faithfulness) | [low_faithfulness.md](low_faithfulness.md) |
| `slo_burn` | SLO tracker (multi-window burn rate) | [slo_burn.md](slo_burn.md) |
| `dependency_breaker` | any dependency's circuit breaker open | [dependency_breaker_open.md](dependency_breaker_open.md) |
| `load_shedding` | priority load shedding refused requests | [load_shedding.md](load_shedding.md) |
| `telemetry_spool` | the trace sink is failing; traces buffered to disk | [telemetry_spool.md](telemetry_spool.md) |
| `not_ready` | `/readyz` not ready, or the scrape failed | [not_ready.md](not_ready.md) |
| `key_flagged` | a key repeatedly blocked by the guard | [key_flagged.md](key_flagged.md) |
| `rate_limited` | rate limits refusing traffic; load-test set-up | [rate_limits_and_load_tests.md](rate_limits_and_load_tests.md) |
| `tenant_budget` | a tenant used its daily model budget | [tenant_budget.md](tenant_budget.md) |
| `remediation_pending` | a risky remediation waits for approval | [remediation_approval.md](remediation_approval.md) |
| `backup_stale` | the newest backup is older than twice the RPO | [backup_restore.md](backup_restore.md) |

Procedures that are not alerts: [backup and restore](backup_restore.md),
[retention](retention.md), [tenant onboarding and offboarding](tenants.md),
[incident lifecycle](incident_lifecycle.md).

## Common commands

Every API call needs a key in `X-API-Key`. Reading needs `telemetry:read`
(auditor, operator, admin); acting needs `sre:operate` (operator, admin).

```bash
export HC=http://127.0.0.1:8100/api/v1 KEY=hcg_...        # an operator key
curl -s -H "X-API-Key: $KEY" $HC/sre | jq                  # ladder, alerts, recent events
curl -s -H "X-API-Key: $KEY" $HC/slo | jq                  # error budgets and burn rates
curl -s -H "X-API-Key: $KEY" $HC/dependencies | jq         # breakers, pools, fallbacks, readiness
curl -s -H "X-API-Key: $KEY" "$HC/incidents?status=open" | jq
curl -s -H "X-API-Key: $KEY" $HC/incidents/<id>/lifecycle | jq
curl -s -H "X-API-Key: $KEY" "$HC/remediations?status=proposed" | jq
curl -s http://127.0.0.1:8100/readyz | jq
curl -s http://127.0.0.1:8100/metrics | grep -v '^#'
```

## The incident flow in one paragraph

The SRE agent opens an incident for the most severe new alert, runs the RCA
subgraph and proposes the risky remediations of that alert type as dry runs.
It marks the incident mitigated after three quiet checks and resolves it only
when recovery is verified: the alert's own signal is clean, no breaker of the
dependency is open and the ladder is back to normal. An operator approves or
rejects each dry run (a different operator from the one who proposed it) and
reviews the resolved incident with a note. See [incident_lifecycle.md](incident_lifecycle.md).
