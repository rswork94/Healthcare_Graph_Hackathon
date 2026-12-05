# load_shedding

Every query holds an in-flight ticket. Each priority class may use a share of
`HCGRAPH_MAX_IN_FLIGHT` (1,024); past it the request gets **503 with
`Retry-After: 2`** at once, which is cheaper than queueing behind an
overloaded model.

| Ladder | interactive | evaluation | batch |
|---|---|---|---|
| normal | 100% | 80% (`HCGRAPH_SHED_EVALUATION_SHARE`) | 50% (`HCGRAPH_SHED_BATCH_SHARE`) |
| elevated | 100% | 50% | 20% |
| open | 100% | 30% | 0% |

A key's class is set when it is created (`hcgraph key create --priority batch`);
a request may lower its own class with `X-HCGraph-Priority: batch`, never raise
it. Cache warm-up and stale-while-revalidate refreshes run as batch.

A shed request counts as a failed availability event for the SLO.

## Check

`GET /dependencies` `shedder`: `in_flight`, `peak`, `limits`, `shed` and
`admitted` by class. `hcgraph_shed_total{priority=...}` in Prometheus.

## Mitigate

- Shedding batch or evaluation traffic is the design working: nothing to do
  unless interactive traffic is shed too.
- Interactive traffic shed: the service is at capacity. Look for the slow
  dependency ([latency_spike.md](latency_spike.md)); raise `HCGRAPH_MAX_IN_FLIGHT`
  only if CPU and memory have room; add instances.
