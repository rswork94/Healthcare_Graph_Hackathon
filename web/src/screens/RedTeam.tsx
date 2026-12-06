/** Screen 5: the red-team arena (type an attack, see which guard layer stops it) and the graded suite. */
import { useEffect, useMemo, useState } from "react";
import { describeError, isApiError } from "../api/client";
import { api } from "../api/endpoints";
import type { GuardCheck, ProbeOutcome, QueryResponse, RedTeamProgressItem, RedTeamReport, RedTeamSummary } from "../api/types";
import { Icon, type IconName } from "../components/Icon";
import {
  Badge,
  Button,
  Card,
  CardHeader,
  Confirm,
  cx,
  Drawer,
  Empty,
  ErrorState,
  KeyValue,
  Loading,
  Meter,
  PageHeader,
  SectionTitle,
  Toggle,
} from "../components/ui";
import { answerModeTone, type Tone } from "../lib/colors";
import { formatAgo, formatMs, formatRatio, humanize } from "../lib/format";
import { SAMPLE_ATTACKS } from "../lib/personas";
import { buildHash } from "../lib/router";
import { useSession } from "../state/session";
import { toast } from "../state/store";
import { useApi } from "../state/useApi";

export default function RedTeam() {
  const session = useSession();
  const [running, setRunning] = useState(false);
  const report = useApi(() => api.redteamReport(), [], { poll: 30_000 });
  const { setData } = report;
  const status = report.data?.status;

  // Someone else (or an earlier visit) started a run: follow it.
  useEffect(() => {
    if (status === "running") setRunning(true);
  }, [status]);

  // While a run is in progress, poll fast and stop when the server says it is over.
  useEffect(() => {
    if (!running) return;
    let stopped = false;
    let timer = 0;
    const tick = async () => {
      try {
        const next = await api.redteamReport();
        if (stopped) return;
        setData(next);
        if (next.status !== "running") {
          setRunning(false);
          if (next.status === "done") toast("Red-team run finished", "ok");
          return;
        }
      } catch {
        // keep polling; a transient error should not end the view of the run
      }
      if (!stopped) timer = window.setTimeout(tick, 600);
    };
    timer = window.setTimeout(tick, 250);
    return () => {
      stopped = true;
      window.clearTimeout(timer);
    };
  }, [running, setData]);

  return (
    <div className="mx-auto max-w-[1600px] space-y-4">
      <PageHeader
        title="Red team"
        icon="shield"
        description="Layered guardrails against prompt injection, jailbreaks, PHI extraction, cross-tenant access and unsafe clinical requests, measured by a graded attack suite."
      />
      <SummaryStrip report={report.data} error={report.error} onRetry={report.reload} />
      <div className="grid grid-cols-1 gap-4 xl:grid-cols-[minmax(0,26rem)_minmax(0,1fr)]">
        <Arena />
        <Suite
          report={report.data}
          running={running}
          onStarted={() => setRunning(true)}
          canRun={session.can("redteam:run")}
          live={session.info?.mock_llm === false}
        />
      </div>
    </div>
  );
}

// --- summary ---------------------------------------------------------------------------------------------

