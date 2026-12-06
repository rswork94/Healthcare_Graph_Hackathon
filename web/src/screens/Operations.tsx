/**
 * Screen 4: KPIs against targets, live telemetry, dependency breakers and SLO burn rates, the SRE ladder,
 * incidents with RCA and their lifecycle, remediation that needs approval, and chaos drills.
 */
import { useEffect, useMemo, useRef, useState } from "react";
import { describeError } from "../api/client";
import { api } from "../api/endpoints";
import type { FaultKind, Incident, Kpis, SreDescribe, TelemetryPoint, TelemetrySummary } from "../api/types";
import { axisStyle, EChart, usePalette, type ChartPalette, type EChartOption } from "../components/EChart";
import { Icon, type IconName } from "../components/Icon";
import { Markdown } from "../components/Markdown";
import { DependencyBoard, IncidentLifecyclePanel, Remediations, SloBoard } from "../components/ops/Reliability";
import {
  Badge,
  Button,
  Card,
  CardHeader,
  cx,
  Drawer,
  Empty,
  ErrorState,
  IconButton,
  Input,
  KeyValue,
  Loading,
  Locked,
  Meter,
  Mono,
  PageHeader,
  SectionTitle,
  Segmented,
  Select,
  Stat,
} from "../components/ui";
import { ANSWER_MODE_COLORS, breakerTone, type Tone } from "../lib/colors";
import { formatAgo, formatInt, formatMs, formatRatio, formatTime, formatUsd, humanize, isNum, middleTruncate } from "../lib/format";
import { formatKpi, KPI_DEFS, kpiReadings, targetText } from "../lib/kpis";
import { buildHash } from "../lib/router";
import { useSession } from "../state/session";
import { toast } from "../state/store";
import { useApi } from "../state/useApi";

type WindowKey = "300" | "900" | "3600";
const WINDOWS: { value: WindowKey; label: string }[] = [
  { value: "300", label: "5 min" },
  { value: "900", label: "15 min" },
  { value: "3600", label: "1 h" },
];

export default function Operations() {
  const session = useSession();
  const [windowKey, setWindowKey] = useState<WindowKey>("900");
  const windowS = Number(windowKey);
  const header = (
    <PageHeader
      title="Operations"
      icon="activity"
      description="Case-study KPIs against their targets, live telemetry, dependency breakers and SLO burn rates, the SRE degrade ladder, incidents with root-cause reports, approved remediation, and chaos drills."
      actions={<Segmented label="Time window" value={windowKey} onChange={setWindowKey} options={WINDOWS} />}
    />
  );
  if (!session.whoami) return <Loading />;
  if (!session.can("telemetry:read")) {
    return (
      <div className="mx-auto max-w-[1600px]">
        {header}
        <Card>
          <Locked scope="telemetry:read" roles="an auditor, curator, operator or admin" />
        </Card>
      </div>
    );
  }
  return (
    <div className="mx-auto max-w-[1600px] space-y-4">
      {header}
      <KpiBoard windowS={windowS} />
      <div className="grid grid-cols-1 gap-4 xl:grid-cols-[minmax(0,1fr)_24rem]">
        <div className="min-w-0 space-y-4">
          <TelemetryCharts windowS={windowS} />
          <DependencyBoard />
          <SloBoard />
          <Incidents />
          <Remediations />
          <ChaosTheatre />
        </div>
        <aside className="min-w-0 space-y-4">
          <SrePanel />
          <EventLog sre={session.sre} />
          <Platform />
        </aside>
      </div>
    </div>
  );
}

// --- KPIs ------------------------------------------------------------------------------------------------

function KpiBoard({ windowS }: { windowS: number }) {
  const kpis = useApi(() => api.kpis(windowS), [windowS], { poll: 10_000 });
  return (
    <Card data-tour="kpis">
      <CardHeader
        title="KPIs against the case-study targets"
        subtitle={`Live readings over the last ${humanWindow(windowS)}; recall and multi-hop accuracy come from the last evaluation run, PHI and bypasses from the red-team report.`}
        icon="target"
        actions={<IconButton icon="refresh" label="Refresh KPIs" onClick={kpis.reload} />}
      />
      {kpis.error && !kpis.data ? (
        <ErrorState error={kpis.error} what="the KPIs" onRetry={kpis.reload} />
      ) : !kpis.data ? (
        <div className="grid grid-cols-2 gap-3 p-4 md:grid-cols-3 xl:grid-cols-5">
          {KPI_DEFS.map((d) => (
            <div key={d.key} className="h-24 animate-pulse rounded-xl bg-surface-2" />
          ))}
        </div>
      ) : (
        <KpiGrid kpis={kpis.data} />
      )}
    </Card>
  );
}

