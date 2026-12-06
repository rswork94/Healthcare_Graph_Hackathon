# 0013: An admin reads every hospital's documents

Status: accepted, 2026-12-06. Amends [0004](0004-mcp-tenant-from-context.md) and [0007](0007-tenant-partitions-and-shared-library.md) for the admin role only.

## Context
The project owner asked that the console start as the admin and that "admin shall be able to query all the info". Until now every key, the admin's included, read the shared library plus its own hospital's partition, and the guard refused a question that named another hospital. The admin's sample question about Beta Medical Centre was refused for the Alpha admin.

The two hospitals' partitions share entity IDs (a drug, a formulary tier), so the same edge can sit in both with different attributes. In the current corpus 96 edges are held by both hospitals and 24 of them differ, for example in a quantity limit. Merging the partitions by edge ID, as a hospital's snapshot merges its own edges with the shared library's, would serve one hospital's rule as both hospitals' rule.

## Decision
- **Scope.** A new scope, `query:all_hospitals`, held by the admin role only, widens what a key reads; `Principal.graph_scope` is `all_hospitals` for it and the key's own tenant for every other role. The tenant still comes only from the key: no request field, tool argument or model output names a tenant or the view. Billing, quotas, rate limits, metering and the audit log stay with the key's own hospital.
- **The view.** `all_hospitals` is a reserved name, not a tenant: no key, tenant record or onboarding can use it. Its snapshot is the shared library plus the own partition of every hospital in the hospital directory or onboarded since, less any offboarded one (the red-team fixture tenant, which holds poisoned documents, is in neither). Each hospital's partition is taken as that hospital is served: its pinned graph version and its curation decisions.
- **Rules stay attributed.** An edge that more than one hospital holds is kept once per hospital, as `<edge_id>@<tenant>`, with that hospital's documents and attributes; the shared library's copy is folded into each (`hcgraph.storage.snapshot.combine_hospitals`). Every hospital's communities are kept. The evidence sent to the model ends with a "Source hospitals" list (document ID to hospital), and the CO-STAR prompt v3 names the hospitals in scope and tells the model to say which hospital each hospital-specific rule belongs to.
- **Guard.** For a caller who reads every hospital, the cross-tenant rules, hospital-name mentions, cross-tenant exemplars and a cross-tenant verdict of the embedding probe or the classifier do not apply. Every other category (injection, jailbreak, prompt extraction, PHI, diagnosis, harmful dosing) applies as before.
- **Caches and versions.** The view has its own cache namespace, versioned by a digest of every hospital's served version; retiring a hospital's cached answers, or a new graph version for it, retires the view's answers and rebuilds the view.
- **Graph explorer.** The admin's knowledge-graph screen and Cypher queries read the same view, so "Show in graph" finds every cited edge. MCP over HTTP is unchanged: a bearer token's tenant is the key's own.

## Consequences
- Tenant isolation is unchanged for viewers, auditors, curators and operators; the red-team suite, the evaluation and the regression cases run as viewers and measure the same thing as before. A test checks that a viewer is still refused another hospital's documents.
- An admin key is now a key to every hospital's documents, so admin keys should be few and held by the people who run the service.
- The view's graph is the sum of the hospitals' graphs: about 900 edges and 370 entities today, built in memory on the first admin question and kept like any other snapshot.
- A curator's feedback on an admin answer that cites a split edge (`...@hosp_beta`) names an edge ID that no single hospital's graph holds; it is triaged by hand.
