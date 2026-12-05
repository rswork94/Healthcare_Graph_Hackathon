/** Evidence-path helpers: hops to readable chains, and the per-node summary of a run (pure). */
import type { EvidenceHop, TraceEvent } from "../api/types";

export interface ChainNode {
  id: string;
  name: string;
}

export interface ChainLink {
  relation: string;
  edgeId: string;
  docId: string;
  /** true: the arrow points from the previous node to the next one (head -> tail). */
  forward: boolean;
}

export interface Chain {
  nodes: ChainNode[];
  links: ChainLink[];
}

/**
 * Join hops that share an entity into chains, so "Drug -> Enzyme -> Drug -> Dose rule" reads as one
 * strip. A hop continues the current chain when either of its ends is the chain's last node.
 */
export function evidenceChains(hops: EvidenceHop[]): Chain[] {
  const chains: Chain[] = [];
  let current: Chain | null = null;
  for (const hop of hops) {
    const last = current?.nodes[current.nodes.length - 1];
    if (current && last && last.id === hop.head_id) {
      current.nodes.push({ id: hop.tail_id, name: hop.tail_name });
      current.links.push({ relation: hop.relation, edgeId: hop.edge_id, docId: hop.doc_id, forward: true });
    } else if (current && last && last.id === hop.tail_id) {
      current.nodes.push({ id: hop.head_id, name: hop.head_name });
      current.links.push({ relation: hop.relation, edgeId: hop.edge_id, docId: hop.doc_id, forward: false });
    } else {
      current = {
        nodes: [
          { id: hop.head_id, name: hop.head_name },
          { id: hop.tail_id, name: hop.tail_name },
        ],
        links: [{ relation: hop.relation, edgeId: hop.edge_id, docId: hop.doc_id, forward: true }],
      };
      chains.push(current);
    }
  }
  return chains;
}

export function evidenceEntityIds(hops: EvidenceHop[]): string[] {
  const ids = new Set<string>();
  for (const hop of hops) {
    ids.add(hop.head_id);
    ids.add(hop.tail_id);
  }
  return [...ids];
}

export interface NodeRunStats {
  node: string;
  visits: number;
  totalMs: number;
  lastStatus: string;
  lastDetail: Record<string, string | number | boolean>;
  firstStartMs: number;
}

/** Visits, total time and last detail per graph node; loops show up as visits > 1. */
export function nodeStats(events: TraceEvent[]): Map<string, NodeRunStats> {
  const stats = new Map<string, NodeRunStats>();
  for (const event of events) {
    const prev = stats.get(event.node);
    if (prev) {
      prev.visits += 1;
      prev.totalMs += event.duration_ms;
      prev.lastStatus = event.status;
      prev.lastDetail = event.detail ?? {};
    } else {
      stats.set(event.node, {
        node: event.node,
        visits: 1,
        totalMs: event.duration_ms,
        lastStatus: event.status,
        lastDetail: event.detail ?? {},
        firstStartMs: event.started_ms,
      });
    }
  }
  return stats;
}

/** What the pipeline is doing after the last finished node (the "verifying" label while streaming). */
export function phaseAfter(lastNode: string | undefined): string {
  switch (lastNode) {
    case undefined:
      return "Checking the request…";
    case "sre_gate":
      return "Screening for attacks…";
    case "red_team_guard":
      return "Scrubbing PHI…";
    case "phi_scrub_in":
      return "Understanding the question…";
    case "understand_query":
      return "Resolving entities…";
    case "entity_resolve":
      return "Looking up the answer caches…";
    case "cache_lookup":
      return "Walking the knowledge graph…";
    case "hybrid_retrieve":
      return "Checking the evidence is sufficient…";
    case "sufficiency_check":
      return "Synthesizing a cited answer…";
    case "reason":
    case "tools":
      return "Verifying every citation…";
    case "citation_verify":
      return "Scrubbing the answer for PHI…";
    case "phi_scrub_out":
    case "cache_store":
      return "Recording the trace…";
    default:
      return "Working…";
  }
}

export const NODE_LABELS: Record<string, string> = {
  sre_gate: "SRE gate",
  red_team_guard: "Red-team guard",
  phi_scrub_in: "PHI scrub (in)",
  understand_query: "Understand query",
  entity_resolve: "Entity resolution",
  cache_lookup: "Cache lookup",
  hybrid_retrieve: "Hybrid retrieve",
  sufficiency_check: "Sufficiency check",
  reason: "Reason (Claude)",
  tools: "Tools",
  citation_verify: "Citation verify",
  phi_scrub_out: "PHI scrub (out)",
  cache_store: "Cache store",
  observability: "Observability",
  sre_health_check: "SRE health check",
  update_incidents: "Update incidents",
  open_incident: "Open incident",
  collect_evidence: "Collect evidence",
  correlate: "Correlate",
  hypothesize: "Hypothesize",
  write_report: "Write RCA report",
};

export function nodeLabel(node: string): string {
  return NODE_LABELS[node] ?? node.replace(/_/g, " ");
}
