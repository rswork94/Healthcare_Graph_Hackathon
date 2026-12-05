# hcgraph web console

The browser UI for hcgraph: ask cited questions, explore the knowledge graph in 3D, watch the LangGraph DAG
run, operate the SRE and chaos tooling, attack the guardrails, read evaluation results, and curate and
administer the platform.

React 19, TypeScript (strict), Vite, Tailwind CSS 4, ECharts, react-force-graph (3D with a 2D fallback),
React Flow with dagre for the DAG, and react-markdown for RCA reports. API types are generated from the
repository's `openapi.json`.

All data is synthetic. The console is a demonstration of decision support, not a clinical system.

## Run it

Node 22 or newer. Every command runs from `web/`.

```bash
npm ci                 # install exactly what package-lock.json pins
npm run build          # type-check and build into web/dist
```

The API serves `web/dist` at `/` when the folder exists at start-up, so after a build start (or restart)
the API and open <http://127.0.0.1:8100/>:

```bash
# from the repository root: mock model, demo keys, nothing is spent
HCGRAPH_MOCK_LLM=true HCGRAPH_DEMO_MODE=true uv run hcgraph serve --port 8100
```

For development with hot reload, keep the API running on 8100 and start Vite on 5174. Vite proxies
`/api`, `/healthz`, `/readyz` and `/metrics` to the API:

```bash
npm run dev            # http://127.0.0.1:5174/
```

Ports 8000 and 5173 belong to another project on the owner's machine and are never used here.

### Scripts

| Script | What it does |
| --- | --- |
| `npm run dev` | Vite dev server on 127.0.0.1:5174 with the API proxy |
| `npm run build` | `tsc` type-check, then the production bundle in `dist/` |
| `npm run preview` | Serve the built bundle on 5174 (same proxy) |
| `npm run typecheck` | TypeScript only |
| `npm run lint` | ESLint (flat config; `no-console` is an error so query text and answers are never logged) |
| `npm test` | Vitest unit tests for the pure logic: SSE parser, citation parser, formatting, KPIs, router, DAG traversal, evidence chains, Cypher templates, audit pack |
| `npm run gen:api` | Regenerate `src/api/schema.d.ts` from `../openapi.json` after an intended API change (`make openapi`) |

## Signing in: personas

In demo mode the console reads `GET /api/v1/demo/keys` and offers each key as a persona (hospital and role)
in the header. The label format is `<tenant>_<role>`, so new keys such as `alpha_curator` or
`alpha_auditor` appear without a code change. Only the label is remembered in `localStorage`; the key
itself stays in memory and is sent as `X-API-Key`. On a 401 the console re-reads the demo keys once
and retries. Without demo mode the console asks for a key.

The tenant always comes from the key on the server. No request body carries a tenant.

The UI reads the role's scopes from `/whoami` and does not call endpoints the role may not use (so a
viewer browsing the console does not fill the audit log with access denials). Those panels show a
"Not available to this role" state that names the missing scope.

## Screens

Every screen except the query console is loaded lazily.

| Screen | Route | What it shows | Endpoints |
| --- | --- | --- | --- |
| Query console | `#/query`, `#/trace/<id>` | Sample questions per persona; streamed answer with live node progress ("verifying" until the final response); citation chips with hover and click cards; evidence path strip; badges for answer mode, faithfulness, citation coverage, latency and tokens saved; "Why this answer?" (seeds, hops, edges kept and pruned, loops, caches, waterfall, kept-edge table, MCP calls); Graph RAG vs flat RAG compare; per-request overrides; threads and follow-ups; thumbs up/down with a reason; as-of date; audit-pack Markdown export; trace permalink | `POST /query/stream`, `POST /query`, `POST /query/compare`, `GET /graph/chunk/{id}`, `GET /graph/edge/{id}`, `GET /graph/entity/{id}`, `GET /traces/{id}`, `POST /feedback`, `GET /config` |
| Knowledge graph | `#/graph?focus=<id>&compare=<version>` | 3D force graph coloured by type or community and sized by degree, community clustering, 2D toggle (and automatic 2D without WebGL), search and fly-to, relation and type filters, hop radius, node drawer with provenance and source passages, evidence path with particles, version diff colouring, "Ask the graph" (plain language to editable read-only Cypher) | `GET /graph/stats`, `/graph/overview`, `/graph/neighborhood`, `/graph/entity/{id}`, `/graph/edge/{id}`, `/graph/chunk/{id}`, `/graph/search`, `/graph/communities`, `POST /graph/cypher`, `GET /versions`, `GET /versions/diff` |
| LangGraph DAG | `#/dag?trace=<id>` | Query and ops graphs from the compiled LangGraph; live highlighting while a query streams; per-node timing heat and loop counters; node inspector with the state each node wrote; trace replay with a play button and scrubber; re-run a trace against current versions; run one SRE tick through the ops graph | `GET /dag`, `GET /traces`, `GET /traces/{id}`, `POST /replay/{id}`, `POST /sre/tick`, `POST /query/stream` |
| Operations | `#/ops` | KPI tiles against the case-study targets (with source and CI); latency, answer-mode, faithfulness/cache and pressure charts on a time axis; SRE ladder, breaker reason, last health sample, alerts, spend against the hourly cap; operator override and manual health check; incidents with the RCA report rendered as Markdown and remediation steps; chaos theatre (inject, drive fresh traffic, tick, watch the incident appear); operator timeline; MCP servers and cache layers | `GET /kpis`, `/telemetry/series`, `/telemetry/summary`, `/sre`, `POST /sre/state`, `POST /sre/tick`, `GET /incidents`, `/incidents/{id}`, `GET/POST/DELETE /chaos`, `GET /mcp`, `POST /query` |
| Red team | `#/redteam` | Attack arena: type or pick an attack, see the verdict, category and the guard layer that stopped it, then optionally send it as a real query; graded suite with a live 25-probe tile matrix, the 24 benign controls and the held-out set; summary (ASR, detection, PHI leaks, false positives, precision, gate); by category and by catching layer; per-probe drawer with the answer excerpt and a link to its trace | `POST /redteam/check`, `POST /redteam/run`, `GET /redteam/report`, `POST /query` |
| Evaluation lab | `#/eval` | KPI tiles with 95% CIs and gate status; run metadata; ablation table and chart; per-hop and per-kind tables; per-question results with filters and a drill-down drawer (missing key facts, trace links); version leaderboard; sweep frontier (recall vs token reduction, coloured by P95, recommended point ringed). A results file from `tests/eval/results/` can be opened locally; it is read in the browser and never uploaded | `GET /eval/runs`, `/eval/runs/{name}`, `/kpis` (fallback), `/kpis/history`, `/sweeps/latest` |
| Curation and admin | `#/admin?tab=<tab>` | Feedback triage (regression case or dismiss); curation queue (approve, reject, merge, resolve, with the edge evidence inline); graph versions with diff, promote and rollback (confirmed); hyperparameters with ranges (editable for `config:write`, ingest-time ones read-only, saved with a reason); feature flags; config history; audit log with hash-chain verification, JSON and FHIR AuditEvent export; gap and drift reports | `GET /feedback`, `POST /feedback/{id}/triage`, `GET /curation/queue`, `POST /curation/decisions`, `GET /versions`, `/versions/diff`, `POST /versions/promote`, `/versions/rollback`, `GET/PUT /config`, `GET /config/history`, `GET/PUT /flags`, `GET /audit`, `/audit/export?format=fhir`, `/reports/gaps`, `/reports/drift` |

