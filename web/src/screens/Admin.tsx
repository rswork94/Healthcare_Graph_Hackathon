/** Screen 7: curation and administration (feedback triage, curation queue, versions, settings, audit, reports). */
import { useMemo, useState, type ReactNode } from "react";
import { describeError, isApiError } from "../api/client";
import { api } from "../api/endpoints";
import type {
  AuditEntry,
  CurationItem,
  FeedbackItem,
  GraphVersion,
  HyperparameterSpec,
  ReportSection,
  SectionReport,
  VersionDiff,
  VersionsResponse,
} from "../api/types";
import { Icon, type IconName } from "../components/Icon";
import { Markdown } from "../components/Markdown";
import { SourceLoader } from "../components/query/sources";
import {
  Badge,
  Button,
  Card,
  CardHeader,
  Confirm,
  cx,
  Empty,
  ErrorState,
  Input,
  Loading,
  Locked,
  Mono,
  PageHeader,
  SectionTitle,
  Tabs,
  Toggle,
} from "../components/ui";
import { TenantsAndLimits } from "../components/ops/Reliability";
import { downloadBlob, downloadText } from "../lib/download";
import { formatAgo, formatDateTime, formatInt, formatScore, humanize, isNum, middleTruncate } from "../lib/format";
import { buildHash, navigate, useRoute } from "../lib/router";
import { useSession } from "../state/session";
import { toast } from "../state/store";
import { useApi } from "../state/useApi";

type TabId = "feedback" | "curation" | "versions" | "hyper" | "flags" | "history" | "audit" | "reports" | "tenants";

const TABS: { value: TabId; label: string; icon: IconName }[] = [
  { value: "feedback", label: "Feedback", icon: "thumbUp" },
  { value: "curation", label: "Curation", icon: "check" },
  { value: "versions", label: "Graph versions", icon: "layers" },
  { value: "hyper", label: "Hyperparameters", icon: "sliders" },
  { value: "flags", label: "Feature flags", icon: "zap" },
  { value: "history", label: "Config history", icon: "history" },
  { value: "audit", label: "Audit log", icon: "lock" },
  { value: "reports", label: "Gap and drift", icon: "file" },
  { value: "tenants", label: "Tenants and limits", icon: "user" },
];

export default function Admin() {
  const route = useRoute();
  const requested = route.params.get("tab") as TabId | null;
  const tab: TabId = requested && TABS.some((t) => t.value === requested) ? requested : "feedback";
  return (
    <div className="mx-auto max-w-[1400px] space-y-4">
      <PageHeader
        title="Curation and admin"
        icon="sliders"
        description="Close the loop: triage feedback, review low-confidence triples, promote or roll back graph versions, tune settings, watch tenant budgets and limits, and audit every change."
      />
      <Card>
        <div className="px-2 pt-1" data-tour="admin-tabs">
          <Tabs label="Admin sections" value={tab} onChange={(t) => navigate(buildHash("admin", [], { tab: t }))} tabs={TABS} />
        </div>
        <div className="p-4" role="tabpanel">
          {tab === "feedback" ? <FeedbackTab /> : null}
          {tab === "curation" ? <CurationTab /> : null}
          {tab === "versions" ? <VersionsTab /> : null}
          {tab === "hyper" ? <HyperTab /> : null}
          {tab === "flags" ? <FlagsTab /> : null}
          {tab === "history" ? <HistoryTab /> : null}
          {tab === "audit" ? <AuditTab /> : null}
          {tab === "reports" ? <ReportsTab /> : null}
          {tab === "tenants" ? <TenantsAndLimits /> : null}
        </div>
      </Card>
    </div>
  );
}

function TabIntro({ title, children, actions }: { title: string; children: ReactNode; actions?: ReactNode }) {
  return (
    <div className="mb-4 flex flex-wrap items-start justify-between gap-3">
      <div className="min-w-0">
        <h2 className="text-base font-semibold text-text">{title}</h2>
        <p className="max-w-3xl text-sm text-muted">{children}</p>
      </div>
      {actions ? <div className="flex flex-wrap items-center gap-2">{actions}</div> : null}
    </div>
  );
}

// --- feedback --------------------------------------------------------------------------------------------

