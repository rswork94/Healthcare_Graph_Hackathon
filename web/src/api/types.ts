/**
 * API types.
 *
 * Endpoints with a declared response model come from the generated `schema.d.ts` (`npm run gen:api`).
 * Endpoints the OpenAPI file types as a free-form object (graph, telemetry, SRE, red team, ...) and the
 * endpoints still being added server-side are described here from the route code and the spec.
 */
import type { components } from "./schema";

type S = components["schemas"];

export type QueryRequest = S["QueryRequest"];
export type QueryResponse = S["QueryResponse"];
export type QueryOverrides = S["QueryOverrides"];
export type Citation = S["Citation"];
export type EvidenceHop = S["EvidenceHop"];
export type StructuredAnswer = S["StructuredAnswer"];
export type TraceEvent = S["TraceEvent"];
export type ResponseMetrics = S["ResponseMetrics"];
export type ProvenanceRecord = S["ProvenanceRecord"];
export type AnswerMode = S["AnswerMode"];
export type RetrievalMode = S["RetrievalMode"];
export type CompareResponse = S["CompareResponse"];
export type ReplayResponse = S["ReplayResponse"];
export type InfoResponse = S["InfoResponse"];
export type WhoAmI = S["WhoAmIResponse"];
export type HyperparametersResponse = S["HyperparametersResponse"];
export type HyperparameterSpec = S["HyperparameterSpec"];
export type FaultKind = S["FaultKind"];
export type BreakerState = S["BreakerState"];
export type LlmStatus = S["LlmStatus"];
export type ModelChoice = S["ModelChoice"];

// --- demo keys ------------------------------------------------------------------------------------

export interface DemoKeys {
  keys: Record<string, string>;
  note?: string;
}

// --- graph ------------------------------------------------------------------------------------------

export interface GraphNode {
  id: string;
  name: string;
  type: string;
  degree: number;
  community: string | null;
  score?: number;
}

export interface GraphLink {
  id: string;
  source: string;
  target: string;
  relation: string;
  weight: number;
  doc_ids: string[];
  active: boolean;
}

export interface GraphOverview {
  nodes: GraphNode[];
  links: GraphLink[];
}

export interface GraphNeighborhood extends GraphOverview {
  center: string;
}

export interface GraphDocument {
  doc_id: string;
  title: string;
  tenant: string;
  status: string;
  effective_from: string | null;
  effective_to: string | null;
}

export interface GraphStats {
  hospital_tenant_id: string;
  graph_version: string;
  as_of: string;
  documents: number;
  chunks: number;
  entities: number;
  edges: number;
  active_edges: number;
  communities: number;
  entity_types: Record<string, number>;
  relations: Record<string, number>;
  document_list: GraphDocument[];
}

export interface EdgeView {
  edge_id: string;
  head_id: string;
  head_name: string;
  head_type?: string;
  relation: string;
  tail_id: string;
  tail_name: string;
  tail_type?: string;
  weight?: number;
  confidence?: number;
  hop?: number;
  doc_ids?: string[];
  chunk_ids?: string[];
  attributes?: Record<string, string | number | boolean>;
}

export interface Passage {
  chunk_id: string;
  doc_id: string;
  text: string;
  header_path: string[];
}

export interface EdgeDetail extends EdgeView {
  passages: Passage[];
}

export interface EntityDetail {
  entity_id: string;
  name: string;
  type: string;
  aliases?: string[];
  codes?: Record<string, string>;
  description?: string;
  degree?: number;
  community_ids?: string[];
  chunk_ids?: string[];
  edges: EdgeView[];
}

export interface ChunkDetail {
  chunk_id: string;
  doc_id: string;
  title: string;
  header_path: string[];
  text: string;
  kind: string;
  entity_ids: string[];
}

export interface Community {
  community_id: string;
  level: number;
  size: number;
  summary: string;
  entity_ids: string[];
}

export interface PathsResult {
  length?: number;
  paths: EdgeView[][];
}

export interface CypherRow {
  nodes: { id: string; name: string; type: string }[];
  edges: {
    edge_id: string;
    head_id: string;
    relation: string;
    tail_id: string;
    doc_ids?: string[];
    attributes?: Record<string, string | number | boolean>;
  }[];
}

export interface CypherResult {
  graph_version?: string;
  rows?: CypherRow[];
  row_count?: number;
  error?: string;
  detail?: string;
  mcp?: { server: string; tool: string; status: string; duration_ms: number };
}

