import { describe, expect, it } from "vitest";
import {
  formatAgo,
  formatCompact,
  formatDateTime,
  formatMs,
  formatPct,
  formatRatio,
  formatUsd,
  humanize,
  meetsTarget,
  middleTruncate,
  relationLabel,
  tokenSavings,
} from "./format";

describe("format", () => {
  it("formats durations", () => {
    expect(formatMs(0.42)).toBe("0.42 ms");
    expect(formatMs(7.25)).toBe("7.3 ms");
    expect(formatMs(840.4)).toBe("840 ms");
    expect(formatMs(1240)).toBe("1.24 s");
    expect(formatMs(12_500)).toBe("12.5 s");
    expect(formatMs(125_000)).toBe("2 min 5 s");
    expect(formatMs(null)).toBe("–");
    expect(formatMs(Number.NaN)).toBe("–");
  });

  it("formats ratios, percents, counts and money", () => {
    expect(formatRatio(0.9839)).toBe("98.4%");
    expect(formatPct(82.92)).toBe("82.9%");
    expect(formatCompact(1234)).toBe("1.2k");
    expect(formatCompact(15_000)).toBe("15k");
    expect(formatCompact(1_500_000)).toBe("1.5M");
    expect(formatUsd(0)).toBe("$0.00");
    expect(formatUsd(0.0042)).toBe("$0.0042");
    expect(formatUsd(1.8)).toBe("$1.80");
  });

  it("formats times in UTC and relative to now", () => {
    expect(formatDateTime("2026-12-05T17:09:34.710933Z")).toBe("2026-12-05 17:09:34 UTC");
    const now = Date.parse("2026-12-05T17:10:00Z");
    expect(formatAgo("2026-12-05T17:09:58Z", now)).toBe("just now");
    expect(formatAgo("2026-12-05T17:09:00Z", now)).toBe("1 min ago");
    expect(formatAgo("2026-12-05T14:10:00Z", now)).toBe("3 h ago");
    expect(formatAgo("2026-12-03T17:10:00Z", now)).toBe("2 d ago");
  });

  it("humanizes identifiers with acronyms", () => {
    expect(humanize("llm_primary")).toBe("LLM primary");
    expect(humanize("phi_extraction")).toBe("PHI extraction");
    expect(humanize("cache_hit_p95_ms")).toBe("Cache hit P95 ms");
    expect(relationLabel("REQUIRES_PRIOR_AUTH")).toBe("requires prior auth");
  });

  it("truncates in the middle", () => {
    expect(middleTruncate("tr-2cf7e3f1c47b4e48937c", 12)).toBe("tr-2cf…8937c");
    expect(middleTruncate("short", 12)).toBe("short");
  });

  it("computes token savings and target checks", () => {
    expect(tokenSavings(12618, 2155)).toBeCloseTo(82.92, 1);
    expect(tokenSavings(0, 10)).toBeNull();
    expect(meetsTarget(0.96, 0.95, ">=")).toBe(true);
    expect(meetsTarget(2600, 2500, "<")).toBe(false);
    expect(meetsTarget(0, 0, "==")).toBe(true);
    expect(meetsTarget(null, 1, ">=")).toBeNull();
  });
});
