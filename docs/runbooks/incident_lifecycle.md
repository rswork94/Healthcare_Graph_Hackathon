# Incident lifecycle

```
open --(alert quiet for 3 checks)--> mitigated --(recovery verified)--> resolved --(review note)--> reviewed
  ^                                      |
  +-------(the alert comes back)---------+
```

| Transition | Who | Condition |
|---|---|---|
| open to mitigated | SRE agent or an operator | none (the agent waits for three quiet checks) |
| mitigated to open | SRE agent or an operator | the alert came back |
| mitigated to resolved | SRE agent or an operator | **recovery verified** |
| resolved to reviewed | an operator only | a review note |

**Recovery verified** means, over the SRE window: the alert's own signal is
clean (zero 429s, zero throttles, zero MCP timeouts, P95 under target, error
rate under 5%, rolling faithfulness at target, depending on the alert type), no
circuit breaker of the alert's dependency is open, and the ladder is normal.
The agent tries after six quiet checks; an operator's resolve runs the same
checks and is refused (409, with the failing checks) when they do not pass.

Every transition is appended to `var/ops/incident_lifecycle.jsonl` with the
actor, the note and the evidence, and to the audit log for operator actions; a
webhook notification goes out when `HCGRAPH_ALERT_WEBHOOK_URL` is set.

```bash
curl -s -H "X-API-Key: $KEY" $HC/incidents/<id>/lifecycle | jq      # history, checks, proposals
curl -s -X POST -H "X-API-Key: $KEY" -H 'Content-Type: application/json' \
  -d '{"to":"reviewed","note":"cause: ...; follow-up: ..."}' $HC/incidents/<id>/transition
```

## Webhook

Off by default. With `HCGRAPH_ALERT_WEBHOOK_URL` set (http or https), the
service posts JSON for `incident.open`, `incident.<status>`, `ladder.transition`,
`slo.burn`, `key.flagged`, `tenant.budget_exhausted` and
`remediation.executed`: `{"event", "service", "environment", "at", "detail"}`
with IDs and numbers only (no query text, no PHI). With
`HCGRAPH_ALERT_WEBHOOK_SECRET` set, the body is signed:
`X-HCGraph-Signature: sha256=<HMAC-SHA256 of the body>`. Delivery is
fire-and-forget through its own breaker and pool, so a dead receiver never slows
the service.
