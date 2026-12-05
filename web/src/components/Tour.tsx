/**
 * Guided tour: steps through the main screens with a spotlight on each feature. It works in mock
 * mode (no API key, no cost) and never sends a question on its own.
 */
import { useEffect, useLayoutEffect, useState, type CSSProperties } from "react";
import { createPortal } from "react-dom";
import { buildHash, navigate, type ScreenId } from "../lib/router";
import { store, useStore } from "../state/store";
import { Icon } from "./Icon";
import { Button, IconButton } from "./ui";

interface Step {
  screen?: ScreenId;
  target?: string;
  title: string;
  body: string;
}

export const TOUR: Step[] = [
  {
    title: "Welcome to hcgraph",
    body: "A Graph RAG console for hospital protocols, formularies and policies. This tour visits the seven screens in about a minute. In mock mode a deterministic stand-in answers instead of Claude: no key and no cost.",
  },
  {
    screen: "query",
    target: "persona",
    title: "Personas: hospital + role",
    body: "Each persona is an API key for one hospital (tenant) and one role. The tenant comes from the key and is never sent in a request. Switch to a viewer to see screens lock; switch hospitals to see tenant isolation.",
  },
  {
    screen: "query",
    target: "samples",
    title: "Ask a question",
    body: "Pick a sample question for this persona or type your own. The answer streams node by node through the LangGraph DAG and stays marked 'verifying' until the citation check passes.",
  },
  {
    screen: "query",
    target: "query-options",
    title: "Compare, tune and time-travel",
    body: "Compare Graph RAG with flat vector RAG side by side, override hops, pruning and RRF per request, choose local or global retrieval, ask 'as of' a past date, and keep follow-ups in one thread.",
  },
  {
    screen: "query",
    target: "conversation",
    title: "Cited, verified answers",
    body: "Every claim carries a [Source: Doc | Node/Edge] citation. Hover a chip to read the passage; the evidence path shows the hops; 'Why this answer?' shows seeds, hops, pruning, loops and cache hits. Export an audit pack or copy a trace permalink.",
  },
  {
    screen: "graph",
    target: "graph-canvas",
    title: "Knowledge graph explorer",
    body: "A 3D force graph coloured by entity type and sized by degree. Search and fly to an entity, filter relations, set a hop radius around a focus node, open its provenance, and see the last answer's evidence path light up.",
  },
  {
    screen: "graph",
    target: "cypher",
    title: "Ask the graph",
    body: "Plain-language questions become a restricted, read-only Cypher query run through the MCP graph server. The query is shown and editable; the tenant still comes from your key.",
  },
  {
    screen: "dag",
    target: "dag-canvas",
    title: "The LangGraph DAG",
    body: "Both graphs as they are compiled. Nodes light up live while a query streams, with timing heat and loop counters. Scrub through recent traces to replay how an answer was made.",
  },
  {
    screen: "ops",
    target: "kpis",
    title: "Operations",
    body: "KPI tiles against the case-study targets, live latency and answer-mode charts, the SRE ladder and breaker, and incidents with their RCA reports.",
  },
  {
    screen: "ops",
    target: "chaos",
    title: "Chaos theatre",
    body: "Operators inject a fault (LLM 429s, latency, graph throttling, MCP timeouts, low faithfulness), send traffic, and watch the breaker trip and the RCA report arrive.",
  },
  {
    screen: "redteam",
    target: "arena",
    title: "Attack arena",
    body: "Type an attack and see which guard layer stops it. Run the 25-probe suite and the benign controls as a live tile matrix.",
  },
  {
    screen: "eval",
    target: "eval",
    title: "Evaluation lab",
    body: "Golden-set KPIs with confidence intervals, per-question drill-down to the trace, per-hop and per-kind tables, ablations, the version leaderboard and the hyperparameter sweep frontier.",
  },
  {
    screen: "admin",
    target: "admin-tabs",
    title: "Curation and admin",
    body: "Triage feedback, review triples and merges, compare, promote and roll back graph versions, tune the hyperparameters within their ranges, flip feature flags, and read or export the hash-chained audit log.",
  },
  {
    screen: "query",
    target: "palette",
    title: "Get around fast",
    body: "Ctrl/Cmd+K opens the command palette (screens, personas, sample questions, entity search). Alt+1 to Alt+7 switch screens. That's the tour.",
  },
];

interface Box {
  top: number;
  left: number;
  width: number;
  height: number;
}

