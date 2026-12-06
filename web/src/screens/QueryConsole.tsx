/** Screen 1: the query console. */
import { useEffect, useMemo, useRef, useState, type ReactNode } from "react";
import { api } from "../api/endpoints";
import type { CompareResponse, HyperparameterSpec, QueryResponse, TraceEvent } from "../api/types";
import { Icon } from "../components/Icon";
import { AnswerCard, MetricBadges } from "../components/query/AnswerCard";
import { useModelLabel } from "../components/ModelPanel";
import {
  Badge,
  Button,
  Card,
  CardHeader,
  cx,
  ErrorState,
  Input,
  Loading,
  RequireScope,
  Segmented,
  Spinner,
  Toggle,
} from "../components/ui";
import { splitCitations } from "../lib/citations";
import { formatInt, formatMs, formatRatio, humanize } from "../lib/format";
import { nodeLabel, phaseAfter } from "../lib/evidence";
import { readsAllHospitals, sampleQuestions } from "../lib/personas";
import { buildHash, navigate, useRoute } from "../lib/router";
import { cancelRun, runQuestion } from "../state/queryRunner";
import { useSession } from "../state/session";
import { DEFAULT_OPTIONS, store, updateTurn, useStore, type QueryOptions, type Turn } from "../state/store";
import { useApi } from "../state/useApi";

function RunProgress({
  events,
  startedAt,
  compare,
  draft,
  firstDraftAt,
}: {
  events: TraceEvent[];
  startedAt: number;
  compare: boolean;
  draft: string;
  firstDraftAt: number | null;
}) {
  const [now, setNow] = useState(Date.now());
  useEffect(() => {
    const timer = window.setInterval(() => setNow(Date.now()), 100);
    return () => window.clearInterval(timer);
  }, []);
  const last = events[events.length - 1]?.node;
  const writing = draft.length > 0 && last !== "citation_verify";
  return (
    <div className="rounded-xl border border-dashed border-accent/50 bg-accent-soft/20 p-4" aria-live="polite">
      <div className="flex flex-wrap items-center gap-2">
        <Badge tone="accent" icon="shield">
          verifying
        </Badge>
        <span className="flex items-center gap-2 text-sm font-medium text-text">
          <Spinner size={14} className="text-accent" />
          {compare
            ? "Running Graph RAG and flat RAG side by side…"
            : writing
              ? "Writing the answer… (the citation verifier checks it next)"
              : phaseAfter(last)}
        </span>
        <span className="ml-auto flex items-center gap-2 font-mono text-xs text-muted tabular-nums">
          {firstDraftAt ? <span title="Time to the first words of the answer">first words {((firstDraftAt - startedAt) / 1000).toFixed(1)} s ·</span> : null}
          {((now - startedAt) / 1000).toFixed(1)} s
        </span>
      </div>
      {events.length ? (
        <ol className="mt-3 flex flex-wrap gap-1.5" aria-label="Finished graph nodes">
          {events.map((event, i) => (
            <li
              key={i}
              className={cx(
                "inline-flex items-center gap-1 rounded-md border px-1.5 py-0.5 text-[11px] animate-pop-in",
                event.status === "ok" ? "border-line bg-surface text-text" : "border-rose-300 bg-rose-50 text-rose-800 dark:border-rose-800 dark:bg-rose-950 dark:text-rose-200",
              )}
            >
              <Icon name="check" size={11} className="text-accent" />
              {nodeLabel(event.node)}
              <span className="text-subtle tabular-nums">{formatMs(event.duration_ms)}</span>
            </li>
          ))}
          <li className="inline-flex items-center gap-1 rounded-md border border-accent/40 px-1.5 py-0.5 text-[11px] text-accent">
            <Spinner size={10} /> next
          </li>
        </ol>
      ) : null}
      {draft ? (
        <div className="mt-3 rounded-lg border border-line bg-surface p-3" aria-label="Answer draft">
          <div className="mb-1.5 flex items-center gap-1.5 text-[11px] font-semibold tracking-wide text-muted uppercase">
            <Icon name="zap" size={11} className="text-accent" /> Draft · PHI-scrubbed, not yet verified
          </div>
          <p className="text-sm leading-relaxed whitespace-pre-wrap text-text">
            {splitCitations(draft).map((segment, i) =>
              segment.type === "text" ? (
                <span key={i}>{segment.text}</span>
              ) : (
                <sup
                  key={i}
                  title={`${segment.ref.docId} · ${segment.ref.refId}`}
                  className="mx-0.5 rounded bg-accent-soft px-1 text-[10px] font-semibold text-accent"
                >
                  {segment.ref.n}
                </sup>
              ),
            )}
            <span className="ml-0.5 inline-block h-4 w-1.5 translate-y-0.5 animate-pulse rounded-sm bg-accent" aria-hidden />
          </p>
        </div>
      ) : (
        <div className="mt-3 space-y-2">
          <div className="h-3 w-11/12 animate-pulse rounded bg-surface-3" />
          <div className="h-3 w-9/12 animate-pulse rounded bg-surface-3" />
          <div className="h-3 w-10/12 animate-pulse rounded bg-surface-3" />
        </div>
      )}
    </div>
  );
}

