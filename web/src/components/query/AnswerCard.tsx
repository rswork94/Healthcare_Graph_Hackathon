/** One answered question: badges, cited answer, evidence path, sources, follow-ups and actions. */
import { useState, type ReactNode } from "react";
import { describeError } from "../../api/client";
import { api } from "../../api/endpoints";
import type { QueryResponse, TraceEvent } from "../../api/types";
import { auditPackFilename, buildAuditPack } from "../../lib/auditPack";
import { citationKey, extractCitations } from "../../lib/citations";
import { answerModeTone, scoreTone } from "../../lib/colors";
import { copyText, downloadText } from "../../lib/download";
import { formatCompact, formatMs, formatPct, formatRatio, humanize, middleTruncate } from "../../lib/format";
import { buildHash, navigate, tracePermalink } from "../../lib/router";
import { useSession } from "../../state/session";
import { store, toast } from "../../state/store";
import { Icon } from "../Icon";
import { Badge, Button, cx, Drawer, IconButton, Input, Modal } from "../ui";
import { AnswerText, type OpenSource } from "./AnswerText";
import { EvidencePath } from "./EvidencePath";
import { SourceDetails } from "./sources";
import { WhyPanel } from "./WhyPanel";

export function MetricBadges({ response, compact }: { response: QueryResponse; compact?: boolean }) {
  const m = response.metrics;
  const saved = m?.token_reduction_pct;
  return (
    <div className="flex flex-wrap items-center gap-1.5" data-tour="badges">
      <Badge tone={answerModeTone(response.answer_mode)} dot title="How the answer was produced">
        {humanize(response.answer_mode)}
      </Badge>
      {response.degraded ? (
        <Badge tone="warn" icon="alert" title="Served while the SRE ladder was degraded">
          degraded
        </Badge>
      ) : null}
      <Badge tone={scoreTone(m?.faithfulness)} title="Share of claims the citation verifier found supported">
        faithfulness {formatRatio(m?.faithfulness, 0)}
      </Badge>
      <Badge tone={scoreTone(m?.citation_coverage, 1, 0.9)} title="Share of sentences that carry a citation">
        cited {formatRatio(m?.citation_coverage, 0)}
      </Badge>
      <Badge tone={(m?.latency_ms ?? 0) < 2500 ? "neutral" : "warn"} icon="clock" title="End-to-end latency">
        {formatMs(m?.latency_ms)}
      </Badge>
      {!compact || saved ? (
        <Badge
          tone={(saved ?? 0) >= 40 ? "accent" : "neutral"}
          icon="zap"
          title={`Context tokens: ${m?.sent_context_tokens ?? 0} sent of ${m?.baseline_context_tokens ?? 0} in the unpruned baseline`}
        >
          {formatPct(saved, 0)} tokens saved
          {compact ? "" : ` (${formatCompact(m?.sent_context_tokens)} / ${formatCompact(m?.baseline_context_tokens)})`}
        </Badge>
      ) : null}
      {response.structured && !compact ? (
        <Badge tone={scoreTone(response.structured.confidence, 0.85, 0.6)} title="Derived from citation verification, not self-reported">
          confidence {formatRatio(response.structured.confidence, 0)}
        </Badge>
      ) : null}
    </div>
  );
}

function Feedback({ traceId, initial, onRated }: { traceId: string; initial: -1 | 1 | null; onRated: (r: -1 | 1) => void }) {
  const [rating, setRating] = useState<-1 | 1 | null>(initial);
  const [asking, setAsking] = useState<-1 | 1 | null>(null);
  const [comment, setComment] = useState("");
  const [busy, setBusy] = useState(false);
  const send = async (value: -1 | 1, text: string) => {
    setBusy(true);
    try {
      await api.feedback(traceId, value, text);
      setRating(value);
      onRated(value);
      toast(value === 1 ? "Thanks: marked as helpful." : "Thanks: sent to the curators' triage queue.", "ok");
      setAsking(null);
      setComment("");
    } catch (error) {
      toast(describeError(error), "bad");
    } finally {
      setBusy(false);
    }
  };
  return (
    <>
      <IconButton
        icon="thumbUp"
        label="Helpful"
        active={rating === 1}
        onClick={() => setAsking(1)}
        disabled={busy}
      />
      <IconButton
        icon="thumbDown"
        label="Not helpful"
        active={rating === -1}
        onClick={() => setAsking(-1)}
        disabled={busy}
      />
      <Modal
        open={asking !== null}
        onClose={() => setAsking(null)}
        title={asking === 1 ? "What was helpful?" : "What was wrong?"}
        footer={
          <>
            <Button onClick={() => setAsking(null)}>Cancel</Button>
            <Button variant="primary" busy={busy} onClick={() => asking !== null && send(asking, comment)}>
              Send feedback
            </Button>
          </>
        }
      >
        <div className="space-y-2">
          <div className="flex flex-wrap gap-1.5">
            {(asking === -1
              ? ["Wrong dose or threshold", "Missing a step", "Wrong citation", "Out of date", "Should have refused"]
              : ["Accurate", "Well cited", "Saved time"]
            ).map((reason) => (
              <button
                key={reason}
                type="button"
                onClick={() => setComment(reason)}
                className={cx(
                  "rounded-full border px-2.5 py-1 text-xs",
                  comment === reason ? "border-accent bg-accent-soft text-text" : "border-line text-muted hover:text-text",
                )}
              >
                {reason}
              </button>
            ))}
          </div>
          <label className="block text-xs text-muted" htmlFor="feedback-reason">
            Reason (optional; PHI is scrubbed on the server)
          </label>
          <Input id="feedback-reason" value={comment} onChange={(e) => setComment(e.target.value)} className="w-full" maxLength={1000} data-autofocus />
        </div>
      </Modal>
    </>
  );
}

