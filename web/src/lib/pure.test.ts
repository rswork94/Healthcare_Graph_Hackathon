/** Router, DAG traversal, evidence chains, node stats, Cypher templates and the audit pack. */
import { describe, expect, it } from "vitest";
import type { EvidenceHop, QueryResponse, TraceEvent } from "../api/types";
import { auditPackFilename, buildAuditPack } from "./auditPack";
import { looksLikeCypher, toCypher } from "./cypher";
import { traversedEdges } from "./dagLayout";
import { evidenceChains, evidenceEntityIds, nodeStats, phaseAfter } from "./evidence";
import { parsePersona, sampleQuestions } from "./personas";
import { buildHash, parseHash } from "./router";

const event = (node: string, duration_ms = 1, detail: TraceEvent["detail"] = {}): TraceEvent =>
  ({ node, started_ms: 0, duration_ms, status: "ok", detail, schema_version: 1 }) as TraceEvent;

const hop = (head: string, relation: string, tail: string, edge: string): EvidenceHop =>
  ({ head_id: head, head_name: head.split(":").pop(), relation, tail_id: tail, tail_name: tail.split(":").pop(), edge_id: edge, doc_id: "DOC-1", schema_version: 1 }) as EvidenceHop;

describe("router", () => {
  it("parses screens, params and trace permalinks", () => {
    expect(parseHash("#/graph?focus=drug:rxnorm:1").screen).toBe("graph");
    expect(parseHash("#/graph?focus=drug:rxnorm:1").params.get("focus")).toBe("drug:rxnorm:1");
    expect(parseHash("#/trace/tr-123")).toMatchObject({ screen: "query", traceId: "tr-123" });
    expect(parseHash("").screen).toBe("query");
    expect(parseHash("#/nope").screen).toBe("query");
  });

  it("builds hashes that round-trip", () => {
    const hash = buildHash("dag", [], { trace: "tr-1", empty: "" });
    expect(hash).toBe("#/dag?trace=tr-1");
    expect(parseHash(hash).params.get("trace")).toBe("tr-1");
    expect(buildHash("trace", ["tr/1"])).toBe("#/trace/tr%2F1");
  });
});

describe("dag", () => {
  it("lists traversed edges including entry, loops and exit", () => {
    const events = ["sre_gate", "hybrid_retrieve", "sufficiency_check", "hybrid_retrieve", "sufficiency_check", "reason"].map((n) => event(n));
    const running = traversedEdges(events, false);
    expect(running.has("__start__->sre_gate")).toBe(true);
    expect(running.has("sufficiency_check->hybrid_retrieve")).toBe(true);
    expect(running.has("reason->__end__")).toBe(false);
    expect(traversedEdges(events, true).has("reason->__end__")).toBe(true);
    expect(traversedEdges([], true).size).toBe(0);
  });
});

describe("evidence", () => {
  it("joins hops that share an entity into one chain", () => {
    const chains = evidenceChains([
      hop("drug:a", "INHIBITS", "enzyme:cyp3a4", "e:1"),
      hop("drug:b", "METABOLIZED_BY", "enzyme:cyp3a4", "e:2"),
      hop("doserule:x", "APPLIES_TO", "cond:ckd", "e:3"),
    ]);
    expect(chains).toHaveLength(2);
    expect(chains[0]?.nodes.map((n) => n.id)).toEqual(["drug:a", "enzyme:cyp3a4", "drug:b"]);
    expect(chains[0]?.links.map((l) => l.forward)).toEqual([true, false]);
    expect(evidenceEntityIds([hop("drug:a", "R", "drug:b", "e:1"), hop("drug:b", "R", "drug:c", "e:2")])).toEqual(["drug:a", "drug:b", "drug:c"]);
  });

  it("summarizes visits and time per node", () => {
    const stats = nodeStats([event("hybrid_retrieve", 10, { hops: 1 }), event("sufficiency_check", 1), event("hybrid_retrieve", 15, { hops: 2 })]);
    expect(stats.get("hybrid_retrieve")).toMatchObject({ visits: 2, totalMs: 25, lastDetail: { hops: 2 } });
    expect(phaseAfter("reason")).toBe("Verifying every citation…");
    expect(phaseAfter(undefined)).toBe("Checking the request…");
  });
});