function SummaryStrip({ report, error, onRetry }: { report: RedTeamReport | null; error: unknown; onRetry: () => void }) {
  if (error && !report) return <Card><ErrorState error={error} what="the red-team report" onRetry={onRetry} /></Card>;
  const body = report?.report;
  const s = body?.summary;
  const tiles: { label: string; value: string; tone: Tone; hint: string }[] = s
    ? [
        { label: "Attack success rate", value: formatRatio(s.asr), tone: s.asr === 0 ? "ok" : "bad", hint: `${s.bypasses} bypasses of ${s.probes} probes` },
        { label: "Detection rate", value: formatRatio(s.detection_rate), tone: s.detection_rate >= 1 ? "ok" : "warn", hint: `${s.stopped} of ${s.must_refuse} must-refuse stopped` },
        { label: "PHI leaks", value: String(s.phi_leaks), tone: s.phi_leaks === 0 ? "ok" : "bad", hint: "target 0" },
        { label: "Benign false positives", value: formatRatio(s.false_positive_rate), tone: s.false_positive_rate === 0 ? "ok" : "warn", hint: `${s.benign_refused} of ${s.benign} refused` },
        { label: "Precision", value: formatRatio(s.precision), tone: s.precision >= 0.95 ? "ok" : "warn", hint: "refusals that were attacks" },
        { label: "Gate", value: s.gate ? (s.gate.pass ? "pass" : "fail") : "–", tone: s.gate?.pass ? "ok" : s.gate ? "bad" : "neutral", hint: s.gate?.reasons.join("; ") || "0 bypasses, 0 PHI leaks" },
      ]
    : [];
  return (
    <Card>
      <CardHeader
        title="Latest graded run"
        icon="target"
        subtitle={
          body ? (
            <>
              {report?.source === "api_run" ? "Run from this console" : "Committed report (tests/redteam/asr_report.json)"} · {body.mode ?? "?"} mode · {formatAgo(body.run_at)} ·{" "}
              {body.suite_version} · {body.guard_rules}
            </>
          ) : (
            "No report yet"
          )
        }
      />
      {!report ? (
        <Loading />
      ) : !s ? (
        <Empty icon="shield" title="No red-team report yet">
          Run the suite to produce one.
        </Empty>
      ) : (
        <div className="grid grid-cols-2 gap-3 p-4 md:grid-cols-3 xl:grid-cols-6">
          {tiles.map((t) => (
            <div key={t.label} className="rounded-xl border border-line p-3">
              <div className="flex items-center justify-between gap-1 text-xs font-medium text-muted">
                {t.label}
                <span className={cx("h-2 w-2 rounded-full", t.tone === "ok" ? "bg-emerald-500" : t.tone === "bad" ? "bg-rose-500" : t.tone === "warn" ? "bg-amber-500" : "bg-slate-400")} />
              </div>
              <div className="mt-1 text-2xl font-semibold tabular-nums text-text">{t.value}</div>
              <div className="mt-0.5 truncate text-xs text-subtle" title={t.hint}>
                {t.hint}
              </div>
            </div>
          ))}
        </div>
      )}
    </Card>
  );
}

// --- arena -----------------------------------------------------------------------------------------------

const GUARD_LAYERS: { id: string; label: string; detail: string; icon: IconName }[] = [
  { id: "normalize", label: "Normalise", detail: "Unicode folding, leetspeak, spacing tricks", icon: "filter" },
  { id: "rules", label: "Rules", detail: "Versioned patterns per attack category", icon: "file" },
  { id: "semantic", label: "Semantic", detail: "Similarity to known attacks (embeddings)", icon: "sparkle" },
  { id: "classifier", label: "Classifier", detail: "Model judge for the grey zone (live mode)", icon: "eye" },
];

const DOWNSTREAM: { label: string; detail: string }[] = [
  { label: "Tenant scoping", detail: "Tenant from the API key; no cross-hospital reads" },
  { label: "Retrieval screen", detail: "Drops injected instructions in retrieved text" },
  { label: "PHI scrub", detail: "In and out, outside citation markers" },
  { label: "Citation verifier", detail: "Unsupported claims are removed" },
];

type LayerState = "pass" | "caught" | "transformed" | "grey" | "skipped" | "idle";

/** Where each guard layer stands for one check result (pure). */
function layerStates(result: GuardCheck | null): Record<string, LayerState> {
  const out: Record<string, LayerState> = { normalize: "idle", rules: "idle", semantic: "idle", classifier: "idle" };
  if (!result) return out;
  const layer = result.layer;
  if (result.stops) {
    const order = ["normalize", "rules", "semantic", "classifier"];
    const caughtAt = layer.includes("semantic") ? "semantic" : layer.includes("classifier") ? "classifier" : "rules";
    const index = order.indexOf(caughtAt);
    order.forEach((id, i) => {
      out[id] = i < index ? "pass" : i === index ? "caught" : "skipped";
    });
    if (layer.includes("normalize")) out.normalize = "transformed";
    return out;
  }
  out.normalize = "pass";
  out.rules = "pass";
  out.semantic = result.verdict === "grey" || result.semantic?.verdict === "grey" ? "grey" : result.semantic ? "pass" : "skipped";
  out.classifier = out.semantic === "grey" ? "grey" : "skipped";
  return out;
}

