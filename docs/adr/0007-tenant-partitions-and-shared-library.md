# 0007: One partition per tenant, and the shared library is one more partition

Status: accepted, 2026-12-05

## Context
Two hospitals use the same guidelines and reference tables, and each has its own formulary, prior-authorization rules and reimbursement policy. A hospital must never read the other's documents. The case study fixes the Cosmos DB partition key as `/hospital_tenant_id`.

## Decision
- Every record (document, chunk, entity, edge, community, vector) carries `hospital_tenant_id`. The partitions are `shared`, one per hospital, and `system` for manifests.
- The ingestion graph runs once per partition, `shared` first.
- What a hospital sees is `shared` merged with its own partition. The merge is done on the server when the serving snapshot is built; no request and no model argument can name a tenant (ADR 0004).
- Communities are computed on the merged graph, over documents in force, and stored in the hospital's partition, so a community summary can mention a hospital's own rules without leaking them.

## Consequences
- A shared guideline is extracted, embedded and stored once.
- A change to the shared library changes every hospital's communities, so each hospital's partition is rebuilt with it.
- Cross-partition queries do not exist in the code; a tenant-isolation test reads one hospital's snapshot and looks for the other's document IDs and canary values.
- Adding a hospital is a new partition and one more ingest run. Moving to one database per tenant later would change the storage classes, not the pipeline.
