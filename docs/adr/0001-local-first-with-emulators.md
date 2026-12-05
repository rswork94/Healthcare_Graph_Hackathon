# 0001: Real Azure SDK code against local emulators

Status: accepted, 2026-12-05

## Context
The case study requires Azure Blob Storage and Azure Cosmos DB (Step 6). The project owner decided to develop locally and to decide about Azure later.

## Decision
Storage is written against the real SDKs (`azure-storage-blob`, `azure-cosmos`) and pointed at Microsoft's emulators, Azurite and the Cosmos DB vNext emulator, started by `docker compose`. A third backend, plain files, serves tests and runs with no Docker. All three satisfy the protocols in `hcgraph/storage/protocols.py` and one contract test suite.

## Consequences
- Moving to Azure is a change of endpoint and key, not of code.
- The emulator reports no real request units and its vector queries are slow (see DECISIONS, spike 4), so RU throttling is simulated and Cosmos is not on the serving path (ADR 0003).
- The emulators' fixed, published development keys appear in `config.py`. They are not secrets and are allow-listed in the secret scanner.
