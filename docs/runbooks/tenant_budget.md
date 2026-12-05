# tenant_budget

Every tenant has a daily model budget in USD (`HCGRAPH_TENANT_BUDGET_USD_PER_DAY`,
25; per tenant with `hcgraph tenant create --budget`). Spend is metered per
tenant and UTC day from the estimated cost of each model call
(`var/metering/usage.json`).

**When a tenant's spend for the day reaches its budget**, its questions are still
answered, extractively from the graph with citations, and the answer says why:
"Extractive answer (this hospital's daily language-model budget (USD 25.00) is
used up; answers are extractive until 00:00 UTC)". The first time it happens on
a day: an event, an audit entry `tenant.budget_exhausted` and a webhook
notification. A budget of 0 means extractive answers only, always.

This is separate from the service-wide hourly spend cap
(`HCGRAPH_LLM_BUDGET_USD_PER_HOUR`), which protects the whole account.

## Check

`GET /tenants/usage?days=7`: requests, model calls, tokens and USD per tenant
and day, with today's budget and `extractive_only`.

## Mitigate

- Expected (a busy day): nothing; it resets at 00:00 UTC.
- The budget is too low for the tenant's contract: raise it in the tenant
  registry (`var/tenants/registry.yaml`, `budget_usd_per_day`; the server
  re-reads the file) after the account owner agrees.
- Unexpected spend: look for a runaway client in the tenant's traces and its
  cache hit ratio; a low hit ratio means repeated misses.