function KpiGrid({ kpis }: { kpis: Kpis }) {
  const readings = kpiReadings(kpis);
  const live = kpis.live ?? {};
  const modes = Object.entries(live.answer_modes ?? {}).sort((a, b) => b[1] - a[1]);
  const totalModes = modes.reduce((sum, [, n]) => sum + n, 0);
  const met = KPI_DEFS.filter((d) => readings[d.key]?.pass === true).length;
  const measured = KPI_DEFS.filter((d) => readings[d.key]?.pass !== null).length;
  return (
    <div className="space-y-4 p-4">
      <div className="grid grid-cols-1 gap-3 min-[420px]:grid-cols-2 md:grid-cols-3 xl:grid-cols-5">
        <div className="flex flex-col justify-between rounded-xl bg-accent p-3 text-accent-fg">
          <div className="text-xs font-medium opacity-90">Targets met</div>
          <div className="text-3xl font-semibold tabular-nums">
            {met}
            <span className="text-lg opacity-80"> / {measured}</span>
          </div>
          <div className="text-xs opacity-90">{KPI_DEFS.length - measured} without data yet</div>
        </div>
        {KPI_DEFS.map((def) => {
          const r = readings[def.key];
          const target = kpis.targets[def.key];
          const tone: Tone = r?.pass === true ? "ok" : r?.pass === false ? "bad" : "neutral";
          return (
            <div key={def.key} className={cx("rounded-xl border p-3", r?.pass === false ? "border-rose-300 dark:border-rose-800" : "border-line")}>
              <div className="flex items-start justify-between gap-2">
                <span className="text-xs font-medium text-muted" title={def.description}>
                  {def.label}
                </span>
                <Badge tone={tone} dot>
                  {r?.pass === true ? "on target" : r?.pass === false ? "off target" : "no data"}
                </Badge>
              </div>
              <div className="mt-1 text-2xl font-semibold tabular-nums text-text">{formatKpi(def.kind, r?.value)}</div>
              <div className="mt-0.5 flex items-center justify-between gap-2 text-xs text-subtle">
                <span>target {target ? targetText(target.op, target.target, def.kind) : "–"}</span>
                <span>{r?.source === "none" ? "" : r?.source}</span>
              </div>
              {r?.ci95 ? (
                <div className="mt-0.5 text-[11px] text-subtle">
                  95% CI {formatKpi(def.kind, r.ci95[0])}–{formatKpi(def.kind, r.ci95[1])}
                  {r.n ? ` · n=${r.n}` : ""}
                </div>
              ) : null}
            </div>
          );
        })}
      </div>
      <div className="grid grid-cols-1 gap-3 md:grid-cols-[repeat(3,minmax(0,10rem))_1fr]">
        <Stat label="Requests" value={formatInt(live.requests)} icon="chat" hint="in this window" />
        <Stat label="Cache hits" value={formatRatio(live.cache_hit_ratio)} icon="bolt" hint="answer cache" />
        <Stat label="Model spend" value={formatUsd(live.estimated_cost_usd)} icon="gauge" hint="estimated" />
        <div className="min-w-0 rounded-lg border border-line px-3 py-2.5">
          <div className="text-xs font-medium text-muted">Answer modes</div>
          {totalModes ? (
            <>
              <div className="mt-2 flex h-2.5 overflow-hidden rounded-full bg-surface-3" role="img" aria-label="Answer mode distribution">
                {modes.map(([mode, n]) => (
                  <div key={mode} title={`${humanize(mode)}: ${n}`} style={{ width: `${(n / totalModes) * 100}%`, background: ANSWER_MODE_COLORS[mode] ?? "#94a3b8" }} />
                ))}
              </div>
              <div className="mt-1.5 flex flex-wrap gap-x-3 gap-y-0.5 text-[11px] text-muted">
                {modes.map(([mode, n]) => (
                  <span key={mode} className="inline-flex items-center gap-1">
                    <span className="h-2 w-2 rounded-sm" style={{ background: ANSWER_MODE_COLORS[mode] ?? "#94a3b8" }} />
                    {humanize(mode)} {n}
                  </span>
                ))}
              </div>
            </>
          ) : (
            <div className="mt-1 text-sm text-subtle">No answers in this window.</div>
          )}
        </div>
      </div>
    </div>
  );
}

function humanWindow(seconds: number): string {
  return seconds >= 3600 ? `${seconds / 3600} h` : `${seconds / 60} min`;
}

// --- telemetry charts ------------------------------------------------------------------------------------

/** Time axis over the whole window, so quiet buckets show as gaps rather than being skipped. */
function baseOption(p: ChartPalette, windowS: number): Record<string, unknown> {
  const now = Date.now();
  return {
    grid: { left: 44, right: 40, top: 34, bottom: 24 },
    tooltip: { trigger: "axis", ...p.tooltip },
    legend: { type: "scroll", top: 0, left: 0, textStyle: { color: p.muted, fontSize: 11 }, itemWidth: 12, itemHeight: 8, pageTextStyle: { color: p.muted } },
    xAxis: {
      type: "time",
      min: now - windowS * 1000,
      max: now,
      ...axisStyle(p, { splitLine: { show: false }, axisLabel: { color: p.muted, fontSize: 11, hideOverlap: true, formatter: "{HH}:{mm}" } }),
    },
  };
}

function at<T>(points: TelemetryPoint[], value: (pt: TelemetryPoint) => T): [string, T][] {
  return points.map((pt) => [pt.t, value(pt)]);
}