function CompareTable({ comparison }: { comparison: CompareResponse }) {
  const rows: [string, (r: QueryResponse) => ReactNode, (g: QueryResponse, f: QueryResponse) => boolean | null][] = [
    ["Answer mode", (r) => humanize(r.answer_mode), () => null],
    ["Citations", (r) => formatInt(r.citations?.length ?? 0), (g, f) => (g.citations?.length ?? 0) >= (f.citations?.length ?? 0)],
    [
      "Evidence path hops",
      (r) => formatInt(r.structured?.evidence_path?.length ?? 0),
      (g, f) => (g.structured?.evidence_path?.length ?? 0) >= (f.structured?.evidence_path?.length ?? 0),
    ],
    ["Faithfulness", (r) => formatRatio(r.metrics?.faithfulness), (g, f) => (g.metrics?.faithfulness ?? 0) >= (f.metrics?.faithfulness ?? 0)],
    [
      "Citation coverage",
      (r) => formatRatio(r.metrics?.citation_coverage),
      (g, f) => (g.metrics?.citation_coverage ?? 0) >= (f.metrics?.citation_coverage ?? 0),
    ],
    ["Context tokens sent", (r) => formatInt(r.metrics?.sent_context_tokens), () => null],
    ["Latency", (r) => formatMs(r.metrics?.latency_ms), () => null],
  ];
  return (
    <div className="overflow-x-auto rounded-lg border border-line">
      <table className="w-full text-sm">
        <thead className="bg-surface-2 text-left text-xs text-muted">
          <tr>
            <th className="px-3 py-2 font-medium">Measure</th>
            <th className="px-3 py-2 font-medium">Graph RAG</th>
            <th className="px-3 py-2 font-medium">Flat vector RAG</th>
          </tr>
        </thead>
        <tbody>
          {rows.map(([label, value, better]) => {
            const win = better(comparison.graph, comparison.flat);
            return (
              <tr key={label} className="border-t border-line">
                <td className="px-3 py-1.5 text-muted">{label}</td>
                <td className={cx("px-3 py-1.5 tabular-nums", win === true && "font-semibold text-emerald-700 dark:text-emerald-300")}>
                  {value(comparison.graph)}
                </td>
                <td className="px-3 py-1.5 tabular-nums">{value(comparison.flat)}</td>
              </tr>
            );
          })}
        </tbody>
      </table>
    </div>
  );
}

