import { describe, expect, it } from "vitest";
import { extractCitations, refKind, splitCitations, stripCitations, toBlocks } from "./citations";

const ANSWER =
  "Clopidogrel interacts with omeprazole [Source: REF-DDI-MATRIX-006 | e:72a64edd8d82cc6dd5d5]. " +
  "Avoid the combination [Source: GUIDE-ACC-01 | GUIDE-ACC-01::c3] and use pantoprazole " +
  "[Source: REF-DDI-MATRIX-006 | e:72a64edd8d82cc6dd5d5].";

describe("citations", () => {
  it("classifies reference IDs", () => {
    expect(refKind("e:72a64edd8d82cc6dd5d5")).toBe("edge");
    expect(refKind("GUIDE-ACC-01::c3")).toBe("chunk");
    expect(refKind("drug:rxnorm:32968")).toBe("node");
  });

  it("splits text and numbers distinct sources in order of first appearance", () => {
    const segments = splitCitations(ANSWER);
    const cites = segments.filter((s) => s.type === "cite");
    expect(cites).toHaveLength(3);
    expect(cites.map((c) => (c.type === "cite" ? c.ref.n : 0))).toEqual([1, 2, 1]);
    expect(segments[0]).toEqual({ type: "text", text: "Clopidogrel interacts with omeprazole " });
    expect(segments.at(-1)).toEqual({ type: "text", text: "." });
  });

  it("shares numbering across calls for one answer", () => {
    const numbering = new Map<string, number>();
    splitCitations("a [Source: D1 | e:1]", numbering);
    const second = splitCitations("b [Source: D2 | e:2] [Source: D1 | e:1]", numbering);
    expect(second.filter((s) => s.type === "cite").map((s) => (s.type === "cite" ? s.ref.n : 0))).toEqual([2, 1]);
  });

  it("extracts distinct citations", () => {
    const refs = extractCitations(ANSWER);
    expect(refs.map((r) => [r.docId, r.kind, r.n])).toEqual([
      ["REF-DDI-MATRIX-006", "edge", 1],
      ["GUIDE-ACC-01", "chunk", 2],
    ]);
  });

  it("ignores text that only looks like a citation", () => {
    expect(extractCitations("See [Source: missing separator] and [note | x].")).toEqual([]);
  });

  it("strips markers for previews", () => {
    expect(stripCitations(ANSWER)).toBe("Clopidogrel interacts with omeprazole. Avoid the combination and use pantoprazole.");
  });

  it("groups paragraphs and bullet lists; a blank line ends a list", () => {
    const blocks = toBlocks("Intro line\nsecond line\n\n- one\n* two\n\n1. three\nOutro");
    expect(blocks).toEqual([
      { type: "paragraph", lines: ["Intro line", "second line"] },
      { type: "list", items: ["one", "two"] },
      { type: "list", items: ["three"] },
      { type: "paragraph", lines: ["Outro"] },
    ]);
  });
});