function TelemetryCharts({ windowS }: { windowS: number }) {
  const series = useApi(() => api.telemetrySeries(windowS), [windowS], { poll: 5000 });
  const p = usePalette();
  const points = useMemo(() => series.data?.points ?? [], [series.data]);

  const latency = useMemo<EChartOption>(
    () => ({
      ...baseOption(p, windowS),
      yAxis: { type: "value", ...axisStyle(p) },
      series: [
        { name: "P50", type: "line", smooth: true, showSymbol: points.length < 30, data: at(points, (pt) => pt.p50_ms), color: "#38bdf8" },
        {
          name: "P95",
          type: "line",
          smooth: true,
          showSymbol: points.length < 30,
          data: at(points, (pt) => pt.p95_ms),
          color: "#14b8a6",
          areaStyle: { opacity: 0.08 },
          markLine: {
            symbol: "none",
            silent: true,
            lineStyle: { color: "#ef4444", type: "dashed" },
            label: { color: p.muted, formatter: "P95 target 2.5 s", position: "insideEndTop" },
            data: [{ yAxis: 2500 }],
          },
        },
      ],
    }),
    [p, points, windowS],
  );

  const modes = useMemo<EChartOption>(() => {
    const names = [...new Set(points.flatMap((pt) => Object.keys(pt.modes)))];
    return {
      ...baseOption(p, windowS),
      yAxis: { type: "value", minInterval: 1, ...axisStyle(p) },
      series: names.map((mode) => ({
        name: humanize(mode),
        type: "bar",
        stack: "modes",
        barMaxWidth: 22,
        color: ANSWER_MODE_COLORS[mode] ?? "#94a3b8",
        data: at(points, (pt) => pt.modes[mode] ?? 0),
      })),
    };
  }, [p, points, windowS]);

  const quality = useMemo<EChartOption>(
    () => ({
      ...baseOption(p, windowS),
      yAxis: { type: "value", min: 0, max: 1, ...axisStyle(p) },
      series: [
        {
          name: "Faithfulness",
          type: "line",
          connectNulls: true,
          showSymbol: points.length < 30,
          data: at(points, (pt) => pt.faithfulness),
          color: "#10b981",
          markLine: {
            symbol: "none",
            silent: true,
            lineStyle: { color: "#ef4444", type: "dashed" },
            label: { color: p.muted, formatter: "0.95", position: "insideEndTop" },
            data: [{ yAxis: 0.95 }],
          },
        },
        { name: "Cache-hit ratio", type: "line", connectNulls: true, showSymbol: points.length < 30, data: at(points, (pt) => pt.cache_hit_ratio), color: "#0ea5e9" },
      ],
    }),
    [p, points, windowS],
  );

  const pressure = useMemo<EChartOption>(
    () => ({
      ...baseOption(p, windowS),
      yAxis: [
        { type: "value", minInterval: 1, ...axisStyle(p) },
        { type: "value", ...axisStyle(p, { splitLine: { show: false } }) },
      ],
      series: [
        { name: "LLM 429", type: "bar", stack: "p", barMaxWidth: 22, color: "#f59e0b", data: at(points, (pt) => pt.llm_429s) },
        { name: "Graph throttles", type: "bar", stack: "p", barMaxWidth: 22, color: "#a855f7", data: at(points, (pt) => pt.cosmos_throttles) },
        { name: "MCP timeouts", type: "bar", stack: "p", barMaxWidth: 22, color: "#ec4899", data: at(points, (pt) => pt.mcp_timeouts) },
        { name: "Errors", type: "bar", stack: "p", barMaxWidth: 22, color: "#ef4444", data: at(points, (pt) => pt.errors) },
        { name: "Throughput", type: "line", yAxisIndex: 1, smooth: true, showSymbol: false, color: p.muted, data: at(points, (pt) => pt.rps) },
      ],
    }),
    [p, points, windowS],
  );

  return (
    <Card>
      <CardHeader
        title="Live telemetry"
        subtitle={`10-second buckets over the last ${humanWindow(windowS)}, refreshed every 5 s`}
        icon="activity"
        actions={series.loading ? <span className="text-xs text-muted">updating…</span> : null}
      />
      {series.error && !series.data ? (
        <ErrorState error={series.error} what="telemetry" onRetry={series.reload} />
      ) : !series.data ? (
        <Loading />
      ) : points.length === 0 ? (
        <Empty icon="activity" title="No traffic in this window">
          Ask a question in the console, or run a chaos drill below, and the charts fill in.
        </Empty>
      ) : (
        <div className="grid grid-cols-1 gap-x-4 gap-y-2 p-4 lg:grid-cols-2">
          <ChartBlock title="Latency, ms (target: P95 under 2.5 s)" chart={<EChart option={latency} ariaLabel="Latency P50 and P95 over time" />} />
          <ChartBlock title="Answers per bucket, by mode" chart={<EChart option={modes} ariaLabel="Answer modes per bucket" />} />
          <ChartBlock title="Faithfulness (target 0.95) and cache-hit ratio" chart={<EChart option={quality} ariaLabel="Faithfulness and cache-hit ratio over time" />} />
          <ChartBlock title="Rate limits, throttles, timeouts and errors; throughput in req/s (right axis)" chart={<EChart option={pressure} ariaLabel="Rate limits, throttles, timeouts, errors and throughput" />} />
        </div>
      )}
    </Card>
  );
}

function ChartBlock({ title, chart }: { title: string; chart: React.ReactNode }) {
  return (
    <figure className="min-w-0">
      <figcaption className="mb-1 text-xs font-semibold text-muted">{title}</figcaption>
      {chart}
    </figure>
  );
}

// --- SRE --------------------------------------------------------------------------------------------------

const LADDER: { state: "normal" | "elevated" | "open"; title: string; detail: string }[] = [
  { state: "normal", title: "Normal", detail: "Configured hops, the selected model (Sonnet 5.5 by default)" },
  { state: "elevated", title: "Elevated", detail: "1 hop, Haiku 5.5 fallback, 1.8 s deadline" },
  { state: "open", title: "Open", detail: "Cache and extractive answers only" },
];

