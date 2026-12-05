/** Screen 6: evaluation runs, per-question drill-down, ablations, version leaderboard and the sweep frontier. */
import { useMemo, useRef, useState } from "react";
import { isApiError } from "../api/client";
import { api } from "../api/endpoints";
import type { EvalConfigSummary, EvalQuestionResult, EvalRun, KpiHistoryRow, MetricValue, SweepResult } from "../api/types";
import { axisStyle, EChart, usePalette, type EChartOption } from "../components/EChart";
import { Icon } from "../components/Icon";
import {
  Badge,
  Button,
  Card,
  CardHeader,
  cx,
  Drawer,
  Empty,
  ErrorState,
  Input,
  KeyValue,
  Loading,
  Mono,
  PageHeader,
  SectionTitle,
  Select,
} from "../components/ui";
import { ANSWER_MODE_COLORS, answerModeTone } from "../lib/colors";
import { formatDateTime, formatMs, formatPct, formatScore, formatUsd, humanize, isNum } from "../lib/format";
import { gateValue, mainSummary } from "../lib/kpis";
import { buildHash } from "../lib/router";
import { useSession } from "../state/session";
import { toast } from "../state/store";
import { useApi } from "../state/useApi";

const METRICS: { key: string; label: string; scale?: number; pct?: boolean }[] = [
  { key: "context_recall", label: "Context recall" },
  { key: "faithfulness", label: "Faithfulness" },
  { key: "citation_coverage", label: "Citation coverage" },
  { key: "multi_hop_accuracy", label: "Multi-hop accuracy" },
  { key: "token_reduction", label: "Token reduction", scale: 100, pct: true },
  { key: "delivered_faithfulness", label: "Delivered faithfulness" },
];

function metric(summary: EvalConfigSummary | undefined, key: string): MetricValue | undefined {
  const value = summary?.[key];
  return value && typeof value === "object" && "value" in value ? (value as MetricValue) : undefined;
}

function fmt(value: number | null | undefined, pct?: boolean, scale = 1): string {
  if (!isNum(value)) return "–";
  return pct ? formatPct(value * scale) : formatScore(value * scale, 3);
}

type Source = { kind: "server"; name: string } | { kind: "latest" } | { kind: "file"; name: string; run: EvalRun };