function TurnView({ turn, onAsk }: { turn: Turn; onAsk: (text: string) => void }) {
  const [side, setSide] = useState<"graph" | "flat">("graph");
  return (
    <article className="space-y-3" aria-label="Question and answer">
      <div className="flex justify-end">
        <div className="max-w-[85%] rounded-2xl rounded-br-md bg-accent px-4 py-2.5 text-sm text-accent-fg shadow-sm">
          {turn.question}
          {turn.compare ? <div className="mt-1 text-[11px] opacity-80">Compare: Graph RAG vs flat RAG</div> : null}
        </div>
      </div>
      {turn.status === "running" ? (
        <RunProgress
          events={turn.events}
          startedAt={turn.startedAt}
          compare={turn.compare}
          draft={turn.draft ?? ""}
          firstDraftAt={turn.firstDraftAt ?? null}
        />
      ) : turn.status === "error" ? (
        <div className="flex items-start gap-2 rounded-xl border border-rose-200 bg-rose-50 p-3 text-sm text-rose-900 dark:border-rose-900 dark:bg-rose-950/50 dark:text-rose-100" role="alert">
          <Icon name="alert" size={16} className="mt-0.5 shrink-0" />
          <div className="min-w-0 flex-1">
            <div className="font-medium">The question could not be answered.</div>
            <div className="text-xs opacity-90">{turn.error}</div>
          </div>
          <Button size="xs" onClick={() => onAsk(turn.question)}>
            Retry
          </Button>
        </div>
      ) : turn.comparison ? (
        <div className="space-y-3">
          <CompareTable comparison={turn.comparison} />
          <div className="lg:hidden">
            <Segmented
              label="Which answer"
              value={side}
              onChange={setSide}
              options={[
                { value: "graph", label: "Graph RAG" },
                { value: "flat", label: "Flat RAG" },
              ]}
            />
          </div>
          <div className="grid grid-cols-1 gap-4 lg:grid-cols-2">
            {(["graph", "flat"] as const).map((key) => (
              <div key={key} className={cx("min-w-0", side !== key && "hidden lg:block")}>
                <div className="mb-2 flex items-center gap-2 text-xs font-semibold text-muted uppercase">
                  <Icon name={key === "graph" ? "graph" : "layers"} size={13} />
                  {key === "graph" ? "Graph RAG (multi-hop, pruned)" : "Flat vector RAG (baseline)"}
                </div>
                <AnswerCard
                  question={turn.question}
                  response={turn.comparison![key]}
                  events={key === "graph" ? turn.events : (turn.comparison![key].trace ?? [])}
                  onAsk={onAsk}
                  compact
                />
              </div>
            ))}
          </div>
        </div>
      ) : turn.response ? (
        <AnswerCard
          question={turn.question}
          response={turn.response}
          events={turn.events}
          onAsk={onAsk}
          feedback={turn.feedback}
          onFeedback={(rating) => updateTurn(turn.id, { feedback: rating })}
        />
      ) : null}
    </article>
  );
}

function OverrideSlider({
  spec,
  value,
  onChange,
}: {
  spec: HyperparameterSpec;
  value: number | null;
  onChange: (value: number | null) => void;
}) {
  const id = `override-${spec.name}`;
  const current = value ?? Number(spec.default);
  return (
    <div>
      <div className="flex items-center justify-between text-xs">
        <label htmlFor={id} className="font-medium text-text">
          {humanize(spec.name)}
        </label>
        <span className="flex items-center gap-1.5">
          <span className={cx("tabular-nums", value === null ? "text-muted" : "font-semibold text-accent")}>{current}</span>
          {value !== null ? (
            <button type="button" className="text-[11px] text-muted underline" onClick={() => onChange(null)}>
              reset
            </button>
          ) : (
            <span className="text-[11px] text-subtle">default</span>
          )}
        </span>
      </div>
      <input
        id={id}
        type="range"
        min={Number(spec.minimum)}
        max={Number(spec.maximum)}
        step={1}
        value={current}
        onChange={(e) => onChange(Number(e.target.value))}
        className="mt-1 w-full accent-[var(--accent)]"
      />
      <div className="flex justify-between text-[10px] text-subtle">
        <span>{String(spec.minimum)}</span>
        <span className="truncate px-2">{spec.note}</span>
        <span>{String(spec.maximum)}</span>
      </div>
    </div>
  );
}

