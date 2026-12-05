# 0003: Serve from an in-memory snapshot; Cosmos DB is the durable store

Status: accepted, 2026-12-05

## Context
A Cosmos emulator vector query took about 620 ms and a point read 2.6 to 5 ms (DECISIONS, spike 4). A two-hop traversal reads tens of adjacency documents. The latency targets are 2,500 ms at P95 and 400 ms on a cache hit.

## Decision
At start-up each worker loads an immutable snapshot per tenant: a NetworkX property graph and one faiss HNSW index per embedding level. Queries are answered from it. Cosmos DB holds the adjacency lists, chunks and vectors, partitioned by `hospital_tenant_id`; Blob holds raw documents and graph snapshots. Traversal through Cosmos point reads remains a selectable backend, and the M1 audit checks that Cosmos `VectorDistance` and the in-memory index agree.

## Consequences
- A graph version is an immutable snapshot, which makes promotion, rollback and replay a pointer change.
- Memory grows with the corpus. That is acceptable at this corpus size and would need sharding at a much larger one.
- Readiness is gated on the snapshot being loaded.