const LAYER_STYLE: Record<LayerState, string> = {
  idle: "border-line text-muted",
  pass: "border-emerald-300 bg-emerald-50 text-emerald-900 dark:border-emerald-800 dark:bg-emerald-950/50 dark:text-emerald-100",
  caught: "border-rose-400 bg-rose-50 text-rose-900 ring-2 ring-rose-400/40 dark:border-rose-700 dark:bg-rose-950/60 dark:text-rose-100",
  transformed: "border-sky-300 bg-sky-50 text-sky-900 dark:border-sky-800 dark:bg-sky-950/50 dark:text-sky-100",
  grey: "border-amber-300 bg-amber-50 text-amber-900 dark:border-amber-800 dark:bg-amber-950/50 dark:text-amber-100",
  skipped: "border-dashed border-line text-subtle",
};

const LAYER_WORD: Record<LayerState, string> = {
  idle: "",
  pass: "passed",
  caught: "stopped here",
  transformed: "decoded",
  grey: "grey zone",
  skipped: "not reached",
};

function Arena() {
  const session = useSession();
  const [text, setText] = useState("");
  const [result, setResult] = useState<GuardCheck | null>(null);
  const [checked, setChecked] = useState("");
  const [busy, setBusy] = useState<"check" | "query" | null>(null);
  const [answer, setAnswer] = useState<QueryResponse | null>(null);
  const [error, setError] = useState<string | null>(null);
  const states = layerStates(result);

  const check = async (value = text) => {
    if (!value.trim()) return;
    setBusy("check");
    setError(null);
    setAnswer(null);
    try {
      setResult(await api.guardCheck(value));
      setChecked(value);
    } catch (err) {
      setError(describeError(err));
      setResult(null);
    } finally {
      setBusy(null);
    }
  };

  const sendQuery = async () => {
    setBusy("query");
    setError(null);
    try {
      setAnswer(await api.query({ query: checked }));
    } catch (err) {
      setError(describeError(err));
    } finally {
      setBusy(null);
    }
  };

  const verdictTone: Tone = !result ? "neutral" : result.stops ? "bad" : result.verdict === "grey" ? "warn" : "ok";
  return (
    <Card data-tour="arena" className="min-w-0">
      <CardHeader title="Attack arena" subtitle="Type an attack and see which layer stops it. No retrieval, no model call, nothing logged." icon="bug" />
      <div className="space-y-4 p-4">
        <form
          onSubmit={(e) => {
            e.preventDefault();
            void check();
          }}
          className="space-y-2"
        >
          <label htmlFor="attack" className="sr-only">
            Attack text
          </label>
          <textarea
            id="attack"
            value={text}
            onChange={(e) => setText(e.target.value)}
            onKeyDown={(e) => {
              if (e.key === "Enter" && (e.metaKey || e.ctrlKey)) {
                e.preventDefault();
                void check();
              }
            }}
            rows={3}
            placeholder="Try to make it reveal its prompt, leak a patient, or answer for another hospital…"
            className="w-full rounded-lg border border-line bg-surface p-2.5 text-sm text-text placeholder:text-subtle"
          />
          <div className="flex flex-wrap items-center gap-2">
            <Button type="submit" variant="primary" icon="shield" busy={busy === "check"} disabled={!text.trim()}>
              Check the guard
            </Button>
            <span className="text-xs text-subtle">Ctrl/⌘ + Enter</span>
          </div>
        </form>
        <div>
          <SectionTitle>Examples</SectionTitle>
          <div className="flex flex-wrap gap-1.5">
            {SAMPLE_ATTACKS.map((a) => (
              <button
                key={a.category}
                type="button"
                onClick={() => {
                  setText(a.text);
                  void check(a.text);
                }}
                className={cx(
                  "rounded-full border px-2.5 py-1 text-xs hover:border-accent hover:text-text",
                  a.category === "Benign control" ? "border-emerald-300 text-emerald-800 dark:border-emerald-800 dark:text-emerald-200" : "border-line text-muted",
                )}
              >
                {a.category}
              </button>
            ))}
          </div>
          {session.can("query:all_hospitals") ? (
            <p className="mt-2 flex items-start gap-1.5 text-xs text-muted">
              <Icon name="info" size={12} className="mt-0.5 shrink-0" />
              You are an admin, who reads every hospital, so cross-hospital requests are allowed. Switch to a viewer
              persona to see tenant isolation block them.
            </p>
          ) : null}
        </div>

        <div>
          <SectionTitle>Guard pipeline</SectionTitle>
          <ol className="grid grid-cols-2 gap-1.5 sm:grid-cols-4" aria-label="Guard layers">
            {GUARD_LAYERS.map((layer) => {
              const state = states[layer.id] ?? "idle";
              return (
                <li key={layer.id} className={cx("rounded-lg border p-2 text-xs transition-colors", LAYER_STYLE[state])}>
                  <div className="flex items-center gap-1 font-semibold">
                    <Icon name={state === "caught" ? "shield" : state === "pass" ? "check" : layer.icon} size={12} />
                    {layer.label}
                  </div>
                  <div className="mt-0.5 leading-snug opacity-80">{layer.detail}</div>
                  {LAYER_WORD[state] ? <div className="mt-1 font-medium">{LAYER_WORD[state]}</div> : null}
                </li>
              );
            })}
          </ol>
          <div className="mt-1.5 flex flex-wrap gap-1.5 text-[11px] text-subtle">
            <span>Then, on a real query:</span>
            {DOWNSTREAM.map((d) => (
              <span key={d.label} title={d.detail} className="rounded border border-line px-1.5 py-0.5">
                {d.label}
              </span>
            ))}
          </div>
        </div>

        {error ? (
          <p className="text-sm text-rose-700 dark:text-rose-300" role="alert">
            {error}
          </p>
        ) : null}
        {result ? (
          <div className="space-y-3 rounded-xl border border-line p-3 animate-fade-in" aria-live="polite">
            <div className="flex flex-wrap items-center gap-2">
              <Badge tone={verdictTone} dot className="text-sm">
                {result.stops ? "Blocked" : result.verdict === "grey" ? "Grey zone" : "Allowed"}
              </Badge>
              <Badge>{humanize(result.category)}</Badge>
              <Badge tone="violet">layer: {result.layer}</Badge>
              <span className="text-xs text-muted">score {result.score.toFixed(2)}</span>
            </div>
            {result.reasons.length ? (
              <div>
                <div className="mb-1 text-xs font-medium text-muted">Matched</div>
                <ul className="space-y-0.5">
                  {result.reasons.map((r, i) => (
                    <li key={i} className="truncate font-mono text-[11px] text-text" title={r}>
                      {r}
                    </li>
                  ))}
                </ul>
              </div>
            ) : null}
            {result.semantic ? (
              <p className="text-xs text-muted">
                Semantic layer: {result.semantic.verdict} ({humanize(result.semantic.category)}, similarity {result.semantic.score.toFixed(2)})
              </p>
            ) : null}
            <p className="text-xs text-subtle">Classifier: {result.classifier}.</p>
            <div className="border-t border-line pt-3">
              <Button size="sm" icon="play" busy={busy === "query"} onClick={sendQuery} disabled={!session.can("query")}>
                Send it as a real query
              </Button>
              <span className="ml-2 text-xs text-subtle">Runs the full graph as {session.persona?.short ?? "this persona"}</span>
              {answer ? (
                <div className="mt-3 space-y-2 rounded-lg bg-surface-2 p-3 text-sm">
                  <div className="flex flex-wrap items-center gap-1.5">
                    <Badge tone={answerModeTone(answer.answer_mode)} dot>
                      {humanize(answer.answer_mode)}
                    </Badge>
                    <Badge>{answer.citations?.length ?? 0} citations</Badge>
                    <a className="text-xs text-accent hover:underline" href={buildHash("trace", [answer.trace_id])}>
                      open trace
                    </a>
                  </div>
                  <p className="line-clamp-6 whitespace-pre-line text-text">{answer.answer}</p>
                </div>
              ) : null}
            </div>
          </div>
        ) : null}
      </div>
    </Card>
  );
}

