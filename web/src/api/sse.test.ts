import { describe, expect, it } from "vitest";
import { parseSse, readSse, SseParser } from "./sse";

const NODE = 'event: node\ndata: {"type":"node","node":"sre_gate"}\n\n';
const RESPONSE = 'event: response\ndata: {"type":"response"}\n\n';

describe("SseParser", () => {
  it("parses whole events", () => {
    const events = parseSse(NODE + RESPONSE);
    expect(events).toEqual([
      { event: "node", data: '{"type":"node","node":"sre_gate"}' },
      { event: "response", data: '{"type":"response"}' },
    ]);
  });

  it("handles any chunk split, including inside a CRLF", () => {
    const text = (NODE + RESPONSE).replace(/\n/g, "\r\n");
    for (let size = 1; size <= 7; size++) {
      const parser = new SseParser();
      const out = [];
      for (let i = 0; i < text.length; i += size) out.push(...parser.push(text.slice(i, i + size)));
      out.push(...parser.end());
      expect(out.map((e) => e.event)).toEqual(["node", "response"]);
      expect(out[0]?.data).toBe('{"type":"node","node":"sre_gate"}');
    }
  });

  it("joins multi-line data, ignores comments and keeps the id", () => {
    const events = parseSse(": keep-alive\nid: 7\ndata: line one\ndata: line two\n\n");
    expect(events).toEqual([{ event: "message", data: "line one\nline two", id: "7" }]);
  });

  it("dispatches a final event that lacks its blank line", () => {
    expect(parseSse("event: response\ndata: {}")).toEqual([{ event: "response", data: "{}" }]);
  });

  it("drops events with no data", () => {
    expect(parseSse("event: ping\n\n")).toEqual([]);
  });
});

describe("readSse", () => {
  it("reads a streamed Response body", async () => {
    const encoder = new TextEncoder();
    const body = new ReadableStream<Uint8Array>({
      start(controller) {
        controller.enqueue(encoder.encode(NODE.slice(0, 10)));
        controller.enqueue(encoder.encode(NODE.slice(10) + RESPONSE));
        controller.close();
      },
    });
    const seen: string[] = [];
    await readSse(new Response(body), (event) => seen.push(event.event));
    expect(seen).toEqual(["node", "response"]);
  });
});