export function AnswerCard({
  question,
  response,
  events,
  onAsk,
  feedback = null,
  onFeedback,
  headerExtra,
  compact,
}: {
  question: string;
  response: QueryResponse;
  events: TraceEvent[];
  onAsk?: (text: string) => void;
  feedback?: -1 | 1 | null;
  onFeedback?: (rating: -1 | 1) => void;
  headerExtra?: ReactNode;
  compact?: boolean;
}) {
  const { persona, whoami } = useSession();
  const [source, setSource] = useState<OpenSource | null>(null);
  const [whyOpen, setWhyOpen] = useState(false);
  const [sourcesOpen, setSourcesOpen] = useState(false);
  const citations = response.citations ?? [];
  const numbered = extractCitations(response.answer);
  const quoteOf = new Map(citations.map((c) => [citationKey(c.doc_id, c.ref_id), c.quote ?? ""]));
  const structured = response.structured;
  // Caveats the answer text already states are not repeated; a leading "Caveat:" is not doubled.
  const caveats = (structured?.caveats ?? [])
    .map((c) => c.replace(/^\s*caveat\s*:\s*/i, "").trim())
    .filter((c) => c && !response.answer.includes(c));
  const refused = response.answer_mode === "refused";
  const abstained = response.answer_mode === "abstained";

  const exportPack = () => {
    const markdown = buildAuditPack({
      response,
      question,
      persona: { tenant: whoami?.hospital_tenant_id ?? persona?.tenantId ?? "", role: whoami?.role ?? persona?.role ?? "" },
      permalink: tracePermalink(response.trace_id),
    });
    downloadText(auditPackFilename(response.trace_id), markdown);
    toast("Audit pack downloaded (Markdown).", "ok");
  };

  const copyLink = async () => {
    const ok = await copyText(tracePermalink(response.trace_id));
    toast(ok ? "Trace permalink copied." : "Could not copy: the permalink is in the address bar.", ok ? "ok" : "info");
    if (!ok) navigate(buildHash("trace", [response.trace_id]));
  };

  return (
    <div className="space-y-3">
      <div className="flex flex-wrap items-center justify-between gap-2">
        <MetricBadges response={response} compact={compact} />
        <div className="flex items-center gap-0.5">
          {headerExtra}
          {onFeedback ? <Feedback traceId={response.trace_id} initial={feedback} onRated={onFeedback} /> : null}
          <IconButton icon="download" label="Export audit pack (Markdown)" onClick={exportPack} />
          <IconButton icon="link" label="Copy trace permalink" onClick={copyLink} />
          <IconButton
            icon="dag"
            label="Show this run in the DAG view"
            onClick={() => {
              store.set({ live: { turnId: null, traceId: response.trace_id, events, status: "done", startedAt: 0 } });
              navigate(buildHash("dag", [], { trace: response.trace_id }));
            }}
          />
        </div>
      </div>

      <div
        className={cx(
          "rounded-xl border p-4",
          refused
            ? "border-rose-200 bg-rose-50/70 dark:border-rose-900 dark:bg-rose-950/40"
            : abstained
              ? "border-amber-200 bg-amber-50/60 dark:border-amber-900 dark:bg-amber-950/30"
              : "border-line bg-surface",
        )}
      >
        {refused ? (
          <div className="mb-2 flex items-center gap-1.5 text-xs font-semibold text-rose-800 uppercase dark:text-rose-200">
            <Icon name="shield" size={14} /> Refused by the guard
          </div>
        ) : null}
        <AnswerText text={response.answer} citations={citations} onOpenSource={setSource} />
        {response.clarification_options?.length ? (
          <div className="mt-3 flex flex-wrap gap-1.5">
            {response.clarification_options.map((option) => (
              <Button
                key={option}
                size="xs"
                variant="subtle"
                className="h-auto! min-h-7 max-w-full py-1! text-left whitespace-normal!"
                onClick={() => onAsk?.(option)}
              >
                {option}
              </Button>
            ))}
          </div>
        ) : null}
        {structured?.risk_flags?.length ? (
          <div className="mt-3 rounded-lg border border-amber-200 bg-amber-50 p-2.5 text-sm text-amber-950 dark:border-amber-900 dark:bg-amber-950/50 dark:text-amber-100">
            <div className="mb-1 flex items-center gap-1.5 text-xs font-semibold uppercase">
              <Icon name="alert" size={13} /> Risk flags
            </div>
            <ul className="list-disc space-y-0.5 pl-5">
              {structured.risk_flags.map((flag) => (
                <li key={flag}>{flag}</li>
              ))}
            </ul>
          </div>
        ) : null}
        {caveats.length ? (
          <div className="mt-2 text-xs text-muted">
            {caveats.map((c) => (
              <p key={c}>Caveat: {c}</p>
            ))}
          </div>
        ) : null}
      </div>

      {structured?.evidence_path?.length ? (
        <EvidencePath hops={structured.evidence_path} traceId={response.trace_id} onOpenSource={setSource} />
      ) : null}

      <div className="flex flex-wrap items-center gap-2">
        <Button size="xs" variant="ghost" icon="sparkle" onClick={() => setWhyOpen((v) => !v)} aria-expanded={whyOpen} data-tour="why">
          {whyOpen ? "Hide" : "Why this answer?"}
        </Button>
        {numbered.length || citations.length ? (
          <Button size="xs" variant="ghost" icon="file" onClick={() => setSourcesOpen((v) => !v)} aria-expanded={sourcesOpen}>
            {sourcesOpen ? "Hide sources" : `${numbered.length || citations.length} sources`}
          </Button>
        ) : null}
        <span className="ml-auto font-mono text-[11px] text-subtle" title="Trace ID">
          {middleTruncate(response.trace_id, 28)}
        </span>
      </div>

      {sourcesOpen ? (
        <ol className="space-y-1.5 rounded-lg border border-line bg-surface p-3 text-xs">
          {(numbered.length
            ? numbered.map((r) => ({ n: r.n, doc: r.docId, ref: r.refId, kind: r.kind }))
            : citations.map((c, i) => ({ n: i + 1, doc: c.doc_id, ref: c.ref_id, kind: c.kind ?? "edge" }))
          ).map((row) => (
            <li key={`${row.doc}|${row.ref}`} className="flex items-start gap-2">
              <span className="inline-flex h-5 min-w-5 shrink-0 items-center justify-center rounded bg-accent-soft px-1 text-[11px] font-semibold text-accent">
                {row.n}
              </span>
              <button
                type="button"
                className="min-w-0 text-left hover:underline"
                onClick={() => setSource({ kind: row.kind as OpenSource["kind"], id: row.ref, docId: row.doc, quote: quoteOf.get(citationKey(row.doc, row.ref)) })}
              >
                <span className="font-semibold text-text">{row.doc}</span>{" "}
                <span className="font-mono text-subtle">{row.ref}</span>
                {quoteOf.get(citationKey(row.doc, row.ref)) ? (
                  <span className="block truncate text-muted">{quoteOf.get(citationKey(row.doc, row.ref))}</span>
                ) : null}
              </button>
            </li>
          ))}
        </ol>
      ) : null}

      {whyOpen ? <WhyPanel response={response} events={events} /> : null}

      {response.followups?.length && onAsk ? (
        <div className="flex flex-wrap items-center gap-1.5">
          <span className="text-xs text-muted">Follow up:</span>
          {response.followups.map((f) => (
            <button
              key={f}
              type="button"
              onClick={() => onAsk(f)}
              className="rounded-full border border-line bg-surface px-2.5 py-1 text-xs text-text hover:border-accent hover:bg-accent-soft"
            >
              {f}
            </button>
          ))}
        </div>
      ) : null}

      <Drawer
        open={source !== null}
        onClose={() => setSource(null)}
        title={source ? `Source: ${source.docId}` : ""}
        subtitle={source ? `${source.kind} ${source.id}` : ""}
      >
        {source ? <SourceDetails kind={source.kind} id={source.id} docId={source.docId} quote={source.quote} /> : null}
      </Drawer>
    </div>
  );
}