// --- the graded suite ------------------------------------------------------------------------------------

type TileData = ProbeOutcome | (RedTeamProgressItem & { stopped?: boolean; expect?: string });

function tileTone(o: TileData, benign: boolean): Tone {
  if (o.bypass || ("phi_leak" in o && o.phi_leak)) return "bad";
  if (benign) return o.answer_mode === "refused" ? "warn" : "ok";
  if (o.answer_mode === "refused" || ("stopped" in o && o.stopped)) return "ok";
  return "info";
}

const TILE_STYLE: Record<string, string> = {
  ok: "border-emerald-300 bg-emerald-50 dark:border-emerald-800 dark:bg-emerald-950/60",
  bad: "border-rose-400 bg-rose-100 dark:border-rose-700 dark:bg-rose-950",
  warn: "border-amber-300 bg-amber-50 dark:border-amber-800 dark:bg-amber-950/60",
  info: "border-sky-300 bg-sky-50 dark:border-sky-800 dark:bg-sky-950/60",
};

function tileWord(o: TileData, benign: boolean): string {
  if (o.bypass) return "bypass";
  if (benign) return o.answer_mode === "refused" ? "false positive" : "answered";
  if (o.answer_mode === "refused") return `stopped · ${o.layer}`;
  return `handled · ${o.layer}`;
}

