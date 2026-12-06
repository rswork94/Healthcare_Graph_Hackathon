/** Screen 3: the LangGraph DAG, live while a query streams, and trace replay with a scrubber. */
import "@xyflow/react/dist/style.css";
import {
  Background,
  Controls,
  Handle,
  MarkerType,
  Position,
  ReactFlow,
  ReactFlowProvider,
  useReactFlow,
  type Edge,
  type Node,
  type NodeProps,
} from "@xyflow/react";
import { useEffect, useMemo, useState } from "react";
import { describeError } from "../api/client";
import { api } from "../api/endpoints";
import type { DagGraph, ReplayResponse, TraceEvent } from "../api/types";
import { Icon } from "../components/Icon";
import {
  Badge,
  Button,
  Card,
  CardHeader,
  cx,
  Empty,
  ErrorState,
  IconButton,
  Input,
  KeyValue,
  Loading,
  PageHeader,
  Segmented,
  Select,
} from "../components/ui";
import { heatColor } from "../lib/colors";
import { layoutBounds, layoutDag, NODE_HEIGHT, NODE_WIDTH, traversedEdges, type Positioned } from "../lib/dagLayout";
import { nodeLabel, nodeStats, type NodeRunStats } from "../lib/evidence";
import { formatAgo, formatMs, humanize, middleTruncate } from "../lib/format";
import { useRoute } from "../lib/router";
import { runQuestion } from "../state/queryRunner";
import { useSession } from "../state/session";
import { toast, useStore } from "../state/store";
import { useApi } from "../state/useApi";

const DESCRIPTIONS: Record<string, string> = {
  sre_gate: "Reads the SRE ladder: hop cap, model and deadline for this request.",
  red_team_guard: "Layered guard: normalisation, rules, semantic similarity (and a classifier in live mode).",
  phi_scrub_in: "Redacts PHI in the question before anything is embedded, cached or logged.",
  understand_query: "Intent, local or global mode, and rewriting of follow-ups into standalone questions.",
  entity_resolve: "Maps mentions to canonical entities through mcp-clinical-terminology.",
  cache_lookup: "Exact and semantic answer caches (verified answers only).",
  hybrid_retrieve: "Seeds, k-hop traversal through mcp-azure-cosmos-graph, BM25 + vector + PageRank, RRF, top-k pruning.",
  sufficiency_check: "Enough evidence? Expand a hop, reason, or abstain.",
  reason: "The selected Claude model (Sonnet 5.5 by default, or the Haiku 5.5 fallback) writes the cited answer, streamed as it is written; may call tools.",
  tools: "Typed tools and MCP tools the model asked for.",
  citation_verify: "Checks every claim against its cited evidence; retries or falls back to extractive.",
  phi_scrub_out: "Redacts PHI in the answer outside citation markers.",
  cache_store: "Stores verified answers in the exact and semantic caches.",
  observability: "Writes the trace off the hot path.",
  sre_health_check: "Computes the health sample from the telemetry rollups and moves the ladder.",
  update_incidents: "Mitigates or resolves open incidents; decides whether an RCA is needed.",
  open_incident: "Opens an incident for the alert.",
  collect_evidence: "Pulls metrics, traces and operator events through mcp-telemetry-store.",
  correlate: "Compares the alert window with the window before it.",
  hypothesize: "Ranks root-cause hypotheses with a confidence.",
  write_report: "Writes the RCA report with immediate and preventive remediation.",
};

interface DagNodeData extends Record<string, unknown> {
  id: string;
  stage: string | null;
  stats: NodeRunStats | null;
  heat: number;
  current: boolean;
  terminal: boolean;
  selected: boolean;
}