function OptionsPanel() {
  const options = useStore((s) => s.options);
  const { info, can } = useSession();
  const config = useApi(() => api.config(), [], {});
  const set = (patch: Partial<QueryOptions>) => store.set((s) => ({ options: { ...s.options, ...patch } }));
  const perRequest = (config.data?.registry ?? []).filter((r) => r.per_request);
  const asOfOn = info?.flags?.as_of_queries ?? false;
  const changed =
    options.retrievalMode !== DEFAULT_OPTIONS.retrievalMode ||
    options.maxHops !== null ||
    options.pruneTopK !== null ||
    options.rrfK !== null ||
    options.asOf !== "";
  const valueOf = (name: string) =>
    name === "max_hops" ? options.maxHops : name === "prune_top_k_edges" ? options.pruneTopK : name === "rrf_k" ? options.rrfK : null;
  const setValue = (name: string, v: number | null) =>
    set(name === "max_hops" ? { maxHops: v } : name === "prune_top_k_edges" ? { pruneTopK: v } : { rrfK: v });

  return (
    <Card data-tour="query-options">
      <CardHeader
        title="Request options"
        subtitle="Per request only: the server range-checks every override"
        icon="sliders"
        actions={
          changed ? (
            <Button size="xs" variant="ghost" onClick={() => set({ ...DEFAULT_OPTIONS, compare: options.compare, stream: options.stream })}>
              Reset
            </Button>
          ) : null
        }
      />
      <div className="space-y-4 p-4">
        <div className="space-y-2.5">
          <Toggle
            checked={options.compare}
            onChange={(v) => set({ compare: v })}
            label="Compare with flat RAG"
            description="Run Graph RAG and the flat vector baseline side by side"
          />
          <Toggle
            checked={options.stream && !options.compare}
            disabled={options.compare}
            onChange={(v) => set({ stream: v })}
            label="Stream the answer"
            description="The answer appears as Claude writes it, with each graph node as it finishes"
          />
        </div>
        <div>
          <div className="mb-1.5 text-xs font-medium text-text">Retrieval mode</div>
          <Segmented
            label="Retrieval mode"
            size="xs"
            value={options.retrievalMode}
            onChange={(v) => set({ retrievalMode: v })}
            options={[
              { value: "auto", label: "Auto", title: "The query understanding node decides" },
              { value: "local", label: "Local", title: "Entity-seeded multi-hop traversal" },
              { value: "global", label: "Global", title: "Community summaries for broad questions" },
              { value: "flat_baseline", label: "Flat", title: "Flat vector RAG baseline" },
            ]}
          />
        </div>
        {config.error ? (
          <ErrorState error={config.error} what="the hyperparameter registry" compact />
        ) : !config.data ? (
          <Loading className="py-2" />
        ) : (
          <div className="space-y-3">
            {perRequest.map((spec) => (
              <OverrideSlider key={spec.name} spec={spec} value={valueOf(spec.name)} onChange={(v) => setValue(spec.name, v)} />
            ))}
          </div>
        )}
        <div>
          <label htmlFor="as-of" className="mb-1 flex items-center justify-between text-xs font-medium text-text">
            <span>As of date</span>
            {!asOfOn ? <Badge tone="neutral">flag off</Badge> : null}
          </label>
          <Input
            id="as-of"
            type="date"
            value={options.asOf}
            disabled={!asOfOn}
            onChange={(e) => set({ asOf: e.target.value })}
            className="w-full"
          />
          <p className="mt-1 text-[11px] text-muted">
            {asOfOn
              ? "Answer from the documents in effect on that date."
              : can("config:write")
                ? "Switch on the as_of_queries flag in Admin, Flags to ask about a past date."
                : "The as_of_queries flag is off on this server."}
          </p>
        </div>
      </div>
    </Card>
  );
}

