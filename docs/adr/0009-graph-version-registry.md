# 0009: A per-tenant pointer chooses the served graph version; curator decisions are overrides on top

Status: accepted, 2026-12-05

## Context
Before M8 a tenant was served whatever the last ingest wrote. A formulary that changes mid-quarter would reach users the moment it was ingested, with no check that the new graph answers as well as the old one, no one-step way back, and no record of which graph was in force on a given day. Curators also need to correct the graph (reject a doubtful triple, merge two names for one drug, settle two tiers in force at once) without re-running extraction.

## Decision
- Graph versions are immutable. Every ingest keeps each partition's bundle in Blob Storage under `graph-snapshots/<partition>/<version>/`, so any registered version can be loaded again after the graph store has moved on.
- A **version registry** (`hcgraph.versioning.lifecycle`, one JSON file per tenant under `var/versions/`) holds the active pointer, the candidates, the retired versions, the gate result of each, and the history of pointer moves. A new ingest registers a candidate; it is not served.
- **Promotion** moves the pointer and is refused unless the candidate passed the no-spend evaluation gate (`hcgraph graph gate`: recall and token reduction on the golden test split must not regress against the active version). **Rollback** moves the pointer back one step. Both are admin-only (`graph:promote`), feature-flagged and audited.
- **Curator decisions** are appended to an override log (`hcgraph.storage.overrides`) and applied whenever a tenant's snapshot is built. The served version becomes `<graph version>+cur<seq>`; the stored version is never edited.

## Consequences
- Cache keys and traces already carry the graph version, so moving the pointer or recording a decision retires the old cache namespace without a flush, and a replay can pin both the version and the override sequence.
- "Which graph was in force on 1 March" is read from the pointer history; dated questions use the documents in force on that date.
- Bundles accumulate in Blob Storage; retention of retired versions is a policy to set before production (none is deleted today).
- The registry is a local file owned by one API process. A multi-replica deployment needs it in a shared store (Blob with an ETag condition, or Cosmos DB); the class has a single load and save path to replace.
- A CLI promotion changes the file but not the snapshots a running server holds; that server serves the new version after a restart. Promotion through the API takes effect at once.
