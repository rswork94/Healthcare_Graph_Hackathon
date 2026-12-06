/** Screen 2: the knowledge graph explorer. */
import { useCallback, useEffect, useMemo, useRef, useState } from "react";
import { describeError, isApiError } from "../api/client";
import { api } from "../api/endpoints";
import type { CypherResult, GraphLink, GraphNode, VersionDiff } from "../api/types";
import { AskTheGraph } from "../components/graph/AskTheGraph";
import { EntityDrawer } from "../components/graph/EntityDrawer";
import { ForceView, webglAvailable, type ForceViewHandle, type VLink, type VNode } from "../components/graph/ForceView";
import { Icon } from "../components/Icon";
import {
  Badge,
  Button,
  Card,
  CardHeader,
  cx,
  ErrorState,
  IconButton,
  Input,
  Loading,
  PageHeader,
  Segmented,
  Select,
  Toggle,
} from "../components/ui";
import { communityColor, entityColor, typeFromId } from "../lib/colors";
import { evidenceEntityIds } from "../lib/evidence";
import { formatInt, middleTruncate, relationLabel } from "../lib/format";
import { buildHash, navigate, useRoute } from "../lib/router";
import { store, useStore } from "../state/store";
import { useApi } from "../state/useApi";

type Highlight = { kind: "evidence" | "cypher" | "community"; label: string; nodes: Set<string>; edges: Set<string> } | null;

const EMPTY = new Set<string>();

function withAlpha(hex: string, alpha: number): string {
  const m = /^#([0-9a-f]{6})$/i.exec(hex);
  if (!m?.[1]) return hex;
  const n = parseInt(m[1], 16);
  return `rgba(${(n >> 16) & 255}, ${(n >> 8) & 255}, ${n & 255}, ${alpha})`;
}

function endpoint(value: string | VNode): string {
  return typeof value === "string" ? value : value.id;
}