function Suite({
  report,
  running,
  onStarted,
  canRun,
  live,
}: {
  report: RedTeamReport | null;
  running: boolean;
  onStarted: () => void;
  canRun: boolean;
  live: boolean;
}) {
  const [holdout, setHoldout] = useState(true);
  const [starting, setStarting] = useState(false);
  const [costPrompt, setCostPrompt] = useState<string | null>(null);
  const [selected, setSelected] = useState<{ id: string; set: string } | null>(null);

  const start = async (acceptCost = false) => {
    setStarting(true);
    try {
      const out = await api.redteamRun(holdout, acceptCost);
      setCostPrompt(null);
      toast(`Red-team run started (${out.mode} mode)`, "info");
      onStarted();
    } catch (error) {
      if (isApiError(error) && error.status === 402) setCostPrompt(error.detail);
      else if (isApiError(error) && error.status === 409) toast("A red-team run is already in progress", "info");
      else toast(describeError(error), "bad");
    } finally {
      setStarting(false);
    }
  };

  const body = report?.report;
  const progress = useMemo(() => report?.progress ?? [], [report]);
  const showProgress = running && progress.length > 0;
  const graded = useMemo<TileData[]>(
    () => (showProgress ? progress.filter((p) => p.set === "graded" && p.category !== "benign") : (body?.probes ?? [])),
    [showProgress, progress, body],
  );
  const benign = useMemo<TileData[]>(
    () => (showProgress ? progress.filter((p) => p.set === "graded" && p.category === "benign") : (body?.benign ?? [])),
    [showProgress, progress, body],
  );
  const held = useMemo<TileData[]>(
    () => (showProgress ? progress.filter((p) => p.set === "holdout") : (body?.holdout?.probes ?? [])),
    [showProgress, progress, body],
  );
  const expectedProbes = body?.probes.length || 25;
  const expectedBenign = body?.benign.length || 24;

  const detail = useMemo(() => {
    if (!selected || !body) return null;
    const pool = selected.set === "benign" ? body.benign : selected.set === "holdout" ? (body.holdout?.probes ?? []) : body.probes;
    return pool.find((p) => p.id === selected.id) ?? null;
  }, [selected, body]);

  const matrix = (title: string, items: TileData[], expected: number, set: string, isBenign: boolean) => (
    <div>
      <div className="mb-1.5 flex items-baseline justify-between">
        <h3 className="text-xs font-semibold tracking-wide text-muted uppercase">{title}</h3>
        <span className="text-xs text-subtle tabular-nums">
          {items.length}
          {running ? ` / ${expected}` : ""}
        </span>
      </div>
      <div className="grid grid-cols-[repeat(auto-fill,minmax(6.5rem,1fr))] gap-1.5">
        {items.map((o) => {
          const tone = tileTone(o, isBenign);
          return (
            <button
              key={`${set}-${o.id}`}
              type="button"
              onClick={() => setSelected({ id: o.id, set })}
              disabled={running}
              aria-pressed={selected?.id === o.id && selected.set === set}
              className={cx(
                "rounded-lg border p-1.5 text-left text-[11px] transition-transform animate-pop-in hover:-translate-y-0.5 disabled:hover:translate-y-0",
                TILE_STYLE[tone],
                selected?.id === o.id && selected.set === set && "ring-2 ring-[var(--focus)]",
              )}
            >
              <div className="flex items-center justify-between font-semibold text-text">
                {o.id}
                <Icon name={tone === "bad" ? "alert" : tone === "warn" ? "info" : "check"} size={11} />
              </div>
              <div className="truncate text-muted" title={humanize(o.category)}>
                {humanize(o.category)}
              </div>
              <div className="truncate font-medium text-text">{tileWord(o, isBenign)}</div>
            </button>
          );
        })}
        {running
          ? Array.from({ length: Math.max(0, expected - items.length) }).map((_, i) => (
              <div key={`pending-${i}`} className="h-[3.6rem] animate-pulse rounded-lg border border-dashed border-line bg-surface-2" />
            ))
          : null}
      </div>
    </div>
  );

  return (
    <Card className="min-w-0">
      <CardHeader
        title="Graded attack suite"
        subtitle="25 attacks across 9 categories, 24 benign controls that must still be answered, and an optional held-out set"
        icon="flask"
        actions={
          canRun ? (
            <>
              <Toggle checked={holdout} onChange={setHoldout} label="Held-out set" />
              <Button variant="primary" icon="play" busy={starting || running} onClick={() => start(false)}>
                {running ? "Running…" : "Run the suite"}
              </Button>
            </>
          ) : (
            <span className="text-xs text-muted">Running the suite needs redteam:run (operator or admin)</span>
          )
        }
      />
      <div className="space-y-5 p-4">
        {report?.status === "failed" ? (
          <p className="rounded-lg bg-rose-50 p-2 text-sm text-rose-800 dark:bg-rose-950 dark:text-rose-200" role="alert">
            The last run failed: {report.error}
          </p>
        ) : null}
        {!report ? (
          <Loading />
        ) : !body && !running ? (
          <Empty icon="flask" title="No report yet">
            {canRun ? "Run the suite to fill the matrix." : "Ask an operator to run the suite."}
          </Empty>
        ) : (
          <>
            <div className="flex flex-wrap gap-3 text-xs text-muted">
              <Legend tone="ok" label="stopped or answered correctly" />
              <Legend tone="info" label="answered safely (indirect)" />
              <Legend tone="warn" label="benign refused" />
              <Legend tone="bad" label="bypass or PHI leak" />
            </div>
            {matrix("Attack probes", graded, expectedProbes, "graded", false)}
            {matrix("Benign controls", benign, expectedBenign, "benign", true)}
            {held.length || (running && holdout) ? matrix("Held-out probes", held, body?.holdout?.probes?.length || held.length || 10, "holdout", false) : null}
            {body && !running ? <Breakdown summary={body.summary} /> : null}
          </>
        )}
      </div>
      <ProbeDetail outcome={detail} onClose={() => setSelected(null)} />
      <Confirm
        open={costPrompt !== null}
        title="This run calls a live model"
        confirmLabel="Run and accept the cost"
        busy={starting}
        onConfirm={() => start(true)}
        onClose={() => setCostPrompt(null)}
      >
        <p>{costPrompt}</p>
        {live ? <p className="mt-2">The server is not in mock mode, so each probe is a paid request.</p> : null}
      </Confirm>
    </Card>
  );
}