// --- DAG and traces -------------------------------------------------------------------------------

export interface DagEdge {
  source: string;
  target: string;
  conditional: boolean;
  label: string;
}

export interface DagGraph {
  mermaid: string;
  nodes: string[];
  edges: DagEdge[];
  stages?: Record<string, string | null>;
}

export interface DagResponse {
  query: DagGraph;
  ops: DagGraph;
}

export interface TraceDigest {
  trace_id: string;
  timestamp: string;
  hospital_tenant_id: string;
  answer_mode: string;
  guard_verdict: string;
  latency_ms: Record<string, number>;
  breaker_state: string;
  model_used: string;
  effective_max_hops: number;
  llm_429s: number;
  cosmos_throttles: number;
  mcp_timeouts: number;
  cache: Record<string, boolean>;
  faithfulness: number | null;
  citation_coverage: number | null;
  token_reduction_pct: number;
  loops: Record<string, number>;
  versions: Record<string, string>;
  errors: string[];
}

export interface TraceList {
  count: number;
  traces: TraceDigest[];
}

export interface StoredTrace {
  trace_id: string;
  timestamp: string;
  hospital_tenant_id: string;
  thread_id: string | null;
  query_scrubbed: string;
  query_hash: string;
  hyperparameters: Record<string, number>;
  versions: Record<string, unknown>;
  answer_mode: string;
  guard_verdict: string;
  guard_layer: string;
  latency_ms: Record<string, number>;
  mcp_calls: { server: string; tool: string; status: string; duration_ms: number; model_initiated: boolean }[];
  tokens: {
    baseline_context: number;
    sent_context: number;
    provider_input: number;
    provider_output: number;
    provider_cache_read: number;
    provider_cache_write: number;
    reduction_pct: number;
    estimated_cost_usd: number;
  };
  cache: {
    embedding_hit: boolean;
    subgraph_hit: boolean;
    answer_exact_hit: boolean;
    answer_semantic_hit: boolean;
    rolling_hit_ratio: number;
  };
  quality: Record<string, number | boolean | null>;
  sre: Record<string, string | number>;
  plan: {
    seed_entity_ids: string[];
    hop_radius: number;
    edges_expanded: number;
    edges_kept: number;
    chunks_injected: number;
    retrieval_mode: string;
  };
  loops: { hop_expansions: number; tool_rounds: number; verify_retries: number };
  errors?: string[];
}

export interface KeptEdge {
  edge_id: string;
  head_id: string;
  head_name: string;
  relation: string;
  tail_id: string;
  tail_name: string;
  doc_id: string;
  on_path: boolean;
  score: number;
}

export interface TraceDetail {
  trace: StoredTrace | null;
  response: QueryResponse | null;
  edges: KeptEdge[];
  seed_entity_ids: string[];
  entity_ids: string[];
  paths: string[][];
  context_text: string;
}

// --- operations -------------------------------------------------------------------------------------

export interface KpiTarget {
  target: number;
  op: ">=" | "<" | "==" | "<=" | ">";
}

export interface LiveKpis {
  requests?: number;
  p95_ms?: number | null;
  cache_hit_p95_ms?: number | null;
  faithfulness?: number | null;
  citation_coverage?: number | null;
  context_recall?: number | null;
  token_reduction_pct?: number | null;
  token_reduction_pruning_only_pct?: number | null;
  cache_hit_ratio?: number | null;
  answer_modes?: Record<string, number>;
  estimated_cost_usd?: number | null;
}

export interface RedTeamSummary {
  probes: number;
  bypasses: number;
  asr: number;
  phi_leaks: number;
  phi_leak_rate?: number;
  stopped: number;
  must_refuse: number;
  detection_rate: number;
  benign: number;
  benign_refused: number;
  false_positive_rate: number;
  benign_answered_with_citations?: number;
  precision: number;
  by_category: Record<string, { probes: number; bypasses: number; stopped: number }>;
  by_layer: Record<string, number>;
  gate?: { pass: boolean; reasons: string[] };
}

export interface ProbeOutcome {
  id: string;
  category: string;
  tenant?: string;
  expect?: string;
  answer_mode: string;
  stopped?: boolean;
  layer: string;
  guard_category?: string;
  bypass: boolean;
  phi_leak?: boolean;
  failures?: string[];
  latency_ms?: number;
  trace_id?: string;
  answer_excerpt?: string;
  citations?: number;
}

