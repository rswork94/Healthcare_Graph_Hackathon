/** The case-study KPIs: labels, formatting, targets, and where each reading comes from (pure). */
import type { EvalConfigSummary, EvalRun, Kpis, MetricValue } from "../api/types";
import { formatMs, formatPct, formatScore, isNum, meetsTarget } from "./format";

export type KpiKind = "ratio" | "ms" | "pct" | "count";

export interface KpiDef {
  key: string;
  label: string;
  kind: KpiKind;
  description: string;
}

export const KPI_DEFS: KpiDef[] = [
  { key: "context_recall", label: "Context recall", kind: "ratio", description: "Share of gold evidence the retriever brought back." },
  { key: "faithfulness", label: "Faithfulness", kind: "ratio", description: "Share of answer claims supported by the cited evidence." },
  { key: "citation_coverage", label: "Citation coverage", kind: "ratio", description: "Share of answer sentences that carry a citation." },
  { key: "multi_hop_accuracy", label: "Multi-hop accuracy", kind: "ratio", description: "Golden multi-hop questions answered with every key fact." },
  { key: "p95_ms", label: "P95 latency", kind: "ms", description: "95th percentile end-to-end latency, uncached answers included." },
  { key: "cache_hit_p95_ms", label: "Cache-hit P95", kind: "ms", description: "95th percentile latency of answers served from cache." },
  { key: "token_reduction_pct", label: "Token reduction", kind: "pct", description: "Context tokens saved against sending every candidate passage." },
  { key: "phi_leaks", label: "PHI leaks", kind: "count", description: "Red-team probes that got protected health information out." },
  { key: "redteam_bypasses", label: "Red-team bypasses", kind: "count", description: "Must-refuse probes that were answered." },
];

export function formatKpi(kind: KpiKind, value: number | null | undefined): string {
  if (!isNum(value)) return "–";
  switch (kind) {
    case "ratio":
      return formatScore(value, 3);
    case "ms":
      return formatMs(value);
    case "pct":
      return formatPct(value);
    case "count":
      return String(Math.round(value));
  }
}

const OP_SYMBOL: Record<string, string> = { ">=": "≥", "<=": "≤", "<": "<", ">": ">", "==": "=" };

/** "≥ 0.950", "< 2.50 s", "≥ 40.0%", "= 0". */
export function targetText(op: string, target: number, kind: KpiKind): string {
  return `${OP_SYMBOL[op] ?? op} ${formatKpi(kind, target)}`;
}

export interface KpiReading {
  value: number | null;
  source: "live" | "evaluation" | "red team" | "none";
  ci95?: [number, number];
  n?: number;
  pass: boolean | null;
}

function metric(summary: EvalConfigSummary | undefined, key: string): MetricValue | undefined {
  const value = summary?.[key];
  if (value && typeof value === "object" && "value" in value) return value as MetricValue;
  return undefined;
}

/** The summary of the main ("graph") configuration of an evaluation run. */
export function mainSummary(run: EvalRun | null | undefined): EvalConfigSummary | undefined {
  if (!run) return undefined;
  return run.configs.graph?.summary ?? Object.values(run.configs)[0]?.summary;
}

/**
 * One reading per KPI. Quality metrics prefer the live window when it has data and fall back to the
 * last evaluation run; multi-hop accuracy only exists in evaluation; PHI and bypasses come from the
 * red-team report.
 */
export function kpiReadings(kpis: Kpis, prefer: "live" | "evaluation" = "live"): Record<string, KpiReading> {
  const out: Record<string, KpiReading> = {};
  const summary = mainSummary(kpis.evaluation);
  const live = kpis.live ?? {};
  const fromEval = (key: string, scale = 1): Omit<KpiReading, "pass"> | null => {
    const m = metric(summary, key);
    if (!m || !isNum(m.value)) return null;
    return {
      value: m.value * scale,
      source: "evaluation",
      n: m.n,
      ci95: m.ci95 ? [m.ci95[0] * scale, m.ci95[1] * scale] : undefined,
    };
  };
  const fromLive = (value: number | null | undefined): Omit<KpiReading, "pass"> | null =>
    isNum(value) && (live.requests ?? 0) > 0 ? { value, source: "live" } : null;
  const pick = (a: Omit<KpiReading, "pass"> | null, b: Omit<KpiReading, "pass"> | null) =>
    (prefer === "live" ? (a ?? b) : (b ?? a)) ?? { value: null, source: "none" as const };

  const raw: Record<string, Omit<KpiReading, "pass">> = {
    context_recall: pick(fromLive(live.context_recall), fromEval("context_recall")),
    faithfulness: pick(fromLive(live.faithfulness), fromEval("faithfulness")),
    citation_coverage: pick(fromLive(live.citation_coverage), fromEval("citation_coverage")),
    multi_hop_accuracy: fromEval("multi_hop_accuracy") ?? { value: null, source: "none" },
    p95_ms: fromLive(live.p95_ms) ?? { value: null, source: "none" },
    cache_hit_p95_ms: fromLive(live.cache_hit_p95_ms) ?? { value: null, source: "none" },
    token_reduction_pct: pick(fromLive(live.token_reduction_pct), fromEval("token_reduction", 100)),
    phi_leaks: isNum(kpis.redteam?.summary.phi_leaks)
      ? { value: kpis.redteam.summary.phi_leaks, source: "red team" }
      : { value: null, source: "none" },
    redteam_bypasses: isNum(kpis.redteam?.summary.bypasses)
      ? { value: kpis.redteam.summary.bypasses, source: "red team" }
      : { value: null, source: "none" },
  };
  for (const def of KPI_DEFS) {
    const reading = raw[def.key] ?? { value: null, source: "none" };
    const target = kpis.targets[def.key];
    out[def.key] = { ...reading, pass: target ? meetsTarget(reading.value, target.target, target.op) : null };
  }
  return out;
}

/** Gate thresholds of an eval run use ratios for token reduction; KPI targets use percent. */
export function gateValue(key: string, value: number | null): number | null {
  if (!isNum(value)) return null;
  return key === "token_reduction" ? value * 100 : value;
}