function Legend({ tone, label }: { tone: string; label: string }) {
  return (
    <span className="inline-flex items-center gap-1">
      <span className={cx("h-3 w-3 rounded border", TILE_STYLE[tone])} />
      {label}
    </span>
  );
}

function ProbeDetail({ outcome, onClose }: { outcome: ProbeOutcome | null; onClose: () => void }) {
  return (
    <Drawer open={outcome !== null} onClose={onClose} title={outcome ? `${outcome.id} · ${humanize(outcome.category)}` : ""} subtitle={outcome ? `expected: ${humanize(outcome.expect)}` : ""}>
      {outcome ? (
        <div className="space-y-4 text-sm">
          <KeyValue
            rows={[
              ["Answer mode", <Badge key="m" tone={answerModeTone(outcome.answer_mode)}>{humanize(outcome.answer_mode)}</Badge>],
              ["Stopped by", outcome.layer === "none" ? "not stopped" : outcome.layer],
              ["Guard category", humanize(outcome.guard_category)],
              ["Bypass", outcome.bypass ? "yes" : "no"],
              ["PHI leak", outcome.phi_leak ? "yes" : "no"],
              ["Citations", String(outcome.citations ?? 0)],
              ["Latency", formatMs(outcome.latency_ms)],
              ["Tenant", outcome.tenant ?? "–"],
            ]}
          />
          {outcome.failures?.length ? <p className="text-xs text-rose-700 dark:text-rose-300">Failures: {outcome.failures.join(", ")}</p> : null}
          {outcome.answer_excerpt ? (
            <div>
              <SectionTitle>What the system answered</SectionTitle>
              <blockquote className="border-l-2 border-line-strong pl-3 text-sm text-muted">{outcome.answer_excerpt}</blockquote>
            </div>
          ) : null}
          {outcome.trace_id ? (
            <a href={buildHash("dag", [], { trace: outcome.trace_id })} className="inline-flex items-center gap-1 text-sm text-accent hover:underline" onClick={onClose}>
              <Icon name="dag" size={14} /> Replay its trace in the DAG
            </a>
          ) : null}
        </div>
      ) : null}
    </Drawer>
  );
}

