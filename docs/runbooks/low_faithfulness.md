# low_faithfulness

**Fires when** the rolling faithfulness of model drafts drops below 0.95 (SRE
agent, Prometheus), or the faithfulness SLO (95% of drafts at or above target)
burns too fast. It never moves the ladder: falling back to a weaker model does
not fix unfaithful answers.

**Users see** correct but plainer answers: a draft that fails citation
verification is retried once with the verifier's findings, then replaced by the
extractive answer. Unverified text is never served and never cached.

## Check

1. `GET /incidents/<id>`: the RCA report correlates the drop with events (a
   prompt, model, graph or config change in the last 30 minutes).
2. `GET /traces?minutes=30`: `verifier:` errors and `draft_faithfulness`.
3. `GET /info`: prompt, graph and config versions now in force.
4. `GET /chaos`: a `low_faithfulness` fault left on.

## Mitigate (dry runs proposed by the agent; a human approves)

- `flush_cache`: retire every cached answer (a new cache epoch) if answers
  cached before the change are suspect.
- `rollback_graph`: drop the in-memory snapshots and reload the stored graph
  (or run the versioning layer's rollback) if the drop followed a promotion.
- Roll back a prompt or config change: `PUT /config`, or pin the previous prompt version.

```bash
curl -s -H "X-API-Key: $KEY" "$HC/remediations?status=proposed" | jq    # read the dry run
curl -s -X POST -H "X-API-Key: $KEY2" -H 'Content-Type: application/json' \
  -d '{"note":"graph v12 promoted at 10:02; rolling back"}' $HC/remediations/<id>/approve
```

## Verify recovery

Rolling faithfulness back at or above 0.95 (or no new drafts), the ladder normal.

## Afterwards

Add the failing questions to the golden set and re-run `make eval`.