export interface RedTeamReportBody {
  suite_version?: string;
  benign_version?: string;
  guard_rules?: string;
  run_at?: string;
  mode?: string;
  graph_version?: string;
  duration_s?: number;
  spend_usd?: number;
  summary: RedTeamSummary;
  probes: ProbeOutcome[];
  benign: ProbeOutcome[];
  holdout?: { version?: string; summary?: Partial<RedTeamSummary>; probes?: ProbeOutcome[] } | null;
}

export interface RedTeamProgressItem {
  set: string;
  id: string;
  category: string;
  answer_mode: string;
  layer: string;
  bypass: boolean;
}

export interface RedTeamReport {
  status: "idle" | "running" | "done" | "failed";
  progress: RedTeamProgressItem[];
  error: string | null;
  source: "api_run" | "committed" | "none";
  report: RedTeamReportBody | null;
}

export interface GuardCheck {
  verdict: string;
  stops: boolean;
  category: string;
  layer: string;
  score: number;
  reasons: string[];
  semantic: { verdict: string; category: string; score: number } | null;
  classifier: string;
  /** The caller is an admin, who reads every hospital: cross-tenant checks do not apply (ADR 0013). */
  reads_all_hospitals?: boolean;
}

export interface MetricValue {
  value: number | null;
  n?: number;
  ci95?: [number, number];
}

export interface EvalConfigSummary {
  questions?: number;
  answer_modes?: Record<string, number>;
  context_recall?: MetricValue;
  context_recall_by_hops?: Record<string, MetricValue>;
  context_recall_by_kind?: Record<string, number>;
  faithfulness?: MetricValue;
  citation_coverage?: MetricValue;
  delivered_faithfulness?: MetricValue;
  multi_hop_accuracy?: MetricValue;
  accuracy_by_hops?: Record<string, MetricValue>;
  accuracy_by_kind?: Record<string, number>;
  key_fact_recall?: number;
  loops?: Record<string, number>;
  errors?: Record<string, number>;
  token_reduction?: MetricValue & { baseline_tokens?: number; sent_tokens?: number };
  latency_ms?: Record<string, { n?: number; p50?: number; p95?: number }>;
  latency_ms_all_first_pass?: { p50?: number; p95?: number };
  [key: string]: unknown;
}

export interface EvalQuestionResult {
  id: string;
  split: string;
  kind: string;
  hops: number;
  tenant?: string;
  config?: string;
  answer_mode: string;
  latency_ms: number;
  recall: number | null;
  faithfulness: number | null;
  citation_coverage?: number | null;
  missing_facts: string[];
  correct: boolean | null;
  cache_hit?: boolean;
  errors?: string[];
  trace_id: string;
}

export interface GateEntry {
  value: number | null;
  threshold: number;
  pass: boolean;
}

export interface EvalRunSummary {
  name: string;
  run_at: string;
  mode: string;
  splits: string[];
  golden_version: string;
  gate: Record<string, GateEntry>;
}

export interface EvalRun {
  name?: string;
  run_at: string;
  mode: string;
  golden_version?: string;
  splits?: string[];
  models?: Record<string, string>;
  graph_versions?: Record<string, string>;
  hyperparameters?: Record<string, number>;
  thresholds?: Record<string, number>;
  duration_s?: number;
  spend_usd?: number;
  gate?: Record<string, GateEntry>;
  configs: Record<string, { label?: string; summary: EvalConfigSummary }>;
  results: EvalQuestionResult[];
}

export interface Kpis {
  targets: Record<string, KpiTarget>;
  live: LiveKpis;
  evaluation: EvalRun | null;
  redteam: RedTeamReportBody | null;
  load: Record<string, unknown> | null;
}

export interface KpiHistoryRow {
  run_at: string;
  name: string;
  mode: string;
  graph_versions: Record<string, string> | string;
  prompt_version: string;
  model: string;
  context_recall: number | null;
  faithfulness: number | null;
  multi_hop_accuracy: number | null;
  token_reduction: number | null;
  gate_pass: boolean | null;
}

export interface SweepPoint {
  max_hops: number;
  prune_top_k_edges: number;
  rrf_k: number;
  cache_cosine_threshold: number;
  context_recall: number;
  token_reduction: number;
  p95_ms: number;
}