export default function EvalLab() {
  const session = useSession();
  const runs = useApi(() => api.evalRuns(), []);
  const runsUnavailable = isApiError(runs.error) && runs.error.unavailable;
  // Fallback: the last evaluation published with the KPIs (needs telemetry:read, like the KPI board).
  const kpis = useApi(() => api.kpis(3600), [], {
    enabled: session.can("telemetry:read") && (runsUnavailable || (runs.data?.length ?? 0) === 0),
  });
  const [picked, setPicked] = useState<Source | null>(null);
  const fileInput = useRef<HTMLInputElement>(null);

  const firstName = runs.data?.[0]?.name;
  const source: Source | null = picked ?? (firstName ? { kind: "server", name: firstName } : kpis.data?.evaluation ? { kind: "latest" } : null);
  const serverName = source?.kind === "server" ? source.name : null;
  const serverRun = useApi(() => api.evalRun(serverName ?? ""), [serverName], { enabled: !!serverName, keepPrevious: false });

  const run: EvalRun | null =
    source?.kind === "file" ? source.run : source?.kind === "server" ? serverRun.data : source?.kind === "latest" ? (kpis.data?.evaluation ?? null) : null;

  const openFile = async (file: File) => {
    try {
      const parsed = JSON.parse(await file.text()) as EvalRun;
      if (!parsed || typeof parsed !== "object" || !parsed.configs || !Array.isArray(parsed.results)) {
        toast("That file is not an evaluation result (it needs configs and results).", "bad");
        return;
      }
      setPicked({ kind: "file", name: file.name, run: parsed });
      toast(`Opened ${file.name} (read in the browser, not uploaded)`, "ok");
    } catch {
      toast("Could not read that file as JSON.", "bad");
    }
  };

  const loading = runs.loading || (runsUnavailable && kpis.loading) || (!!serverName && serverRun.loading && !serverRun.data);
  return (
    <div className="mx-auto max-w-[1600px] space-y-4" data-tour="eval">
      <PageHeader
        title="Evaluation lab"
        icon="flask"
        description="Golden-set results with 95% confidence intervals, per-question drill-down, ablations, the version leaderboard and the hyperparameter sweep."
        actions={
          <>
            {runs.data?.length ? (
              <>
                <label htmlFor="eval-run" className="sr-only">
                  Evaluation run
                </label>
                <Select
                  id="eval-run"
                  value={source?.kind === "server" ? source.name : ""}
                  onChange={(e) => setPicked(e.target.value ? { kind: "server", name: e.target.value } : null)}
                >
                  {source?.kind === "file" ? <option value="">{source.name} (file)</option> : null}
                  {runs.data.map((r) => (
                    <option key={r.name} value={r.name}>
                      {r.name} · {r.mode} · {formatDateTime(r.run_at).slice(0, 16)}
                    </option>
                  ))}
                </Select>
              </>
            ) : null}
            <input
              ref={fileInput}
              type="file"
              accept="application/json,.json"
              className="sr-only"
              aria-label="Open an evaluation results file"
              data-testid="eval-file"
              onChange={(e) => {
                const file = e.target.files?.[0];
                if (file) void openFile(file);
                e.target.value = "";
              }}
            />
            <Button icon="file" onClick={() => fileInput.current?.click()}>
              Open results file
            </Button>
          </>
        }
      />

      {loading && !run ? (
        <Card>
          <Loading label="Loading evaluation runs…" />
        </Card>
      ) : !run ? (
        <Card>
          {runs.error && !runsUnavailable ? (
            <ErrorState error={runs.error} what="evaluation runs" onRetry={runs.reload} />
          ) : serverRun.error ? (
            <ErrorState error={serverRun.error} what="that run" onRetry={serverRun.reload} />
          ) : (
            <Empty
              icon="flask"
              title={runsUnavailable ? "Evaluation runs are not available on this server" : "No evaluation run yet"}
              action={
                <Button icon="file" variant="primary" onClick={() => fileInput.current?.click()}>
                  Open a results file
                </Button>
              }
            >
              {runsUnavailable ? (
                <>
                  This API build does not serve <code className="font-mono">/api/v1/eval/runs</code> yet, and no{" "}
                  <code className="font-mono">latest.json</code> is published. Open a file from{" "}
                  <code className="font-mono">tests/eval/results/</code> (for example <code className="font-mono">mock-test-ablations.json</code>); it is read in
                  the browser and never uploaded.
                </>
              ) : (
                <>
                  Run <code className="font-mono">make eval</code> to produce one, or open a results file.
                </>
              )}
            </Empty>
          )}
        </Card>
      ) : (
        <RunView run={run} label={source?.kind === "file" ? source.name : source?.kind === "server" ? source.name : "latest.json"} />
      )}

      <div className="grid grid-cols-1 gap-4 xl:grid-cols-2">
        <Leaderboard />
        <SweepFrontier />
      </div>
    </div>
  );
}

// --- one run ---------------------------------------------------------------------------------------------

