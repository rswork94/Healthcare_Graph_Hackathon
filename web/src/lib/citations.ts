/**
 * Inline citations: answers cite sources exactly as `[Source: Doc_ID | Node/Edge_ID]`.
 * These helpers split an answer into text and citation segments and number the distinct sources
 * in order of first appearance, so the UI can render chips ([1], [2], ...) with hover cards.
 */

export type RefKind = "edge" | "chunk" | "node";

export interface CitationRef {
  docId: string;
  refId: string;
  kind: RefKind;
  /** 1-based number of this source in the answer (shared by repeated citations). */
  n: number;
}

export type Segment = { type: "text"; text: string } | { type: "cite"; ref: CitationRef };

const MARKER = /\[Source:\s*([^|\]\n]+?)\s*\|\s*([^\]\n]+?)\s*\]/g;

export function refKind(refId: string): RefKind {
  if (refId.startsWith("e:")) return "edge";
  if (refId.includes("::")) return "chunk";
  return "node";
}

export function citationKey(docId: string, refId: string): string {
  return `${docId}|${refId}`;
}

/** Split `text` into text and citation segments. `numbering` is shared across calls for one answer. */
export function splitCitations(text: string, numbering: Map<string, number> = new Map()): Segment[] {
  const segments: Segment[] = [];
  let last = 0;
  for (const match of text.matchAll(MARKER)) {
    const index = match.index ?? 0;
    if (index > last) segments.push({ type: "text", text: text.slice(last, index) });
    const docId = (match[1] ?? "").trim();
    const refId = (match[2] ?? "").trim();
    const key = citationKey(docId, refId);
    let n = numbering.get(key);
    if (n === undefined) {
      n = numbering.size + 1;
      numbering.set(key, n);
    }
    segments.push({ type: "cite", ref: { docId, refId, kind: refKind(refId), n } });
    last = index + match[0].length;
  }
  if (last < text.length) segments.push({ type: "text", text: text.slice(last) });
  return segments;
}

/** Every distinct citation in `text`, numbered in order of first appearance. */
export function extractCitations(text: string): CitationRef[] {
  const seen = new Map<string, CitationRef>();
  for (const segment of splitCitations(text)) {
    if (segment.type === "cite") {
      const key = citationKey(segment.ref.docId, segment.ref.refId);
      if (!seen.has(key)) seen.set(key, segment.ref);
    }
  }
  return [...seen.values()];
}

/** The answer without its citation markers (for compact previews). */
export function stripCitations(text: string): string {
  return text
    .replace(MARKER, "")
    .replace(/[ \t]+([.,;:])/g, "$1")
    .replace(/[ \t]{2,}/g, " ")
    .trim();
}

export type Block = { type: "paragraph"; lines: string[] } | { type: "list"; items: string[] };

/**
 * Group answer text into paragraphs and bullet lists. Answers are plain text with "- " bullets and
 * blank-line paragraph breaks, so a full markdown renderer is not needed (and citations stay chips).
 */
export function toBlocks(text: string): Block[] {
  const blocks: Block[] = [];
  let paragraph: string[] = [];
  let list: string[] = [];
  const flushParagraph = () => {
    if (paragraph.length) blocks.push({ type: "paragraph", lines: paragraph });
    paragraph = [];
  };
  const flushList = () => {
    if (list.length) blocks.push({ type: "list", items: list });
    list = [];
  };
  for (const raw of text.split(/\r?\n/)) {
    const line = raw.trimEnd();
    const bullet = /^\s*(?:[-*•]|\d+[.)])\s+(.*)$/.exec(line);
    if (bullet) {
      flushParagraph();
      list.push(bullet[1] ?? "");
    } else if (line.trim() === "") {
      flushParagraph();
      flushList();
    } else {
      flushList();
      paragraph.push(line.trim());
    }
  }
  flushParagraph();
  flushList();
  return blocks;
}
