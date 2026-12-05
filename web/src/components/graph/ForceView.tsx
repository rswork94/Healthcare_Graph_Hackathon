/**
 * The force-directed knowledge graph, in 3D (three.js, react-force-graph-3d) or 2D (canvas). Both
 * renderers are lazy chunks: the 2D view never downloads three.js.
 */
import { forwardRef, lazy, Suspense, useCallback, useEffect, useImperativeHandle, useMemo, useRef, useState, type ComponentType, type Ref } from "react";
import { Loading } from "../ui";

export interface VNode {
  id: string;
  name: string;
  type: string;
  degree: number;
  community: string | null;
  ghost?: boolean;
  x?: number;
  y?: number;
  z?: number;
  vx?: number;
  vy?: number;
  vz?: number;
  fx?: number;
  fy?: number;
}

export interface VLink {
  id: string;
  source: string | VNode;
  target: string | VNode;
  relation: string;
  weight: number;
  ghost?: boolean;
}

interface FgHandle {
  cameraPosition?: (pos: { x?: number; y?: number; z?: number }, lookAt?: { x: number; y: number; z: number }, ms?: number) => void;
  centerAt?: (x?: number, y?: number, ms?: number) => void;
  zoom?: (scale?: number, ms?: number) => number;
  zoomToFit?: (ms?: number, padding?: number) => void;
  d3Force?: (name: string, force?: unknown) => unknown;
  d3ReheatSimulation?: () => void;
}

type AnyGraph = ComponentType<Record<string, unknown> & { ref?: Ref<FgHandle> }>;

const ForceGraph3D = lazy(() => import("react-force-graph-3d")) as unknown as AnyGraph;
const ForceGraph2D = lazy(() => import("react-force-graph-2d")) as unknown as AnyGraph;

export interface ForceViewHandle {
  flyTo: (id: string) => void;
  fit: () => void;
}

export interface ForceViewProps {
  nodes: VNode[];
  links: VLink[];
  mode: "3d" | "2d";
  dark: boolean;
  nodeColor: (node: VNode) => string;
  linkColor: (link: VLink) => string;
  linkWidth: (link: VLink) => number;
  linkParticles: (link: VLink) => number;
  highlighted: Set<string>;
  focusId: string | null;
  cluster: boolean;
  onNodeClick: (node: VNode) => void;
  onBackgroundClick?: () => void;
}

export function webglAvailable(): boolean {
  try {
    const canvas = document.createElement("canvas");
    return Boolean(canvas.getContext("webgl2") ?? canvas.getContext("webgl"));
  } catch {
    return false;
  }
}

function escapeHtml(text: string): string {
  return text.replace(/[&<>"']/g, (ch) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" })[ch] ?? ch);
}

/** Pulls nodes of the same community towards their centroid (community clustering). */
function clusterForce(strength: number) {
  let nodes: VNode[] = [];
  const force = (alpha: number) => {
    const sums = new Map<string, { x: number; y: number; z: number; n: number }>();
    for (const node of nodes) {
      if (!node.community) continue;
      const s = sums.get(node.community) ?? { x: 0, y: 0, z: 0, n: 0 };
      s.x += node.x ?? 0;
      s.y += node.y ?? 0;
      s.z += node.z ?? 0;
      s.n += 1;
      sums.set(node.community, s);
    }
    for (const node of nodes) {
      const s = node.community ? sums.get(node.community) : undefined;
      if (!s || s.n < 2) continue;
      const k = strength * alpha;
      node.vx = (node.vx ?? 0) + (s.x / s.n - (node.x ?? 0)) * k;
      node.vy = (node.vy ?? 0) + (s.y / s.n - (node.y ?? 0)) * k;
      node.vz = (node.vz ?? 0) + (s.z / s.n - (node.z ?? 0)) * k;
    }
  };
  force.initialize = (init: VNode[]) => {
    nodes = init;
  };
  return force;
}