function RunView({ run, label }: { run: EvalRun; label: string }) {
  const summary = mainSummary(run);
  const configs = Object.entries(run.configs);
  const mainKey = run.configs.graph ? "graph" : (configs[0]?.[0] ?? "graph");
  return (
    <>
      <Card>
        <CardHeader
          title={`Run ${label}`}
          subtitle={`${formatDateTime(run.run_at)} · ${run.mode} mode · ${run.golden_version ?? "golden set"} · splits ${(run.splits ?? []).join(", ") || "–"}`}
          icon="flask"
          actions={
            run.gate ? (
              <Badge tone={Object.values(run.gate).every((g) => g.pass) ? "ok" : "warn"} dot>
                gate {Object.values(run.gate).filter((g) => g.pass).length}/{Object.keys(run.gate).length}
              </Badge>
            ) : null
          }
        />
        <div className="space-y-4 p-4">
          <div className="grid grid-cols-1 gap-3 min-[420px]:grid-cols-2 md:grid-cols-3 xl:grid-cols-6">
            {METRICS.map((m) => {
              const value = metric(summary, m.key);
              const gate = run.gate?.[m.key];
              const threshold = gate ? gateValue(m.key, gate.threshold) : null;
              return (
                <div key={m.key} className={cx("rounded-xl border p-3", gate && !gate.pass ? "border-rose-300 dark:border-rose-800" : "border-line")}>
                  <div className="flex items-start justify-between gap-1 text-xs font-medium text-muted">
                    {m.label}
                    {gate ? (
                      <Badge tone={gate.pass ? "ok" : "bad"} dot>
                        {gate.pass ? "pass" : "fail"}
                      </Badge>
                    ) : null}
                  </div>
                  <div className="mt-1 text-2xl font-semibold tabular-nums text-text">{fmt(value?.value, m.pct, m.scale)}</div>
                  {value?.ci95 ? (
                    <CiBar low={value.ci95[0]} high={value.ci95[1]} value={value.value ?? 0} threshold={gate?.threshold ?? null} />
                  ) : null}
                  <div className="mt-1 text-[11px] text-subtle">
                    {value?.ci95 ? `95% CI ${fmt(value.ci95[0], m.pct, m.scale)}–${fmt(value.ci95[1], m.pct, m.scale)}` : ""}
                    {value?.n ? ` · n=${value.n}` : ""}
                    {threshold !== null ? ` · target ${m.pct ? formatPct(threshold, 0) : formatScore(threshold, 2)}` : ""}
                  </div>
                </div>
              );
            })}
          </div>
          <div className="grid grid-cols-1 gap-4 md:grid-cols-2 2xl:grid-cols-3">
            <div>
              <SectionTitle>Run</SectionTitle>
              <KeyValue
                rows={[
                  ["Questions", String(summary?.questions ?? run.results.filter((r) => (r.config ?? mainKey) === mainKey).length)],
                  ["Duration", isNum(run.duration_s) ? `${run.duration_s.toFixed(1)} s` : "–"],
                  ["Spend", formatUsd(run.spend_usd)],
                  ...Object.entries(run.models ?? {}).map(([k, v]): [string, string] => [`${humanize(k)} model`, v]),
                  ["Graph version", <Mono key="g">{[...new Set(Object.values(run.graph_versions ?? {}))].join(", ") || "–"}</Mono>],
                ]}
              />
            </div>
            <div>
              <SectionTitle>Latency (first pass)</SectionTitle>
              <KeyValue
                rows={[
                  ["P50", formatMs(summary?.latency_ms_all_first_pass?.p50)],
                  ["P95", formatMs(summary?.latency_ms_all_first_pass?.p95)],
                  ...Object.entries(summary?.latency_ms ?? {}).map(([mode, l]): [string, string] => [humanize(mode), `${formatMs(l.p50)} / ${formatMs(l.p95)} (n=${l.n ?? "–"})`]),
                ]}
              />
            </div>
            <div>
              <SectionTitle>Answer modes and loops</SectionTitle>
              <div className="flex flex-wrap gap-1.5">
                {Object.entries(summary?.answer_modes ?? {}).map(([mode, n]) => (
                  <Badge key={mode} tone={answerModeTone(mode)}>
                    {humanize(mode)} {n}
                  </Badge>
                ))}
              </div>
              <div className="mt-2 flex flex-wrap gap-1.5">
                {Object.entries(summary?.loops ?? {}).map(([loop, n]) => (
                  <Badge key={loop} tone="violet">
                    {humanize(loop)} {n}
                  </Badge>
                ))}
              </div>
              {Object.keys(run.hyperparameters ?? {}).length ? (
                <p className="mt-2 text-xs text-muted">
                  {Object.entries(run.hyperparameters ?? {})
                    .filter(([k]) => ["max_hops", "prune_top_k_edges", "rrf_k", "cache_cosine_threshold"].includes(k))
                    .map(([k, v]) => `${humanize(k)} ${v}`)
                    .join(" · ")}
                </p>
              ) : null}
            </div>
          </div>
        </div>
      </Card>

      {configs.length > 1 ? <Ablations run={run} /> : null}

      <div className="grid grid-cols-1 gap-4 xl:grid-cols-2">
        <ByHops summary={summary} />
        <ByKind summary={summary} results={run.results.filter((r) => (r.config ?? mainKey) === mainKey)} />
      </div>

      <Questions run={run} mainKey={mainKey} />
    </>
  );
}

function CiBar({ low, high, value, threshold }: { low: number; high: number; value: number; threshold: number | null }) {
  // all on a 0..1 scale
  const clamp = (x: number) => Math.max(0, Math.min(1, x)) * 100;
  return (
    <div className="relative mt-2 h-1.5 rounded-full bg-surface-3" aria-hidden>
      <div className="absolute inset-y-0 rounded-full bg-accent/40" style={{ left: `${clamp(low)}%`, width: `${Math.max(1, clamp(high) - clamp(low))}%` }} />
      <div className="absolute top-1/2 h-2.5 w-0.5 -translate-y-1/2 rounded bg-accent" style={{ left: `${clamp(value)}%` }} />
      {threshold !== null ? <div className="absolute -top-0.5 h-2.5 w-px bg-rose-500" style={{ left: `${clamp(threshold)}%` }} title="target" /> : null}
    </div>
  );
}