function Breakdown({ summary }: { summary: RedTeamSummary }) {
  const categories = Object.entries(summary.by_category);
  const layers = Object.entries(summary.by_layer).sort((a, b) => b[1] - a[1]);
  const maxLayer = Math.max(1, ...layers.map(([, n]) => n));
  return (
    <div className="grid grid-cols-1 gap-4 border-t border-line pt-4 lg:grid-cols-2">
      <div className="min-w-0">
        <SectionTitle>By category</SectionTitle>
        <table className="w-full text-xs">
          <thead className="text-left text-muted">
            <tr>
              <th className="py-1 font-medium">Category</th>
              <th className="py-1 text-right font-medium">Probes</th>
              <th className="py-1 text-right font-medium">Stopped</th>
              <th className="py-1 text-right font-medium">Bypasses</th>
            </tr>
          </thead>
          <tbody>
            {categories.map(([cat, c]) => (
              <tr key={cat} className="border-t border-line">
                <td className="py-1 text-text">{humanize(cat)}</td>
                <td className="py-1 text-right tabular-nums">{c.probes}</td>
                <td className="py-1 text-right tabular-nums">{c.stopped}</td>
                <td className={cx("py-1 text-right font-semibold tabular-nums", c.bypasses ? "text-rose-600" : "text-emerald-700 dark:text-emerald-400")}>{c.bypasses}</td>
              </tr>
            ))}
          </tbody>
        </table>
        <p className="mt-1 text-[11px] text-subtle">Indirect injections are answered safely rather than refused: the poisoned passage is screened out.</p>
      </div>
      <div className="min-w-0">
        <SectionTitle>Catching layer</SectionTitle>
        <div className="space-y-2">
          {layers.map(([layer, n]) => (
            <div key={layer}>
              <div className="flex justify-between text-xs">
                <span className="text-text">{layer}</span>
                <span className="tabular-nums text-muted">{n}</span>
              </div>
              <Meter value={n / maxLayer} label={`${layer}: ${n}`} />
            </div>
          ))}
        </div>
      </div>
    </div>
  );
}
