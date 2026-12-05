/** Number, time and label formatting shared by every screen (pure, unit tested). */

export function isNum(value: unknown): value is number {
  return typeof value === "number" && Number.isFinite(value);
}

/** Milliseconds: "840 ms", "1.24 s", "2 min 5 s". */
export function formatMs(ms: number | null | undefined): string {
  if (!isNum(ms)) return "–";
  if (ms < 1) return `${ms.toFixed(2)} ms`;
  if (ms < 10) return `${ms.toFixed(1)} ms`;
  if (ms < 1000) return `${Math.round(ms)} ms`;
  if (ms < 60_000) return `${(ms / 1000).toFixed(ms < 10_000 ? 2 : 1)} s`;
  const minutes = Math.floor(ms / 60_000);
  const seconds = Math.round((ms % 60_000) / 1000);
  return `${minutes} min ${seconds} s`;
}

/** A ratio in [0, 1] as a percentage: 0.9839 -> "98.4%". */
export function formatRatio(value: number | null | undefined, digits = 1): string {
  if (!isNum(value)) return "–";
  return `${(value * 100).toFixed(digits)}%`;
}

/** A value already in percent: 82.92 -> "82.9%". */
export function formatPct(value: number | null | undefined, digits = 1): string {
  if (!isNum(value)) return "–";
  return `${value.toFixed(digits)}%`;
}

export function formatInt(value: number | null | undefined): string {
  if (!isNum(value)) return "–";
  return Math.round(value).toLocaleString("en-US");
}

/** Compact counts: 1234 -> "1.2k", 1_500_000 -> "1.5M". */
export function formatCompact(value: number | null | undefined): string {
  if (!isNum(value)) return "–";
  const abs = Math.abs(value);
  if (abs >= 1_000_000) return `${(value / 1_000_000).toFixed(1)}M`;
  if (abs >= 10_000) return `${Math.round(value / 1000)}k`;
  if (abs >= 1000) return `${(value / 1000).toFixed(1)}k`;
  return String(Math.round(value));
}

export function formatUsd(value: number | null | undefined): string {
  if (!isNum(value)) return "–";
  if (value === 0) return "$0.00";
  if (value < 0.01) return `$${value.toFixed(4)}`;
  return `$${value.toFixed(2)}`;
}

export function formatScore(value: number | null | undefined, digits = 2): string {
  if (!isNum(value)) return "–";
  return value.toFixed(digits);
}

function toDate(value: string | number | Date): Date | null {
  const date = value instanceof Date ? value : new Date(value);
  return Number.isNaN(date.getTime()) ? null : date;
}

/** "2026-12-05 17:09:34 UTC" */
export function formatDateTime(value: string | number | Date | null | undefined): string {
  if (value === null || value === undefined || value === "") return "–";
  const date = toDate(value);
  if (!date) return String(value);
  return `${date.toISOString().slice(0, 19).replace("T", " ")} UTC`;
}

/** "17:09:34" in local time. */
export function formatTime(value: string | number | Date | null | undefined): string {
  if (value === null || value === undefined || value === "") return "–";
  const date = toDate(value);
  if (!date) return String(value);
  return date.toLocaleTimeString("en-GB", { hour12: false });
}

/** "just now", "42 s ago", "5 min ago", "3 h ago", "2 d ago". */
export function formatAgo(value: string | number | Date | null | undefined, now: number = Date.now()): string {
  if (value === null || value === undefined || value === "") return "–";
  const date = toDate(value);
  if (!date) return String(value);
  const seconds = Math.max(0, Math.round((now - date.getTime()) / 1000));
  if (seconds < 5) return "just now";
  if (seconds < 60) return `${seconds} s ago`;
  if (seconds < 3600) return `${Math.floor(seconds / 60)} min ago`;
  if (seconds < 86_400) return `${Math.floor(seconds / 3600)} h ago`;
  return `${Math.floor(seconds / 86_400)} d ago`;
}

/** snake_case or SCREAMING_CASE to "Sentence case": "llm_primary" -> "LLM primary". */
export function humanize(value: string | null | undefined): string {
  if (!value) return "–";
  const words = value
    .replace(/[_:-]+/g, " ")
    .replace(/([a-z])([A-Z])/g, "$1 $2")
    .trim()
    .toLowerCase()
    .split(/\s+/);
  const acronyms: Record<string, string> = {
    llm: "LLM",
    rag: "RAG",
    phi: "PHI",
    mcp: "MCP",
    sre: "SRE",
    rca: "RCA",
    rrf: "RRF",
    asr: "ASR",
    cpt: "CPT",
    icd10: "ICD-10",
    p95: "P95",
    p50: "P50",
    id: "ID",
    ids: "IDs",
    dag: "DAG",
    kpi: "KPI",
    fhir: "FHIR",
    ddi: "DDI",
    cyp: "CYP",
  };
  return words
    .map((word, index) => {
      const fixed = acronyms[word];
      if (fixed) return fixed;
      return index === 0 ? word.charAt(0).toUpperCase() + word.slice(1) : word;
    })
    .join(" ");
}

/** Relation names read better in lower case with spaces: "REQUIRES_PRIOR_AUTH" -> "requires prior auth". */
export function relationLabel(relation: string): string {
  return relation.replace(/_/g, " ").toLowerCase();
}

/** Truncate in the middle so both ends of an ID stay readable. */
export function middleTruncate(value: string, max = 24): string {
  if (value.length <= max) return value;
  const head = Math.ceil((max - 1) / 2);
  const tail = Math.floor((max - 1) / 2);
  return `${value.slice(0, head)}…${value.slice(value.length - tail)}`;
}

/** Token reduction as a percentage of the baseline context. */
export function tokenSavings(baseline: number | null | undefined, sent: number | null | undefined): number | null {
  if (!isNum(baseline) || !isNum(sent) || baseline <= 0) return null;
  return Math.max(0, Math.min(100, ((baseline - sent) / baseline) * 100));
}

/** Compare a value with a KPI target: ">=", "<", "==", ... */
export function meetsTarget(value: number | null | undefined, target: number, op: string): boolean | null {
  if (!isNum(value)) return null;
  switch (op) {
    case ">=":
      return value >= target;
    case ">":
      return value > target;
    case "<":
      return value < target;
    case "<=":
      return value <= target;
    case "==":
      return value === target;
    default:
      return null;
  }
}