function Ablations({ run }: { run: EvalRun }) {
  const p = usePalette();
  const rows = Object.entries(run.configs);
  const cols: { key: string; label: string; pct?: boolean; scale?: number; lowerBetter?: boolean; latency?: boolean }[] = [
    { key: "context_recall", label: "Recall" },
    { key: "faithfulness", label: "Faithfulness" },
    { key: "citation_coverage", label: "Coverage" },
    { key: "multi_hop_accuracy", label: "Multi-hop acc." },
    { key: "token_reduction", label: "Token reduction", pct: true, scale: 100 },
    { key: "p95", label: "P95 latency", lowerBetter: true, latency: true },
  ];
  const valueOf = (summary: EvalConfigSummary, key: string): number | null =>
    key === "p95" ? (summary.latency_ms_all_first_pass?.p95 ?? null) : (metric(summary, key)?.value ?? null);
  const best: Record<string, number | null> = {};
  for (const c of cols) {
    const values = rows.map(([, r]) => valueOf(r.summary, c.key)).filter(isNum);
    best[c.key] = values.length ? (c.lowerBetter ? Math.min(...values) : Math.max(...values)) : null;
  }
  const option = useMemo<EChartOption>(
    () => ({
      grid: { left: 40, right: 12, top: 30, bottom: 60 },
      tooltip: { trigger: "axis", ...p.tooltip },
      legend: { top: 0, right: 0, textStyle: { color: p.muted, fontSize: 11 } },
      xAxis: { type: "category", data: rows.map(([k]) => k), ...axisStyle(p, { splitLine: { show: false }, axisLabel: { color: p.muted, fontSize: 11, rotate: 20 } }) },
      yAxis: { type: "value", min: 0, max: 1, ...axisStyle(p) },
      series: [
        { name: "Recall", type: "bar", barMaxWidth: 18, color: "#14b8a6", data: rows.map(([, r]) => metric(r.summary, "context_recall")?.value ?? null) },
        { name: "Multi-hop acc.", type: "bar", barMaxWidth: 18, color: "#6366f1", data: rows.map(([, r]) => metric(r.summary, "multi_hop_accuracy")?.value ?? null) },
        { name: "Token reduction", type: "bar", barMaxWidth: 18, color: "#f59e0b", data: rows.map(([, r]) => metric(r.summary, "token_reduction")?.value ?? null) },
      ],
    }),
    [p, rows],
  );
  return (
    <Card>
      <CardHeader title="Ablations" subtitle="The same questions under each configuration; the best value per column is highlighted" icon="layers" />
      <div className="grid grid-cols-1 gap-4 p-4 xl:grid-cols-[minmax(0,3fr)_minmax(0,2fr)]">
        <div className="overflow-x-auto">
          <table className="w-full min-w-[640px] text-sm">
            <thead className="text-left text-xs text-muted">
              <tr>
                <th className="py-1.5 pr-2 font-medium">Configuration</th>
                {cols.map((c) => (
                  <th key={c.key} className="px-2 py-1.5 text-right font-medium">
                    {c.label}
                  </th>
                ))}
              </tr>
            </thead>
            <tbody>
              {rows.map(([key, r]) => (
                <tr key={key} className="border-t border-line">
                  <td className="py-1.5 pr-2">
                    <div className="font-medium text-text">{key}</div>
                    <div className="text-xs text-muted">{r.label}</div>
                  </td>
                  {cols.map((c) => {
                    const v = valueOf(r.summary, c.key);
                    const isBest = isNum(v) && v === best[c.key] && rows.length > 1;
                    return (
                      <td key={c.key} className={cx("px-2 py-1.5 text-right tabular-nums", isBest ? "font-semibold text-emerald-700 dark:text-emerald-400" : "text-text")}>
                        {c.latency ? formatMs(v) : fmt(v, c.pct, c.scale)}
                      </td>
                    );
                  })}
                </tr>
              ))}
            </tbody>
          </table>
        </div>
        <EChart option={option} height={240} ariaLabel="Recall, multi-hop accuracy and token reduction per configuration" />
      </div>
    </Card>
  );
}

