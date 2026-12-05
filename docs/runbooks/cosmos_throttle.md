# cosmos_throttle

**Fires when** 3 or more graph-store throttles (Cosmos DB 429, `TooManyRequests`)
happen in the window, or the `graph_store` dependency's breaker opens.

**Users see** nothing on the hot path: answers are served from the in-memory
snapshot of each tenant's graph. Only `graph_backend=store` traversals and
partition loads touch the store; with its breaker open they use the snapshot,
and a partition that cannot be read loads from the bundled snapshot
(`data/snapshot/`), marked `(store unavailable)` under `engine.graph` in
`GET /telemetry/summary`. When
the breaker closes again those partitions are re-read from the store.

## Check

1. `GET /dependencies`: `graph_store` breaker, timeouts, fallbacks.
2. `GET /telemetry/summary`: `cosmos_ru_charge` and `cosmos_throttles`.
3. Was an ingest or a graph promotion running? Bulk writes use the same RU budget.

## Mitigate

- Wait for the ingest to finish, or pause it (ingest is resumable).
- Raise the container's RU/s (Azure deployment) or switch traversals back to the
  snapshot (`HCGRAPH_GRAPH_BACKEND=snapshot`, the default).
- Locally (`local` backend) a throttle can only come from the chaos endpoint:
  `DELETE /chaos?kind=cosmos_throttle`.

## Verify recovery

Zero throttles over the window and the `graph_store` breaker closed.