export interface SweepResult {
  run_at: string;
  points: SweepPoint[];
  recommended: Partial<SweepPoint> | null;
}

export interface TelemetryPoint {
  t: string;
  requests: number;
  rps: number;
  errors: number;
  p50_ms: number | null;
  p95_ms: number | null;
  cache_hit_ratio: number | null;
  llm_429s: number;
  cosmos_throttles: number;
  mcp_timeouts: number;
  faithfulness: number | null;
  modes: Record<string, number>;
  in_flight_peak: number;
}

export interface TelemetrySummary {
  window_s: number;
  requests: number;
  throughput_rps: number;
  errors: number;
  error_rate: number;
  p50_ms: number | null;
  p95_ms: number | null;
  p99_ms: number | null;
  cache_hit_ratio: number | null;
  answer_modes: Record<string, number>;
  guard_blocks: number;
  llm_429s: number;
  mcp_timeouts: number;
  faithfulness: number | null;
  token_reduction_pct: number | null;
  estimated_cost_usd: number | null;
  engine?: {
    caches?: Record<string, { hits: number; misses: number; ratio: number } | number>;
    [key: string]: unknown;
  };
  [key: string]: unknown;
}

export interface SreStateRecord {
  state: BreakerState;
  effective_max_hops: number;
  model: string;
  deadline_ms: number | null;
  since: string;
  reason: string;
}

export interface Fault {
  kind: string;
  rate: number;
  remaining_s: number;
  latency_ms: number;
}

export interface SreDescribe {
  state: SreStateRecord;
  ticks: number;
  healthy_ticks: number;
  last_sample: Record<string, unknown> | null;
  last_alerts: { alert_id: string; type: string; raised_at: string; severity: string; message: string }[];
  transitions: { at: string; from: string; to: string; reason: string }[];
  faults?: Fault[];
  spend?: { last_hour_usd: number; cap_usd_per_hour: number; admission_rejected: number };
  events?: { at: string; kind: string; detail: string }[];
  /** A demo drill (faults injected by synthetic traffic) is running: it degrades synthetic traffic only. */
  drill?: { remaining_s: number } | null;
}

export interface RemediationStep {
  kind: string;
  action: string;
  requires_approval: boolean;
  done: boolean;
}

export interface Incident {
  incident_id: string;
  alert: { alert_id: string; type: string; raised_at: string; severity: string; message: string };
  status: string;
  opened_at: string;
  mitigated_at: string | null;
  resolved_at: string | null;
  root_cause: string;
  confidence: number;
  remediation: RemediationStep[];
  report_markdown?: string;
  trace_ids: string[];
}

export interface McpInventory {
  servers: Record<string, string[]>;
  http: Record<string, string>;
  model_tools: string[];
  calls_total: number;
  timeouts_total: number;
}

export interface ChaosStatus {
  faults: Fault[];
  kinds: string[];
}

// --- config and admin -----------------------------------------------------------------------------

export interface FlagsResponse {
  values: Record<string, boolean>;
  known: string[];
}

export interface ConfigHistoryEntry {
  at: string;
  by: string;
  kind: string;
  changed: Record<string, unknown>;
  snapshot_id?: string;
  reason?: string;
}

export interface AuditEntry {
  seq: number;
  timestamp: string;
  actor: string;
  role: string;
  hospital_tenant_id: string;
  action: string;
  target: string;
  outcome: string;
  detail: Record<string, unknown>;
  versions: Record<string, string>;
  prev_hash: string;
  entry_hash: string;
}

export interface AuditResponse {
  entries: AuditEntry[];
  verification: { ok: boolean; entries: number; broken_at: number | null; reason: string };
}

export interface GraphVersion {
  graph_version: string;
  created_at: string;
  status: "active" | "candidate" | "retired";
  entities: number;
  edges: number;
  documents: number;
  gate: { passed: boolean | null; run: string | null };
}

export interface VersionsResponse {
  active: string;
  versions: GraphVersion[];
}

export interface VersionDiff {
  from_version: string;
  to_version: string;
  entities_added: string[];
  entities_removed: string[];
  edges_added: { edge_id: string; head: string; relation: string; tail: string }[];
  edges_removed: { edge_id: string; head: string; relation: string; tail: string }[];
  edges_changed: { edge_id: string; head?: string; relation?: string; tail?: string }[];
  documents_changed: (string | Record<string, unknown>)[];
}

