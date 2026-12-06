/** One typed function per endpoint the console uses. */
import { rawRequest, request } from "./client";
import { readSse } from "./sse";
import type {
  AuditResponse,
  ChaosStatus,
  ChunkDetail,
  Community,
  CompareResponse,
  ConfigHistoryEntry,
  DependenciesReport,
  CurationItem,
  CypherResult,
  DagResponse,
  DemoKeys,
  EdgeDetail,
  EntityDetail,
  EvalRun,
  EvalRunSummary,
  FaultKind,
  FeedbackItem,
  FlagsResponse,
  GraphNeighborhood,
  GraphNode,
  GraphOverview,
  GraphStats,
  GuardCheck,
  HyperparametersResponse,
  Incident,
  IncidentLifecycle,
  InfoResponse,
  KpiHistoryRow,
  Kpis,
  McpInventory,
  PathsResult,
  QueryResponse,
  RedTeamReport,
  Remediation,
  RemediationAction,
  ReplayResponse,
  RetrievalMode,
  SectionReport,
  SecurityLimits,
  SloReport,
  SreDescribe,
  SweepResult,
  TelemetryPoint,
  TelemetrySummary,
  TenantUsage,
  TraceDetail,
  TraceEvent,
  TraceList,
  VersionDiff,
  VersionsResponse,
  WhoAmI,
  LlmStatus,
} from "./types";

const V1 = "/api/v1";

/** The body of a query request. The tenant is never part of it: it comes from the API key. */
export interface QueryBody {
  query: string;
  thread_id?: string | null;
  overrides?: { max_hops?: number | null; prune_top_k_edges?: number | null; rrf_k?: number | null };
  retrieval_mode?: RetrievalMode;
  as_of?: string | null;
}

export type StreamEvent =
  | ({ type: "node"; trace_id: string } & TraceEvent)
  /** The answer while the model writes it: the whole PHI-scrubbed draft so far. */
  | { type: "draft"; trace_id: string; attempt: number; text: string; withheld?: boolean }
  | { type: "response"; response: QueryResponse }
  | { type: "error"; status: number; detail: string; retry_after_s?: number };

/** A change to the answering model or the OpenRouter key. The key is write-only. */
export interface LlmChange {
  model?: string;
  provider?: "openrouter" | "anthropic";
  /** For `provider` (or the current one). Sent once, never stored in the browser. */
  api_key?: string;
  clear_api_key?: boolean;
}

