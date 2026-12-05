# remediation_pending (risky remediation needs approval)

The SRE agent never runs a risky action itself. When it opens an incident it
proposes the actions that fit the alert type, each as a **dry run** that says
exactly what would change:

| Action | Proposed for | The dry run shows | Approval does |
|---|---|---|---|
| `flush_cache` | `low_faithfulness` | the tenants affected, the cache counters now | a new cache epoch for those tenants: old answers, subgraphs and semantic entries become unreachable and expire on their TTL (query embeddings are kept) |
| `rollback_graph` | `low_faithfulness` | the graph versions serving now, where each partition came from | the versioning layer's rollback when it is registered; otherwise drop the in-memory snapshots, reload them from storage and retire cached answers |
| `change_routing` | `llm_rate_limit`, `latency_spike` | the ladder now, the state it is pinned to, for how long | pins the ladder to elevated (fallback model, one hop) or open (extractive) for `duration_s`; alerts can still move it further |

Four eyes: a proposal made by an operator must be approved or rejected by a
different operator key. Proposals from the SRE agent can be decided by any
operator. Every step is in the audit log (`remediation.proposed`,
`remediation.approved`, `remediation.rejected`) and in
`var/ops/remediations.jsonl`.

## Decide

```bash
curl -s -H "X-API-Key: $KEY" "$HC/remediations?status=proposed" | jq
curl -s -X POST -H "X-API-Key: $KEY" -H 'Content-Type: application/json' \
  -d '{"note":"drop started with prompt costar.v3"}' $HC/remediations/<id>/approve
curl -s -X POST -H "X-API-Key: $KEY" -H 'Content-Type: application/json' \
  -d '{"note":"not related to the cache"}' $HC/remediations/<id>/reject
```

An operator can propose one too (`POST /remediations` with `action`, `params`
and `rationale`): `flush_cache` and `rollback_graph` take `{"tenant": "<id>"}`
or nothing (all tenants); `change_routing` takes `mode` (`fallback` or
`extractive`) and `duration_s` (60 to 3,600).

## Afterwards

The result (`executed` or `failed` with the error) is on the proposal. Note the
decision in the incident review.