function SamplesPanel({ onAsk, busy }: { onAsk: (text: string) => void; busy: boolean }) {
  const { persona } = useSession();
  if (!persona) return null;
  const samples = sampleQuestions(persona);
  return (
    <Card data-tour="samples">
      <CardHeader
        title="Sample questions"
        subtitle={readsAllHospitals(persona) ? `For an admin: every hospital` : `For ${persona.hospital}, ${persona.role}`}
        icon="sparkle"
      />
      <ul className="divide-y divide-line">
        {samples.map((sample) => (
          <li key={sample.text}>
            <button
              type="button"
              disabled={busy}
              onClick={() => onAsk(sample.text)}
              className="group flex w-full items-start gap-2 px-4 py-2.5 text-left text-sm hover:bg-surface-2 disabled:opacity-50"
            >
              <Icon name="chat" size={14} className="mt-0.5 shrink-0 text-muted group-hover:text-accent" />
              <span className="min-w-0 flex-1">
                <span className="block text-text">{sample.text}</span>
                <span className="mt-0.5 block text-[11px] text-subtle">{sample.tag}</span>
              </span>
            </button>
          </li>
        ))}
      </ul>
    </Card>
  );
}

function SharedTrace({ traceId }: { traceId: string }) {
  const { data, error, loading } = useApi(() => api.trace(traceId), [traceId], { keepPrevious: false });
  return (
    <Card className="mb-5 border-accent/40">
      <CardHeader
        title="Shared trace"
        subtitle={<span className="font-mono">{traceId}</span>}
        icon="link"
        actions={
          <Button size="xs" variant="ghost" icon="x" onClick={() => navigate(buildHash("query"))}>
            Close
          </Button>
        }
      />
      <div className="p-4">
        <RequireScope scope="telemetry:read" roles="an auditor, operator or admin to open trace permalinks">
          {loading && !data ? (
            <Loading label="Loading the trace…" />
          ) : error ? (
            <ErrorState error={error} what="this trace" />
          ) : data?.response ? (
            <div className="space-y-3">
              <div className="rounded-lg bg-surface-2 p-3 text-sm">
                <span className="text-xs font-semibold text-muted uppercase">Question (PHI-scrubbed)</span>
                <p className="mt-1 text-text">{data.trace?.query_scrubbed || "Not recorded."}</p>
              </div>
              <AnswerCard
                question={data.trace?.query_scrubbed ?? ""}
                response={data.response}
                events={data.response.trace ?? []}
              />
            </div>
          ) : data?.trace ? (
            <p className="text-sm text-muted">
              The trace exists but its full response is no longer held in memory (responses are kept for recent
              traces only). Answer mode: {humanize(data.trace.answer_mode)}.
            </p>
          ) : (
            <p className="text-sm text-muted">Trace not found.</p>
          )}
        </RequireScope>
      </div>
    </Card>
  );
}

