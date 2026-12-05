# 0001: Real Azure SDK code against local emulators

Status: accepted, 2026-12-05; amended 2026-12-06

## Context
The case study requires Azure Blob Storage and Azure Cosmos DB (Step 6). The project owner decided to develop locally and to decide about Azure later.

## Decision
Storage is written against the real SDKs (`azure-storage-blob`, `azure-cosmos`) and pointed at Microsoft's emulators, Azurite and the Cosmos DB vNext emulator, started by `docker compose`. A third backend, plain files, serves tests and runs with no Docker. All three satisfy the protocols in `hcgraph/storage/protocols.py` and one contract test suite.

## Consequences
- Moving to Azure is a change of endpoint and key, not of code.
- The emulator reports no real request units and its vector queries are slow (see DECISIONS, spike 4), so RU throttling is simulated and Cosmos is not on the serving path (ADR 0003).
- The emulators' fixed, published development keys appear in `config.py`. They are not secrets and are allow-listed in the secret scanner.

## Amendment, 2026-12-06
The project owner removed Docker from the run path. The emulators are no longer used and the repository has no compose file. Everything runs on the `local` file backend (graph and blobs under `data/processed`) and the in-process cache; tests, `make ingest-replay`, `hcgraph serve` and the load tests all use it. The Azure SDK backend (`CosmosGraphStore`, `AzureBlobStore`) stays in the code, behind the same protocols and contract tests, for a later Azure deployment, and so does the Redis cache (`HCGRAPH_REDIS_URL`) ([DEPLOY_AZURE.md](../DEPLOY_AZURE.md)). The `Dockerfile` is a deployment artifact: it is linted, built and smoke-tested only by the CI `image` job, never on the development machine. The emulator defaults in `config.py` only matter if someone selects the `azure` backend without real endpoints.
