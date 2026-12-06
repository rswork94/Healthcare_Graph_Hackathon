/**
 * Runs a question: streamed (SSE, node by node), plain, or as a Graph RAG vs flat RAG comparison.
 * Updates the conversation, the live run (the DAG view highlights it) and the evidence the
 * explorer highlights. Nothing about the question or answer is logged.
 */
import { describeError } from "../api/client";
import { api, type QueryBody } from "../api/endpoints";
import type { QueryResponse, TraceEvent } from "../api/types";
import { newId, store, updateTurn, type QueryOptions, type Turn } from "./store";

export interface RunContext {
  persona: string;
  /** Called with the SRE state the answer reports (sre_gate node), for roles without telemetry. */
  onSre?: (state: string, detail: { reason?: string; maxHops?: number; model?: string }) => void;
}

let controller: AbortController | null = null;

export function cancelRun(): void {
  controller?.abort();
  controller = null;
}

export function buildBody(question: string, options: QueryOptions, threadId: string | null): QueryBody {
  const overrides: QueryBody["overrides"] = {};
  if (options.maxHops !== null) overrides.max_hops = options.maxHops;
  if (options.pruneTopK !== null) overrides.prune_top_k_edges = options.pruneTopK;
  if (options.rrfK !== null) overrides.rrf_k = options.rrfK;
  const body: QueryBody = { query: question, retrieval_mode: options.retrievalMode };
  if (Object.keys(overrides).length) body.overrides = overrides;
  if (threadId) body.thread_id = threadId;
  if (options.asOf) body.as_of = options.asOf;
  return body;
}

function reportSre(events: TraceEvent[], context: RunContext) {
  const gate = events.find((e) => e.node === "sre_gate");
  const detail = gate?.detail ?? {};
  const state = typeof detail.state === "string" ? detail.state : null;
  if (state && context.onSre) {
    context.onSre(state, {
      maxHops: typeof detail.max_hops === "number" ? detail.max_hops : undefined,
      model: typeof detail.model === "string" ? detail.model : undefined,
    });
  }
}

function finish(turnId: string, response: QueryResponse, context: RunContext) {
  const events = response.trace?.length ? response.trace : (store.get().turns.find((t) => t.id === turnId)?.events ?? []);
  updateTurn(turnId, { status: "done", response, events });
  store.set((s) => ({
    live: { ...s.live, turnId, traceId: response.trace_id, events, status: "done" },
    evidence: response.structured?.evidence_path?.length
      ? { traceId: response.trace_id, hops: response.structured.evidence_path, extraEdgeIds: [] }
      : s.evidence,
  }));
  reportSre(events, context);
}

export async function runQuestion(question: string, context: RunContext): Promise<void> {
  const text = question.trim();
  if (!text) return;
  cancelRun();
  const state = store.get();
  const options = state.options;
  const threadId = state.threadId ?? newId("thread");
  const turn: Turn = {
    id: newId("turn"),
    question: text,
    threadId,
    persona: context.persona,
    compare: options.compare,
    status: "running",
    events: [],
    response: null,
    comparison: null,
    error: null,
    startedAt: Date.now(),
    feedback: null,
    draft: "",
    draftAttempt: 0,
    firstDraftAt: null,
  };
  store.set((s) => ({
    turns: [...s.turns, turn],
    threadId,
    draft: "",
    live: { turnId: turn.id, traceId: null, events: [], status: "running", startedAt: turn.startedAt },
  }));
  const body = buildBody(text, options, threadId);
  controller = new AbortController();
  const signal = controller.signal;
  try {
    if (options.compare) {
      const comparison = await api.compare(body, signal);
      updateTurn(turn.id, { comparison });
      finish(turn.id, comparison.graph, context);
    } else if (options.stream) {
      let final: QueryResponse | null = null;
      let streamError: string | null = null;
      await api.stream(
        body,
        (event) => {
          if (event.type === "node") {
            const { type: _type, trace_id: traceId, ...node } = event;
            const traceEvent = node as TraceEvent;
            updateTurn(turn.id, (t) => ({ events: [...t.events, traceEvent] }));
            store.set((s) => ({
              live: { ...s.live, traceId, events: [...s.live.events, traceEvent] },
            }));
          } else if (event.type === "draft") {
            const { attempt, text } = event;
            updateTurn(turn.id, (t) => ({
              draft: attempt < t.draftAttempt ? t.draft : text,
              draftAttempt: Math.max(attempt, t.draftAttempt),
              firstDraftAt: t.firstDraftAt ?? (text ? Date.now() : null),
            }));
          } else if (event.type === "response") {
            final = event.response;
          } else if (event.type === "error") {
            streamError = event.retry_after_s
              ? `${event.detail} Try again in ${Math.ceil(event.retry_after_s)} s.`
              : event.detail;
          }
        },
        signal,
      );
      if (!final) throw new Error(streamError ?? "The stream ended without an answer.");
      finish(turn.id, final, context);
    } else {
      const response = await api.query(body, signal);
      finish(turn.id, response, context);
    }
  } catch (error) {
    const message = signal.aborted ? "Cancelled." : describeError(error);
    updateTurn(turn.id, { status: "error", error: message });
    store.set((s) => ({ live: { ...s.live, status: "error" } }));
  } finally {
    if (controller?.signal === signal) controller = null;
  }
}