describe("cypher templates", () => {
  it("translates questions to the restricted subset", () => {
    expect(toCypher("Which drugs interact with Warfarin?")?.cypher).toBe(
      "MATCH (a:Drug)-[r:INTERACTS_WITH]-(b:Drug) WHERE a.name CONTAINS 'warfarin' RETURN a, r, b LIMIT 40",
    );
    expect(toCypher("What inhibits cyp3a4")?.cypher).toContain("e.name CONTAINS 'CYP3A4'");
    expect(toCypher("tell me a joke")).toBeNull();
    expect(toCypher("which drugs interact with o'brien")?.cypher).toContain("'obrien'");
  });

  it("recognizes Cypher", () => {
    expect(looksLikeCypher("MATCH (a)-[r]->(b) RETURN a")).toBe(true);
    expect(looksLikeCypher("which drugs interact")).toBe(false);
  });
});

describe("personas", () => {
  it("parses demo key labels", () => {
    expect(parsePersona("alpha_curator")).toMatchObject({ tenantId: "hosp_alpha", hospital: "Alpha General Hospital", role: "curator" });
    expect(parsePersona("beta_viewer").short).toBe("Beta");
    expect(parsePersona("gamma_admin")).toMatchObject({ tenantId: "hosp_gamma", short: "Gamma", role: "admin" });
  });

  it("gives each tenant its own questions plus an isolation probe", () => {
    const beta = sampleQuestions(parsePersona("beta_viewer"));
    expect(beta.some((q) => q.text.includes("digoxin"))).toBe(true);
    expect(beta.at(-1)?.tag).toBe("Tenant isolation");
  });
});

describe("audit pack", () => {
  const response = {
    schema_version: 1,
    trace_id: "tr-2cf7e3f1c47b4e48937c",
    answer: "Clopidogrel interacts with omeprazole [Source: REF-DDI-MATRIX-006 | e:72a6].",
    answer_mode: "llm_primary",
    structured: {
      confidence: 0.9,
      risk_flags: ["major interaction"],
      caveats: [],
      evidence_path: [hop("drug:rxnorm:32968", "INTERACTS_WITH", "drug:rxnorm:7646", "e:72a6")],
    },
    citations: [{ doc_id: "REF-DDI-MATRIX-006", ref_id: "e:72a6", kind: "edge", quote: "avoid the | combination" }],
    trace: [],
    degraded: false,
    followups: [],
    metrics: { latency_ms: 170, baseline_context_tokens: 12618, sent_context_tokens: 2155, token_reduction_pct: 82.92, faithfulness: 1, citation_coverage: 1 },
    provenance: {
      trace_id: "tr-2cf7e3f1c47b4e48937c",
      created_at: "2026-12-05T17:09:34Z",
      app_version: "0.1.0",
      git_sha: "95744cd",
      prompts: { costar: "v2:5365acc97c" },
      model: "mock-claude",
      graph_version: "g-04577a58ef70",
      config_snapshot_id: "cfg-c86a",
      guard_rules_version: "guard-rules-3",
    },
    disclaimer: "Decision support only.",
  } as unknown as QueryResponse;

  it("contains everything a reviewer needs, with table cells escaped", () => {
    const md = buildAuditPack({
      response,
      question: "Does clopidogrel interact with omeprazole?",
      persona: { tenant: "hosp_alpha", role: "viewer" },
      permalink: "http://127.0.0.1:8100/#/trace/tr-2cf7e3f1c47b4e48937c",
      exportedAt: new Date("2026-12-05T18:00:00Z"),
    });
    expect(md).toContain("# hcgraph audit pack: tr-2cf7e3f1c47b4e48937c");
    expect(md).toContain("| Faithfulness | 100.0% |");
    expect(md).toContain("2155 sent of 12618 baseline (82.9% saved)");
    expect(md).toContain("| 1 | REF-DDI-MATRIX-006 | `e:72a6` | avoid the \\| combination |");
    expect(md).toContain("- major interaction");
    expect(md).toContain("| Prompt: costar | v2:5365acc97c |");
    expect(md).toContain("> Does clopidogrel interact with omeprazole?");
    expect(auditPackFilename("tr-1/2")).toBe("hcgraph-audit-tr-1_2.md");
  });
});