export const api = {
  // --- meta ----------------------------------------------------------------------------------------
  health: (signal?: AbortSignal) => request<{ status: string }>("/healthz", { anonymous: true, signal }),
  ready: (signal?: AbortSignal) => request<{ ready: boolean; kill_switch: boolean }>("/readyz", { anonymous: true, signal }),
  demoKeys: () => request<DemoKeys>(`${V1}/demo/keys`, { anonymous: true }),
  whoami: () => request<WhoAmI>(`${V1}/whoami`),
  info: () => request<InfoResponse>(`${V1}/info`),

  // --- query ---------------------------------------------------------------------------------------
  query: (body: QueryBody, signal?: AbortSignal) =>
    request<QueryResponse>(`${V1}/query`, { method: "POST", body, signal }),
  compare: (body: QueryBody, signal?: AbortSignal) =>
    request<CompareResponse>(`${V1}/query/compare`, { method: "POST", body, signal }),
  // --- the answering model (first page) -----------------------------------------------------------
  llm: () => request<LlmStatus>(`${V1}/llm`),
  setLlm: (change: LlmChange) => request<LlmStatus>(`${V1}/llm`, { method: "PUT", body: change }),

  /** SSE over POST: `node` events per finished graph node, `draft` events as the answer is written, then `response`. */
  async stream(body: QueryBody, onEvent: (event: StreamEvent) => void, signal?: AbortSignal): Promise<void> {
    const response = await rawRequest(`${V1}/query/stream`, { method: "POST", body, signal });
    await readSse(response, (event) => {
      try {
        const parsed = JSON.parse(event.data) as StreamEvent;
        onEvent(parsed);
      } catch {
        // a malformed event is skipped; the final response still arrives
      }
    });
  },
  feedback: (trace_id: string, rating: -1 | 1, comment: string) =>
    request<{ stored: boolean }>(`${V1}/feedback`, { method: "POST", body: { trace_id, rating, comment } }),

  // --- graph ---------------------------------------------------------------------------------------
  graphStats: () => request<GraphStats>(`${V1}/graph/stats`),
  graphOverview: (limit = 400, types?: string) =>
    request<GraphOverview>(`${V1}/graph/overview`, { query: { limit, types } }),
  graphNeighborhood: (entity_id: string, hops = 1, limit = 150) =>
    request<GraphNeighborhood>(`${V1}/graph/neighborhood`, { query: { entity_id, hops, limit } }),
  graphEntity: (id: string) => request<EntityDetail>(`${V1}/graph/entity/${encodeURIComponent(id)}`),
  graphEdge: (id: string) => request<EdgeDetail>(`${V1}/graph/edge/${encodeURIComponent(id)}`),
  graphChunk: (id: string) => request<ChunkDetail>(`${V1}/graph/chunk/${encodeURIComponent(id)}`),
  graphSearch: (q: string, signal?: AbortSignal) =>
    request<{ results: GraphNode[] }>(`${V1}/graph/search`, { query: { q }, signal }),
  graphPath: (source: string, target: string, max_length = 4) =>
    request<PathsResult>(`${V1}/graph/path`, { query: { source, target, max_length } }),
  graphCommunities: (limit = 50) => request<{ communities: Community[] }>(`${V1}/graph/communities`, { query: { limit } }),
  cypher: (query: string) => request<CypherResult>(`${V1}/graph/cypher`, { method: "POST", body: { query } }),

  // --- DAG and traces ------------------------------------------------------------------------------
  dag: () => request<DagResponse>(`${V1}/dag`),
  traces: (params: { minutes?: number; limit?: number; answer_mode?: string; errors_only?: boolean } = {}) =>
    request<TraceList>(`${V1}/traces`, { query: params }),
  trace: (id: string) => request<TraceDetail>(`${V1}/traces/${encodeURIComponent(id)}`),
  replay: (id: string) => request<ReplayResponse>(`${V1}/replay/${encodeURIComponent(id)}`, { method: "POST" }),

  // --- operations ----------------------------------------------------------------------------------
  kpis: (window_s = 3600) => request<Kpis>(`${V1}/kpis`, { query: { window_s } }),
  kpiHistory: () => request<KpiHistoryRow[]>(`${V1}/kpis/history`),
  telemetrySummary: (window_s = 300) => request<TelemetrySummary>(`${V1}/telemetry/summary`, { query: { window_s } }),
  telemetrySeries: (window_s = 900) =>
    request<{ points: TelemetryPoint[] }>(`${V1}/telemetry/series`, { query: { window_s } }),
  sre: () => request<SreDescribe>(`${V1}/sre`),
  sreOverride: (state: "normal" | "elevated" | "open", reason: string) =>
    request<SreDescribe>(`${V1}/sre/state`, { method: "POST", body: { state, reason } }),
  sreTick: () =>
    request<{ sre: SreDescribe; alert_type: string | null; incident_id: string | null }>(`${V1}/sre/tick`, {
      method: "POST",
    }),
  incidents: (limit = 50, status?: string) =>
    request<{ incidents: Incident[] }>(`${V1}/incidents`, { query: { limit, status } }),
  incident: (id: string) => request<Incident>(`${V1}/incidents/${encodeURIComponent(id)}`),
  mcp: () => request<McpInventory>(`${V1}/mcp`),
  chaosStatus: () => request<ChaosStatus>(`${V1}/chaos`),
  chaosInject: (
    kind: FaultKind,
    opts: { rate?: number; duration_s?: number; latency_ms?: number; target?: string | null } = {},
  ) =>
    request<{ injected: string; remaining_s: number }>(`${V1}/chaos`, { method: "POST", body: { kind, ...opts } }),
  chaosClear: (kind?: FaultKind) =>
    request<{ faults: unknown[] }>(`${V1}/chaos`, { method: "DELETE", query: { kind } }),

  // --- reliability (M11) --------------------------------------------------------------------------
  slo: () => request<SloReport>(`${V1}/slo`),
  dependencies: () => request<DependenciesReport>(`${V1}/dependencies`),
  drain: (timeout_s = 20) =>
    request<{ draining: boolean; in_flight_left: number }>(`${V1}/ops/drain`, { method: "POST", body: { timeout_s } }),
  resume: () => request<{ draining: boolean }>(`${V1}/ops/resume`, { method: "POST" }),
  warmup: () => request<Record<string, unknown>>(`${V1}/ops/warmup`, { method: "POST" }),
  incidentLifecycle: (id: string) => request<IncidentLifecycle>(`${V1}/incidents/${encodeURIComponent(id)}/lifecycle`),
  incidentTransition: (id: string, to: "mitigated" | "resolved" | "reviewed" | "open", note: string) =>
    request<{ incident_id: string; status: string }>(`${V1}/incidents/${encodeURIComponent(id)}/transition`, {
      method: "POST",
      body: { to, note },
    }),
  remediations: (status?: string) => request<{ remediations: Remediation[] }>(`${V1}/remediations`, { query: { status } }),
  proposeRemediation: (action: RemediationAction, params: Record<string, unknown>, rationale: string, incident_id?: string | null) =>
    request<Remediation>(`${V1}/remediations`, { method: "POST", body: { action, params, rationale, incident_id: incident_id ?? null } }),
  approveRemediation: (id: string, note: string) =>
    request<Remediation>(`${V1}/remediations/${encodeURIComponent(id)}/approve`, { method: "POST", body: { note } }),
  rejectRemediation: (id: string, note: string) =>
    request<Remediation>(`${V1}/remediations/${encodeURIComponent(id)}/reject`, { method: "POST", body: { note } }),
  tenantUsage: (days = 7) => request<TenantUsage>(`${V1}/tenants/usage`, { query: { days } }),
  securityLimits: () => request<SecurityLimits>(`${V1}/security/limits`),
  clearFlag: (key_id: string) =>
    request<{ cleared: string }>(`${V1}/security/flagged-keys/${encodeURIComponent(key_id)}/clear`, { method: "POST" }),

  // --- red team ------------------------------------------------------------------------------------
  guardCheck: (text: string) => request<GuardCheck>(`${V1}/redteam/check`, { method: "POST", body: { text } }),
  /** A live-model run answers 402 with its estimated cost until `acceptCost` is sent. */
  redteamRun: (holdout = true, acceptCost = false) =>
    request<{ started: boolean; mode: string }>(`${V1}/redteam/run`, {
      method: "POST",
      body: { holdout, accept_cost: acceptCost },
    }),
  redteamReport: () => request<RedTeamReport>(`${V1}/redteam/report`),

  // --- evaluation ----------------------------------------------------------------------------------
  evalRuns: () => request<EvalRunSummary[]>(`${V1}/eval/runs`),
  evalRun: (name: string) => request<EvalRun>(`${V1}/eval/runs/${encodeURIComponent(name)}`),
  sweepsLatest: () => request<SweepResult>(`${V1}/sweeps/latest`),

  // --- config and admin ----------------------------------------------------------------------------
  config: () => request<HyperparametersResponse>(`${V1}/config`),
  putConfig: (values: Record<string, number>, reason: string) =>
    request<{ values: Record<string, number>; snapshot_id: string; changed: Record<string, unknown> }>(
      `${V1}/config`,
      { method: "PUT", body: { values, reason } },
    ),
  configHistory: () => request<{ history: ConfigHistoryEntry[] }>(`${V1}/config/history`),
  flags: () => request<FlagsResponse>(`${V1}/flags`),
  putFlags: (values: Record<string, boolean>, reason: string) =>
    request<{ values: Record<string, boolean> }>(`${V1}/flags`, { method: "PUT", body: { values, reason } }),
  audit: (limit = 200) => request<AuditResponse>(`${V1}/audit`, { query: { limit } }),
  auditExportFhir: () => rawRequest(`${V1}/audit/export`, { query: { format: "fhir" } }),
  versions: () => request<VersionsResponse>(`${V1}/versions`),
  versionDiff: (from_version: string, to_version: string) =>
    request<VersionDiff>(`${V1}/versions/diff`, { query: { from_version, to_version } }),
  promote: (graph_version: string) =>
    request<{ active: string; previous: string }>(`${V1}/versions/promote`, { method: "POST", body: { graph_version } }),
  rollback: () => request<{ active: string; previous: string }>(`${V1}/versions/rollback`, { method: "POST", body: {} }),
  feedbackList: () => request<FeedbackItem[] | { items: FeedbackItem[] }>(`${V1}/feedback`),
  triage: (feedback_id: string, decision: "regression" | "dismiss", note: string) =>
    request<unknown>(`${V1}/feedback/${encodeURIComponent(feedback_id)}/triage`, {
      method: "POST",
      body: { decision, note },
    }),
  curationQueue: () => request<{ items: CurationItem[] }>(`${V1}/curation/queue`),
  curationDecide: (item_id: string, action: "approve" | "reject" | "merge" | "resolve", note: string) =>
    request<unknown>(`${V1}/curation/decisions`, { method: "POST", body: { item_id, action, note } }),
  reportGaps: () => request<SectionReport>(`${V1}/reports/gaps`),
  reportDrift: () => request<SectionReport>(`${V1}/reports/drift`),
};
