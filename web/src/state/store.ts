/**
 * App-wide state shared between screens: the conversation, the live (streaming) run the DAG view
 * highlights, the last answer's evidence path the explorer highlights, toasts and the theme.
 *
 * In memory only. Query text and answers are never written to local storage or the console.
 */
import { useSyncExternalStore } from "react";
import type { CompareResponse, EvidenceHop, LlmStatus, QueryResponse, TraceEvent } from "../api/types";

export function createStore<T extends object>(initial: T) {
  let state = initial;
  const listeners = new Set<() => void>();
  return {
    get: () => state,
    set(update: Partial<T> | ((prev: T) => Partial<T>)) {
      const patch = typeof update === "function" ? update(state) : update;
      state = { ...state, ...patch };
      for (const listener of listeners) listener();
    },
    subscribe(listener: () => void) {
      listeners.add(listener);
      return () => listeners.delete(listener);
    },
  };
}

export interface QueryOptions {
  retrievalMode: "auto" | "local" | "global" | "flat_baseline";
  maxHops: number | null;
  pruneTopK: number | null;
  rrfK: number | null;
  asOf: string;
  compare: boolean;
  stream: boolean;
}

export const DEFAULT_OPTIONS: QueryOptions = {
  retrievalMode: "auto",
  maxHops: null,
  pruneTopK: null,
  rrfK: null,
  asOf: "",
  compare: false,
  stream: true,
};

export type TurnStatus = "running" | "done" | "error";

export interface Turn {
  id: string;
  question: string;
  threadId: string | null;
  /** Persona label the question was asked as. */
  persona: string;
  compare: boolean;
  status: TurnStatus;
  events: TraceEvent[];
  response: QueryResponse | null;
  comparison: CompareResponse | null;
  error: string | null;
  startedAt: number;
  feedback: -1 | 1 | null;
  /** The answer while the model writes it (PHI-scrubbed, not yet verified); replaced by `response`. */
  draft: string;
  /** Which model message the draft belongs to: a tool round or the verifier's retry starts a new one. */
  draftAttempt: number;
  /** When the first draft text arrived (time to first token, as the user saw it). */
  firstDraftAt: number | null;
}

export interface LiveRun {
  turnId: string | null;
  traceId: string | null;
  events: TraceEvent[];
  status: "idle" | TurnStatus;
  startedAt: number;
}

export interface Evidence {
  traceId: string;
  hops: EvidenceHop[];
  /** Edges kept for the answer (beyond the path), when the trace detail was readable. */
  extraEdgeIds: string[];
}

export interface Toast {
  id: number;
  tone: "ok" | "bad" | "info";
  text: string;
}

export interface AppState {
  turns: Turn[];
  threadId: string | null;
  options: QueryOptions;
  draft: string;
  live: LiveRun;
  evidence: Evidence | null;
  toasts: Toast[];
  theme: "light" | "dark";
  paletteOpen: boolean;
  aboutOpen: boolean;
  tourStep: number | null;
  /** Which model answers, through which provider (from `GET /llm`); null until loaded. */
  llm: LlmStatus | null;
}

function initialTheme(): "light" | "dark" {
  if (typeof document === "undefined") return "light";
  return document.documentElement.classList.contains("dark") ? "dark" : "light";
}

export const store = createStore<AppState>({
  turns: [],
  threadId: null,
  options: DEFAULT_OPTIONS,
  draft: "",
  live: { turnId: null, traceId: null, events: [], status: "idle", startedAt: 0 },
  evidence: null,
  toasts: [],
  theme: initialTheme(),
  paletteOpen: false,
  aboutOpen: false,
  tourStep: null,
  llm: null,
});

export function useStore<R>(selector: (state: AppState) => R): R {
  return useSyncExternalStore(store.subscribe, () => selector(store.get()), () => selector(store.get()));
}

let toastSeq = 0;

export function toast(text: string, tone: Toast["tone"] = "info"): void {
  const id = ++toastSeq;
  store.set((s) => ({ toasts: [...s.toasts.slice(-3), { id, tone, text }] }));
  window.setTimeout(() => store.set((s) => ({ toasts: s.toasts.filter((t) => t.id !== id) })), 4500);
}

export function setTheme(theme: "light" | "dark"): void {
  document.documentElement.classList.toggle("dark", theme === "dark");
  try {
    localStorage.setItem("hcgraph.theme", theme);
  } catch {
    // storage may be blocked; the theme still applies for this page
  }
  store.set({ theme });
}

export function toggleTheme(): void {
  setTheme(store.get().theme === "dark" ? "light" : "dark");
}

export function updateTurn(id: string, patch: Partial<Turn> | ((turn: Turn) => Partial<Turn>)): void {
  store.set((s) => ({
    turns: s.turns.map((turn) => (turn.id === id ? { ...turn, ...(typeof patch === "function" ? patch(turn) : patch) } : turn)),
  }));
}

export function newId(prefix = "id"): string {
  const random =
    typeof crypto !== "undefined" && "randomUUID" in crypto
      ? crypto.randomUUID().replace(/-/g, "").slice(0, 16)
      : Math.random().toString(16).slice(2, 18);
  return `${prefix}-${random}`;
}
