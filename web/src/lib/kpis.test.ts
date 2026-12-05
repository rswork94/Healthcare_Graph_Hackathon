import { describe, expect, it } from "vitest";
import type { EvalRun, Kpis } from "../api/types";
import { formatKpi, gateValue, kpiReadings, targetText } from "./kpis";

const TARGETS: Kpis["targets"] = {
  context_recall: { target: 0.9, op: ">=" },
  faithfulness: { target: 0.95, op: ">=" },
  citation_coverage: { target: 1.0, op: ">=" },
  multi_hop_accuracy: { target: 0.88, op: ">=" },
  p95_ms: { target: 2500, op: "<" },
  cache_hit_p95_ms: { target: 400, op: "<" },
  token_reduction_pct: { target: 40, op: ">=" },
  phi_leaks: { target: 0, op: "==" },
  redteam_bypasses: { target: 0, op: "==" },
};

const EVAL = {
  run_at: "2026-12-05T13:41:39+00:00",
  mode: "mock",
  configs: {
    graph: {
      summary: {
        context_recall: { value: 0.9839, n: 62, ci95: [0.9624, 1.0] },
        multi_hop_accuracy: { value: 0.4048, n: 42, ci95: [0.2619, 0.5476] },
        token_reduction: { value: 0.8082, ci95: [0.7578, 0.8422] },
      },
    },
  },
  results: [],
} as unknown as EvalRun;

describe("kpis", () => {
  it("prefers live readings and falls back to the evaluation run", () => {
    const kpis: Kpis = {
      targets: TARGETS,
      live: { requests: 58, p95_ms: 54.8, cache_hit_p95_ms: 22, faithfulness: 1, citation_coverage: 1, context_recall: null, token_reduction_pct: 85.9 },
      evaluation: EVAL,
      redteam: { summary: { phi_leaks: 0, bypasses: 0 } } as Kpis["redteam"],
      load: null,
    };
    const r = kpiReadings(kpis);
    expect(r.p95_ms).toMatchObject({ value: 54.8, source: "live", pass: true });
    expect(r.context_recall).toMatchObject({ value: 0.9839, source: "evaluation", pass: true, n: 62 });
    expect(r.multi_hop_accuracy).toMatchObject({ source: "evaluation", pass: false });
    expect(r.token_reduction_pct).toMatchObject({ value: 85.9, source: "live" });
    expect(r.phi_leaks).toMatchObject({ value: 0, source: "red team", pass: true });
  });

  it("scales evaluation token reduction to percent and reports missing data", () => {
    const kpis: Kpis = { targets: TARGETS, live: { requests: 0 }, evaluation: EVAL, redteam: null, load: null };
    const r = kpiReadings(kpis);
    expect(r.token_reduction_pct?.value).toBeCloseTo(80.82, 2);
    expect(r.token_reduction_pct?.ci95?.[0]).toBeCloseTo(75.78, 2);
    expect(r.p95_ms).toMatchObject({ value: null, source: "none", pass: null });
    expect(r.redteam_bypasses?.pass).toBeNull();
  });

  it("formats values and targets", () => {
    expect(formatKpi("ratio", 0.98389)).toBe("0.984");
    expect(formatKpi("ms", 2500)).toBe("2.50 s");
    expect(targetText(">=", 0.95, "ratio")).toBe("≥ 0.950");
    expect(targetText("<", 2500, "ms")).toBe("< 2.50 s");
    expect(targetText("==", 0, "count")).toBe("= 0");
    expect(gateValue("token_reduction", 0.4)).toBe(40);
    expect(gateValue("faithfulness", 0.95)).toBe(0.95);
  });
});
