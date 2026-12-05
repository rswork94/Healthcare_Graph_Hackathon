# slo_burn

Three SLOs, each over a 7-day period (`HCGRAPH_SLO_PERIOD_DAYS`):

| SLO | Good event | Objective | Error budget | Alert type when burning |
|---|---|---|---|---|
| availability | the request did not fail (handled degradations count as good) | 99.5% | 0.5% | `error_rate` |
| latency | answered within 2,500 ms (refusals and clarifications excluded) | 95% | 5% | `latency_spike` |
| faithfulness | a model draft at or above 0.95 | 95% | 5% | `low_faithfulness` |

The burn rate is the error ratio over a window divided by the budget: 1.0
spends the whole budget exactly over the period. Alerts use two windows each,
so a fast burn pages quickly and a short blip does not:

| Long / short window | Burn rate | Budget spent before it fires | Severity |
|---|---|---|---|
| 1 h / 5 min | 14.4 | 2% in an hour | page (a `warning` that can move the ladder) |
| 6 h / 30 min | 6 | 5% in six hours | page |
| 1 d / 2 h | 3 | 10% in a day | ticket (`info`: an incident, no ladder move) |
| 3 d / 6 h | 1 | 10% in three days | ticket |

At least `HCGRAPH_SLO_MIN_EVENTS` (10) events must be in the short window.
`HCGRAPH_SLO_TIME_SCALE` compresses every window for demos and tests only.

## Check

1. `GET /slo`: budget remaining, burn rate per window, the alerts firing.
2. The alert type in the incident points at the symptom runbook:
   [error_rate](error_rate.md), [latency_spike](latency_spike.md),
   [low_faithfulness](low_faithfulness.md).

## Mitigate

Follow the symptom runbook. A ticket-level burn is a trend, not an outage: look
for a slow regression (a cache hit ratio drifting down, a prompt change).

## Budget exhausted

When `hcgraph_slo_error_budget_remaining < 0`, freeze risky changes (graph
promotions, prompt and model changes) until the budget recovers, and review
what spent it. The SLO counters persist in `var/ops/slo.json` across restarts.