function FeedbackTab() {
  const session = useSession();
  const canTriage = session.can("curation:write");
  const list = useApi(() => api.feedbackList(), [], { enabled: canTriage });
  const [busy, setBusy] = useState<string | null>(null);
  const [filter, setFilter] = useState<"new" | "all">("new");
  const items: FeedbackItem[] = useMemo(() => {
    const data = list.data;
    if (!data) return [];
    return Array.isArray(data) ? data : (data.items ?? []);
  }, [list.data]);
  const shown = items.filter((f) => filter === "all" || f.status === "new");

  const triage = async (item: FeedbackItem, decision: "regression" | "dismiss") => {
    setBusy(item.feedback_id);
    try {
      await api.triage(item.feedback_id, decision, decision === "regression" ? "added to the regression set from the console" : "dismissed from the console");
      toast(decision === "regression" ? "Added to the regression set" : "Dismissed", "ok");
      list.reload();
    } catch (error) {
      toast(describeError(error), "bad");
    } finally {
      setBusy(null);
    }
  };

  return (
    <>
      <TabIntro
        title="Feedback triage"
        actions={
          canTriage && list.data ? (
            <div className="flex gap-1 text-xs">
              <Button size="xs" variant={filter === "new" ? "subtle" : "ghost"} onClick={() => setFilter("new")}>
                Needs triage
              </Button>
              <Button size="xs" variant={filter === "all" ? "subtle" : "ghost"} onClick={() => setFilter("all")}>
                All
              </Button>
            </div>
          ) : null
        }
      >
        Thumbs-down answers land here. A curator turns a real failure into a regression case (it joins the golden set and the
        next evaluation must fix it) or dismisses it.
      </TabIntro>
      {!canTriage ? (
        <Locked scope="curation:write" roles="a curator or admin" />
      ) : list.error ? (
        <ErrorState error={list.error} what="feedback" onRetry={list.reload} />
      ) : !list.data ? (
        <Loading />
      ) : shown.length === 0 ? (
        <Empty icon="thumbUp" title={filter === "new" ? "Nothing to triage" : "No feedback yet"}>
          Give an answer a thumbs down in the query console and it shows up here.
        </Empty>
      ) : (
        <ul className="divide-y divide-line rounded-xl border border-line">
          {shown.map((f) => (
            <li key={f.feedback_id} className="flex flex-wrap items-start gap-3 p-3">
              <span className={cx("mt-0.5 inline-flex h-7 w-7 items-center justify-center rounded-full", f.rating < 0 ? "bg-rose-100 text-rose-700 dark:bg-rose-950 dark:text-rose-300" : "bg-emerald-100 text-emerald-700 dark:bg-emerald-950 dark:text-emerald-300")}>
                <Icon name={f.rating < 0 ? "thumbDown" : "thumbUp"} size={14} />
              </span>
              <div className="min-w-0 flex-1">
                <div className="text-sm text-text">{f.reason || <span className="text-muted">No reason given</span>}</div>
                <div className="mt-0.5 flex flex-wrap gap-x-3 text-xs text-muted">
                  <span>{formatAgo(f.created_at)}</span>
                  <a className="font-mono text-accent hover:underline" href={buildHash("trace", [f.trace_id])}>
                    {middleTruncate(f.trace_id, 22)}
                  </a>
                  <Badge tone={f.status === "regression" ? "warn" : f.status === "dismissed" ? "neutral" : "info"}>{f.status}</Badge>
                </div>
              </div>
              {f.status === "new" ? (
                <div className="flex gap-1.5">
                  <Button size="xs" icon="flask" busy={busy === f.feedback_id} onClick={() => triage(f, "regression")}>
                    Regression case
                  </Button>
                  <Button size="xs" variant="ghost" onClick={() => triage(f, "dismiss")} disabled={busy === f.feedback_id}>
                    Dismiss
                  </Button>
                </div>
              ) : null}
            </li>
          ))}
        </ul>
      )}
    </>
  );
}

// --- curation --------------------------------------------------------------------------------------------

const CURATION_KIND: Record<string, { label: string; tone: "warn" | "info" | "bad" | "neutral" }> = {
  low_confidence: { label: "Low-confidence triple", tone: "warn" },
  merge_candidate: { label: "Merge candidate", tone: "info" },
  contradiction: { label: "Contradiction", tone: "bad" },
};

