# key_flagged

**Fires when** one API key's requests were blocked by the red-team guard
`HCGRAPH_ATTACK_FLAG_THRESHOLD` (5) times within `HCGRAPH_ATTACK_WINDOW_S`
(600 s). The key is flagged (audit entry `key.flagged`, an event, a webhook
notification) and throttled to `HCGRAPH_ATTACK_THROTTLE_PER_MINUTE` (6) for
`HCGRAPH_ATTACK_COOLDOWN_S` (900 s); excess requests get 429 with `Retry-After`.
The throttle applies in every load profile.

Diagnosis or prescription refusals are not counted: only blocks (prompt
injection, PHI extraction, cross-tenant requests, system-prompt extraction).

## Check

1. `GET /security/limits`: `flagged_keys` with the key, tenant category and time.
2. `GET /audit` (entries with action `key.flagged`) and the key's recent traces
   (`GET /traces?minutes=30` as an operator): what was attempted. Traces hold
   the scrubbed question only.
3. Who owns the key: `hcgraph key list`.

## Mitigate

- An attack: revoke the key (`hcgraph key revoke <key_id>`; it stops working at
  once) and tell the tenant's security contact.
- A false positive (a legitimate user tripping the guard): clear the flag
  (`POST /security/flagged-keys/<key_id>/clear`) and add the question to the
  red-team benign set so the guard is fixed, then re-run `make redteam`.
- A compromised key: rotate it (`hcgraph key rotate <key_id>`).