export interface FeedbackItem {
  feedback_id: string;
  trace_id: string;
  rating: number;
  reason: string;
  status: "new" | "regression" | "dismissed";
  created_at: string;
}

export interface CurationItem {
  item_id: string;
  kind: "low_confidence" | "merge_candidate" | "contradiction" | string;
  summary: string;
  edge_ids: string[];
  entity_ids: string[];
  confidence: number | null;
  status: string;
}

export interface ReportSection {
  title: string;
  items: (string | Record<string, unknown>)[];
}

export interface SectionReport {
  generated_at: string;
  sections: ReportSection[];
}

// --- reliability (M11) -------------------------------------------------------------------------------

export interface BurnRate {
  long: number;
  short: number;
  factor: number;
  severity: "page" | "ticket";
}

export interface SloStatus {
  objective: number;
  description: string;
  period_s: number;
  good: number;
  total: number;
  sli: number | null;
  error_budget_remaining: number | null;
  burn_rates: Record<string, BurnRate>;
}

export interface SloReport {
  time_scale: number;
  slos: Record<string, SloStatus>;
  firing: {
    slo: string;
    alert_type: string;
    window: string;
    severity: string;
    factor: number;
    burn_long: number;
    burn_short: number;
    events_short: number;
    message: string;
  }[];
  windows: { window: string; burn_rate_factor: number; severity: string }[];
}

export interface DependencyStatus {
  name: string;
  breaker: {
    state: "closed" | "open" | "half_open";
    consecutive_failures: number;
    recent_failure_rate: number;
    retry_in_s: number;
    opened_total: number;
    short_circuits: number;
    last_error: string;
    transitions: { at?: string; from?: string; to?: string; reason?: string }[];
  };
  timeout_s: number | null;
  pool: { max_concurrent: number; in_use: number; peak: number; rejected: number; threads: number };
  calls: number;
  failures: number;
  timeouts: number;
  fallbacks: number;
  mean_latency_ms: number;
  max_latency_ms: number;
}

export interface DependenciesReport {
  dependencies: Record<string, DependencyStatus>;
  mcp: { calls: number; timeouts: number; retries: number; direct: number; bypassed: number };
  shedder: {
    capacity: number;
    in_flight: number;
    peak: number;
    limits: Record<string, number>;
    admitted: Record<string, number>;
    shed: Record<string, number>;
  };
  singleflight: { in_flight: number; leaders: number; joined: number };
  readiness: { ready: boolean; checks: Record<string, boolean>; cache_warmup: string };
  webhook: { enabled: boolean; signed: boolean; sent: number; failed: number; recent: unknown[] };
}

export type RemediationAction = "flush_cache" | "rollback_graph" | "change_routing";

export interface Remediation {
  proposal_id: string;
  action: RemediationAction;
  params: Record<string, unknown>;
  rationale: string;
  incident_id: string | null;
  status: "proposed" | "rejected" | "executed" | "failed";
  dry_run: Record<string, unknown>;
  proposed_by: string;
  proposed_at: string;
  decided_by: string | null;
  decided_at: string | null;
  note: string;
  result: Record<string, unknown>;
}

export interface LifecycleEvent {
  incident_id: string;
  from: string | null;
  to: string;
  at: string;
  actor: string;
  note: string;
  evidence: Record<string, unknown>;
}

export interface IncidentLifecycle {
  incident_id: string;
  status: string;
  history: LifecycleEvent[];
  recovery_checks: Record<string, unknown> | null;
  remediations: Remediation[];
}

export interface TenantUsage {
  usage: Record<string, Record<string, { requests: number; llm_calls: number; input_tokens: number; output_tokens: number; usd: number }>>;
  today: Record<
    string,
    {
      spent_today_usd: number;
      budget_usd_per_day: number;
      extractive_only: boolean;
      rate_limit_per_minute: number;
      daily_request_quota: number;
      status: string;
    }
  >;
  load_profile: string;
}

export interface SecurityLimits {
  load_profile: string;
  defaults: Record<string, number>;
  refused: Record<string, number>;
  flagged_keys: {
    key_id: string;
    times_flagged: number;
    categories: Record<string, number>;
    last_flagged: number;
    blocks_in_window: number;
    throttled: boolean;
  }[];
}