All paths are under `/api/v1` except `/healthz`, `/readyz` and `/metrics`.

Around every screen: persona switcher, SRE pill (state from `/sre`, or from the last answer for roles
without telemetry), a degraded-answers banner when the ladder leaves normal, the synthetic-data
disclaimer, an about panel built from `/info` and `/whoami`, a guided tour, a command palette
(Ctrl/Cmd+K: screens, actions, personas, sample questions, entity search), Alt+1 to Alt+7 to switch
screens, `/` to focus the question box, and light and dark themes.

## Endpoints that may be missing

Some endpoints are added by a later milestone. When the server answers 404 or 405 for one of them the
panel shows a quiet "not available on this server" state and the rest of the screen keeps working. When
the server answers 404 with "feature 'X' is switched off", the panel says so and offers to switch the flag
on for roles with `config:write`.

| Endpoint | Where it is used | Fallback |
| --- | --- | --- |
| `GET /versions`, `/versions/diff`, `POST /versions/promote`, `/versions/rollback` | Graph explorer (version selector), Admin (graph versions) | Not-available state |
| `GET /eval/runs`, `/eval/runs/{name}` | Evaluation lab | `/kpis` `evaluation`, then "open a results file" |
| `GET /kpis/history`, `/sweeps/latest` | Evaluation lab | Not-available state |
| `GET /feedback`, `POST /feedback/{id}/triage` | Admin (feedback) | Not-available state |
| `GET /curation/queue`, `POST /curation/decisions` | Admin (curation) | Not-available state |
| `GET /reports/gaps`, `/reports/drift` | Admin (gap and drift) | Not-available state |
| `GET /audit/export?format=fhir` | Admin (audit log) | Toast; JSON export still works |

## Privacy and safety in the UI

- No `console` calls (enforced by ESLint). Question text and answers are never logged or put in URLs;
  permalinks carry only the trace ID.
- Persona keys are not persisted; only the persona label is.
- Anything that can spend money says so first: a live-mode red-team run shows the server's cost
  estimate and needs an explicit confirmation, and the chaos theatre warns when the server is not in
  mock mode.
- Risky actions (promote, rollback) use a confirmation dialog; configuration and flag changes ask for a
  reason, which lands in the config history and the audit log.

## Layout

```
src/
  api/          typed client (X-API-Key, 401 retry, error classification), SSE parser, endpoint list,
                generated OpenAPI types and hand-written types for free-form responses
  lib/          pure helpers (formatting, citations, KPIs, evidence chains, DAG layout, router,
                personas, Cypher templates, audit pack); unit tested
  state/        session (personas, scopes, SRE polling), app store, query runner, useApi hook
  components/   UI kit, layout, header, command palette, tour, charts, markdown, query and graph parts
  screens/      one file per screen
```

## Accessibility

Keyboard reachable throughout (skip link, focus rings, arrow keys in tabs, Escape closes overlays),
labelled controls, `aria-live` regions for streamed progress and drill logs, colour never the only
signal (badges carry text), text and badge colours picked for WCAG AA contrast in both themes,
reduced-motion respected, and layouts that work down to phone width.