function CurationTab() {
  const session = useSession();
  const canCurate = session.can("curation:write");
  const queue = useApi(() => api.curationQueue(), [], { enabled: canCurate });
  const [notes, setNotes] = useState<Record<string, string>>({});
  const [busy, setBusy] = useState<string | null>(null);
  const [expanded, setExpanded] = useState<string | null>(null);
  const items: CurationItem[] = queue.data?.items ?? [];

  const decide = async (item: CurationItem, action: "approve" | "reject" | "merge" | "resolve") => {
    setBusy(item.item_id);
    try {
      await api.curationDecide(item.item_id, action, notes[item.item_id] ?? "");
      toast(`${humanize(action)}d: recorded with an audit entry`, "ok");
      queue.reload();
    } catch (error) {
      toast(describeError(error), "bad");
    } finally {
      setBusy(null);
    }
  };

  return (
    <>
      <TabIntro title="Curation queue">
        Extraction is reviewed, not trusted blindly: low-confidence triples, entities that look like duplicates and edges that
        contradict each other wait here. Every decision is versioned and audited.
      </TabIntro>
      {!canCurate ? (
        <Locked scope="curation:write" roles="a curator or admin" />
      ) : queue.error ? (
        <ErrorState error={queue.error} what="the curation queue" onRetry={queue.reload} />
      ) : !queue.data ? (
        <Loading />
      ) : items.length === 0 ? (
        <Empty icon="check" title="The queue is empty">
          Nothing needs review for this hospital.
        </Empty>
      ) : (
        <div className="space-y-3">
          {items.map((item) => {
            const meta = CURATION_KIND[item.kind] ?? { label: humanize(item.kind), tone: "neutral" as const };
            const decided = item.status && item.status !== "open" && item.status !== "new";
            return (
              <div key={item.item_id} className="rounded-xl border border-line p-3">
                <div className="flex flex-wrap items-center gap-2">
                  <Badge tone={meta.tone} dot>
                    {meta.label}
                  </Badge>
                  {isNum(item.confidence) ? <Badge>confidence {formatScore(item.confidence)}</Badge> : null}
                  {decided ? <Badge tone="ok">{item.status}</Badge> : null}
                  <span className="ml-auto font-mono text-[11px] text-subtle">{item.item_id}</span>
                </div>
                <p className="mt-2 text-sm text-text">{item.summary}</p>
                <div className="mt-2 flex flex-wrap gap-1.5 text-xs">
                  {item.entity_ids.map((id) => (
                    <a key={id} href={buildHash("graph", [], { focus: id })} className="rounded bg-surface-2 px-1.5 py-0.5 font-mono text-accent hover:underline">
                      {id}
                    </a>
                  ))}
                  {item.edge_ids.map((id) => (
                    <button key={id} type="button" onClick={() => setExpanded(expanded === id ? null : id)} className="rounded bg-surface-2 px-1.5 py-0.5 font-mono text-text hover:underline" aria-expanded={expanded === id}>
                      {middleTruncate(id, 28)} {expanded === id ? "▴" : "▾"}
                    </button>
                  ))}
                </div>
                {expanded && item.edge_ids.includes(expanded) ? (
                  <div className="mt-2 rounded-lg border border-line p-2">
                    <SourceLoader kind="edge" id={expanded} />
                  </div>
                ) : null}
                {!decided ? (
                  <div className="mt-3 flex flex-wrap items-center gap-2">
                    <Input
                      aria-label="Decision note"
                      placeholder="Note (audited)"
                      value={notes[item.item_id] ?? ""}
                      onChange={(e) => setNotes((n) => ({ ...n, [item.item_id]: e.target.value }))}
                      className="min-w-0 flex-1"
                    />
                    {item.kind === "merge_candidate" ? (
                      <Button size="sm" variant="primary" busy={busy === item.item_id} onClick={() => decide(item, "merge")}>
                        Merge
                      </Button>
                    ) : item.kind === "contradiction" ? (
                      <Button size="sm" variant="primary" busy={busy === item.item_id} onClick={() => decide(item, "resolve")}>
                        Resolve
                      </Button>
                    ) : (
                      <Button size="sm" variant="primary" icon="check" busy={busy === item.item_id} onClick={() => decide(item, "approve")}>
                        Approve
                      </Button>
                    )}
                    <Button size="sm" variant="ghost" icon="x" disabled={busy === item.item_id} onClick={() => decide(item, "reject")}>
                      Reject
                    </Button>
                  </div>
                ) : null}
              </div>
            );
          })}
        </div>
      )}
    </>
  );
}

// --- versions --------------------------------------------------------------------------------------------

function normalizeVersions(data: VersionsResponse | GraphVersion[] | null): VersionsResponse | null {
  if (!data) return null;
  if (Array.isArray(data)) return { active: data.find((v) => v.status === "active")?.graph_version ?? "", versions: data };
  return data;
}

