/** Layered layout of a LangGraph graph (dagre), plus which edges a run actually traversed (pure). */
import { Graph, layout } from "@dagrejs/dagre";
import type { DagEdge, TraceEvent } from "../api/types";

export const NODE_WIDTH = 190;
export const NODE_HEIGHT = 64;

export interface Positioned {
  id: string;
  x: number;
  y: number;
}

export function layoutDag(nodes: string[], edges: DagEdge[], direction: "TB" | "LR" = "TB"): Map<string, Positioned> {
  const g = new Graph({ multigraph: true });
  g.setGraph({ rankdir: direction, nodesep: 32, ranksep: 42, marginx: 16, marginy: 16 });
  g.setDefaultEdgeLabel(() => ({}));
  const all = new Set(nodes);
  for (const e of edges) {
    all.add(e.source);
    all.add(e.target);
  }
  for (const id of all) {
    const terminal = id === "__start__" || id === "__end__";
    g.setNode(id, { width: terminal ? 90 : NODE_WIDTH, height: terminal ? 34 : NODE_HEIGHT });
  }
  edges.forEach((e, i) => g.setEdge(e.source, e.target, {}, `e${i}`));
  layout(g);
  const out = new Map<string, Positioned>();
  for (const id of all) {
    const n = g.node(id) as { x: number; y: number; width: number; height: number } | undefined;
    if (n) out.set(id, { id, x: n.x - n.width / 2, y: n.y - n.height / 2 });
  }
  return out;
}

/** Width and height of a laid-out graph, so the canvas can be sized to show it at a readable zoom. */
export function layoutBounds(positions: Map<string, Positioned>): { width: number; height: number } {
  let minX = Infinity;
  let minY = Infinity;
  let maxX = -Infinity;
  let maxY = -Infinity;
  for (const p of positions.values()) {
    const terminal = p.id === "__start__" || p.id === "__end__";
    minX = Math.min(minX, p.x);
    minY = Math.min(minY, p.y);
    maxX = Math.max(maxX, p.x + (terminal ? 90 : NODE_WIDTH));
    maxY = Math.max(maxY, p.y + (terminal ? 34 : NODE_HEIGHT));
  }
  if (!Number.isFinite(minX)) return { width: 0, height: 0 };
  return { width: maxX - minX, height: maxY - minY };
}

/** Edge keys "source->target" a run went through, in order, including the entry and exit. */
export function traversedEdges(events: TraceEvent[], done: boolean): Set<string> {
  const keys = new Set<string>();
  if (events.length === 0) return keys;
  keys.add(`__start__->${events[0]?.node}`);
  for (let i = 1; i < events.length; i++) keys.add(`${events[i - 1]?.node}->${events[i]?.node}`);
  const last = events[events.length - 1]?.node;
  if (done && last) keys.add(`${last}->__end__`);
  return keys;
}