function DagNode({ data }: NodeProps<Node<DagNodeData>>) {
  if (data.terminal) {
    return (
      <div className="flex h-[34px] w-[90px] items-center justify-center rounded-full border border-line-strong bg-surface-2 text-[11px] font-semibold text-muted">
        <Handle type="target" position={Position.Top} className="!opacity-0" />
        {data.id === "__start__" ? "START" : "END"}
        <Handle type="source" position={Position.Bottom} className="!opacity-0" />
      </div>
    );
  }
  const visited = data.stats !== null;
  return (
    <div
      className={cx(
        "relative rounded-xl border bg-surface px-3 py-2 shadow-sm transition-all",
        visited ? "border-transparent" : "border-line",
        data.current && "animate-pulse-ring",
        data.selected && "ring-2 ring-[var(--focus)]",
      )}
      style={{
        width: NODE_WIDTH,
        height: NODE_HEIGHT,
        boxShadow: visited ? `inset 0 0 0 2px ${heatColor(data.heat)}` : undefined,
        background: visited ? `color-mix(in oklab, ${heatColor(data.heat)} 14%, var(--surface))` : undefined,
      }}
    >
      <Handle type="target" position={Position.Top} className="!h-1.5 !w-1.5 !border-0 !bg-line-strong" />
      <div className="flex items-center justify-between gap-1">
        <span className={cx("truncate text-[13px] font-semibold", visited ? "text-text" : "text-muted")}>{nodeLabel(data.id)}</span>
        {data.stats && data.stats.visits > 1 ? (
          <span className="rounded-full bg-amber-500 px-1.5 text-[10px] font-bold text-white" title="Loop: visited more than once">
            ×{data.stats.visits}
          </span>
        ) : null}
      </div>
      <div className="mt-0.5 flex items-center justify-between gap-1 text-[11px] text-muted">
        <span className="truncate font-mono">{data.id}</span>
        {data.stats && data.stats.totalMs > 0 ? <span className="font-semibold tabular-nums text-text">{formatMs(data.stats.totalMs)}</span> : null}
      </div>
      {data.stats && data.stats.lastStatus !== "ok" ? (
        <span className="absolute -top-2 -right-2 rounded-full bg-rose-600 px-1.5 text-[10px] font-bold text-white">{data.stats.lastStatus}</span>
      ) : null}
      <Handle type="source" position={Position.Bottom} className="!h-1.5 !w-1.5 !border-0 !bg-line-strong" />
    </div>
  );
}

const nodeTypes = { dag: DagNode };

function Flow({
  graph,
  positions,
  events,
  done,
  selected,
  onSelect,
}: {
  graph: DagGraph;
  positions: Map<string, Positioned>;
  events: TraceEvent[];
  done: boolean;
  selected: string | null;
  onSelect: (id: string | null) => void;
}) {
  const { fitView } = useReactFlow();
  const stats = useMemo(() => nodeStats(events), [events]);
  const traversed = useMemo(() => traversedEdges(events, done), [events, done]);
  const slowest = useMemo(() => Math.max(0.001, ...[...stats.values()].map((s) => s.totalMs)), [stats]);
  const current = !done ? events[events.length - 1]?.node : undefined;

  const nodes = useMemo<Node<DagNodeData>[]>(
    () =>
      [...positions.values()].map((p) => ({
        id: p.id,
        type: "dag",
        position: { x: p.x, y: p.y },
        draggable: false,
        data: {
          id: p.id,
          stage: graph.stages?.[p.id] ?? null,
          stats: stats.get(p.id) ?? null,
          heat: (stats.get(p.id)?.totalMs ?? 0) / slowest,
          current: p.id === current,
          terminal: p.id === "__start__" || p.id === "__end__",
          selected: p.id === selected,
        },
      })),
    [positions, graph, stats, slowest, current, selected],
  );

  const edges = useMemo<Edge[]>(
    () =>
      graph.edges.map((e, i) => {
        const hot = traversed.has(`${e.source}->${e.target}`);
        return {
          id: `e${i}`,
          source: e.source,
          target: e.target,
          label: e.label || undefined,
          animated: hot && !done,
          style: {
            stroke: hot ? "var(--accent)" : "var(--line-strong)",
            strokeWidth: hot ? 2.4 : 1.2,
            strokeDasharray: e.conditional && !hot ? "5 4" : undefined,
          },
          labelStyle: { fill: "var(--muted)", fontSize: 10 },
          labelBgStyle: { fill: "var(--surface)" },
          markerEnd: { type: MarkerType.ArrowClosed, color: hot ? "var(--accent)" : "var(--line-strong)", width: 16, height: 16 },
        };
      }),
    [graph, traversed, done],
  );

  useEffect(() => {
    const timer = window.setTimeout(() => fitView({ padding: 0.04, duration: 300, maxZoom: 1 }), 60);
    return () => window.clearTimeout(timer);
  }, [positions, fitView]);

  return (
    <ReactFlow
      nodes={nodes}
      edges={edges}
      nodeTypes={nodeTypes}
      fitView
      fitViewOptions={{ padding: 0.04, maxZoom: 1 }}
      minZoom={0.2}
      maxZoom={1.8}
      zoomOnScroll={false}
      preventScrolling={false}
      zoomOnPinch
      nodesConnectable={false}
      elementsSelectable
      onNodeClick={(_, node) => onSelect(node.id.startsWith("__") ? null : node.id)}
      onPaneClick={() => onSelect(null)}
    >
      <Background gap={20} size={1} color="var(--line)" />
      <Controls showInteractive={false} position="bottom-left" />
    </ReactFlow>
  );
}