export function Tour() {
  const step = useStore((s) => s.tourStep);
  const [box, setBox] = useState<Box | null>(null);
  const current = step === null ? null : TOUR[step];

  useEffect(() => {
    if (!current) return;
    if (current.screen) navigate(buildHash(current.screen));
  }, [current]);

  useLayoutEffect(() => {
    if (!current) return;
    setBox(null);
    if (!current.target) return;
    let tries = 0;
    let timer = 0;
    let element: Element | null = null;
    const measure = () => {
      if (!element) return;
      const rect = element.getBoundingClientRect();
      setBox({ top: rect.top, left: rect.left, width: rect.width, height: rect.height });
    };
    const find = () => {
      const candidates = Array.from(document.querySelectorAll(`[data-tour="${current.target}"]`));
      element = candidates.find((el) => (el as HTMLElement).offsetParent !== null) ?? null;
      if (element) {
        element.scrollIntoView({ block: "center", behavior: "smooth" });
        window.setTimeout(measure, 350);
      } else if (tries++ < 40) {
        timer = window.setTimeout(find, 100);
      }
    };
    find();
    window.addEventListener("resize", measure);
    window.addEventListener("scroll", measure, true);
    return () => {
      window.clearTimeout(timer);
      window.removeEventListener("resize", measure);
      window.removeEventListener("scroll", measure, true);
    };
  }, [current]);

  useEffect(() => {
    if (step === null) return;
    const onKey = (event: KeyboardEvent) => {
      if (event.key === "Escape") store.set({ tourStep: null });
      if (event.key === "ArrowRight") store.set({ tourStep: step + 1 < TOUR.length ? step + 1 : null });
      if (event.key === "ArrowLeft" && step > 0) store.set({ tourStep: step - 1 });
    };
    window.addEventListener("keydown", onKey);
    return () => window.removeEventListener("keydown", onKey);
  }, [step]);

  if (step === null || !current) return null;

  const finish = () => {
    store.set({ tourStep: null });
    try {
      localStorage.setItem("hcgraph.tour", "done");
    } catch {
      // ignore
    }
  };
  const next = () => (step + 1 < TOUR.length ? store.set({ tourStep: step + 1 }) : finish());
  const back = () => step > 0 && store.set({ tourStep: step - 1 });

  const pad = 6;
  const vw = window.innerWidth;
  const vh = window.innerHeight;
  const cardWidth = Math.min(360, vw - 24);
  let cardStyle: CSSProperties = { left: (vw - cardWidth) / 2, top: Math.max(16, vh / 2 - 140), width: cardWidth };
  if (box) {
    const below = box.top + box.height + 12;
    const fitsBelow = below + 220 < vh;
    const top = fitsBelow ? below : Math.max(12, box.top - 12 - 220);
    const left = Math.max(12, Math.min(vw - cardWidth - 12, box.left + box.width / 2 - cardWidth / 2));
    cardStyle = { left, top: Math.min(top, vh - 232), width: cardWidth };
  }

  return createPortal(
    <div className="fixed inset-0 z-[90]" role="dialog" aria-modal="true" aria-label={`Tour step ${step + 1}: ${current.title}`}>
      {box ? (
        <div
          className="pointer-events-none absolute rounded-xl ring-2 ring-accent transition-all duration-300"
          style={{
            top: box.top - pad,
            left: box.left - pad,
            width: box.width + pad * 2,
            height: box.height + pad * 2,
            boxShadow: "0 0 0 9999px rgba(2, 6, 23, 0.55)",
          }}
        />
      ) : (
        <div className="absolute inset-0 bg-slate-950/55" />
      )}
      <div
        className="absolute rounded-xl border border-line bg-surface p-4 shadow-2xl animate-fade-in"
        style={cardStyle}
      >
        <div className="mb-1 flex items-center justify-between gap-2">
          <span className="inline-flex items-center gap-1.5 text-xs font-medium text-accent">
            <Icon name="sparkle" size={13} /> Step {step + 1} of {TOUR.length}
          </span>
          <IconButton icon="x" label="End tour" onClick={finish} />
        </div>
        <h2 className="text-base font-semibold text-text">{current.title}</h2>
        <p className="mt-1 text-sm text-muted">{current.body}</p>
        <div className="mt-3 flex items-center gap-1.5">
          {TOUR.map((_, i) => (
            <span key={i} className={`h-1.5 rounded-full ${i === step ? "w-4 bg-accent" : "w-1.5 bg-surface-3"}`} />
          ))}
        </div>
        <div className="mt-3 flex justify-end gap-2">
          {step > 0 ? (
            <Button size="sm" variant="ghost" onClick={back} icon="chevronLeft">
              Back
            </Button>
          ) : null}
          <Button size="sm" variant="primary" onClick={next} data-autofocus iconRight={step + 1 < TOUR.length ? "chevronRight" : undefined}>
            {step + 1 < TOUR.length ? "Next" : "Finish"}
          </Button>
        </div>
      </div>
    </div>,
    document.body,
  );
}