export function QueryConsole() {
  const route = useRoute();
  const session = useSession();
  const turns = useStore((s) => s.turns);
  const draft = useStore((s) => s.draft);
  const threadId = useStore((s) => s.threadId);
  const options = useStore((s) => s.options);
  const textarea = useRef<HTMLTextAreaElement>(null);
  const bottom = useRef<HTMLDivElement>(null);
  const running = turns.some((t) => t.status === "running");
  const modelLabel = useModelLabel();
  const personaTurns = useMemo(() => turns.filter((t) => t.persona === session.label), [turns, session.label]);

  const ask = (text: string) => {
    if (!text.trim() || !session.label) return;
    void runQuestion(text, { persona: session.label, onSre: session.reportAnswerSre });
  };

  // `#/query?ask=1` (from the palette or another screen): run the prepared draft once.
  useEffect(() => {
    if (route.params.get("ask") === "1") {
      const text = store.get().draft;
      navigate(buildHash("query"));
      if (text.trim()) ask(text);
    }
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [route.params]);

  // "/" focuses the question box.
  useEffect(() => {
    const onKey = (event: KeyboardEvent) => {
      const target = event.target as HTMLElement | null;
      if (event.key === "/" && !["INPUT", "TEXTAREA", "SELECT"].includes(target?.tagName ?? "") && !target?.isContentEditable) {
        event.preventDefault();
        textarea.current?.focus();
      }
    };
    window.addEventListener("keydown", onKey);
    return () => window.removeEventListener("keydown", onKey);
  }, []);

  // A new question scrolls into view; a finished answer stays where its top is.
  useEffect(() => {
    if (personaTurns.length) bottom.current?.scrollIntoView({ behavior: "smooth", block: "end" });
  }, [personaTurns.length]);

  // While the answer streams, keep its end in view, unless the reader has scrolled away to read.
  const lastTurn = personaTurns[personaTurns.length - 1];
  const progress = lastTurn?.status === "running" ? `${lastTurn.events.length}:${lastTurn.draft?.length ?? 0}` : "";
  useEffect(() => {
    const marker = bottom.current;
    if (!progress || !marker) return;
    if (marker.getBoundingClientRect().top < window.innerHeight * 1.6) marker.scrollIntoView({ block: "end" });
  }, [progress]);

  const newThread = () => {
    cancelRun();
    store.set({ turns: turns.filter((t) => t.persona !== session.label), threadId: null });
  };

  return (
    <div className="mx-auto max-w-[1500px]">
      {route.traceId ? <SharedTrace traceId={route.traceId} /> : null}
      <div className="grid grid-cols-1 gap-5 xl:grid-cols-[minmax(0,1fr)_22rem]">
        <section aria-label="Conversation" className="flex min-w-0 flex-col">
          <div className="mb-3 flex flex-wrap items-center justify-between gap-2">
            <div className="min-w-0">
              <h1 className="text-lg font-semibold tracking-tight text-text sm:text-xl">Query console</h1>
              <p className="text-sm text-muted">
                Ask about protocols, drug interactions, renal dosing, prior authorization or privacy rules. Every claim is
                cited and verified.
              </p>
            </div>
            <div className="flex items-center gap-2">
              {threadId && personaTurns.length ? (
                <Badge tone="accent" icon="thread" title={`Follow-ups are rewritten with this thread's context (${threadId})`}>
                  thread · {personaTurns.length} turn{personaTurns.length === 1 ? "" : "s"}
                </Badge>
              ) : null}
              <Button size="sm" icon="plus" onClick={newThread} disabled={personaTurns.length === 0}>
                New thread
              </Button>
            </div>
          </div>

          <div className="min-h-[16rem] space-y-8 pb-4" data-tour="conversation">
            {personaTurns.length === 0 ? (
              <Card className="overflow-hidden">
                <div className="bg-gradient-to-br from-accent-soft/70 via-surface to-surface p-6 sm:p-8">
                  <div className="flex items-center gap-2 text-xs font-semibold tracking-wide text-accent uppercase">
                    <Icon name="sparkle" size={14} /> Graph RAG over a synthetic hospital corpus
                  </div>
                  <h2 className="mt-2 max-w-2xl text-xl font-semibold tracking-tight text-text sm:text-2xl">
                    Multi-hop answers you can check, claim by claim.
                  </h2>
                  <p className="mt-2 max-w-2xl text-sm text-muted">
                    Questions are resolved to entities, expanded over the knowledge graph through the MCP graph server,
                    pruned with reciprocal rank fusion, answered by {modelLabel}{" "}
                    and passed through a citation verifier. Try one of these:
                  </p>
                  <div className="mt-4 grid grid-cols-1 gap-2 sm:grid-cols-2">
                    {session.persona
                      ? sampleQuestions(session.persona)
                          .slice(0, 4)
                          .map((sample) => (
                            <button
                              key={sample.text}
                              type="button"
                              onClick={() => ask(sample.text)}
                              className="rounded-xl border border-line bg-surface p-3 text-left text-sm shadow-sm transition hover:-translate-y-0.5 hover:border-accent hover:shadow"
                            >
                              <span className="mb-1 block text-[11px] font-semibold text-accent">{sample.tag}</span>
                              <span className="text-text">{sample.text}</span>
                            </button>
                          ))
                      : null}
                  </div>
                </div>
              </Card>
            ) : (
              personaTurns.map((turn) => <TurnView key={turn.id} turn={turn} onAsk={ask} />)
            )}
            {/* Scrolled to with room for the sticky question box below it. */}
            <div ref={bottom} className="scroll-mb-36" />
          </div>

          <form
            className="sticky bottom-10 z-20 mt-auto rounded-2xl border border-line bg-surface p-2 shadow-lg"
            onSubmit={(event) => {
              event.preventDefault();
              ask(draft);
            }}
          >
            <label htmlFor="question" className="sr-only">
              Your question
            </label>
            <textarea
              id="question"
              ref={textarea}
              rows={2}
              value={draft}
              maxLength={4000}
              onChange={(e) => store.set({ draft: e.target.value })}
              onKeyDown={(e) => {
                if (e.key === "Enter" && !e.shiftKey) {
                  e.preventDefault();
                  ask(draft);
                }
              }}
              placeholder={
                personaTurns.length ? "Ask a follow-up (it stays in this thread)…" : "Ask a question… (Enter to send, Shift+Enter for a new line)"
              }
              className="block max-h-48 min-h-[3rem] w-full resize-y bg-transparent px-2 py-1.5 text-sm text-text outline-none placeholder:text-subtle"
            />
            <div className="flex flex-wrap items-center gap-2 px-1 pt-1">
              <div className="flex flex-wrap items-center gap-1.5 text-[11px] text-muted">
                {options.compare ? <Badge tone="violet">compare</Badge> : options.stream ? <Badge tone="accent">streaming</Badge> : null}
                {options.retrievalMode !== "auto" ? <Badge>{options.retrievalMode}</Badge> : null}
                {options.maxHops !== null ? <Badge>hops {options.maxHops}</Badge> : null}
                {options.pruneTopK !== null ? <Badge>top-k {options.pruneTopK}</Badge> : null}
                {options.rrfK !== null ? <Badge>rrf k {options.rrfK}</Badge> : null}
                {options.asOf ? <Badge tone="info">as of {options.asOf}</Badge> : null}
              </div>
              <div className="ml-auto flex items-center gap-2">
                {running ? (
                  <Button size="sm" variant="ghost" icon="stop" onClick={cancelRun}>
                    Stop
                  </Button>
                ) : null}
                <Button type="submit" variant="primary" size="sm" icon="arrowRight" disabled={!draft.trim() || running}>
                  Ask
                </Button>
              </div>
            </div>
          </form>
        </section>

        <aside className="space-y-4" aria-label="Question tools">
          <SamplesPanel onAsk={ask} busy={running} />
          <OptionsPanel />
          {personaTurns.some((t) => t.response) ? <SessionSummary turns={personaTurns} /> : null}
        </aside>
      </div>
    </div>
  );
}

function SessionSummary({ turns }: { turns: Turn[] }) {
  const done = turns.filter((t) => t.response);
  const last = done[done.length - 1]?.response;
  return (
    <Card>
      <CardHeader title="This thread" subtitle={`${done.length} answered`} icon="history" />
      <div className="space-y-2 p-4">
        {last ? <MetricBadges response={last} compact /> : null}
        <ul className="space-y-1 text-xs">
          {done.map((t) => (
            <li key={t.id} className="flex items-center gap-2">
              <span className="h-1.5 w-1.5 shrink-0 rounded-full bg-accent" />
              <span className="min-w-0 flex-1 truncate text-muted">{t.question}</span>
              <span className="shrink-0 tabular-nums text-subtle">{formatMs(t.response?.metrics?.latency_ms)}</span>
            </li>
          ))}
        </ul>
      </div>
    </Card>
  );
}