function ByHops({ summary }: { summary: EvalConfigSummary | undefined }) {
  const hops = [...new Set([...Object.keys(summary?.context_recall_by_hops ?? {}), ...Object.keys(summary?.accuracy_by_hops ?? {})])].sort();
  return (
    <Card>
      <CardHeader title="By hop count" subtitle="Harder questions need more hops; the CI shows how sure each number is" icon="branch" />
      {hops.length === 0 ? (
        <Empty title="No per-hop breakdown in this run" className="py-6" />
      ) : (
        <div className="overflow-x-auto p-4">
          <table className="w-full text-sm">
            <thead className="text-left text-xs text-muted">
              <tr>
                <th className="py-1.5 font-medium">Hops</th>
                <th className="py-1.5 text-right font-medium">n</th>
                <th className="py-1.5 text-right font-medium">Context recall</th>
                <th className="py-1.5 text-right font-medium">Accuracy</th>
              </tr>
            </thead>
            <tbody>
              {hops.map((h) => {
                const r = summary?.context_recall_by_hops?.[h];
                const a = summary?.accuracy_by_hops?.[h];
                return (
                  <tr key={h} className="border-t border-line">
                    <td className="py-1.5 font-medium text-text">{h}-hop</td>
                    <td className="py-1.5 text-right tabular-nums text-muted">{r?.n ?? a?.n ?? "–"}</td>
                    <td className="py-1.5 text-right tabular-nums">
                      {fmt(r?.value)} {r?.ci95 ? <span className="text-xs text-subtle">[{fmt(r.ci95[0])}, {fmt(r.ci95[1])}]</span> : null}
                    </td>
                    <td className="py-1.5 text-right tabular-nums">
                      {fmt(a?.value)} {a?.ci95 ? <span className="text-xs text-subtle">[{fmt(a.ci95[0])}, {fmt(a.ci95[1])}]</span> : null}
                    </td>
                  </tr>
                );
              })}
            </tbody>
          </table>
        </div>
      )}
    </Card>
  );
}

function ByKind({ summary, results }: { summary: EvalConfigSummary | undefined; results: EvalQuestionResult[] }) {
  const counts = new Map<string, number>();
  for (const r of results) counts.set(r.kind, (counts.get(r.kind) ?? 0) + 1);
  const kinds = [...new Set([...Object.keys(summary?.context_recall_by_kind ?? {}), ...Object.keys(summary?.accuracy_by_kind ?? {})])].sort(
    (a, b) => (summary?.accuracy_by_kind?.[a] ?? 0) - (summary?.accuracy_by_kind?.[b] ?? 0),
  );
  return (
    <Card>
      <CardHeader title="By question kind" subtitle="Sorted by accuracy, weakest first" icon="filter" />
      {kinds.length === 0 ? (
        <Empty title="No per-kind breakdown in this run" className="py-6" />
      ) : (
        <div className="max-h-80 overflow-auto p-4">
          <table className="w-full text-sm">
            <thead className="sticky top-0 bg-surface text-left text-xs text-muted">
              <tr>
                <th className="py-1.5 font-medium">Kind</th>
                <th className="py-1.5 text-right font-medium">n</th>
                <th className="py-1.5 text-right font-medium">Recall</th>
                <th className="py-1.5 text-right font-medium">Accuracy</th>
              </tr>
            </thead>
            <tbody>
              {kinds.map((k) => {
                const acc = summary?.accuracy_by_kind?.[k];
                return (
                  <tr key={k} className="border-t border-line">
                    <td className="py-1.5 text-text">{humanize(k)}</td>
                    <td className="py-1.5 text-right tabular-nums text-muted">{counts.get(k) ?? "–"}</td>
                    <td className="py-1.5 text-right tabular-nums">{fmt(summary?.context_recall_by_kind?.[k])}</td>
                    <td className={cx("py-1.5 text-right tabular-nums", isNum(acc) && acc < 0.5 ? "text-rose-600 dark:text-rose-400" : "")}>{fmt(acc)}</td>
                  </tr>
                );
              })}
            </tbody>
          </table>
        </div>
      )}
    </Card>
  );
}

// --- per-question ----------------------------------------------------------------------------------------