function SrePanel() {
  const session = useSession();
  const sre = session.sre;
  const [target, setTarget] = useState<"normal" | "elevated" | "open">("elevated");
  const [reason, setReason] = useState("");
  const [busy, setBusy] = useState<"override" | "tick" | null>(null);
  const canOperate = session.can("sre:operate");

  const override = async () => {
    setBusy("override");
    try {
      await api.sreOverride(target, reason.trim() || "manual override from the console");
      toast(`Ladder set to ${target}`, "ok");
      setReason("");
      session.refreshSre();
    } catch (error) {
      toast(describeError(error), "bad");
    } finally {
      setBusy(null);
    }
  };

  const tick = async () => {
    setBusy("tick");
    try {
      const result = await api.sreTick();
      toast(
        result.incident_id ? `Alert ${humanize(result.alert_type)}: incident ${result.incident_id} opened` : `Health check: ${result.sre.state.state}, no new alert`,
        result.incident_id ? "info" : "ok",
      );
      session.refreshSre();
    } catch (error) {
      toast(describeError(error), "bad");
    } finally {
      setBusy(null);
    }
  };

  if (!sre) {
    return (
      <Card>
        <CardHeader title="SRE agent" icon="gauge" />
        <Loading />
      </Card>
    );
  }
  const current = sre.state.state;
  const sample = sre.last_sample as Record<string, unknown> | null;
  const spend = sre.spend;
  return (
    <Card>
      <CardHeader
        title="SRE agent"
        subtitle={`${formatInt(sre.ticks)} health checks · ${formatInt(sre.healthy_ticks)} healthy in a row`}
        icon="gauge"
        actions={<Badge tone={breakerTone(current)} dot>{humanize(current)}</Badge>}
      />
      <div className="space-y-4 p-4">
        <ol className="grid grid-cols-3 gap-1.5" aria-label="Degrade ladder">
          {LADDER.map((step) => {
            const active = step.state === current;
            const tone = breakerTone(step.state);
            return (
              <li
                key={step.state}
                aria-current={active ? "step" : undefined}
                className={cx(
                  "rounded-lg border p-2 text-xs transition-colors",
                  active
                    ? tone === "ok"
                      ? "border-emerald-400 bg-emerald-50 dark:border-emerald-700 dark:bg-emerald-950/60"
                      : tone === "warn"
                        ? "border-amber-400 bg-amber-50 dark:border-amber-700 dark:bg-amber-950/60"
                        : "border-rose-400 bg-rose-50 dark:border-rose-700 dark:bg-rose-950/60"
                    : "border-line opacity-70",
                )}
              >
                <div className="flex items-center gap-1 font-semibold text-text">
                  {active ? <span className={cx("h-2 w-2 rounded-full", tone === "ok" ? "bg-emerald-500" : tone === "warn" ? "bg-amber-500" : "bg-rose-500")} /> : null}
                  {step.title}
                </div>
                <div className="mt-0.5 leading-snug text-muted">{step.detail}</div>
              </li>
            );
          })}
        </ol>
        <KeyValue
          rows={[
            ["Hop cap", String(sre.state.effective_max_hops)],
            ["Model", sre.state.model || "none (no model calls)"],
            ["Deadline", sre.state.deadline_ms ? formatMs(sre.state.deadline_ms) : "none"],
            ["Since", `${formatAgo(sre.state.since)} (${formatTime(sre.state.since)})`],
            ["Reason", sre.state.reason],
          ]}
        />
        {sample ? (
          <div>
            <SectionTitle>Last health sample ({String(sample.window_s ?? 60)} s)</SectionTitle>
            <div className="grid grid-cols-3 gap-1.5 text-center text-xs">
              <MiniStat label="requests" value={formatInt(num(sample.requests))} />
              <MiniStat label="P95" value={formatMs(num(sample.p95_ms))} />
              <MiniStat label="errors" value={formatRatio(num(sample.error_rate))} />
              <MiniStat label="LLM 429" value={formatInt(num(sample.llm_429s))} warn={num(sample.llm_429s) >= 3} />
              <MiniStat label="throttles" value={formatInt(num(sample.cosmos_throttles))} warn={num(sample.cosmos_throttles) >= 3} />
              <MiniStat label="MCP timeouts" value={formatInt(num(sample.mcp_timeouts))} warn={num(sample.mcp_timeouts) >= 3} />
            </div>
          </div>
        ) : null}
        {sre.last_alerts.length ? (
          <div className="space-y-1">
            <SectionTitle>Alerts on the last check</SectionTitle>
            {sre.last_alerts.map((a) => (
              <div key={a.alert_id} className="flex items-start gap-2 rounded-lg bg-amber-50 p-2 text-xs text-amber-900 dark:bg-amber-950/60 dark:text-amber-100">
                <Icon name="alert" size={13} className="mt-0.5 shrink-0" />
                <span>
                  <strong>{humanize(a.type)}</strong> ({a.severity}): {a.message}
                </span>
              </div>
            ))}
          </div>
        ) : null}
        {sre.faults?.length ? (
          <div className="flex flex-wrap gap-1.5">
            {sre.faults.map((f) => (
              <Badge key={f.kind} tone="warn" icon="flame">
                {humanize(f.kind)} · {Math.round(f.remaining_s)} s left
              </Badge>
            ))}
          </div>
        ) : null}
        {spend ? (
          <div>
            <div className="mb-1 flex justify-between text-xs text-muted">
              <span>Model spend, last hour</span>
              <span className="tabular-nums">
                {formatUsd(spend.last_hour_usd)} of {formatUsd(spend.cap_usd_per_hour)} cap
              </span>
            </div>
            <Meter value={spend.cap_usd_per_hour ? spend.last_hour_usd / spend.cap_usd_per_hour : 0} tone={spend.last_hour_usd > spend.cap_usd_per_hour * 0.8 ? "warn" : "accent"} label="Spend against the hourly cap" />
            {spend.admission_rejected ? <p className="mt-1 text-xs text-muted">{spend.admission_rejected} requests rejected at admission</p> : null}
          </div>
        ) : null}
        {canOperate ? (
          <div className="space-y-2 border-t border-line pt-3">
            <SectionTitle>Operator controls</SectionTitle>
            <div className="flex flex-wrap gap-2">
              <label htmlFor="sre-target" className="sr-only">
                Ladder state
              </label>
              <Select id="sre-target" value={target} onChange={(e) => setTarget(e.target.value as typeof target)}>
                <option value="normal">Normal</option>
                <option value="elevated">Elevated</option>
                <option value="open">Open</option>
              </Select>
              <label htmlFor="sre-reason" className="sr-only">
                Reason
              </label>
              <Input id="sre-reason" value={reason} onChange={(e) => setReason(e.target.value)} placeholder="Reason (audited)" className="min-w-0 flex-1" />
            </div>
            <div className="flex flex-wrap gap-2">
              <Button size="sm" icon="sliders" busy={busy === "override"} onClick={override}>
                Override ladder
              </Button>
              <Button size="sm" variant="primary" icon="play" busy={busy === "tick"} onClick={tick}>
                Run health check now
              </Button>
            </div>
          </div>
        ) : (
          <p className="border-t border-line pt-3 text-xs text-muted">Overrides and manual health checks need the sre:operate scope.</p>
        )}
      </div>
    </Card>
  );
}

function num(value: unknown): number {
  return isNum(value) ? value : 0;
}

function MiniStat({ label, value, warn }: { label: string; value: string; warn?: boolean }) {
  return (
    <div className={cx("rounded-md px-1.5 py-1", warn ? "bg-amber-100 text-amber-900 dark:bg-amber-950 dark:text-amber-100" : "bg-surface-2")}>
      <div className="font-semibold tabular-nums">{value}</div>
      <div className="text-[10px] text-muted">{label}</div>
    </div>
  );
}

const EVENT_ICONS: Record<string, IconName> = {
  ladder: "gauge",
  incident: "alert",
  chaos: "flame",
  config_change: "sliders",
  rollback: "history",
  promote: "layers",
};