interface ReplaySource {
  id: string;
  label: string;
  at: string | number;
}

export default function DagView() {
  const route = useRoute();
  const session = useSession();
  const live = useStore((s) => s.live);
  const turns = useStore((s) => s.turns);
  const dag = useApi(() => api.dag(), []);
  const canTelemetry = session.can("telemetry:read");
  const traces = useApi(() => api.traces({ minutes: 1440, limit: 40 }), [], { enabled: canTelemetry, poll: 15000 });

  const [which, setWhich] = useState<"query" | "ops">("query");
  const [source, setSource] = useState<"live" | "replay">("live");
  const [replayId, setReplayId] = useState<string>("");
  const [replayEvents, setReplayEvents] = useState<TraceEvent[]>([]);
  const [replayError, setReplayError] = useState<string | null>(null);
  const [step, setStep] = useState(0);
  const [playing, setPlaying] = useState(false);
  const [selected, setSelected] = useState<string | null>(null);
  const [question, setQuestion] = useState("");
  const [rerun, setRerun] = useState<ReplayResponse | null>(null);
  const [rerunBusy, setRerunBusy] = useState(false);
  const [opsEvents, setOpsEvents] = useState<TraceEvent[]>([]);
  const [tickBusy, setTickBusy] = useState(false);

  // Replay sources: server traces when the role may read telemetry, else this session's answers.
  const sources = useMemo<ReplaySource[]>(() => {
    const local: ReplaySource[] = turns
      .filter((t) => t.response)
      .map((t) => ({ id: t.response!.trace_id, label: t.question, at: t.startedAt }))
      .reverse();
    if (!canTelemetry || !traces.data) return local;
    const asked = new Map(local.map((l) => [l.id, l.label]));
    const fromServer = traces.data.traces.map((t) => ({
      id: t.trace_id,
      label: asked.get(t.trace_id) ?? `${humanize(t.answer_mode)} · ${formatMs(t.latency_ms.total)}`,
      at: t.timestamp,
    }));
    const seen = new Set(fromServer.map((s) => s.id));
    return [...local.filter((l) => !seen.has(l.id)), ...fromServer];
  }, [turns, canTelemetry, traces.data]);

  // `#/dag?trace=...` opens that trace in replay.
  const routeTrace = route.params.get("trace");
  useEffect(() => {
    if (routeTrace && routeTrace !== live.traceId) {
      setSource("replay");
      setReplayId(routeTrace);
    }
  }, [routeTrace, live.traceId]);

  // Load the replayed trace's events.
  useEffect(() => {
    if (source !== "replay" || !replayId) return;
    setReplayError(null);
    setRerun(null);
    const local = turns.find((t) => t.response?.trace_id === replayId);
    if (local) {
      setReplayEvents(local.events);
      setStep(local.events.length);
      return;
    }
    if (live.traceId === replayId && live.events.length) {
      setReplayEvents(live.events);
      setStep(live.events.length);
      return;
    }
    if (!canTelemetry) {
      setReplayError("Replaying server traces needs the telemetry:read scope.");
      return;
    }
    let cancelled = false;
    api
      .trace(replayId)
      .then((detail) => {
        if (cancelled) return;
        const events = detail.response?.trace ?? [];
        setReplayEvents(events);
        setStep(events.length);
        if (!events.length) setReplayError("This trace has no node timeline (its response is no longer in memory).");
      })
      .catch((e: unknown) => !cancelled && setReplayError(describeError(e)));
    return () => {
      cancelled = true;
    };
  }, [source, replayId, turns, live, canTelemetry]);

  // Play the scrubber.
  useEffect(() => {
    if (!playing) return;
    if (step >= replayEvents.length) {
      setPlaying(false);
      return;
    }
    const timer = window.setTimeout(() => setStep((s) => s + 1), 450);
    return () => window.clearTimeout(timer);
  }, [playing, step, replayEvents.length]);

  const graph = which === "query" ? dag.data?.query : dag.data?.ops;
  const positions = useMemo(() => (graph ? layoutDag(graph.nodes, graph.edges) : null), [graph]);
  // Size the canvas to the graph (about 0.8 zoom) so it reads without zooming; the page scrolls.
  const canvasHeight = positions ? Math.round(Math.min(1500, Math.max(420, layoutBounds(positions).height * 0.8 + 48))) : 520;
  const events =
    which === "ops" ? opsEvents : source === "live" ? live.events : replayEvents.slice(0, Math.min(step, replayEvents.length));
  const done = which === "ops" ? true : source === "live" ? live.status !== "running" : step >= replayEvents.length;
  const stats = nodeStats(events);
  const selectedStats = selected ? stats.get(selected) : undefined;

  const runLive = () => {
    if (!question.trim() || !session.label) return;
    setSource("live");
    setWhich("query");
    void runQuestion(question, { persona: session.label, onSre: session.reportAnswerSre });
    setQuestion("");
  };

  const tick = async () => {
    setTickBusy(true);
    try {
      const result = await api.sreTick();
      const path = ["sre_health_check", "update_incidents"];
      if (result.incident_id) path.push("open_incident", "collect_evidence", "correlate", "hypothesize", "write_report");
      // The tick endpoint reports the outcome, not per-node timings: highlight the path without heat.
      setOpsEvents(path.map((node, i) => ({ node, started_ms: i, duration_ms: 0, status: "ok", detail: {}, schema_version: 1 })));
      toast(
        result.incident_id
          ? `Alert ${result.alert_type ?? ""}: incident ${result.incident_id} opened with an RCA report.`
          : `Health check done: ladder ${result.sre.state.state}, no new incident.`,
        result.incident_id ? "info" : "ok",
      );
    } catch (error) {
      toast(describeError(error), "bad");
    } finally {
      setTickBusy(false);
    }
  };

  const replayNow = async () => {
    if (!replayId) return;
    setRerunBusy(true);
    try {
      setRerun(await api.replay(replayId));
    } catch (error) {
      toast(describeError(error), "bad");
    } finally {
      setRerunBusy(false);
    }
  };

  return (
    <div className="mx-auto max-w-[1600px]">
      <PageHeader
        title="LangGraph DAG"
        icon="dag"
        description="The compiled query and ops graphs. Nodes light up as a streamed query passes through them; heat shows time spent, ×N marks loops."
        actions={
          <Segmented
            label="Graph"
            value={which}
            onChange={setWhich}
            options={[
              { value: "query", label: "Query graph", icon: "chat" },
              { value: "ops", label: "Ops graph", icon: "activity" },
            ]}
          />
        }
      />
      <div className="grid grid-cols-1 gap-4 xl:grid-cols-[minmax(0,1fr)_22rem]">
        <Card className="min-w-0 overflow-hidden">
          <div className="flex flex-wrap items-center gap-2 border-b border-line px-3 py-2 text-xs">
            {which === "query" ? (
              <>
                <Segmented
                  label="Source"
                  size="xs"
                  value={source}
                  onChange={setSource}
                  options={[
                    { value: "live", label: "Live", icon: "bolt" },
                    { value: "replay", label: "Replay", icon: "history" },
                  ]}
                />
                {source === "live" ? (
                  live.status === "running" ? (
                    <Badge tone="accent" dot>
                      streaming · {live.events.length} nodes
                    </Badge>
                  ) : live.events.length ? (
                    <Badge tone="ok">last run {live.traceId ? middleTruncate(live.traceId, 20) : ""}</Badge>
                  ) : (
                    <span className="text-muted">Ask a question below or in the console to watch it run.</span>
                  )
                ) : (
                  <span className="text-muted">{replayEvents.length ? `step ${Math.min(step, replayEvents.length)} of ${replayEvents.length}` : "Pick a trace"}</span>
                )}
              </>
            ) : (
              <span className="text-muted">The SRE health check runs every few seconds; an alert opens the RCA subgraph.</span>
            )}
            <span className="ml-auto flex items-center gap-2 text-muted">
              <span className="flex items-center gap-1">
                <span className="h-2 w-6 rounded" style={{ background: `linear-gradient(90deg, ${heatColor(0)}, ${heatColor(0.5)}, ${heatColor(1)})` }} />
                fast → slow
              </span>
              <span className="hidden items-center gap-1 sm:flex">
                <span className="h-0 w-5 border-t border-dashed border-line-strong" /> conditional
              </span>
            </span>
          </div>
          <div className="relative" style={{ height: canvasHeight }} data-tour="dag-canvas">
            {dag.error ? (
              <ErrorState error={dag.error} what="the DAG" onRetry={dag.reload} className="h-full" />
            ) : !graph || !positions ? (
              <Loading label="Loading the graphs…" className="h-full" />
            ) : (
              <ReactFlowProvider key={which}>
                <Flow graph={graph} positions={positions} events={events} done={done} selected={selected} onSelect={setSelected} />
              </ReactFlowProvider>
            )}
          </div>
          {which === "query" && source === "replay" && replayEvents.length ? (
            <div className="flex items-center gap-2 border-t border-line px-3 py-2">
              <IconButton
                icon={playing ? "pause" : "play"}
                label={playing ? "Pause" : "Play"}
                onClick={() => {
                  if (!playing && step >= replayEvents.length) setStep(0);
                  setPlaying((p) => !p);
                }}
              />
              <label htmlFor="scrubber" className="sr-only">
                Replay position
              </label>
              <input
                id="scrubber"
                type="range"
                min={0}
                max={replayEvents.length}
                value={Math.min(step, replayEvents.length)}
                onChange={(e) => {
                  setPlaying(false);
                  setStep(Number(e.target.value));
                }}
                className="flex-1 accent-[var(--accent)]"
              />
              <span className="w-40 truncate text-right text-xs text-muted">
                {step === 0 ? "start" : nodeLabel(replayEvents[Math.min(step, replayEvents.length) - 1]?.node ?? "")}
              </span>
            </div>
          ) : null}
        </Card>

        <aside className="space-y-4">
          {which === "query" ? (
            <Card>
              <CardHeader title="Run and watch" subtitle="Streams through the query graph" icon="bolt" />
              <form
                className="flex gap-2 p-3"
                onSubmit={(e) => {
                  e.preventDefault();
                  runLive();
                }}
              >
                <label htmlFor="dag-question" className="sr-only">
                  Question
                </label>
                <Input
                  id="dag-question"
                  value={question}
                  onChange={(e) => setQuestion(e.target.value)}
                  placeholder="e.g. renal dose of apixaban in CKD 4"
                  className="h-9 min-w-0 flex-1"
                />
                <Button type="submit" variant="primary" icon="play" disabled={!question.trim() || live.status === "running"}>
                  Run
                </Button>
              </form>
            </Card>
          ) : (
            <Card>
              <CardHeader title="Health check" subtitle="Run one SRE tick now" icon="activity" />
              <div className="p-3">
                {session.can("sre:operate") ? (
                  <Button variant="primary" icon="play" busy={tickBusy} onClick={tick}>
                    Run the ops graph
                  </Button>
                ) : (
                  <p className="text-xs text-muted">Running a health check needs the sre:operate scope (operator or admin).</p>
                )}
              </div>
            </Card>
          )}

          {which === "query" ? (
            <Card>
              <CardHeader
                title="Trace replay"
                subtitle={canTelemetry ? "Recent traces on this server" : "This session's answers"}
                icon="history"
                actions={canTelemetry ? <IconButton icon="refresh" label="Refresh traces" onClick={traces.reload} /> : null}
              />
              <div className="space-y-2 p-3">
                {sources.length === 0 ? (
                  <Empty icon="history" title="No traces yet" className="py-4">
                    Ask a question first.
                  </Empty>
                ) : (
                  <Select
                    value={replayId}
                    onChange={(e) => {
                      setReplayId(e.target.value);
                      setSource("replay");
                      setPlaying(false);
                    }}
                    className="w-full"
                    aria-label="Trace to replay"
                  >
                    <option value="">Choose a trace…</option>
                    {sources.map((s) => (
                      <option key={s.id} value={s.id}>
                        {formatAgo(s.at)} · {s.label.length > 48 ? `${s.label.slice(0, 47)}…` : s.label}
                      </option>
                    ))}
                  </Select>
                )}
                {replayError ? <p className="text-xs text-rose-700 dark:text-rose-300">{replayError}</p> : null}
                {replayId && session.can("replay") ? (
                  <div className="space-y-2 border-t border-line pt-2">
                    <Button size="sm" icon="refresh" busy={rerunBusy} onClick={replayNow}>
                      Re-run against current versions
                    </Button>
                    {rerun ? (
                      <div className="flex flex-wrap gap-1.5 text-xs">
                        <Badge tone={rerun.same_mode ? "ok" : "warn"}>{rerun.same_mode ? "same answer mode" : "answer mode changed"}</Badge>
                        <Badge tone={rerun.same_citations ? "ok" : "warn"}>citation overlap {(rerun.citation_overlap * 100).toFixed(0)}%</Badge>
                        <Badge>{humanize(rerun.replay.answer_mode)}</Badge>
                      </div>
                    ) : null}
                  </div>
                ) : null}
              </div>
            </Card>
          ) : null}

          <Card>
            <CardHeader title={selected ? nodeLabel(selected) : "Node inspector"} subtitle={selected ?? "Click a node"} icon="eye" />
            <div className="space-y-3 p-3 text-sm">
              {selected ? (
                <>
                  <p className="text-muted">{DESCRIPTIONS[selected] ?? "A node of the compiled graph."}</p>
                  <KeyValue
                    rows={[
                      ["Telemetry stage", graph?.stages?.[selected] ?? "–"],
                      ["Visits", String(selectedStats?.visits ?? 0)],
                      ["Time", formatMs(selectedStats?.totalMs)],
                      ["Status", selectedStats?.lastStatus ?? "not reached"],
                    ]}
                  />
                  {selectedStats && Object.keys(selectedStats.lastDetail).length ? (
                    <div>
                      <div className="mb-1 text-xs font-semibold text-muted uppercase">State written (last visit)</div>
                      <dl className="grid grid-cols-[auto_1fr] gap-x-3 gap-y-0.5 rounded-lg bg-surface-2 p-2 font-mono text-[11px]">
                        {Object.entries(selectedStats.lastDetail).map(([k, v]) => (
                          <div key={k} className="contents">
                            <dt className="text-muted">{k}</dt>
                            <dd className="break-all text-text">{String(v)}</dd>
                          </div>
                        ))}
                      </dl>
                    </div>
                  ) : null}
                </>
              ) : (
                <p className="text-muted">Select a node to see what it does and the state it wrote on the current run.</p>
              )}
            </div>
          </Card>

          {events.length && which === "query" ? (
            <Card>
              <CardHeader title="Timeline" icon="clock" subtitle={`${events.length} node visits`} />
              <ol className="max-h-72 space-y-0.5 overflow-y-auto p-3 text-xs">
                {events.map((e, i) => (
                  <li key={i}>
                    <button
                      type="button"
                      onClick={() => setSelected(e.node)}
                      className={cx("flex w-full items-center gap-2 rounded px-1.5 py-0.5 text-left hover:bg-surface-2", selected === e.node && "bg-surface-2")}
                    >
                      <span className="w-5 text-right text-subtle tabular-nums">{i + 1}</span>
                      <Icon name={e.status === "ok" ? "check" : "alert"} size={11} className={e.status === "ok" ? "text-accent" : "text-rose-500"} />
                      <span className="flex-1 truncate">{nodeLabel(e.node)}</span>
                      <span className="tabular-nums text-muted">{formatMs(e.duration_ms)}</span>
                    </button>
                  </li>
                ))}
              </ol>
            </Card>
          ) : null}
        </aside>
      </div>
    </div>
  );
}
