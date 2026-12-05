/** Colours used consistently across the explorer, the evidence path, charts and legends. */

export const ENTITY_COLORS: Record<string, string> = {
  Drug: "#3b82f6",
  DrugClass: "#8b5cf6",
  Condition: "#ef4444",
  Enzyme: "#f59e0b",
  DoseRule: "#10b981",
  PriorAuthRule: "#ec4899",
  FormularyTier: "#06b6d4",
  BillingCode: "#84cc16",
  Procedure: "#f97316",
  LabTest: "#14b8a6",
  AdverseEvent: "#d946ef",
  Regulation: "#94a3b8",
};

const FALLBACK = ["#60a5fa", "#a78bfa", "#f472b6", "#fbbf24", "#34d399", "#22d3ee", "#fb923c", "#a3e635"];

/** Entity type of a canonical ID prefix, for hops that only carry IDs. */
const PREFIX_TYPES: Record<string, string> = {
  drug: "Drug",
  class: "DrugClass",
  cond: "Condition",
  enzyme: "Enzyme",
  doserule: "DoseRule",
  pa: "PriorAuthRule",
  parule: "PriorAuthRule",
  tier: "FormularyTier",
  code: "BillingCode",
  cpt: "BillingCode",
  hcpcs: "BillingCode",
  proc: "Procedure",
  lab: "LabTest",
  ae: "AdverseEvent",
  reg: "Regulation",
};

export function typeFromId(id: string): string | null {
  const prefix = id.split(":")[0]?.toLowerCase() ?? "";
  return PREFIX_TYPES[prefix] ?? null;
}

export function entityColor(type: string | null | undefined): string {
  if (!type) return "#94a3b8";
  const known = ENTITY_COLORS[type];
  if (known) return known;
  let hash = 0;
  for (const ch of type) hash = (hash * 31 + ch.charCodeAt(0)) >>> 0;
  return FALLBACK[hash % FALLBACK.length] ?? "#94a3b8";
}

export function hslToHex(h: number, s: number, l: number): string {
  const sat = s / 100;
  const light = l / 100;
  const k = (n: number) => (n + h / 30) % 12;
  const a = sat * Math.min(light, 1 - light);
  const f = (n: number) => light - a * Math.max(-1, Math.min(k(n) - 3, Math.min(9 - k(n), 1)));
  const hex = (x: number) =>
    Math.round(x * 255)
      .toString(16)
      .padStart(2, "0");
  return `#${hex(f(0))}${hex(f(8))}${hex(f(4))}`;
}

/** A stable colour per community ID (golden-angle hues), as hex so every renderer can parse it. */
export function communityColor(id: string | null | undefined, dark = true): string {
  if (!id) return dark ? "#475569" : "#94a3b8";
  let hash = 0;
  for (const ch of id) hash = (hash * 131 + ch.charCodeAt(0)) >>> 0;
  const hue = (hash * 137.508) % 360;
  return hslToHex(hue, dark ? 70 : 62, dark ? 60 : 46);
}

export const ANSWER_MODE_COLORS: Record<string, string> = {
  llm_primary: "#14b8a6",
  llm_fallback: "#6366f1",
  cache_exact: "#0ea5e9",
  cache_semantic: "#38bdf8",
  extractive: "#f59e0b",
  abstained: "#94a3b8",
  refused: "#ef4444",
  clarification: "#a855f7",
};

export type Tone = "neutral" | "accent" | "ok" | "warn" | "bad" | "info" | "violet";

/** Badge tone of an answer mode. */
export function answerModeTone(mode: string | null | undefined): Tone {
  switch (mode) {
    case "llm_primary":
      return "ok";
    case "llm_fallback":
      return "violet";
    case "cache_exact":
    case "cache_semantic":
      return "info";
    case "extractive":
      return "warn";
    case "refused":
      return "bad";
    default:
      return "neutral";
  }
}

export function breakerTone(state: string | null | undefined): Tone {
  if (state === "normal") return "ok";
  if (state === "elevated") return "warn";
  if (state === "open") return "bad";
  return "neutral";
}

/** Score in [0, 1] to a tone with the case-study thresholds (faithfulness 0.95, coverage 1.0). */
export function scoreTone(value: number | null | undefined, good = 0.95, fair = 0.8): Tone {
  if (value === null || value === undefined || Number.isNaN(value)) return "neutral";
  if (value >= good) return "ok";
  if (value >= fair) return "warn";
  return "bad";
}

/** Heat colour for a 0..1 intensity (node timing heat in the DAG). */
export function heatColor(intensity: number): string {
  const t = Math.max(0, Math.min(1, intensity));
  // teal (fast) -> amber -> red (slow)
  const stops: [number, number, number][] = [
    [20, 184, 166],
    [245, 158, 11],
    [239, 68, 68],
  ];
  const scaled = t * (stops.length - 1);
  const i = Math.min(stops.length - 2, Math.floor(scaled));
  const f = scaled - i;
  const a = stops[i] ?? [0, 0, 0];
  const b = stops[i + 1] ?? [0, 0, 0];
  const mix = (k: number) => Math.round((a[k] ?? 0) + ((b[k] ?? 0) - (a[k] ?? 0)) * f);
  return `rgb(${mix(0)}, ${mix(1)}, ${mix(2)})`;
}