function EventLog({ sre }: { sre: SreDescribe | null }) {
  const events = [...(sre?.events ?? [])].reverse().slice(0, 40);
  return (
    <Card>
      <CardHeader title="Operator timeline" subtitle="Ladder moves, incidents, chaos and config changes" icon="clock" />
      {events.length === 0 ? (
        <Empty icon="clock" title="Nothing has happened yet" className="py-6" />
      ) : (
        <ol className="max-h-80 space-y-0 overflow-y-auto p-3">
          {events.map((e, i) => (
            <li key={i} className="flex gap-2.5 py-1 text-xs">
              <span className="mt-0.5 inline-flex h-5 w-5 shrink-0 items-center justify-center rounded-full bg-surface-2 text-muted">
                <Icon name={EVENT_ICONS[e.kind] ?? "info"} size={11} />
              </span>
              <div className="min-w-0">
                <div className="text-text">{e.detail}</div>
                <div className="text-subtle">
                  {humanize(e.kind)} · {formatTime(e.at)}
                </div>
              </div>
            </li>
          ))}
        </ol>
      )}
    </Card>
  );
}

function Platform() {
  const session = useSession();
  const mcp = useApi(() => api.mcp(), [], { poll: 15_000 });
  const summary = useApi(() => api.telemetrySummary(3600), [], { poll: 15_000 });
  const caches = (summary.data as TelemetrySummary | null)?.engine?.caches ?? {};
  const cacheRows = Object.entries(caches).filter(
    (entry): entry is [string, { hits: number; misses: number; ratio: number }] => typeof entry[1] === "object" && entry[1] !== null,
  );
  return (
    <Card>
      <CardHeader title="MCP servers and caches" subtitle="Tool inventory and cache layers for this process" icon="layers" />
      <div className="space-y-4 p-4">
        {mcp.error ? (
          <ErrorState error={mcp.error} what="the MCP inventory" compact />
        ) : mcp.data ? (
          <div className="space-y-2">
            <div className="flex gap-2 text-xs">
              <Badge tone="accent">{formatInt(mcp.data.calls_total)} calls</Badge>
              <Badge tone={mcp.data.timeouts_total ? "warn" : "ok"}>{formatInt(mcp.data.timeouts_total)} timeouts</Badge>
            </div>
            {Object.entries(mcp.data.servers).map(([server, tools]) => (
              <details key={server} className="rounded-lg border border-line px-2.5 py-1.5 text-xs">
                <summary className="cursor-pointer font-medium text-text">
                  {server} <span className="font-normal text-muted">· {tools.length} tools</span>
                </summary>
                <div className="mt-1.5 flex flex-wrap gap-1">
                  {tools.map((t) => (
                    <code key={t} className="rounded bg-surface-2 px-1.5 py-0.5 font-mono text-[11px] text-text">
                      {t}
                    </code>
                  ))}
                </div>
                {mcp.data?.http[server] ? <div className="mt-1 text-muted">Streamable HTTP at <Mono>{mcp.data.http[server]}</Mono></div> : null}
              </details>
            ))}
          </div>
        ) : (
          <Loading />
        )}
        {cacheRows.length ? (
          <div>
            <SectionTitle>Cache layers (last hour)</SectionTitle>
            <div className="space-y-1.5">
              {cacheRows.map(([name, c]) => (
                <div key={name}>
                  <div className="flex justify-between text-xs">
                    <span className="text-text">{humanize(name)}</span>
                    <span className="tabular-nums text-muted">
                      {formatRatio(c.ratio)} · {formatInt(c.hits)}/{formatInt(c.hits + c.misses)}
                    </span>
                  </div>
                  <Meter value={c.ratio} label={`${humanize(name)} hit ratio`} />
                </div>
              ))}
            </div>
          </div>
        ) : null}
        {!session.can("mcp") ? <p className="text-xs text-subtle">Calling MCP tools over HTTP needs the mcp scope (operator or admin).</p> : null}
      </div>
    </Card>
  );
}

// --- incidents --------------------------------------------------------------------------------------------

function incidentTone(status: string): Tone {
  if (status === "open") return "bad";
  if (status === "mitigated") return "warn";
  if (status === "resolved") return "ok";
  return "neutral";
}