function VersionsTab() {
  const session = useSession();
  const canWrite = session.can("config:write");
  const raw = useApi(() => api.versions(), []);
  const data = normalizeVersions(raw.data as VersionsResponse | GraphVersion[] | null);
  const [diff, setDiff] = useState<VersionDiff | null>(null);
  const [diffBusy, setDiffBusy] = useState<string | null>(null);
  const [confirm, setConfirm] = useState<{ kind: "promote" | "rollback"; version?: string } | null>(null);
  const [acting, setActing] = useState(false);

  const showDiff = async (version: string) => {
    if (!data) return;
    setDiffBusy(version);
    try {
      setDiff(await api.versionDiff(data.active, version));
    } catch (error) {
      toast(describeError(error), "bad");
    } finally {
      setDiffBusy(null);
    }
  };

  const act = async () => {
    if (!confirm) return;
    setActing(true);
    try {
      const out = confirm.kind === "promote" && confirm.version ? await api.promote(confirm.version) : await api.rollback();
      toast(`Active graph is now ${out.active} (was ${out.previous})`, "ok");
      setConfirm(null);
      setDiff(null);
      raw.reload();
      session.refreshInfo();
    } catch (error) {
      toast(describeError(error), "bad");
    } finally {
      setActing(false);
    }
  };

  return (
    <>
      <TabIntro
        title="Graph versions"
        actions={
          canWrite && data && data.versions.length > 1 ? (
            <Button size="sm" variant="danger" icon="history" onClick={() => setConfirm({ kind: "rollback" })}>
              Roll back
            </Button>
          ) : null
        }
      >
        Every ingest builds an immutable graph version. A candidate is promoted only after it passes the evaluation gate, and a
        rollback is one click. Answers record the version they came from.
      </TabIntro>
      {raw.error ? (
        <ErrorState error={raw.error} what="graph versions" onRetry={raw.reload} />
      ) : !data ? (
        <Loading />
      ) : data.versions.length === 0 ? (
        <Empty icon="layers" title="No versions recorded" />
      ) : (
        <div className="overflow-x-auto rounded-xl border border-line">
          <table className="w-full min-w-[720px] text-sm">
            <thead className="bg-surface-2 text-left text-xs text-muted">
              <tr>
                <th className="px-3 py-2 font-medium">Version</th>
                <th className="px-2 py-2 font-medium">Status</th>
                <th className="px-2 py-2 font-medium">Built</th>
                <th className="px-2 py-2 text-right font-medium">Entities</th>
                <th className="px-2 py-2 text-right font-medium">Edges</th>
                <th className="px-2 py-2 text-right font-medium">Documents</th>
                <th className="px-2 py-2 font-medium">Gate</th>
                <th className="px-3 py-2 text-right font-medium">Actions</th>
              </tr>
            </thead>
            <tbody>
              {data.versions.map((v) => (
                <tr key={v.graph_version} className="border-t border-line">
                  <td className="px-3 py-2 font-mono text-xs font-medium text-text">{v.graph_version}</td>
                  <td className="px-2 py-2">
                    <Badge tone={v.status === "active" ? "ok" : v.status === "candidate" ? "info" : "neutral"} dot>
                      {v.status}
                    </Badge>
                  </td>
                  <td className="px-2 py-2 text-xs text-muted">{formatAgo(v.created_at)}</td>
                  <td className="px-2 py-2 text-right tabular-nums">{formatInt(v.entities)}</td>
                  <td className="px-2 py-2 text-right tabular-nums">{formatInt(v.edges)}</td>
                  <td className="px-2 py-2 text-right tabular-nums">{formatInt(v.documents)}</td>
                  <td className="px-2 py-2 text-xs">
                    {v.gate?.passed === true ? <Badge tone="ok">passed</Badge> : v.gate?.passed === false ? <Badge tone="bad">failed</Badge> : <span className="text-subtle">not run</span>}
                    {v.gate?.run ? <div className="text-subtle">{v.gate.run}</div> : null}
                  </td>
                  <td className="px-3 py-2 text-right">
                    <div className="inline-flex gap-1.5">
                      {v.graph_version !== data.active ? (
                        <Button size="xs" icon="branch" busy={diffBusy === v.graph_version} onClick={() => showDiff(v.graph_version)}>
                          Diff
                        </Button>
                      ) : null}
                      {canWrite && v.status === "candidate" ? (
                        <Button size="xs" variant="primary" icon="arrowRight" onClick={() => setConfirm({ kind: "promote", version: v.graph_version })}>
                          Promote
                        </Button>
                      ) : null}
                    </div>
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}
      {diff ? <DiffView diff={diff} onClose={() => setDiff(null)} /> : null}
      <Confirm
        open={confirm !== null}
        title={confirm?.kind === "promote" ? `Promote ${confirm.version}?` : "Roll back to the previous version?"}
        confirmLabel={confirm?.kind === "promote" ? "Promote" : "Roll back"}
        danger={confirm?.kind === "rollback"}
        busy={acting}
        onConfirm={act}
        onClose={() => setConfirm(null)}
      >
        {confirm?.kind === "promote"
          ? "New queries will read this version. Cached answers from the old version are not reused because the cache key includes the graph version. You can roll back."
          : "The previously active version becomes active again. The change is audited and can itself be reversed by promoting again."}
      </Confirm>
    </>
  );
}

function DiffView({ diff, onClose }: { diff: VersionDiff; onClose: () => void }) {
  const groups: { title: string; tone: string; items: string[] }[] = [
    { title: "Entities added", tone: "text-emerald-700 dark:text-emerald-400", items: diff.entities_added ?? [] },
    { title: "Entities removed", tone: "text-rose-700 dark:text-rose-400", items: diff.entities_removed ?? [] },
    { title: "Edges added", tone: "text-emerald-700 dark:text-emerald-400", items: (diff.edges_added ?? []).map((e) => `${e.head} ${e.relation} ${e.tail}`) },
    { title: "Edges removed", tone: "text-rose-700 dark:text-rose-400", items: (diff.edges_removed ?? []).map((e) => `${e.head} ${e.relation} ${e.tail}`) },
    { title: "Edges changed", tone: "text-amber-700 dark:text-amber-400", items: (diff.edges_changed ?? []).map((e) => (e.head ? `${e.head} ${e.relation ?? ""} ${e.tail ?? ""}` : e.edge_id)) },
    { title: "Documents changed", tone: "text-sky-700 dark:text-sky-400", items: (diff.documents_changed ?? []).map((d) => (typeof d === "string" ? d : JSON.stringify(d))) },
  ];
  return (
    <div className="mt-4 rounded-xl border border-line p-4 animate-fade-in">
      <div className="mb-3 flex flex-wrap items-center justify-between gap-2">
        <div className="text-sm font-semibold text-text">
          Diff <Mono>{diff.from_version}</Mono> → <Mono>{diff.to_version}</Mono>
        </div>
        <div className="flex gap-2">
          <a href={buildHash("graph", [], { compare: diff.to_version })} className="inline-flex h-7 items-center rounded-lg border border-line px-2 text-xs text-text hover:bg-surface-2">
            Colour it in the explorer
          </a>
          <Button size="xs" variant="ghost" icon="x" onClick={onClose}>
            Close
          </Button>
        </div>
      </div>
      <div className="grid grid-cols-1 gap-3 sm:grid-cols-2 lg:grid-cols-3">
        {groups.map((g) => (
          <div key={g.title} className="min-w-0">
            <div className={cx("mb-1 text-xs font-semibold", g.tone)}>
              {g.title} · {g.items.length}
            </div>
            {g.items.length ? (
              <ul className="max-h-40 space-y-0.5 overflow-y-auto text-xs text-text">
                {g.items.slice(0, 200).map((item, i) => (
                  <li key={i} className="truncate font-mono" title={item}>
                    {item}
                  </li>
                ))}
              </ul>
            ) : (
              <p className="text-xs text-subtle">none</p>
            )}
          </div>
        ))}
      </div>
    </div>
  );
}

// --- hyperparameters -------------------------------------------------------------------------------------

function HyperTab() {
  const session = useSession();
  const canWrite = session.can("config:write");
  const config = useApi(() => api.config(), []);
  const [draft, setDraft] = useState<Record<string, string>>({});
  const [reason, setReason] = useState("");
  const [saving, setSaving] = useState(false);
  const values = config.data?.values as Record<string, number> | undefined;
  const registry: HyperparameterSpec[] = config.data?.registry ?? [];
  const changes = Object.entries(draft).filter(([k, v]) => v !== "" && Number(v) !== values?.[k]);
  const invalid = changes.filter(([k, v]) => {
    const spec = registry.find((s) => s.name === k);
    const n = Number(v);
    return !spec || Number.isNaN(n) || n < spec.minimum || n > spec.maximum;
  });

  const save = async () => {
    setSaving(true);
    try {
      const out = await api.putConfig(Object.fromEntries(changes.map(([k, v]) => [k, Number(v)])), reason.trim() || "changed from the console");
      toast(`Saved: snapshot ${out.snapshot_id}`, "ok");
      setDraft({});
      setReason("");
      config.reload();
      session.refreshInfo();
    } catch (error) {
      toast(describeError(error), "bad");
    } finally {
      setSaving(false);
    }
  };

  return (
    <>
      <TabIntro title="Hyperparameters">
        Query-time settings apply to the next request (and some can be overridden per request in the console). Ingest-time
        settings need a re-ingest, which costs model calls, so they are read-only here. Every change is versioned with a
        snapshot ID and audited.
      </TabIntro>
      {config.error ? (
        <ErrorState error={config.error} what="the configuration" onRetry={config.reload} />
      ) : !config.data ? (
        <Loading />
      ) : (
        <>
          <div className="overflow-x-auto rounded-xl border border-line">
            <table className="w-full min-w-[760px] text-sm">
              <thead className="bg-surface-2 text-left text-xs text-muted">
                <tr>
                  <th className="px-3 py-2 font-medium">Setting</th>
                  <th className="px-2 py-2 font-medium">Value</th>
                  <th className="px-2 py-2 font-medium">Range</th>
                  <th className="px-2 py-2 font-medium">Default</th>
                  <th className="px-2 py-2 font-medium">Applies</th>
                  <th className="px-3 py-2 font-medium">Note</th>
                </tr>
              </thead>
              <tbody>
                {registry.map((spec) => {
                  const current = values?.[spec.name];
                  const editable = canWrite && spec.applies !== "ingest";
                  const draftValue = draft[spec.name];
                  const changed = draftValue !== undefined && draftValue !== "" && Number(draftValue) !== current;
                  const bad = changed && invalid.some(([k]) => k === spec.name);
                  const step = Number.isInteger(spec.minimum) && Number.isInteger(spec.maximum) && Number.isInteger(spec.default) ? 1 : 0.01;
                  return (
                    <tr key={spec.name} className={cx("border-t border-line", changed && "bg-accent-soft/50")}>
                      <td className="px-3 py-2">
                        <div className="font-mono text-xs font-medium text-text">{spec.name}</div>
                        <div className="text-xs text-muted">{humanize(spec.name)}</div>
                      </td>
                      <td className="px-2 py-2">
                        {editable ? (
                          <Input
                            type="number"
                            aria-label={`${spec.name} value`}
                            min={spec.minimum}
                            max={spec.maximum}
                            step={step}
                            value={draftValue ?? String(current ?? "")}
                            onChange={(e) => setDraft((d) => ({ ...d, [spec.name]: e.target.value }))}
                            className={cx("w-24 tabular-nums", bad && "border-rose-500")}
                            aria-invalid={bad || undefined}
                          />
                        ) : (
                          <span className="font-semibold tabular-nums text-text">{String(current ?? "–")}</span>
                        )}
                      </td>
                      <td className="px-2 py-2 text-xs tabular-nums text-muted">
                        {spec.minimum} – {spec.maximum}
                      </td>
                      <td className="px-2 py-2 text-xs tabular-nums text-muted">{String(spec.default)}</td>
                      <td className="px-2 py-2">
                        <Badge tone={spec.applies === "ingest" ? "neutral" : "accent"}>{spec.applies}</Badge>
                        {spec.per_request ? <Badge tone="violet" className="ml-1">per request</Badge> : null}
                      </td>
                      <td className="px-3 py-2 text-xs text-muted">{spec.note}</td>
                    </tr>
                  );
                })}
              </tbody>
            </table>
          </div>
          <div className="mt-3 flex flex-wrap items-center gap-2">
            <span className="text-xs text-muted">
              Snapshot <Mono>{config.data.snapshot_id}</Mono>
            </span>
            {canWrite ? (
              <>
                <Input aria-label="Reason for the change" placeholder="Reason (audited)" value={reason} onChange={(e) => setReason(e.target.value)} className="ml-auto w-64 max-w-full" />
                <Button variant="ghost" size="sm" disabled={!changes.length} onClick={() => setDraft({})}>
                  Reset
                </Button>
                <Button variant="primary" size="sm" icon="check" busy={saving} disabled={!changes.length || invalid.length > 0} onClick={save}>
                  Save {changes.length || ""} change{changes.length === 1 ? "" : "s"}
                </Button>
              </>
            ) : (
              <span className="ml-auto text-xs text-muted">Editing needs config:write (operator or admin).</span>
            )}
          </div>
          {invalid.length ? <p className="mt-1 text-xs text-rose-700 dark:text-rose-300">Out of range: {invalid.map(([k]) => k).join(", ")}</p> : null}
        </>
      )}
    </>
  );
}

// --- flags -----------------------------------------------------------------------------------------------

const FLAG_NOTES: Record<string, string> = {
  lexical_rank: "BM25 lexical rank fused with vector and PageRank scores in hybrid retrieval.",
  path_retrieval: "Shortest-path evidence between resolved entities for multi-hop questions.",
  global_mode: "Community summaries answer corpus-wide (global) questions.",
  guard_semantic: "Semantic-similarity layer of the red-team guard.",
  answer_streaming: "Token-level streaming of the answer text.",
  feedback: "Thumbs up or down on answers, with a reason.",
  shadow_challenger: "Shadow-runs a challenger configuration on a sample of live traffic.",
  graph_promotion: "Promotion and rollback of graph versions behind the evaluation gate.",
  as_of_queries: "Point-in-time questions against the graph as of a date.",
  curation: "Curation queue for low-confidence triples, merges and contradictions.",
  ask_the_graph: "Plain language to read-only Cypher in the graph explorer.",
  chaos: "Fault injection for chaos drills (operators).",
  prometheus_metrics: "Prometheus metrics at /metrics.",
};

function FlagsTab() {
  const session = useSession();
  const canWrite = session.can("config:write");
  const flags = useApi(() => api.flags(), []);
  const [busy, setBusy] = useState<string | null>(null);
  const [reason, setReason] = useState("");

  const set = async (flag: string, value: boolean) => {
    setBusy(flag);
    try {
      await api.putFlags({ [flag]: value }, reason.trim() || "changed from the console");
      toast(`${humanize(flag)} ${value ? "on" : "off"}`, "ok");
      flags.reload();
      session.refreshInfo();
    } catch (error) {
      toast(describeError(error), "bad");
    } finally {
      setBusy(null);
    }
  };

  return (
    <>
      <TabIntro
        title="Feature flags"
        actions={canWrite ? <Input aria-label="Reason for flag changes" placeholder="Reason (audited)" value={reason} onChange={(e) => setReason(e.target.value)} className="w-60" /> : null}
      >
        Off-by-default features ship dark and are switched on here. Each change is recorded in the config history and the audit
        log.
      </TabIntro>
      {flags.error ? (
        <ErrorState error={flags.error} what="feature flags" onRetry={flags.reload} />
      ) : !flags.data ? (
        <Loading />
      ) : (
        <div className="grid grid-cols-1 gap-3 sm:grid-cols-2 xl:grid-cols-3">
          {flags.data.known.map((flag) => (
            <div key={flag} className="rounded-xl border border-line p-3">
              <Toggle
                checked={!!flags.data?.values[flag]}
                disabled={!canWrite || busy === flag}
                onChange={(v) => set(flag, v)}
                label={humanize(flag)}
                description={FLAG_NOTES[flag] ?? flag}
              />
            </div>
          ))}
        </div>
      )}
      {!canWrite ? <p className="mt-3 text-xs text-muted">Changing flags needs config:write (operator or admin).</p> : null}
    </>
  );
}

// --- config history --------------------------------------------------------------------------------------

function renderChange(value: unknown): string {
  if (value && typeof value === "object" && "from" in value && "to" in value) {
    const v = value as { from: unknown; to: unknown };
    return `${String(v.from)} → ${String(v.to)}`;
  }
  return String(value);
}

function HistoryTab() {
  const history = useApi(() => api.configHistory(), []);
  const entries = [...(history.data?.history ?? [])].reverse();
  return (
    <>
      <TabIntro title="Config history">Every hyperparameter and flag change, who made it, and why. Newest first.</TabIntro>
      {history.error ? (
        <ErrorState error={history.error} what="config history" onRetry={history.reload} />
      ) : !history.data ? (
        <Loading />
      ) : entries.length === 0 ? (
        <Empty icon="history" title="No changes yet" />
      ) : (
        <ol className="relative space-y-3 border-l border-line pl-5">
          {entries.map((e, i) => (
            <li key={i} className="relative">
              <span className="absolute top-1.5 -left-[25px] h-2.5 w-2.5 rounded-full border-2 border-surface bg-accent" />
              <div className="flex flex-wrap items-center gap-2 text-xs text-muted">
                <Badge tone={e.kind === "flags" ? "violet" : "accent"}>{e.kind}</Badge>
                <span>{formatDateTime(e.at)}</span>
                <span>by {e.by}</span>
                {e.snapshot_id ? <Mono>{e.snapshot_id}</Mono> : null}
              </div>
              <ul className="mt-1 flex flex-wrap gap-1.5">
                {Object.entries(e.changed).map(([k, v]) => (
                  <li key={k} className="rounded-md bg-surface-2 px-2 py-0.5 font-mono text-xs text-text">
                    {k}: {renderChange(v)}
                  </li>
                ))}
                {Object.keys(e.changed).length === 0 ? <li className="text-xs text-subtle">no effective change</li> : null}
              </ul>
              {e.reason ? <p className="mt-1 text-xs text-muted">“{e.reason}”</p> : null}
            </li>
          ))}
        </ol>
      )}
    </>
  );
}

// --- audit -----------------------------------------------------------------------------------------------

function AuditTab() {
  const session = useSession();
  const canAudit = session.can("audit:read");
  const audit = useApi(() => api.audit(500), [], { enabled: canAudit });
  const [query, setQuery] = useState("");
  const [open, setOpen] = useState<number | null>(null);
  const [exporting, setExporting] = useState(false);
  const entries: AuditEntry[] = useMemo(() => [...(audit.data?.entries ?? [])].reverse(), [audit.data]);
  const shown = entries.filter((e) => !query || `${e.action} ${e.target} ${e.actor} ${e.role} ${e.outcome}`.toLowerCase().includes(query.toLowerCase()));
  const verification = audit.data?.verification;

  const exportFhir = async () => {
    setExporting(true);
    try {
      const response = await api.auditExportFhir();
      const blob = await response.blob();
      downloadBlob(`hcgraph-audit-fhir-${new Date().toISOString().slice(0, 10)}.json`, blob);
      toast("FHIR AuditEvent bundle downloaded", "ok");
    } catch (error) {
      if (isApiError(error) && error.unavailable) toast("FHIR export is not available on this server yet", "info");
      else toast(describeError(error), "bad");
    } finally {
      setExporting(false);
    }
  };

  return (
    <>
      <TabIntro
        title="Audit log"
        actions={
          canAudit ? (
            <>
              <Button size="sm" icon="download" busy={exporting} onClick={exportFhir}>
                FHIR AuditEvent export
              </Button>
              <Button size="sm" variant="ghost" icon="download" disabled={!entries.length} onClick={() => downloadText(`hcgraph-audit-${new Date().toISOString().slice(0, 10)}.json`, JSON.stringify(audit.data, null, 2), "application/json")}>
                JSON
              </Button>
            </>
          ) : null
        }
      >
        Append-only and hash-chained: each entry carries the hash of the one before, so any edit breaks the chain. Queries are
        recorded by ID and hash, never by text.
      </TabIntro>
      {!canAudit ? (
        <Locked scope="audit:read" roles="an auditor, operator or admin" />
      ) : audit.error ? (
        <ErrorState error={audit.error} what="the audit log" onRetry={audit.reload} />
      ) : !audit.data ? (
        <Loading />
      ) : (
        <>
          {verification ? (
            <div
              className={cx(
                "mb-3 flex items-center gap-2 rounded-lg p-2.5 text-sm",
                verification.ok ? "bg-emerald-50 text-emerald-900 dark:bg-emerald-950/60 dark:text-emerald-100" : "bg-rose-50 text-rose-900 dark:bg-rose-950/60 dark:text-rose-100",
              )}
              role="status"
            >
              <Icon name={verification.ok ? "check" : "alert"} size={15} />
              {verification.ok
                ? `Hash chain verified across ${formatInt(verification.entries)} entries.`
                : `Hash chain broken at entry ${verification.broken_at}: ${verification.reason}`}
            </div>
          ) : null}
          <div className="mb-2 flex items-center gap-2">
            <Input aria-label="Filter audit entries" placeholder="Filter by action, target, actor…" value={query} onChange={(e) => setQuery(e.target.value)} className="w-72 max-w-full" />
            <span className="text-xs text-muted">
              {shown.length} of {entries.length}
            </span>
          </div>
          <div className="max-h-[32rem] overflow-auto rounded-xl border border-line">
            <table className="w-full min-w-[760px] text-sm">
              <thead className="sticky top-0 bg-surface-2 text-left text-xs text-muted">
                <tr>
                  <th className="px-3 py-2 font-medium">#</th>
                  <th className="px-2 py-2 font-medium">Time</th>
                  <th className="px-2 py-2 font-medium">Actor</th>
                  <th className="px-2 py-2 font-medium">Action</th>
                  <th className="px-2 py-2 font-medium">Target</th>
                  <th className="px-2 py-2 font-medium">Outcome</th>
                  <th className="px-3 py-2 font-medium">Hash</th>
                </tr>
              </thead>
              <tbody>
                {shown.map((e) => (
                  <FragmentRow key={e.seq} entry={e} open={open === e.seq} onToggle={() => setOpen(open === e.seq ? null : e.seq)} />
                ))}
              </tbody>
            </table>
            {shown.length === 0 ? <Empty title="No entries match" className="py-6" /> : null}
          </div>
        </>
      )}
    </>
  );
}

function FragmentRow({ entry: e, open, onToggle }: { entry: AuditEntry; open: boolean; onToggle: () => void }) {
  return (
    <>
      <tr className="cursor-pointer border-t border-line hover:bg-surface-2" onClick={onToggle}>
        <td className="px-3 py-1.5 tabular-nums text-subtle">
          <button type="button" aria-expanded={open} onClick={onToggle} className="hover:text-text">
            {e.seq}
          </button>
        </td>
        <td className="px-2 py-1.5 text-xs whitespace-nowrap text-muted">{formatDateTime(e.timestamp).slice(5, 19)}</td>
        <td className="px-2 py-1.5 text-xs">
          <div className="text-text">{e.role}</div>
          <div className="font-mono text-subtle">{e.actor}</div>
        </td>
        <td className="px-2 py-1.5 font-mono text-xs text-text">{e.action}</td>
        <td className="max-w-[14rem] truncate px-2 py-1.5 font-mono text-xs text-muted" title={e.target}>
          {e.target}
        </td>
        <td className="px-2 py-1.5">
          <Badge tone={e.outcome === "ok" ? "ok" : e.outcome === "denied" ? "bad" : "warn"}>{e.outcome}</Badge>
        </td>
        <td className="px-3 py-1.5 font-mono text-[11px] text-subtle">{e.entry_hash.slice(0, 10)}…</td>
      </tr>
      {open ? (
        <tr className="bg-surface-2/60">
          <td colSpan={7} className="px-3 py-2">
            <dl className="grid grid-cols-[auto_1fr] gap-x-3 gap-y-0.5 font-mono text-[11px]">
              <dt className="text-muted">tenant</dt>
              <dd className="text-text">{e.hospital_tenant_id}</dd>
              {Object.entries(e.detail).map(([k, v]) => (
                <div key={k} className="contents">
                  <dt className="text-muted">{k}</dt>
                  <dd className="break-all text-text">{typeof v === "object" ? JSON.stringify(v) : String(v)}</dd>
                </div>
              ))}
              {Object.entries(e.versions).map(([k, v]) => (
                <div key={k} className="contents">
                  <dt className="text-muted">{k}</dt>
                  <dd className="text-text">{v}</dd>
                </div>
              ))}
              <dt className="text-muted">prev_hash</dt>
              <dd className="break-all text-text">{e.prev_hash}</dd>
              <dt className="text-muted">entry_hash</dt>
              <dd className="break-all text-text">{e.entry_hash}</dd>
            </dl>
          </td>
        </tr>
      ) : null}
    </>
  );
}

// --- reports ---------------------------------------------------------------------------------------------

function ReportsTab() {
  const session = useSession();
  const allowed = session.can("telemetry:read") || session.can("curation:write");
  return (
    <>
      <TabIntro title="Gap and drift reports">
        Gaps: questions the graph could not answer and the entities or documents they point to. Drift: how answers, retrieval and
        the graph moved since the last baseline.
      </TabIntro>
      {!allowed ? (
        <Locked scope="telemetry:read" roles="a curator, auditor, operator or admin" />
      ) : (
        <div className="grid grid-cols-1 gap-4 lg:grid-cols-2">
          <ReportCard title="Knowledge gaps" icon="search" fetcher={api.reportGaps} />
          <ReportCard title="Drift" icon="activity" fetcher={api.reportDrift} />
        </div>
      )}
    </>
  );
}

function ReportCard({ title, icon, fetcher }: { title: string; icon: IconName; fetcher: () => Promise<SectionReport> }) {
  const report = useApi(fetcher, []);
  const data = report.data as SectionReport | string | null;
  return (
    <Card>
      <CardHeader title={title} icon={icon} subtitle={data && typeof data === "object" && data.generated_at ? `Generated ${formatAgo(data.generated_at)}` : undefined} />
      <div className="p-4">
        {report.error ? (
          <ErrorState error={report.error} what={title.toLowerCase()} onRetry={report.reload} />
        ) : !data ? (
          <Loading />
        ) : typeof data === "string" ? (
          <Markdown>{data}</Markdown>
        ) : (data.sections ?? []).length === 0 ? (
          <Empty title="Nothing to report" />
        ) : (
          <div className="space-y-4">
            {data.sections.map((s: ReportSection) => (
              <div key={s.title}>
                <SectionTitle>{s.title}</SectionTitle>
                {s.items.length === 0 ? (
                  <p className="text-xs text-subtle">none</p>
                ) : (
                  <ul className="space-y-1 text-sm">
                    {s.items.map((item, i) => (
                      <li key={i} className="rounded-md bg-surface-2 px-2 py-1 text-text">
                        {typeof item === "string" ? (
                          item
                        ) : (
                          <span className="flex flex-wrap gap-x-3 gap-y-0.5 text-xs">
                            {Object.entries(item).map(([k, v]) => (
                              <span key={k}>
                                <span className="text-muted">{humanize(k)}:</span> {typeof v === "object" ? JSON.stringify(v) : String(v)}
                              </span>
                            ))}
                          </span>
                        )}
                      </li>
                    ))}
                  </ul>
                )}
              </div>
            ))}
          </div>
        )}
      </div>
    </Card>
  );
}