export default function GraphExplorer() {
  const route = useRoute();
  const theme = useStore((s) => s.theme);
  const evidence = useStore((s) => s.evidence);
  const dark = theme === "dark";
  const view = useRef<ForceViewHandle>(null);

  const [mode, setMode] = useState<"3d" | "2d">(() => (webglAvailable() ? "3d" : "2d"));
  const [colorBy, setColorBy] = useState<"type" | "community">("type");
  const [cluster, setCluster] = useState(false);
  const [limit, setLimit] = useState(400);
  const [hiddenRelations, setHiddenRelations] = useState<Set<string>>(new Set());
  const [hiddenTypes, setHiddenTypes] = useState<Set<string>>(new Set());
  const [focusId, setFocusId] = useState<string | null>(null);
  const [hops, setHops] = useState(0);
  const [selected, setSelected] = useState<string | null>(null);
  const [extraNodes, setExtraNodes] = useState<GraphNode[]>([]);
  const [extraLinks, setExtraLinks] = useState<GraphLink[]>([]);
  const [highlight, setHighlight] = useState<Highlight>(null);
  const [search, setSearch] = useState("");
  const [results, setResults] = useState<GraphNode[]>([]);
  // `#/graph?compare=<version>` (from Admin, Graph versions) opens with the diff colouring on.
  const [compareVersion, setCompareVersion] = useState(() => route.params.get("compare") ?? "");
  const [diff, setDiff] = useState<VersionDiff | null>(null);
  const [diffError, setDiffError] = useState<string | null>(null);

  const stats = useApi(() => api.graphStats(), []);
  const overview = useApi(() => api.graphOverview(limit), [limit]);
  const communities = useApi(() => api.graphCommunities(40), []);
  const versions = useApi(() => api.versions(), []);

  const merge = useCallback((nodes: GraphNode[], links: GraphLink[]) => {
    setExtraNodes((prev) => [...prev, ...nodes]);
    setExtraLinks((prev) => [...prev, ...links]);
  }, []);

  // Stable node objects: the simulation keeps positions when filters change.
  const nodeObjects = useRef(new Map<string, VNode>());
  const { nodes, links } = useMemo(() => {
    const map = nodeObjects.current;
    const seen = new Map<string, VNode>();
    const add = (n: { id: string; name: string; type: string; degree: number; community: string | null }, ghost = false) => {
      let obj = map.get(n.id);
      if (!obj) {
        obj = { ...n, ghost };
        map.set(n.id, obj);
      } else {
        obj.name = n.name;
        obj.type = n.type;
        obj.degree = Math.max(obj.degree, n.degree);
        obj.community = n.community ?? obj.community;
        obj.ghost = ghost;
      }
      seen.set(n.id, obj);
    };
    for (const n of overview.data?.nodes ?? []) add(n);
    for (const n of extraNodes) if (!seen.has(n.id)) add(n);
    for (const hop of evidence?.hops ?? []) {
      if (!seen.has(hop.head_id)) add({ id: hop.head_id, name: hop.head_name, type: typeFromId(hop.head_id) ?? "Entity", degree: 1, community: null });
      if (!seen.has(hop.tail_id)) add({ id: hop.tail_id, name: hop.tail_name, type: typeFromId(hop.tail_id) ?? "Entity", degree: 1, community: null });
    }
    for (const id of diff?.entities_removed ?? []) {
      if (!seen.has(id)) add({ id, name: id, type: typeFromId(id) ?? "Entity", degree: 1, community: null }, true);
    }
    const linkMap = new Map<string, VLink>();
    const pushLink = (l: { id: string; source: string; target: string; relation: string; weight: number }, ghost = false) => {
      if (linkMap.has(l.id) || !seen.has(l.source) || !seen.has(l.target)) return;
      linkMap.set(l.id, { id: l.id, source: l.source, target: l.target, relation: l.relation, weight: l.weight, ghost });
    };
    for (const l of overview.data?.links ?? []) pushLink(l);
    for (const l of extraLinks) pushLink(l);
    for (const hop of evidence?.hops ?? []) pushLink({ id: hop.edge_id, source: hop.head_id, target: hop.tail_id, relation: hop.relation, weight: 1 });
    for (const e of diff?.edges_removed ?? []) pushLink({ id: e.edge_id, source: e.head, target: e.tail, relation: e.relation, weight: 0.5 }, true);
    return { nodes: [...seen.values()], links: [...linkMap.values()] };
  }, [overview.data, extraNodes, extraLinks, evidence, diff]);

  const relationCounts = useMemo(() => {
    const counts = new Map<string, number>();
    for (const l of links) counts.set(l.relation, (counts.get(l.relation) ?? 0) + 1);
    return [...counts.entries()].sort((a, b) => b[1] - a[1]);
  }, [links]);

  const typeCounts = useMemo(() => {
    const counts = new Map<string, number>();
    for (const n of nodes) counts.set(n.type, (counts.get(n.type) ?? 0) + 1);
    return [...counts.entries()].sort((a, b) => b[1] - a[1]);
  }, [nodes]);

  // Filters and the hop radius around the focus node.
  const visible = useMemo(() => {
    const keptLinks = links.filter((l) => !hiddenRelations.has(l.relation));
    let allowed: Set<string> | null = null;
    if (focusId && hops > 0) {
      allowed = new Set([focusId]);
      let frontier = new Set([focusId]);
      for (let h = 0; h < hops; h++) {
        const next = new Set<string>();
        for (const l of keptLinks) {
          const s = endpoint(l.source);
          const t = endpoint(l.target);
          if (frontier.has(s) && !allowed.has(t)) next.add(t);
          if (frontier.has(t) && !allowed.has(s)) next.add(s);
        }
        for (const id of next) allowed.add(id);
        frontier = next;
      }
    }
    const vNodes = nodes.filter((n) => !hiddenTypes.has(n.type) && (!allowed || allowed.has(n.id)));
    const ids = new Set(vNodes.map((n) => n.id));
    const vLinks = keptLinks.filter((l) => ids.has(endpoint(l.source)) && ids.has(endpoint(l.target)));
    return { nodes: vNodes, links: vLinks };
  }, [nodes, links, hiddenRelations, hiddenTypes, focusId, hops]);

  // Evidence from the last answer.
  useEffect(() => {
    if (!evidence) return;
    setHighlight({
      kind: "evidence",
      label: `Evidence path of ${middleTruncate(evidence.traceId, 22)} (${evidence.hops.length} hops)`,
      nodes: new Set(evidenceEntityIds(evidence.hops)),
      edges: new Set([...evidence.hops.map((h) => h.edge_id), ...evidence.extraEdgeIds]),
    });
  }, [evidence]);

  // Focus requested through the URL (evidence path, palette, search).
  const routeFocus = route.params.get("focus");
  useEffect(() => {
    if (!routeFocus) return;
    setFocusId(routeFocus);
    setSelected(routeFocus);
  }, [routeFocus]);

  // Make sure the focus node and its neighbourhood are loaded, then fly to it.
  useEffect(() => {
    if (!focusId) return;
    let cancelled = false;
    api
      .graphNeighborhood(focusId, Math.max(1, hops), 150)
      .then((n) => {
        if (cancelled) return;
        merge(n.nodes, n.links);
        window.setTimeout(() => view.current?.flyTo(focusId), 900);
      })
      .catch(() => undefined);
    return () => {
      cancelled = true;
    };
  }, [focusId, hops, merge]);

  // Search (debounced).
  useEffect(() => {
    if (search.trim().length < 2) {
      setResults([]);
      return;
    }
    const controller = new AbortController();
    const timer = window.setTimeout(() => {
      api
        .graphSearch(search.trim(), controller.signal)
        .then((r) => setResults(r.results.slice(0, 8)))
        .catch(() => undefined);
    }, 200);
    return () => {
      window.clearTimeout(timer);
      controller.abort();
    };
  }, [search]);

  // Version diff.
  const activeVersion = versions.data?.active ?? stats.data?.graph_version ?? "";
  useEffect(() => {
    if (!compareVersion || !activeVersion) {
      setDiff(null);
      setDiffError(null);
      return;
    }
    let cancelled = false;
    api
      .versionDiff(compareVersion, activeVersion)
      .then((d) => {
        if (cancelled) return;
        setDiff(d);
        setDiffError(null);
      })
      .catch((e: unknown) => {
        if (cancelled) return;
        setDiff(null);
        setDiffError(describeError(e));
      });
    return () => {
      cancelled = true;
    };
  }, [compareVersion, activeVersion]);

  const diffSets = useMemo(
    () =>
      diff
        ? {
            addedNodes: new Set(diff.entities_added),
            removedNodes: new Set(diff.entities_removed),
            addedEdges: new Set(diff.edges_added.map((e) => e.edge_id)),
            removedEdges: new Set(diff.edges_removed.map((e) => e.edge_id)),
            changedEdges: new Set(diff.edges_changed.map((e) => e.edge_id)),
          }
        : null,
    [diff],
  );

  const highlightedNodes = highlight?.nodes ?? EMPTY;
  const highlightedEdges = highlight?.edges ?? EMPTY;
  const dimOthers = highlight !== null || diffSets !== null;

  const nodeColor = useCallback(
    (n: VNode) => {
      const base = colorBy === "community" ? communityColor(n.community, dark) : entityColor(n.type);
      if (diffSets) {
        if (diffSets.addedNodes.has(n.id)) return "#22c55e";
        if (diffSets.removedNodes.has(n.id) || n.ghost) return "#ef4444";
      }
      if (n.id === focusId) return base;
      if (highlightedNodes.has(n.id)) return base;
      return dimOthers ? withAlpha(base, dark ? 0.22 : 0.28) : base;
    },
    [colorBy, dark, diffSets, focusId, highlightedNodes, dimOthers],
  );

  const linkColor = useCallback(
    (l: VLink) => {
      if (diffSets) {
        if (diffSets.addedEdges.has(l.id)) return "#22c55e";
        if (diffSets.removedEdges.has(l.id) || l.ghost) return "#ef4444";
        if (diffSets.changedEdges.has(l.id)) return "#f59e0b";
      }
      if (highlightedEdges.has(l.id)) return highlight?.kind === "cypher" ? "#f59e0b" : dark ? "#5eead4" : "#0f766e";
      if (dimOthers) return dark ? "rgba(148,163,184,0.10)" : "rgba(100,116,139,0.12)";
      return dark ? "rgba(148,163,184,0.32)" : "rgba(100,116,139,0.35)";
    },
    [diffSets, highlightedEdges, highlight, dimOthers, dark],
  );

  const linkWidth = useCallback(
    (l: VLink) => (highlightedEdges.has(l.id) || diffSets?.addedEdges.has(l.id) || diffSets?.removedEdges.has(l.id) ? 2.4 : 0.6),
    [highlightedEdges, diffSets],
  );
  const linkParticles = useCallback((l: VLink) => (highlightedEdges.has(l.id) ? 4 : 0), [highlightedEdges]);

  const select = (id: string) => {
    setFocusId(id);
    setSelected(id);
  };

  const onCypher = (result: CypherResult) => {
    const rows = result.rows ?? [];
    const newNodes: GraphNode[] = [];
    const newLinks: GraphLink[] = [];
    for (const row of rows) {
      for (const n of row.nodes) newNodes.push({ id: n.id, name: n.name, type: n.type, degree: 1, community: null });
      for (const e of row.edges)
        newLinks.push({ id: e.edge_id, source: e.head_id, target: e.tail_id, relation: e.relation, weight: 1, doc_ids: e.doc_ids ?? [], active: true });
    }
    merge(newNodes, newLinks);
    setHighlight({
      kind: "cypher",
      label: `Cypher result (${rows.length} matches)`,
      nodes: new Set(newNodes.map((n) => n.id)),
      edges: new Set(newLinks.map((l) => l.id)),
    });
  };

  const s = stats.data;
  return (
    <div className="mx-auto max-w-[1600px]">
      <PageHeader
        title="Knowledge graph"
        icon="graph"
        description={
          s
            ? `${s.hospital_tenant_id === "all_hospitals" ? "Every hospital (admin)" : s.hospital_tenant_id} plus the shared library · graph ${s.graph_version} · as of ${s.as_of}`
            : "Entities, relations and their provenance for your hospital and the shared library"
        }
        actions={
          s ? (
            <div className="flex flex-wrap gap-1.5">
              <Badge tone="accent">{formatInt(s.entities)} entities</Badge>
              <Badge>{formatInt(s.edges)} edges</Badge>
              <Badge>{formatInt(s.documents)} documents</Badge>
              <Badge>{formatInt(s.chunks)} passages</Badge>
              <Badge>{formatInt(s.communities)} communities</Badge>
            </div>
          ) : null
        }
      />

      <div className="grid grid-cols-1 gap-4 xl:grid-cols-[minmax(0,1fr)_20rem]">
        <div className="min-w-0 space-y-4">
          <Card className="relative overflow-hidden">
            <div className="flex flex-wrap items-center gap-2 border-b border-line px-3 py-2">
              <Segmented
                label="Renderer"
                size="xs"
                value={mode}
                onChange={setMode}
                options={[
                  { value: "3d", label: "3D", icon: "cube", title: webglAvailable() ? "WebGL 3D" : "WebGL is not available here" },
                  { value: "2d", label: "2D", icon: "square" },
                ]}
              />
              <Segmented
                label="Colour by"
                size="xs"
                value={colorBy}
                onChange={setColorBy}
                options={[
                  { value: "type", label: "Type" },
                  { value: "community", label: "Community" },
                ]}
              />
              <label className="flex items-center gap-1.5 text-xs text-muted">
                <input type="checkbox" checked={cluster} onChange={(e) => setCluster(e.target.checked)} className="accent-[var(--accent)]" />
                Cluster communities
              </label>
              <label className="flex items-center gap-1.5 text-xs text-muted">
                Nodes
                <Select value={limit} onChange={(e) => setLimit(Number(e.target.value))} className="h-7 text-xs" aria-label="Number of nodes">
                  <option value={150}>150</option>
                  <option value={400}>400</option>
                  <option value={1500}>All</option>
                </Select>
              </label>
              <div className="ml-auto flex items-center gap-1">
                <span className="hidden text-xs text-muted sm:inline">
                  {visible.nodes.length} nodes · {visible.links.length} links
                </span>
                <IconButton icon="target" label="Fit the graph to the view" onClick={() => view.current?.fit()} />
              </div>
            </div>
            {highlight || diffSets ? (
              <div className="flex flex-wrap items-center gap-2 border-b border-line bg-accent-soft/30 px-3 py-1.5 text-xs">
                {highlight ? (
                  <>
                    <Icon name={highlight.kind === "cypher" ? "database" : highlight.kind === "community" ? "layers" : "branch"} size={13} />
                    <span className="font-medium text-text">{highlight.label}</span>
                    {highlight.kind === "evidence" ? <span className="text-muted">particles flow along the cited edges</span> : null}
                    <Button
                      size="xs"
                      variant="ghost"
                      icon="x"
                      onClick={() => {
                        setHighlight(null);
                        if (highlight.kind === "evidence") store.set({ evidence: null });
                      }}
                    >
                      Clear
                    </Button>
                  </>
                ) : null}
                {diffSets ? (
                  <span className="flex items-center gap-2">
                    <span className="flex items-center gap-1">
                      <span className="h-2 w-2 rounded-full bg-green-500" /> added
                    </span>
                    <span className="flex items-center gap-1">
                      <span className="h-2 w-2 rounded-full bg-red-500" /> removed
                    </span>
                    <span className="flex items-center gap-1">
                      <span className="h-2 w-2 rounded-full bg-amber-500" /> changed
                    </span>
                  </span>
                ) : null}
              </div>
            ) : null}
            <div className="relative h-[62vh] min-h-[360px]" data-tour="graph-canvas">
              {overview.error ? (
                <ErrorState error={overview.error} what="the graph" onRetry={overview.reload} className="h-full" />
              ) : !overview.data ? (
                <Loading label="Loading the knowledge graph…" className="h-full" />
              ) : (
                <ForceView
                  ref={view}
                  nodes={visible.nodes}
                  links={visible.links}
                  mode={mode}
                  dark={dark}
                  nodeColor={nodeColor}
                  linkColor={linkColor}
                  linkWidth={linkWidth}
                  linkParticles={linkParticles}
                  highlighted={highlightedNodes}
                  focusId={focusId}
                  cluster={cluster}
                  onNodeClick={(n) => setSelected(n.id)}
                />
              )}
              <div className="pointer-events-none absolute bottom-2 left-2 rounded-md bg-surface/80 px-2 py-1 text-[11px] text-muted backdrop-blur">
                {mode === "3d" ? "Drag to rotate · scroll to zoom · click a node for details" : "Drag to pan · scroll to zoom · click a node for details"}
              </div>
            </div>
          </Card>
          <AskTheGraph onHighlight={onCypher} onSelect={select} />
        </div>

        <aside className="space-y-4" aria-label="Explorer controls">
          <Card>
            <CardHeader title="Search and focus" icon="search" />
            <div className="space-y-3 p-3">
              <div className="relative">
                <Input
                  value={search}
                  onChange={(e) => setSearch(e.target.value)}
                  placeholder="Drug, condition, code, rule…"
                  aria-label="Search entities"
                  className="h-9 w-full"
                  onKeyDown={(e) => {
                    if (e.key === "Enter" && results[0]) {
                      select(results[0].id);
                      setSearch("");
                    }
                  }}
                />
                {results.length ? (
                  <ul className="absolute z-20 mt-1 w-full overflow-hidden rounded-lg border border-line bg-surface shadow-xl" role="listbox">
                    {results.map((r) => (
                      <li key={r.id}>
                        <button
                          type="button"
                          onClick={() => {
                            select(r.id);
                            setSearch("");
                          }}
                          className="flex w-full items-center gap-2 px-2.5 py-1.5 text-left text-sm hover:bg-surface-2"
                        >
                          <span className="h-2 w-2 shrink-0 rounded-full" style={{ background: entityColor(r.type) }} />
                          <span className="min-w-0 flex-1 truncate">{r.name}</span>
                          <span className="text-[11px] text-subtle">{r.type}</span>
                        </button>
                      </li>
                    ))}
                  </ul>
                ) : null}
              </div>
              {focusId ? (
                <div className="space-y-2 rounded-lg border border-line bg-surface-2 p-2.5">
                  <div className="flex items-center gap-2 text-sm">
                    <Icon name="target" size={14} className="text-accent" />
                    <span className="min-w-0 flex-1 truncate font-medium">{nodes.find((n) => n.id === focusId)?.name ?? focusId}</span>
                    <IconButton
                      icon="x"
                      label="Clear focus"
                      onClick={() => {
                        setFocusId(null);
                        setHops(0);
                        if (routeFocus) navigate(buildHash("graph"));
                      }}
                    />
                  </div>
                  <label className="block text-xs text-muted" htmlFor="hop-slider">
                    Hop radius: <strong className="text-text">{hops === 0 ? "whole graph" : `${hops} hop${hops > 1 ? "s" : ""}`}</strong>
                  </label>
                  <input
                    id="hop-slider"
                    type="range"
                    min={0}
                    max={2}
                    step={1}
                    value={hops}
                    onChange={(e) => setHops(Number(e.target.value))}
                    className="w-full accent-[var(--accent)]"
                  />
                  <div className="flex gap-1.5">
                    <Button size="xs" icon="eye" onClick={() => setSelected(focusId)}>
                      Details
                    </Button>
                    <Button size="xs" icon="target" onClick={() => view.current?.flyTo(focusId)}>
                      Fly to
                    </Button>
                  </div>
                </div>
              ) : (
                <p className="text-xs text-muted">Pick an entity to fly to it and limit the view to its neighbourhood.</p>
              )}
            </div>
          </Card>

          <Card>
            <CardHeader title="Entity types" subtitle="Click to hide or show" icon="layers" />
            <div className="flex flex-wrap gap-1.5 p-3">
              {typeCounts.map(([type, count]) => {
                const hidden = hiddenTypes.has(type);
                return (
                  <button
                    key={type}
                    type="button"
                    aria-pressed={!hidden}
                    onClick={() =>
                      setHiddenTypes((prev) => {
                        const next = new Set(prev);
                        if (next.has(type)) next.delete(type);
                        else next.add(type);
                        return next;
                      })
                    }
                    className={cx(
                      "inline-flex items-center gap-1.5 rounded-md border px-2 py-1 text-xs",
                      hidden ? "border-dashed border-line text-subtle line-through" : "border-line text-text hover:border-line-strong",
                    )}
                  >
                    <span className="h-2.5 w-2.5 rounded-full" style={{ background: hidden ? "transparent" : entityColor(type), border: `1.5px solid ${entityColor(type)}` }} />
                    {type}
                    <span className="text-subtle tabular-nums">{count}</span>
                  </button>
                );
              })}
            </div>
          </Card>

          <Card>
            <CardHeader
              title="Relations"
              icon="filter"
              actions={
                hiddenRelations.size ? (
                  <Button size="xs" variant="ghost" onClick={() => setHiddenRelations(new Set())}>
                    Show all
                  </Button>
                ) : null
              }
            />
            <div className="max-h-64 space-y-1 overflow-y-auto p-3">
              {relationCounts.map(([relation, count]) => (
                <label key={relation} className="flex cursor-pointer items-center gap-2 text-xs">
                  <input
                    type="checkbox"
                    checked={!hiddenRelations.has(relation)}
                    onChange={() =>
                      setHiddenRelations((prev) => {
                        const next = new Set(prev);
                        if (next.has(relation)) next.delete(relation);
                        else next.add(relation);
                        return next;
                      })
                    }
                    className="accent-[var(--accent)]"
                  />
                  <span className="flex-1 text-text">{relationLabel(relation)}</span>
                  <span className="text-subtle tabular-nums">{count}</span>
                </label>
              ))}
            </div>
          </Card>

          <Card>
            <CardHeader title="Graph versions" subtitle="Colour the diff against the active version" icon="branch" />
            <div className="space-y-2 p-3">
              {versions.error ? (
                isApiError(versions.error) && versions.error.unavailable ? (
                  <p className="text-xs text-muted">
                    Version history is not available on this server. Active graph: <code className="font-mono">{activeVersion || "–"}</code>
                  </p>
                ) : (
                  <ErrorState error={versions.error} what="graph versions" compact />
                )
              ) : !versions.data ? (
                <Loading className="py-2" />
              ) : (
                <>
                  <label className="block text-xs text-muted" htmlFor="compare-version">
                    Compare <code className="font-mono">{activeVersion}</code> (active) with
                  </label>
                  <Select id="compare-version" value={compareVersion} onChange={(e) => setCompareVersion(e.target.value)} className="w-full">
                    <option value="">No comparison</option>
                    {versions.data.versions
                      .filter((v) => v.graph_version !== activeVersion)
                      .map((v) => (
                        <option key={v.graph_version} value={v.graph_version}>
                          {v.graph_version} ({v.status})
                        </option>
                      ))}
                  </Select>
                  {diffError ? <p className="text-xs text-rose-700 dark:text-rose-300">{diffError}</p> : null}
                  {diff ? (
                    <div className="flex flex-wrap gap-1.5 text-xs">
                      <Badge tone="ok">+{diff.entities_added.length} entities</Badge>
                      <Badge tone="bad">−{diff.entities_removed.length} entities</Badge>
                      <Badge tone="ok">+{diff.edges_added.length} edges</Badge>
                      <Badge tone="bad">−{diff.edges_removed.length} edges</Badge>
                      <Badge tone="warn">{diff.edges_changed.length} changed</Badge>
                    </div>
                  ) : null}
                </>
              )}
            </div>
          </Card>

          <Card>
            <CardHeader title="Communities" subtitle="Louvain clusters with template summaries" icon="layers" />
            <div className="max-h-80 overflow-y-auto">
              {communities.error ? (
                <ErrorState error={communities.error} compact className="p-3" />
              ) : !communities.data ? (
                <Loading className="py-3" />
              ) : (
                <ul className="divide-y divide-line">
                  {communities.data.communities
                    .filter((c) => c.level === 0)
                    .slice(0, 15)
                    .map((c) => {
                      const active = highlight?.kind === "community" && highlight.label.includes(c.community_id);
                      return (
                        <li key={c.community_id}>
                          <button
                            type="button"
                            onClick={() =>
                              active
                                ? setHighlight(null)
                                : setHighlight({ kind: "community", label: `Community ${c.community_id} (${c.size})`, nodes: new Set(c.entity_ids), edges: new Set() })
                            }
                            className={cx("w-full px-3 py-2 text-left text-xs hover:bg-surface-2", active && "bg-accent-soft/40")}
                          >
                            <span className="flex items-center gap-1.5 font-medium text-text">
                              <span className="h-2 w-2 rounded-full" style={{ background: communityColor(c.community_id, dark) }} />
                              {c.size} entities
                              <span className="ml-auto font-mono text-[10px] text-subtle">{c.community_id.slice(-8)}</span>
                            </span>
                            <span className="mt-0.5 line-clamp-2 block text-muted">{c.summary}</span>
                          </button>
                        </li>
                      );
                    })}
                </ul>
              )}
            </div>
          </Card>
          <Card className="p-3">
            <Toggle
              checked={Boolean(evidence)}
              disabled={!evidence}
              onChange={(on) => {
                if (!on) {
                  store.set({ evidence: null });
                  setHighlight(null);
                }
              }}
              label="Last answer's evidence path"
              description={evidence ? `${evidence.hops.length} hops from ${middleTruncate(evidence.traceId, 20)}` : "Ask a question in the console to light up its path here"}
            />
          </Card>
        </aside>
      </div>

      <EntityDrawer
        entityId={selected}
        onClose={() => setSelected(null)}
        onFocus={(id) => {
          setFocusId(id);
          setHops((h) => (h === 0 ? 1 : h));
          setSelected(null);
        }}
        onSelect={(id) => select(id)}
      />
    </div>
  );
}