export const ForceView = forwardRef<ForceViewHandle, ForceViewProps>(function ForceView(props, ref) {
  const { nodes, links, mode, dark, highlighted, focusId, cluster } = props;
  const container = useRef<HTMLDivElement>(null);
  const graph = useRef<FgHandle | null>(null);
  const [ready, setReady] = useState(0);
  const attach = useCallback((handle: FgHandle | null) => {
    graph.current = handle;
    if (handle) setReady((n) => n + 1);
  }, []);
  const [size, setSize] = useState({ width: 600, height: 480 });

  useEffect(() => {
    if (!container.current) return;
    const observer = new ResizeObserver(([entry]) => {
      if (!entry) return;
      setSize({ width: Math.max(200, Math.floor(entry.contentRect.width)), height: Math.max(240, Math.floor(entry.contentRect.height)) });
    });
    observer.observe(container.current);
    return () => observer.disconnect();
  }, []);

  const data = useMemo(() => ({ nodes, links }), [nodes, links]);

  useImperativeHandle(
    ref,
    () => ({
      flyTo(id: string) {
        const node = nodes.find((n) => n.id === id);
        if (!node || node.x === undefined || node.y === undefined) return;
        if (mode === "3d") {
          const distance = 140;
          const z = node.z ?? 0;
          const ratio = 1 + distance / Math.max(1, Math.hypot(node.x, node.y, z));
          graph.current?.cameraPosition?.({ x: node.x * ratio, y: node.y * ratio, z: z * ratio }, { x: node.x, y: node.y, z }, 1200);
        } else {
          graph.current?.centerAt?.(node.x, node.y, 800);
          graph.current?.zoom?.(3.2, 800);
        }
      },
      fit() {
        graph.current?.zoomToFit?.(800, 40);
      },
    }),
    [nodes, mode],
  );

  // Community clustering force on demand.
  useEffect(() => {
    const fg = graph.current;
    if (!fg?.d3Force) return;
    fg.d3Force("cluster", cluster ? clusterForce(mode === "3d" ? 0.12 : 0.08) : null);
    fg.d3ReheatSimulation?.();
  }, [cluster, mode, data, ready]);

  const common = {
    ref: attach,
    graphData: data,
    width: size.width,
    height: size.height,
    backgroundColor: dark ? "#0b1222" : "#f8fafc",
    nodeId: "id",
    nodeVal: (n: VNode) => 1.5 + Math.sqrt(Math.max(0, n.degree)) * 1.6 + (highlighted.has(n.id) ? 4 : 0) + (n.id === focusId ? 6 : 0),
    nodeColor: (n: VNode) => props.nodeColor(n),
    nodeLabel: (n: VNode) =>
      `<div style="font:12px system-ui;padding:4px 6px;border-radius:6px;background:${dark ? "#172033" : "#ffffff"};color:${
        dark ? "#e6e9ef" : "#0f172a"
      };border:1px solid ${dark ? "#34425c" : "#dde3ea"}"><b>${escapeHtml(n.name)}</b><br/><span style="opacity:.75">${escapeHtml(
        n.type,
      )} · degree ${n.degree}${n.ghost ? " · removed" : ""}</span></div>`,
    linkColor: (l: VLink) => props.linkColor(l),
    linkWidth: (l: VLink) => props.linkWidth(l),
    linkLabel: (l: VLink) => escapeHtml(l.relation.replace(/_/g, " ").toLowerCase()),
    linkDirectionalArrowLength: mode === "2d" ? 3 : 2.5,
    linkDirectionalArrowRelPos: 1,
    linkDirectionalParticles: (l: VLink) => props.linkParticles(l),
    linkDirectionalParticleWidth: mode === "3d" ? 2.2 : 2.6,
    linkDirectionalParticleSpeed: 0.008,
    linkDirectionalParticleColor: () => (dark ? "#5eead4" : "#0f766e"),
    onNodeClick: (n: VNode) => props.onNodeClick(n),
    onBackgroundClick: () => props.onBackgroundClick?.(),
    cooldownTicks: 160,
    warmupTicks: 20,
  };

  const canvasLabels = (node: VNode, ctx: CanvasRenderingContext2D, scale: number) => {
    const show = highlighted.has(node.id) || node.id === focusId || scale > 2.6 || node.degree > 20;
    if (!show || node.x === undefined || node.y === undefined) return;
    const size = Math.max(10 / scale, 2.2);
    ctx.font = `${node.id === focusId ? 600 : 500} ${size}px system-ui, sans-serif`;
    ctx.textAlign = "center";
    ctx.textBaseline = "top";
    ctx.fillStyle = dark ? "rgba(230,233,239,0.92)" : "rgba(15,23,42,0.88)";
    const radius = Math.sqrt(1.5 + Math.sqrt(Math.max(0, node.degree)) * 1.6) * 4;
    ctx.fillText(node.name.length > 28 ? `${node.name.slice(0, 27)}…` : node.name, node.x, node.y + radius / 2 + 1);
  };

  return (
    <div ref={container} className="absolute inset-0">
      <Suspense fallback={<Loading label={mode === "3d" ? "Loading the 3D renderer…" : "Loading the 2D renderer…"} className="h-full" />}>
        {mode === "3d" ? (
          <ForceGraph3D {...common} nodeOpacity={0.95} linkOpacity={0.55} nodeResolution={12} showNavInfo={false} enableNodeDrag={false} />
        ) : (
          <ForceGraph2D {...common} nodeRelSize={4} nodeCanvasObjectMode={() => "after"} nodeCanvasObject={canvasLabels} />
        )}
      </Suspense>
    </div>
  );
});