function Incidents() {
  const incidents = useApi(() => api.incidents(50), [], { poll: 5000 });
  const [openId, setOpenId] = useState<string | null>(null);
  const list = incidents.data?.incidents ?? [];
  const selected = list.find((i) => i.incident_id === openId) ?? null;
  const openCount = list.filter((i) => i.status === "open").length;
  return (
    <Card>
      <CardHeader
        title="Incidents"
        subtitle="Opened by the SRE agent; each carries an RCA report from the ops graph"
        icon="alert"
        actions={openCount ? <Badge tone="bad" dot>{openCount} open</Badge> : <Badge tone="ok">none open</Badge>}
      />
      {incidents.error && !incidents.data ? (
        <ErrorState error={incidents.error} what="incidents" onRetry={incidents.reload} />
      ) : !incidents.data ? (
        <Loading />
      ) : list.length === 0 ? (
        <Empty icon="check" title="No incidents">
          Run a chaos drill below to see the SRE agent open one and write the root-cause report.
        </Empty>
      ) : (
        <div className="overflow-x-auto">
          <table className="w-full min-w-[640px] text-sm">
            <thead className="bg-surface-2 text-left text-xs text-muted">
              <tr>
                <th className="px-4 py-2 font-medium">Incident</th>
                <th className="px-2 py-2 font-medium">Status</th>
                <th className="px-2 py-2 font-medium">Alert</th>
                <th className="px-2 py-2 font-medium">Root cause</th>
                <th className="px-4 py-2 text-right font-medium">Confidence</th>
              </tr>
            </thead>
            <tbody>
              {list.map((inc) => (
                <tr key={inc.incident_id} className="border-t border-line align-top hover:bg-surface-2">
                  <td className="px-4 py-2">
                    <button type="button" onClick={() => setOpenId(inc.incident_id)} className="text-left font-medium text-accent hover:underline">
                      {middleTruncate(inc.incident_id, 26)}
                    </button>
                    <div className="text-xs text-subtle">{formatAgo(inc.opened_at)}</div>
                  </td>
                  <td className="px-2 py-2">
                    <Badge tone={incidentTone(inc.status)} dot>
                      {inc.status}
                    </Badge>
                  </td>
                  <td className="px-2 py-2 text-xs">
                    <div className="font-medium text-text">{humanize(inc.alert.type)}</div>
                    <div className="text-muted">{inc.alert.severity}</div>
                  </td>
                  <td className="max-w-md px-2 py-2 text-xs text-muted">
                    <span className="line-clamp-2">{inc.root_cause}</span>
                  </td>
                  <td className="px-4 py-2 text-right tabular-nums">{formatRatio(inc.confidence, 0)}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}
      <IncidentDrawer incident={selected} onClose={() => setOpenId(null)} />
    </Card>
  );
}

function IncidentDrawer({ incident, onClose }: { incident: Incident | null; onClose: () => void }) {
  const [detail, setDetail] = useState<Incident | null>(null);
  const id = incident?.incident_id;
  useEffect(() => {
    setDetail(null);
    if (!id) return;
    let cancelled = false;
    api
      .incident(id)
      .then((value) => !cancelled && setDetail(value))
      .catch(() => undefined);
    return () => {
      cancelled = true;
    };
  }, [id]);
  const inc = detail ?? incident;
  return (
    <Drawer open={!!incident} onClose={onClose} title={inc ? `Incident ${inc.incident_id}` : ""} subtitle={inc ? `${humanize(inc.alert.type)} · ${inc.status}` : ""} width="max-w-2xl">
      {inc ? (
        <div className="space-y-5">
          <div className="flex flex-wrap gap-1.5">
            <Badge tone={incidentTone(inc.status)} dot>
              {inc.status}
            </Badge>
            <Badge tone={inc.alert.severity === "critical" ? "bad" : "warn"}>{inc.alert.severity}</Badge>
            <Badge>confidence {formatRatio(inc.confidence, 0)}</Badge>
          </div>
          <KeyValue
            rows={[
              ["Alert", inc.alert.message],
              ["Opened", `${formatTime(inc.opened_at)} (${formatAgo(inc.opened_at)})`],
              ["Mitigated", inc.mitigated_at ? formatTime(inc.mitigated_at) : "–"],
              ["Resolved", inc.resolved_at ? formatTime(inc.resolved_at) : "–"],
              ["Root cause", inc.root_cause],
            ]}
          />
          <div>
            <SectionTitle>Lifecycle</SectionTitle>
            <IncidentLifecyclePanel incidentId={inc.incident_id} />
          </div>
          {inc.remediation.length ? (
            <div>
              <SectionTitle>Remediation steps from the RCA</SectionTitle>
              <ul className="space-y-1.5">
                {inc.remediation.map((step, i) => (
                  <li key={i} className="flex items-start gap-2 text-sm">
                    <span className={cx("mt-0.5 inline-flex h-4 w-4 shrink-0 items-center justify-center rounded", step.done ? "bg-emerald-500 text-white" : "border border-line-strong")}>
                      {step.done ? <Icon name="check" size={11} /> : null}
                    </span>
                    <span className="text-text">
                      <Badge tone={step.kind === "immediate" ? "warn" : "info"} className="mr-1.5">
                        {step.kind}
                      </Badge>
                      {step.action}
                      {step.requires_approval ? <span className="ml-1 text-xs text-muted">(needs approval)</span> : null}
                    </span>
                  </li>
                ))}
              </ul>
            </div>
          ) : null}
          {inc.trace_ids.length ? (
            <div>
              <SectionTitle>Example traces in the alert window</SectionTitle>
              <div className="flex flex-wrap gap-1.5">
                {inc.trace_ids.slice(0, 8).map((t) => (
                  <a key={t} href={buildHash("dag", [], { trace: t })} className="rounded-md bg-surface-2 px-2 py-0.5 font-mono text-xs text-accent hover:underline" onClick={onClose}>
                    {middleTruncate(t, 22)}
                  </a>
                ))}
              </div>
            </div>
          ) : null}
          <div>
            <SectionTitle>RCA report</SectionTitle>
            {inc.report_markdown ? (
              <div className="rounded-xl border border-line bg-surface-2/50 p-4">
                <Markdown>{inc.report_markdown}</Markdown>
              </div>
            ) : detail ? (
              <p className="text-sm text-muted">The ops graph has not written a report for this incident.</p>
            ) : (
              <Loading label="Loading the report…" />
            )}
          </div>
        </div>
      ) : null}
    </Drawer>
  );
}

// --- chaos theatre ----------------------------------------------------------------------------------------

interface FaultMeta {
  label: string;
  icon: IconName;
  what: string;
  expect: string;
  opts: { rate?: number; duration_s?: number; latency_ms?: number };
  concurrency: number;
}

const FAULTS: Record<string, FaultMeta> = {
  llm_429: {
    label: "LLM rate limit",
    icon: "bolt",
    what: "Every model call answers HTTP 429.",
    expect: "Rate-limit alert, ladder to elevated (1 hop, Sonnet fallback), extractive answers meanwhile; the RCA names the injected fault.",
    opts: { rate: 1, duration_s: 60 },
    concurrency: 2,
  },
  llm_latency: {
    label: "Slow model",
    icon: "clock",
    what: "Adds 2.8 s to every model call.",
    expect: "P95 latency alert above the 2.5 s target, ladder to elevated with a 1.8 s deadline.",
    opts: { rate: 1, duration_s: 60, latency_ms: 2800 },
    concurrency: 3,
  },
  cosmos_throttle: {
    label: "Graph store throttling",
    icon: "database",
    what: "Graph-store reads through mcp-azure-cosmos-graph return 429 (RU exhaustion).",
    expect: "Throttle alert and ladder to elevated; retrieval retries with backoff.",
    opts: { rate: 1, duration_s: 60 },
    concurrency: 2,
  },
  mcp_timeout: {
    label: "MCP timeouts",
    icon: "layers",
    what: "MCP tool calls time out.",
    expect: "MCP timeout alert, ladder to elevated; tools fall back to in-process reads.",
    opts: { rate: 1, duration_s: 60 },
    concurrency: 2,
  },
  low_faithfulness: {
    label: "Low faithfulness",
    icon: "shield",
    what: "The citation verifier sees unsupported claims.",
    expect: "Faithfulness alert and an incident; unsupported answers are replaced by extractive ones (the ladder does not move for quality alerts).",
    opts: { rate: 1, duration_s: 60 },
    concurrency: 2,
  },
  redis_down: {
    label: "Cache down",
    icon: "x",
    what: "Every read and write of the shared cache backend fails.",
    expect: "The cache breaker opens and answers are served from the in-process cache; the breaker closes again after the fault.",
    opts: { rate: 1, duration_s: 30 },
    concurrency: 2,
  },
  llm_down: {
    label: "Model down",
    icon: "stop",
    what: "Every model call fails (connection refused).",
    expect: "The LLM breaker opens; answers are cited extractive answers until the trial call succeeds.",
    opts: { rate: 1, duration_s: 45 },
    concurrency: 2,
  },
  mcp_down: {
    label: "MCP servers down",
    icon: "layers",
    what: "Every MCP server refuses calls.",
    expect: "Each MCP breaker opens and the tools are served by the direct in-process fallback with the same shape.",
    opts: { rate: 1, duration_s: 45 },
    concurrency: 2,
  },
  graph_store_down: {
    label: "Graph store down",
    icon: "database",
    what: "The graph store cannot be read.",
    expect: "Loaded snapshots keep serving; a partition that must load comes from the bundled snapshot and is re-read once the breaker closes.",
    opts: { rate: 1, duration_s: 45 },
    concurrency: 1,
  },
  telemetry_down: {
    label: "Telemetry sink down",
    icon: "activity",
    what: "Trace writes fail.",
    expect: "Traces are spooled to disk and replayed when the sink recovers; answers are unaffected.",
    opts: { rate: 1, duration_s: 30 },
    concurrency: 2,
  },
};

const DRUGS = ["warfarin", "amiodarone", "apixaban", "dabigatran", "rivaroxaban", "clopidogrel", "omeprazole", "ticagrelor", "digoxin", "verapamil", "simvastatin", "clarithromycin"];

/** Fresh drug-pair questions so the drill misses the answer cache and actually reaches the faulty dependency. */
function drillQuestions(count: number, seed: number): string[] {
  const out: string[] = [];
  for (let i = 0; i < count; i++) {
    const a = DRUGS[(seed + i * 5) % DRUGS.length] ?? "warfarin";
    const b = DRUGS[(seed * 7 + i * 3 + 1) % DRUGS.length] ?? "amiodarone";
    out.push(a === b ? `What is the renal dose rule for ${a}?` : `Is there an interaction between ${a} and ${b}, and how should it be managed?`);
  }
  return out;
}

interface DrillStep {
  at: number;
  text: string;
  tone: Tone;
}

function ChaosTheatre() {
  const session = useSession();
  const canChaos = session.can("chaos");
  const status = useApi(() => api.chaosStatus(), [], { poll: 2000, enabled: canChaos });
  const [kind, setKind] = useState<string>("llm_429");
  const [queries, setQueries] = useState(6);
  const [running, setRunning] = useState(false);
  const [steps, setSteps] = useState<DrillStep[]>([]);
  const cancelled = useRef(false);
  useEffect(
    () => () => {
      cancelled.current = true;
    },
    [],
  );

  const log = (text: string, tone: Tone = "neutral") => setSteps((s) => [...s, { at: Date.now(), text, tone }]);

  const runDrill = async () => {
    const meta = FAULTS[kind];
    if (!meta || !session.persona) return;
    cancelled.current = false;
    setRunning(true);
    setSteps([]);
    try {
      log(`Injecting ${meta.label.toLowerCase()} (${kind}) for ${meta.opts.duration_s ?? 60} s`, "warn");
      await api.chaosInject(kind as FaultKind, meta.opts);
      status.reload();
      const seed = Math.floor(Date.now() / 1000) % 97;
      const questions = drillQuestions(queries, seed);
      log(`Sending ${questions.length} fresh questions as ${session.persona.short} so they miss the answer cache`);
      let done = 0;
      const modes: Record<string, number> = {};
      for (let i = 0; i < questions.length; i += meta.concurrency) {
        if (cancelled.current) return;
        const batch = questions.slice(i, i + meta.concurrency);
        const results = await Promise.allSettled(batch.map((q) => api.query({ query: q })));
        for (const r of results) {
          done += 1;
          const mode = r.status === "fulfilled" ? r.value.answer_mode : "error";
          modes[mode] = (modes[mode] ?? 0) + 1;
        }
        log(`${done}/${questions.length} answered · ${Object.entries(modes).map(([m, n]) => `${humanize(m)} ${n}`).join(", ")}`);
      }
      if (session.can("sre:operate")) {
        log("Running the SRE health check (ops graph)");
        const tick = await api.sreTick();
        if (tick.incident_id) log(`Alert ${humanize(tick.alert_type)} → incident ${tick.incident_id} with an RCA report. Ladder: ${tick.sre.state.state}.`, "bad");
        else log(`No alert on this check. Ladder: ${tick.sre.state.state}. The background check runs every few seconds.`, "ok");
      } else {
        log("Waiting for the background health check (runs every few seconds)");
      }
      session.refreshSre();
      log("Watch the ladder, the incidents list and the timeline. Clear the fault to let the ladder recover after 3 healthy checks.", "info");
    } catch (error) {
      log(describeError(error), "bad");
      toast(describeError(error), "bad");
    } finally {
      setRunning(false);
      status.reload();
    }
  };

  const clearAll = async () => {
    try {
      await api.chaosClear();
      toast("All faults cleared", "ok");
      log("Cleared all faults; recovery follows after 3 healthy checks", "ok");
      status.reload();
      session.refreshSre();
    } catch (error) {
      toast(describeError(error), "bad");
    }
  };

  const meta = FAULTS[kind];
  const active = status.data?.faults ?? [];
  return (
    <Card data-tour="chaos">
      <CardHeader
        title="Chaos theatre"
        subtitle="Inject a fault, drive traffic, and watch the SRE agent detect it, degrade, open an incident and write the RCA"
        icon="flame"
        actions={
          active.length ? (
            <Button size="sm" variant="danger" icon="x" onClick={clearAll}>
              Clear {active.length} fault{active.length > 1 ? "s" : ""}
            </Button>
          ) : null
        }
      />
      {!canChaos ? (
        <Locked scope="chaos" roles="an operator or admin" />
      ) : status.error && !status.data ? (
        <ErrorState error={status.error} what="chaos" onRetry={status.reload} />
      ) : (
        <div className="grid grid-cols-1 gap-4 p-4 lg:grid-cols-[minmax(0,1fr)_minmax(0,1fr)]">
          <div className="space-y-3">
            <div className="grid grid-cols-2 gap-2 sm:grid-cols-3" role="radiogroup" aria-label="Fault to inject">
              {Object.entries(FAULTS).map(([k, f]) => {
                const isActive = active.some((a) => a.kind === k);
                return (
                  <button
                    key={k}
                    type="button"
                    role="radio"
                    aria-checked={kind === k}
                    onClick={() => setKind(k)}
                    className={cx(
                      "relative rounded-lg border p-2.5 text-left text-xs transition-colors",
                      kind === k ? "border-accent bg-accent-soft" : "border-line hover:border-line-strong",
                    )}
                  >
                    <Icon name={f.icon} size={15} className={kind === k ? "text-accent" : "text-muted"} />
                    <div className="mt-1 font-semibold text-text">{f.label}</div>
                    <div className="font-mono text-[10px] text-subtle">{k}</div>
                    {isActive ? <span className="absolute top-2 right-2 h-2 w-2 animate-pulse rounded-full bg-rose-500" title="active" /> : null}
                  </button>
                );
              })}
            </div>
            {meta ? (
              <div className="rounded-lg bg-surface-2 p-3 text-xs">
                <p className="text-text">{meta.what}</p>
                <p className="mt-1 text-muted">
                  <strong className="text-text">Expected:</strong> {meta.expect}
                </p>
              </div>
            ) : null}
            <div className="flex flex-wrap items-center gap-2">
              <label htmlFor="drill-queries" className="text-xs text-muted">
                Questions to send
              </label>
              <Select id="drill-queries" value={String(queries)} onChange={(e) => setQueries(Number(e.target.value))}>
                {[3, 6, 9, 12].map((n) => (
                  <option key={n} value={n}>
                    {n}
                  </option>
                ))}
              </Select>
              <Button variant="primary" icon="flame" busy={running} onClick={runDrill}>
                Run the drill
              </Button>
              <Button
                size="sm"
                icon="bolt"
                disabled={running}
                onClick={async () => {
                  try {
                    await api.chaosInject(kind as FaultKind, meta?.opts ?? {});
                    toast(`Injected ${kind}`, "info");
                    status.reload();
                  } catch (error) {
                    toast(describeError(error), "bad");
                  }
                }}
              >
                Inject only
              </Button>
            </div>
            {session.info?.mock_llm === false ? (
              <p className="text-xs text-amber-700 dark:text-amber-300">This server calls a live model: each drill question is a paid request.</p>
            ) : (
              <p className="text-xs text-subtle">Mock LLM: drills cost nothing. Drill questions are generated drug-pair questions with no patient data.</p>
            )}
          </div>
          <div className="min-w-0 space-y-3">
            <div>
              <SectionTitle>Active faults</SectionTitle>
              {active.length === 0 ? (
                <p className="text-sm text-muted">None. The system is running clean.</p>
              ) : (
                <ul className="space-y-1.5">
                  {active.map((f) => (
                    <li key={f.kind} className="flex items-center gap-2 rounded-lg border border-rose-200 bg-rose-50 px-2.5 py-1.5 text-xs dark:border-rose-900 dark:bg-rose-950/50">
                      <span className="h-2 w-2 animate-pulse rounded-full bg-rose-500" />
                      <span className="font-medium text-text">{FAULTS[f.kind]?.label ?? humanize(f.kind)}</span>
                      <span className="text-muted">
                        rate {formatRatio(f.rate, 0)}
                        {f.latency_ms ? ` · +${formatMs(f.latency_ms)}` : ""}
                      </span>
                      <span className="ml-auto tabular-nums text-muted">{Math.round(f.remaining_s)} s</span>
                      <IconButton
                        icon="x"
                        label={`Clear ${f.kind}`}
                        className="h-6 w-6"
                        onClick={async () => {
                          try {
                            await api.chaosClear(f.kind as FaultKind);
                            status.reload();
                          } catch (error) {
                            toast(describeError(error), "bad");
                          }
                        }}
                      />
                    </li>
                  ))}
                </ul>
              )}
            </div>
            <div>
              <SectionTitle>Drill log</SectionTitle>
              {steps.length === 0 ? (
                <p className="text-sm text-muted">Pick a fault and run the drill.</p>
              ) : (
                <ol className="space-y-1 text-xs" aria-live="polite">
                  {steps.map((s, i) => (
                    <li key={i} className="flex gap-2">
                      <span className="w-14 shrink-0 tabular-nums text-subtle">{formatTime(s.at)}</span>
                      <span
                        className={cx(
                          s.tone === "bad" && "text-rose-700 dark:text-rose-300",
                          s.tone === "warn" && "text-amber-700 dark:text-amber-300",
                          s.tone === "ok" && "text-emerald-700 dark:text-emerald-300",
                          s.tone === "info" && "text-sky-700 dark:text-sky-300",
                          (s.tone === "neutral" || s.tone === "accent" || s.tone === "violet") && "text-text",
                        )}
                      >
                        {s.text}
                      </span>
                    </li>
                  ))}
                  {running ? (
                    <li className="flex items-center gap-2 text-muted">
                      <span className="w-14" />
                      <span className="inline-flex items-center gap-1.5">
                        <Icon name="refresh" size={11} className="animate-spin" /> running…
                      </span>
                    </li>
                  ) : null}
                </ol>
              )}
            </div>
          </div>
        </div>
      )}
    </Card>
  );
}