function Questions({ run, mainKey }: { run: EvalRun; mainKey: string }) {
  const configKeys = Object.keys(run.configs);
  const [config, setConfig] = useState(mainKey);
  const [hops, setHops] = useState("all");
  const [outcome, setOutcome] = useState("all");
  const [kind, setKind] = useState("all");
  const [search, setSearch] = useState("");
  const [openId, setOpenId] = useState<string | null>(null);

  const forConfig = useMemo(() => run.results.filter((r) => (r.config ?? mainKey) === config), [run, config, mainKey]);
  const kinds = useMemo(() => [...new Set(forConfig.map((r) => r.kind))].sort(), [forConfig]);
  const rows = forConfig.filter(
    (r) =>
      (hops === "all" || String(r.hops) === hops) &&
      (kind === "all" || r.kind === kind) &&
      (outcome === "all" || (outcome === "wrong" ? r.correct === false : outcome === "right" ? r.correct === true : (r.recall ?? 1) < 1)) &&
      (!search || r.id.toLowerCase().includes(search.toLowerCase())),
  );
  const open = rows.find((r) => r.id === openId) ?? forConfig.find((r) => r.id === openId) ?? null;
  const wrong = forConfig.filter((r) => r.correct === false).length;

  return (
    <Card>
      <CardHeader
        title="Per-question results"
        subtitle={`${forConfig.length} questions · ${wrong} not fully correct. Click a row for the missing facts.`}
        icon="chat"
      />
      <div className="flex flex-wrap items-center gap-2 border-b border-line px-4 py-2.5">
        {configKeys.length > 1 ? (
          <Select aria-label="Configuration" value={config} onChange={(e) => setConfig(e.target.value)}>
            {configKeys.map((k) => (
              <option key={k} value={k}>
                {k}
              </option>
            ))}
          </Select>
        ) : null}
        <Select aria-label="Hop count" value={hops} onChange={(e) => setHops(e.target.value)}>
          <option value="all">All hops</option>
          <option value="1">1-hop</option>
          <option value="2">2-hop</option>
          <option value="3">3-hop</option>
        </Select>
        <Select aria-label="Question kind" value={kind} onChange={(e) => setKind(e.target.value)}>
          <option value="all">All kinds</option>
          {kinds.map((k) => (
            <option key={k} value={k}>
              {humanize(k)}
            </option>
          ))}
        </Select>
        <Select aria-label="Outcome" value={outcome} onChange={(e) => setOutcome(e.target.value)}>
          <option value="all">Any outcome</option>
          <option value="wrong">Not fully correct</option>
          <option value="right">Correct</option>
          <option value="recall">Recall below 1</option>
        </Select>
        <Input aria-label="Search question ID" placeholder="Question ID" value={search} onChange={(e) => setSearch(e.target.value)} className="w-32" />
        <span className="ml-auto text-xs text-muted">{rows.length} shown</span>
      </div>
      <div>
        <div className="max-h-[36rem] overflow-auto">
          <table className="w-full min-w-[720px] text-sm">
            <thead className="sticky top-0 z-10 bg-surface-2 text-left text-xs text-muted">
              <tr>
                <th className="px-4 py-2 font-medium">ID</th>
                <th className="px-2 py-2 font-medium">Kind</th>
                <th className="px-2 py-2 text-right font-medium">Hops</th>
                <th className="px-2 py-2 font-medium">Mode</th>
                <th className="px-2 py-2 text-right font-medium">Recall</th>
                <th className="px-2 py-2 text-right font-medium">Faithful.</th>
                <th className="px-2 py-2 text-center font-medium">Correct</th>
                <th className="px-4 py-2 text-right font-medium">Latency</th>
              </tr>
            </thead>
            <tbody>
              {rows.map((r) => (
                <tr
                  key={`${r.config}-${r.id}`}
                  onClick={() => setOpenId(r.id)}
                  className={cx("cursor-pointer border-t border-line hover:bg-surface-2", openId === r.id && "bg-accent-soft")}
                >
                  <td className="px-4 py-1.5">
                    <button type="button" className="font-mono text-xs font-medium text-accent hover:underline" onClick={() => setOpenId(r.id)}>
                      {r.id}
                    </button>
                  </td>
                  <td className="px-2 py-1.5 text-xs text-text">{humanize(r.kind)}</td>
                  <td className="px-2 py-1.5 text-right tabular-nums">{r.hops}</td>
                  <td className="px-2 py-1.5">
                    <span className="inline-flex items-center gap-1 text-xs">
                      <span className="h-2 w-2 rounded-full" style={{ background: ANSWER_MODE_COLORS[r.answer_mode] ?? "#94a3b8" }} />
                      {humanize(r.answer_mode)}
                    </span>
                  </td>
                  <td className={cx("px-2 py-1.5 text-right tabular-nums", isNum(r.recall) && r.recall < 1 && "text-amber-700 dark:text-amber-400")}>{fmt(r.recall)}</td>
                  <td className="px-2 py-1.5 text-right tabular-nums">{fmt(r.faithfulness)}</td>
                  <td className="px-2 py-1.5 text-center">
                    {r.correct === true ? (
                      <Icon name="check" size={14} className="inline text-emerald-600" />
                    ) : r.correct === false ? (
                      <Icon name="x" size={14} className="inline text-rose-600" />
                    ) : (
                      <span className="text-subtle">–</span>
                    )}
                  </td>
                  <td className="px-4 py-1.5 text-right tabular-nums text-muted">{formatMs(r.latency_ms)}</td>
                </tr>
              ))}
            </tbody>
          </table>
          {rows.length === 0 ? <Empty title="No questions match these filters" className="py-6" /> : null}
        </div>
      </div>
      <Drawer
        open={open !== null}
        onClose={() => setOpenId(null)}
        title={open ? `Question ${open.id}` : ""}
        subtitle={open ? `${humanize(open.kind)} · ${open.hops}-hop · ${config}` : ""}
      >
        {open ? (
          <div className="space-y-4 text-sm">
            <div className="flex flex-wrap gap-1.5">
              {open.correct === false ? <Badge tone="bad">not fully correct</Badge> : open.correct ? <Badge tone="ok">correct</Badge> : null}
              <Badge tone={answerModeTone(open.answer_mode)}>{humanize(open.answer_mode)}</Badge>
              {open.cache_hit ? <Badge tone="info">cache hit</Badge> : null}
            </div>
            <KeyValue
              rows={[
                ["Split", open.split],
                ["Tenant", open.tenant ?? "–"],
                ["Recall", fmt(open.recall)],
                ["Faithfulness", fmt(open.faithfulness)],
                ["Citation coverage", fmt(open.citation_coverage)],
                ["Latency", formatMs(open.latency_ms)],
              ]}
            />
            <div>
              <SectionTitle>Missing key facts</SectionTitle>
              {open.missing_facts.length ? (
                <ul className="list-disc space-y-1 pl-5 text-text">
                  {open.missing_facts.map((f, i) => (
                    <li key={i}>{f}</li>
                  ))}
                </ul>
              ) : (
                <p className="text-muted">None: every key fact was in the answer.</p>
              )}
            </div>
            {open.errors?.length ? <p className="text-xs text-rose-700 dark:text-rose-300">Errors: {open.errors.join(", ")}</p> : null}
            <div className="flex flex-wrap gap-3">
              <a className="inline-flex items-center gap-1 text-accent hover:underline" href={buildHash("dag", [], { trace: open.trace_id })}>
                <Icon name="dag" size={14} /> Replay in the DAG
              </a>
              <a className="inline-flex items-center gap-1 text-accent hover:underline" href={buildHash("trace", [open.trace_id])}>
                <Icon name="link" size={14} /> Open the trace
              </a>
            </div>
            <p className="text-xs text-subtle">
              Trace <Mono>{open.trace_id}</Mono>. Traces from an offline run are only available on the server that ran it.
            </p>
          </div>
        ) : null}
      </Drawer>
    </Card>
  );
}

// --- leaderboard and sweep -------------------------------------------------------------------------------

function Leaderboard() {
  const history = useApi(() => api.kpiHistory(), []);
  const rows = useMemo(() => [...(history.data ?? [])].sort((a, b) => b.run_at.localeCompare(a.run_at)), [history.data]);
  const versions = (r: KpiHistoryRow) => (typeof r.graph_versions === "string" ? r.graph_versions : [...new Set(Object.values(r.graph_versions))].join(", "));
  return (
    <Card>
      <CardHeader title="Version leaderboard" subtitle="Every evaluation run by graph, prompt and model version" icon="history" />
      {history.error ? (
        <ErrorState error={history.error} what="KPI history" onRetry={history.reload} />
      ) : !history.data ? (
        <Loading />
      ) : rows.length === 0 ? (
        <Empty title="No runs recorded yet" />
      ) : (
        <div className="max-h-96 overflow-auto">
          <table className="w-full min-w-[620px] text-sm">
            <thead className="sticky top-0 bg-surface-2 text-left text-xs text-muted">
              <tr>
                <th className="px-4 py-2 font-medium">Run</th>
                <th className="px-2 py-2 font-medium">Versions</th>
                <th className="px-2 py-2 text-right font-medium">Recall</th>
                <th className="px-2 py-2 text-right font-medium">Faithful.</th>
                <th className="px-2 py-2 text-right font-medium">Multi-hop</th>
                <th className="px-2 py-2 text-right font-medium">Tokens saved</th>
                <th className="px-4 py-2 text-center font-medium">Gate</th>
              </tr>
            </thead>
            <tbody>
              {rows.map((r, i) => (
                <tr key={`${r.name}-${i}`} className="border-t border-line">
                  <td className="px-4 py-1.5">
                    <div className="font-medium text-text">{r.name}</div>
                    <div className="text-xs text-subtle">
                      {formatDateTime(r.run_at).slice(0, 16)} · {r.mode}
                    </div>
                  </td>
                  <td className="px-2 py-1.5 text-xs text-muted">
                    <div className="font-mono">{versions(r)}</div>
                    <div>
                      {r.prompt_version} · {r.model}
                    </div>
                  </td>
                  <td className="px-2 py-1.5 text-right tabular-nums">{fmt(r.context_recall)}</td>
                  <td className="px-2 py-1.5 text-right tabular-nums">{fmt(r.faithfulness)}</td>
                  <td className="px-2 py-1.5 text-right tabular-nums">{fmt(r.multi_hop_accuracy)}</td>
                  <td className="px-2 py-1.5 text-right tabular-nums">{isNum(r.token_reduction) ? formatPct(r.token_reduction <= 1 ? r.token_reduction * 100 : r.token_reduction) : "–"}</td>
                  <td className="px-4 py-1.5 text-center">
                    {r.gate_pass === null ? <span className="text-subtle">–</span> : <Badge tone={r.gate_pass ? "ok" : "bad"}>{r.gate_pass ? "pass" : "fail"}</Badge>}
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}
    </Card>
  );
}

function SweepFrontier() {
  const sweep = useApi(() => api.sweepsLatest(), []);
  return (
    <Card>
      <CardHeader title="Hyperparameter sweep" subtitle="Recall against token reduction; colour is P95 latency, the ring marks the recommendation" icon="sliders" />
      {sweep.error ? (
        <ErrorState error={sweep.error} what="the sweep" onRetry={sweep.reload} />
      ) : !sweep.data ? (
        <Loading />
      ) : sweep.data.points.length === 0 ? (
        <Empty title="The sweep has no points" />
      ) : (
        <SweepChart sweep={sweep.data} />
      )}
    </Card>
  );
}

function SweepChart({ sweep }: { sweep: SweepResult }) {
  const p = usePalette();
  const rec = sweep.recommended;
  const option = useMemo<EChartOption>(() => {
    const lat = sweep.points.map((pt) => pt.p95_ms);
    const tr = (v: number) => (v <= 1 ? v * 100 : v);
    return {
      grid: { left: 52, right: 70, top: 20, bottom: 44 },
      tooltip: {
        ...p.tooltip,
        formatter: (params: { data: number[] }) => {
          const [x, y, ms, hops, k, rrf] = params.data;
          return `hops ${hops} · top-k ${k} · rrf_k ${rrf}<br/>recall ${formatScore(y, 3)} · tokens saved ${formatPct(x)}<br/>P95 ${formatMs(ms)}`;
        },
      },
      xAxis: { type: "value", name: "token reduction %", nameLocation: "middle", nameGap: 28, scale: true, ...axisStyle(p) },
      yAxis: { type: "value", name: "context recall", scale: true, ...axisStyle(p) },
      visualMap: {
        dimension: 2,
        min: Math.min(...lat),
        max: Math.max(...lat, Math.min(...lat) + 1),
        right: 0,
        top: "middle",
        itemHeight: 120,
        text: ["slow", "fast"],
        textStyle: { color: p.muted, fontSize: 10 },
        inRange: { color: ["#14b8a6", "#f59e0b", "#ef4444"] },
      },
      series: [
        {
          type: "scatter",
          symbolSize: 11,
          data: sweep.points.map((pt) => [tr(pt.token_reduction), pt.context_recall, pt.p95_ms, pt.max_hops, pt.prune_top_k_edges, pt.rrf_k]),
          markPoint: undefined,
        },
        ...(rec && isNum(rec.token_reduction) && isNum(rec.context_recall)
          ? [
              {
                type: "scatter",
                symbolSize: 22,
                itemStyle: { color: "transparent", borderColor: p.text, borderWidth: 2 },
                data: [[tr(rec.token_reduction), rec.context_recall, rec.p95_ms ?? 0, rec.max_hops ?? 0, rec.prune_top_k_edges ?? 0, rec.rrf_k ?? 0]],
                z: 5,
              },
            ]
          : []),
      ],
    };
  }, [p, sweep, rec]);
  return (
    <div className="space-y-2 p-4">
      <EChart option={option} height={300} ariaLabel="Sweep frontier: context recall against token reduction" />
      {rec ? (
        <p className="text-xs text-muted">
          Recommended: max hops {rec.max_hops ?? "–"}, top-k {rec.prune_top_k_edges ?? "–"}, rrf_k {rec.rrf_k ?? "–"}
          {isNum(rec.cache_cosine_threshold) ? `, cache threshold ${rec.cache_cosine_threshold}` : ""} · swept {formatDateTime(sweep.run_at)}
        </p>
      ) : null}
    </div>
  );
}
