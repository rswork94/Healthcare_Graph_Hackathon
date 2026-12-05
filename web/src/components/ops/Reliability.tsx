/**
 * Operations layer (M11): dependency breakers, SLO burn rates, remediation that needs approval,
 * the incident lifecycle, tenant budgets and security limits. Used by the Operations and Admin screens.
 */
import { useEffect, useState } from "react";
import { describeError } from "../../api/client";
import { api } from "../../api/endpoints";
import type { DependencyStatus, IncidentLifecycle, Remediation, RemediationAction } from "../../api/types";
import type { Tone } from "../../lib/colors";
import { formatAgo, formatInt, formatMs, formatRatio, formatUsd, humanize, middleTruncate } from "../../lib/format";
import { useSession } from "../../state/session";
import { toast } from "../../state/store";
import { useApi } from "../../state/useApi";
import { Badge, Button, Card, CardHeader, Empty, ErrorState, Input, KeyValue, Loading, Meter, Mono, SectionTitle, Select, Stat } from "../ui";

function breakerStateTone(state: string): Tone {
  if (state === "closed") return "ok";
  if (state === "half_open") return "warn";
  if (state === "open") return "bad";
  return "neutral";
}

async function act(what: string, run: () => Promise<unknown>, after?: () => void): Promise<void> {
  try {
    await run();
    toast(what, "ok");
    after?.();
  } catch (error) {
    toast(describeError(error), "bad");
  }
}

// --- dependencies ------------------------------------------------------------------------------------

export function DependencyBoard() {
  const session = useSession();
  const deps = useApi(() => api.dependencies(), [], { poll: 4000 });
  const [busy, setBusy] = useState<string | null>(null);
  const operate = session.can("sre:operate");
  const run = (name: string, label: string, call: () => Promise<unknown>) => {
    setBusy(name);
    void act(label, call, deps.reload).finally(() => setBusy(null));
  };
  const d = deps.data;
  const rows: DependencyStatus[] = d ? Object.values(d.dependencies) : [];
  return (
    <Card>
      <CardHeader
        title="Dependencies, breakers and load shedding"
        subtitle="One circuit breaker, worker pool and timeout per dependency, each with a fallback that keeps answers cited"
        icon="gauge"
        actions={
          operate ? (
            <>
              <Button size="xs" icon="refresh" busy={busy === "warmup"} onClick={() => run("warmup", "Cache warm-up started", () => api.warmup())}>
                Warm up
              </Button>
              {d && !d.readiness.checks.not_draining ? (
                <Button size="xs" icon="play" busy={busy === "resume"} onClick={() => run("resume", "Accepting traffic again", () => api.resume())}>
                  Resume
                </Button>
              ) : (
                <Button size="xs" icon="pause" busy={busy === "drain"} onClick={() => run("drain", "Draining: /readyz now reports not ready", () => api.drain(5))}>
                  Drain
                </Button>
              )}
            </>
          ) : null
        }
      />
      {deps.error && !d ? (
        <ErrorState error={deps.error} what="the dependencies" onRetry={deps.reload} />
      ) : !d ? (
        <Loading />
      ) : (
        <div className="space-y-4 p-4">
          <div className="grid grid-cols-2 gap-2 md:grid-cols-4">
            <Stat
              label="Readiness"
              value={d.readiness.ready ? "ready" : "not ready"}
              tone={d.readiness.ready ? "ok" : "bad"}
              hint={`cache warm-up ${d.readiness.cache_warmup}`}
            />
            <Stat
              label="In flight / capacity"
              value={`${formatInt(d.shedder.in_flight)} / ${formatInt(d.shedder.capacity)}`}
              hint={`peak ${formatInt(d.shedder.peak)}`}
            />
            <Stat
              label="Shed (503)"
              value={formatInt(Object.values(d.shedder.shed).reduce((a, b) => a + b, 0))}
              tone={Object.values(d.shedder.shed).some((n) => n > 0) ? "warn" : "ok"}
              hint={Object.entries(d.shedder.limits)
                .map(([p, n]) => `${p} ≤ ${formatInt(n)}`)
                .join(" · ")}
            />
            <Stat
              label="Single-flight"
              value={`${formatInt(d.singleflight.joined)} joined`}
              hint={`${formatInt(d.singleflight.leaders)} leaders; identical misses share one model call`}
            />
          </div>
          <div className="flex flex-wrap gap-1.5">
            {Object.entries(d.readiness.checks).map(([check, ok]) => (
              <Badge key={check} tone={ok ? "ok" : "bad"} dot>
                {humanize(check)}
              </Badge>
            ))}
          </div>
          <div className="overflow-x-auto">
            <table className="w-full min-w-[720px] text-sm">
              <thead className="bg-surface-2 text-left text-xs text-muted">
                <tr>
                  <th className="px-3 py-2 font-medium">Dependency</th>
                  <th className="px-2 py-2 font-medium">Breaker</th>
                  <th className="px-2 py-2 text-right font-medium">Calls</th>
                  <th className="px-2 py-2 text-right font-medium">Failures</th>
                  <th className="px-2 py-2 text-right font-medium">Timeouts</th>
                  <th className="px-2 py-2 text-right font-medium">Fallbacks</th>
                  <th className="px-2 py-2 text-right font-medium">Pool in use</th>
                  <th className="px-3 py-2 text-right font-medium">Mean latency</th>
                </tr>
              </thead>
              <tbody>
                {rows.map((r) => (
                  <tr key={r.name} className="border-t border-line align-top">
                    <td className="px-3 py-1.5">
                      <Mono>{r.name}</Mono>
                      <div className="text-xs text-subtle">timeout {r.timeout_s === null ? "none" : `${r.timeout_s} s`}</div>
                    </td>
                    <td className="px-2 py-1.5">
                      <Badge tone={breakerStateTone(r.breaker.state)} dot title={r.breaker.last_error || undefined}>
                        {r.breaker.state.replace("_", " ")}
                      </Badge>
                      {r.breaker.state !== "closed" && r.breaker.retry_in_s > 0 ? (
                        <div className="text-xs text-subtle">trial in {r.breaker.retry_in_s.toFixed(0)} s</div>
                      ) : null}
                      {r.breaker.opened_total ? <div className="text-xs text-subtle">opened {r.breaker.opened_total}×</div> : null}
                    </td>
                    <td className="px-2 py-1.5 text-right tabular-nums">{formatInt(r.calls)}</td>
                    <td className="px-2 py-1.5 text-right tabular-nums">{formatInt(r.failures)}</td>
                    <td className="px-2 py-1.5 text-right tabular-nums">{formatInt(r.timeouts)}</td>
                    <td className="px-2 py-1.5 text-right tabular-nums">{formatInt(r.fallbacks)}</td>
                    <td className="px-2 py-1.5 text-right tabular-nums">
                      {r.pool.in_use}/{r.pool.max_concurrent}
                      <div className="text-xs text-subtle">peak {r.pool.peak}</div>
                    </td>
                    <td className="px-3 py-1.5 text-right tabular-nums">{formatMs(r.mean_latency_ms)}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
          <p className="text-xs text-subtle">
            MCP: {formatInt(d.mcp.calls)} calls, {formatInt(d.mcp.retries)} retries, {formatInt(d.mcp.direct)} served by the direct fallback.
            Alert webhook: {d.webhook.enabled ? `on (${d.webhook.signed ? "HMAC-signed" : "unsigned"}), ${d.webhook.sent} sent` : "off (set HCGRAPH_ALERT_WEBHOOK_URL)"}.
          </p>
        </div>
      )}
    </Card>
  );
}

// --- SLOs ------------------------------------------------------------------------------------------------

export function SloBoard() {
  const slo = useApi(() => api.slo(), [], { poll: 10_000 });
  const report = slo.data;
  return (
    <Card>
      <CardHeader
        title="SLOs and error-budget burn"
        subtitle="Multi-window burn-rate alerts (page at 14.4× over 1 h and 6× over 6 h; ticket at 3× and 1×) are raised to the SRE agent"
        icon="target"
        actions={
          report?.firing.length ? (
            <Badge tone="bad" dot>
              {report.firing.length} burning
            </Badge>
          ) : report ? (
            <Badge tone="ok">within budget</Badge>
          ) : null
        }
      />
      {slo.error && !report ? (
        <ErrorState error={slo.error} what="the SLOs" onRetry={slo.reload} />
      ) : !report ? (
        <Loading />
      ) : (
        <div className="grid grid-cols-1 gap-3 p-4 md:grid-cols-3">
          {Object.entries(report.slos).map(([name, s]) => {
            const budget = s.error_budget_remaining ?? 1;
            return (
              <div key={name} className="rounded-lg border border-line p-3">
                <div className="flex items-baseline justify-between">
                  <span className="text-sm font-semibold text-text">{humanize(name)}</span>
                  <span className="text-xs text-muted">objective {formatRatio(s.objective, 1)}</span>
                </div>
                <p className="mt-0.5 text-xs text-subtle">{s.description}</p>
                <div className="mt-2 flex items-baseline justify-between text-xs">
                  <span className="text-muted">SLI</span>
                  <span className="tabular-nums text-text">
                    {s.sli === null ? "no events" : formatRatio(s.sli, 2)} · {formatInt(s.good)}/{formatInt(s.total)}
                  </span>
                </div>
                <div className="mt-1 flex items-baseline justify-between text-xs">
                  <span className="text-muted">Error budget left</span>
                  <span className="tabular-nums text-text">{formatRatio(budget, 0)}</span>
                </div>
                <Meter value={Math.max(0, budget)} tone={budget > 0.5 ? "ok" : budget > 0 ? "warn" : "bad"} label={`${name} error budget`} />
                <div className="mt-2 space-y-0.5">
                  {Object.entries(s.burn_rates).map(([window, b]) => {
                    const burning = b.long >= b.factor && b.short >= b.factor;
                    return (
                      <div key={window} className="flex justify-between text-xs">
                        <span className="text-muted">
                          {window} <span className="text-subtle">({b.severity} ≥ {b.factor}×)</span>
                        </span>
                        <span className={burning ? "font-semibold text-rose-600" : "tabular-nums text-text"}>
                          {b.long.toFixed(2)}× / {b.short.toFixed(2)}×
                        </span>
                      </div>
                    );
                  })}
                </div>
              </div>
            );
          })}
          {report.firing.length ? (
            <div className="md:col-span-3">
              <SectionTitle>Firing</SectionTitle>
              <ul className="space-y-1 text-sm">
                {report.firing.map((f, i) => (
                  <li key={`${f.slo}-${f.window}-${i}`} className="flex items-center gap-2">
                    <Badge tone={f.severity === "page" ? "bad" : "warn"}>{f.severity}</Badge>
                    <span className="text-text">{f.message}</span>
                  </li>
                ))}
              </ul>
            </div>
          ) : null}
        </div>
      )}
    </Card>
  );
}

// --- remediation ----------------------------------------------------------------------------------------

const ACTIONS: { value: RemediationAction; label: string; detail: string }[] = [
  { value: "flush_cache", label: "Flush a tenant's caches", detail: "Retires cached answers and subgraphs (a new cache epoch); embeddings are kept." },
  { value: "rollback_graph", label: "Roll back or reload the graph", detail: "Moves the tenant back to its previous graph version, or reloads the stored graph." },
  { value: "change_routing", label: "Pin the model routing", detail: "Pins the ladder to the fallback model or to extractive answers for a while." },
];

function remediationTone(status: string): Tone {
  if (status === "executed") return "ok";
  if (status === "proposed") return "warn";
  if (status === "failed") return "bad";
  return "neutral";
}

export function Remediations({ incidentId }: { incidentId?: string | null } = {}) {
  const session = useSession();
  const operate = session.can("sre:operate");
  const list = useApi(() => api.remediations(), [], { poll: 5000 });
  const [action, setAction] = useState<RemediationAction>("flush_cache");
  const [tenant, setTenant] = useState("hosp_alpha");
  const [mode, setMode] = useState<"fallback" | "extractive">("fallback");
  const [rationale, setRationale] = useState("");
  const [notes, setNotes] = useState<Record<string, string>>({});
  const [busy, setBusy] = useState<string | null>(null);
  const items = (list.data?.remediations ?? []).filter((r) => !incidentId || r.incident_id === incidentId);

  const propose = () => {
    const params = action === "change_routing" ? { mode, duration_s: 900 } : { tenant: tenant || null };
    setBusy("propose");
    void act(
      "Proposed: another operator must approve it",
      () => api.proposeRemediation(action, params, rationale, incidentId),
      () => {
        setRationale("");
        list.reload();
      },
    ).finally(() => setBusy(null));
  };
  const decide = (r: Remediation, approve: boolean) => {
    const note = notes[r.proposal_id] ?? "";
    setBusy(r.proposal_id);
    void act(
      approve ? "Approved and executed" : "Rejected",
      () => (approve ? api.approveRemediation(r.proposal_id, note) : api.rejectRemediation(r.proposal_id, note)),
      list.reload,
    ).finally(() => setBusy(null));
  };

  return (
    <Card>
      <CardHeader
        title="Remediation"
        subtitle="The agent and operators propose; every proposal is a dry run until a different operator approves it"
        icon="shield"
        actions={items.some((r) => r.status === "proposed") ? <Badge tone="warn" dot>awaiting approval</Badge> : null}
      />
      <div className="space-y-4 p-4">
        {operate ? (
          <div className="grid grid-cols-1 gap-2 rounded-lg border border-line p-3 md:grid-cols-[14rem_10rem_minmax(0,1fr)_auto]">
            <Select aria-label="Remediation action" value={action} onChange={(e) => setAction(e.target.value as RemediationAction)}>
              {ACTIONS.map((a) => (
                <option key={a.value} value={a.value}>
                  {a.label}
                </option>
              ))}
            </Select>
            {action === "change_routing" ? (
              <Select aria-label="Routing mode" value={mode} onChange={(e) => setMode(e.target.value as "fallback" | "extractive")}>
                <option value="fallback">fallback model</option>
                <option value="extractive">extractive only</option>
              </Select>
            ) : (
              <Input aria-label="Tenant" value={tenant} onChange={(e) => setTenant(e.target.value)} placeholder="tenant" />
            )}
            <Input aria-label="Rationale" value={rationale} onChange={(e) => setRationale(e.target.value)} placeholder="Why (at least 3 characters)" />
            <Button variant="primary" icon="plus" busy={busy === "propose"} disabled={rationale.trim().length < 3} onClick={propose}>
              Propose
            </Button>
            <p className="text-xs text-subtle md:col-span-4">{ACTIONS.find((a) => a.value === action)?.detail}</p>
          </div>
        ) : null}
        {list.error && !list.data ? (
          <ErrorState error={list.error} what="remediations" onRetry={list.reload} compact />
        ) : !list.data ? (
          <Loading />
        ) : items.length === 0 ? (
          <Empty icon="check" title="No remediation proposed">
            The RCA agent proposes one when an incident needs it; operators can propose one above.
          </Empty>
        ) : (
          <ul className="space-y-2">
            {items.map((r) => (
              <li key={r.proposal_id} className="rounded-lg border border-line p-3 text-sm">
                <div className="flex flex-wrap items-center gap-2">
                  <Badge tone={remediationTone(r.status)} dot>
                    {r.status}
                  </Badge>
                  <span className="font-medium text-text">{humanize(r.action)}</span>
                  <Mono className="text-xs">{JSON.stringify(r.params)}</Mono>
                  <span className="ml-auto text-xs text-subtle">
                    {middleTruncate(r.proposal_id, 18)} · by {r.proposed_by} · {formatAgo(r.proposed_at)}
                  </span>
                </div>
                <p className="mt-1 text-muted">{r.rationale}</p>
                {typeof r.dry_run.effect === "string" ? <p className="mt-1 text-xs text-subtle">Dry run: {r.dry_run.effect}</p> : null}
                {r.decided_by ? (
                  <p className="mt-1 text-xs text-subtle">
                    {r.status} by {r.decided_by}
                    {r.note ? `: ${r.note}` : ""}
                  </p>
                ) : null}
                {r.status === "proposed" && operate ? (
                  <div className="mt-2 flex flex-wrap items-center gap-2">
                    <Input
                      aria-label="Decision note"
                      className="max-w-xs"
                      value={notes[r.proposal_id] ?? ""}
                      onChange={(e) => setNotes((n) => ({ ...n, [r.proposal_id]: e.target.value }))}
                      placeholder="Note (optional)"
                    />
                    <Button size="xs" variant="primary" icon="check" busy={busy === r.proposal_id} onClick={() => decide(r, true)}>
                      Approve and run
                    </Button>
                    <Button size="xs" icon="x" disabled={busy === r.proposal_id} onClick={() => decide(r, false)}>
                      Reject
                    </Button>
                    {r.proposed_by === session.whoami?.key_id ? (
                      <span className="text-xs text-subtle">You proposed this; a second operator must approve it.</span>
                    ) : null}
                  </div>
                ) : null}
              </li>
            ))}
          </ul>
        )}
      </div>
    </Card>
  );
}

// --- incident lifecycle ------------------------------------------------------------------------------

const NEXT: Record<string, { to: "mitigated" | "resolved" | "reviewed" | "open"; label: string; needsNote?: boolean }[]> = {
  open: [{ to: "mitigated", label: "Mark mitigated" }],
  mitigated: [
    { to: "resolved", label: "Resolve (needs verified recovery)" },
    { to: "open", label: "Reopen" },
  ],
  resolved: [{ to: "reviewed", label: "Close with review note", needsNote: true }],
  reviewed: [],
};

export function IncidentLifecyclePanel({ incidentId, onChanged }: { incidentId: string; onChanged?: () => void }) {
  const session = useSession();
  const [data, setData] = useState<IncidentLifecycle | null>(null);
  const [error, setError] = useState<unknown>(null);
  const [note, setNote] = useState("");
  const [busy, setBusy] = useState(false);
  const [tick, setTick] = useState(0);
  useEffect(() => {
    let cancelled = false;
    api
      .incidentLifecycle(incidentId)
      .then((value) => !cancelled && setData(value))
      .catch((e) => !cancelled && setError(e));
    return () => {
      cancelled = true;
    };
  }, [incidentId, tick]);
  if (error && !data) return <ErrorState error={error} what="the incident lifecycle" compact />;
  if (!data) return <Loading label="Loading the lifecycle…" />;
  const checks = Object.entries(data.recovery_checks ?? {}).filter(
    (entry): entry is [string, { value: unknown; ok: boolean; target?: unknown }] => typeof entry[1] === "object" && entry[1] !== null,
  );
  const move = (to: "mitigated" | "resolved" | "reviewed" | "open") => {
    setBusy(true);
    void act(`Incident ${to}`, () => api.incidentTransition(incidentId, to, note), () => {
      setNote("");
      setTick((t) => t + 1);
      onChanged?.();
    }).finally(() => {
      setBusy(false);
      setTick((t) => t + 1);
    });
  };
  return (
    <div className="space-y-3">
      <ol className="space-y-1.5 border-l border-line pl-3">
        {data.history.map((e, i) => (
          <li key={i} className="text-sm">
            <span className="font-medium text-text">{e.from ? `${e.from} → ${e.to}` : e.to}</span>{" "}
            <span className="text-xs text-subtle">
              {formatAgo(e.at)} by {e.actor}
            </span>
            {e.note ? <div className="text-xs text-muted">{e.note}</div> : null}
          </li>
        ))}
      </ol>
      {checks.length ? (
        <div>
          <SectionTitle>Recovery checks {data.recovery_checks?.verified ? "(verified)" : "(not yet verified)"}</SectionTitle>
          <KeyValue
            rows={checks.map(([name, c]) => [
              humanize(name),
              <span key={name} className={c.ok ? "text-emerald-600" : "text-rose-600"}>
                {String(c.value)}
                {c.target !== undefined ? ` (target ${String(c.target)})` : ""} {c.ok ? "ok" : "not yet"}
              </span>,
            ])}
          />
        </div>
      ) : null}
      {session.can("sre:operate") && NEXT[data.status]?.length ? (
        <div className="flex flex-wrap items-center gap-2">
          <Input aria-label="Transition note" className="max-w-xs" value={note} onChange={(e) => setNote(e.target.value)} placeholder="Note" />
          {NEXT[data.status]?.map((n) => (
            <Button key={n.to} size="xs" busy={busy} disabled={n.needsNote && !note.trim()} onClick={() => move(n.to)}>
              {n.label}
            </Button>
          ))}
        </div>
      ) : null}
    </div>
  );
}

// --- tenants and security (Admin) --------------------------------------------------------------------

export function TenantsAndLimits() {
  const session = useSession();
  const usage = useApi(() => api.tenantUsage(7), [], { poll: 15_000, enabled: session.can("telemetry:read") });
  const limits = useApi(() => api.securityLimits(), [], { poll: 15_000, enabled: session.can("sre:operate") });
  const totals = new Map<string, { requests: number; llm_calls: number; tokens: number; usd: number }>();
  for (const day of Object.values(usage.data?.usage ?? {})) {
    for (const [tenant, u] of Object.entries(day)) {
      const t = totals.get(tenant) ?? { requests: 0, llm_calls: 0, tokens: 0, usd: 0 };
      t.requests += u.requests;
      t.llm_calls += u.llm_calls;
      t.tokens += u.input_tokens + u.output_tokens;
      t.usd += u.usd;
      totals.set(tenant, t);
    }
  }
  return (
    <div className="space-y-6">
      <section>
        <SectionTitle>Tenants today: budgets, rate limits and quotas</SectionTitle>
        {!session.can("telemetry:read") ? (
          <p className="text-sm text-muted">Needs the telemetry:read scope.</p>
        ) : usage.error && !usage.data ? (
          <ErrorState error={usage.error} what="tenant usage" onRetry={usage.reload} compact />
        ) : !usage.data ? (
          <Loading />
        ) : Object.keys(usage.data.today).length === 0 ? (
          <Empty icon="user" title="No tenant traffic yet">
            Ask a question in the Query console to see metering here.
          </Empty>
        ) : (
          <div className="overflow-x-auto">
            <table className="w-full min-w-[720px] text-sm">
              <thead className="bg-surface-2 text-left text-xs text-muted">
                <tr>
                  <th className="px-3 py-2 font-medium">Tenant</th>
                  <th className="px-2 py-2 font-medium">Spend today vs budget</th>
                  <th className="px-2 py-2 text-right font-medium">Rate limit</th>
                  <th className="px-2 py-2 text-right font-medium">Daily quota</th>
                  <th className="px-2 py-2 text-right font-medium">7-day requests</th>
                  <th className="px-2 py-2 text-right font-medium">Model calls</th>
                  <th className="px-3 py-2 text-right font-medium">Tokens</th>
                </tr>
              </thead>
              <tbody>
                {Object.entries(usage.data.today).map(([tenant, t]) => {
                  const total = totals.get(tenant);
                  const share = t.budget_usd_per_day ? t.spent_today_usd / t.budget_usd_per_day : 0;
                  return (
                    <tr key={tenant} className="border-t border-line align-top">
                      <td className="px-3 py-1.5">
                        <Mono>{tenant}</Mono>
                        <div className="mt-0.5 flex gap-1">
                          <Badge tone={t.status === "active" ? "ok" : "warn"}>{t.status}</Badge>
                          {t.extractive_only ? <Badge tone="bad">budget spent: extractive only</Badge> : null}
                        </div>
                      </td>
                      <td className="px-2 py-1.5">
                        <div className="text-xs tabular-nums text-text">
                          {formatUsd(t.spent_today_usd)} of {formatUsd(t.budget_usd_per_day)}
                        </div>
                        <Meter value={share} tone={share < 0.8 ? "ok" : share < 1 ? "warn" : "bad"} label={`${tenant} budget used`} />
                      </td>
                      <td className="px-2 py-1.5 text-right tabular-nums">{formatInt(t.rate_limit_per_minute)}/min</td>
                      <td className="px-2 py-1.5 text-right tabular-nums">{formatInt(t.daily_request_quota)}</td>
                      <td className="px-2 py-1.5 text-right tabular-nums">{formatInt(total?.requests ?? 0)}</td>
                      <td className="px-2 py-1.5 text-right tabular-nums">{formatInt(total?.llm_calls ?? 0)}</td>
                      <td className="px-3 py-1.5 text-right tabular-nums">{formatInt(total?.tokens ?? 0)}</td>
                    </tr>
                  );
                })}
              </tbody>
            </table>
            <p className="mt-2 text-xs text-subtle">
              Load profile: <Mono>{usage.data.load_profile}</Mono>. Tenants are managed with <Mono>hcgraph tenant create|export|purge</Mono>.
            </p>
          </div>
        )}
      </section>
      <section>
        <SectionTitle>Security limits and flagged keys</SectionTitle>
        {!session.can("sre:operate") ? (
          <p className="text-sm text-muted">Needs the sre:operate scope (operator or admin).</p>
        ) : limits.error && !limits.data ? (
          <ErrorState error={limits.error} what="the security limits" onRetry={limits.reload} compact />
        ) : !limits.data ? (
          <Loading />
        ) : (
          <div className="space-y-3">
            <div className="grid grid-cols-2 gap-2 md:grid-cols-4">
              {Object.entries(limits.data.defaults).map(([k, v]) => (
                <Stat key={k} label={humanize(k)} value={k.includes("usd") ? formatUsd(v) : formatInt(v)} />
              ))}
            </div>
            <KeyValue
              rows={
                Object.keys(limits.data.refused).length
                  ? Object.entries(limits.data.refused).map(([scope, n]) => [`Refused: ${humanize(scope)}`, formatInt(n)])
                  : [["Refused requests", "none"]]
              }
            />
            {limits.data.flagged_keys.length === 0 ? (
              <p className="text-sm text-muted">No key is flagged. A key whose requests the guard keeps blocking is flagged and throttled.</p>
            ) : (
              <ul className="space-y-1.5">
                {limits.data.flagged_keys.map((k) => (
                  <li key={k.key_id} className="flex flex-wrap items-center gap-2 rounded-lg border border-line px-3 py-2 text-sm">
                    <Mono>{k.key_id}</Mono>
                    {k.throttled ? <Badge tone="bad">throttled</Badge> : <Badge tone="warn">flagged</Badge>}
                    <span className="text-xs text-muted">
                      {k.times_flagged}× · {Object.entries(k.categories).map(([c, n]) => `${humanize(c)} ${n}`).join(", ")}
                    </span>
                    <Button size="xs" className="ml-auto" onClick={() => void act(`Flag on ${k.key_id} cleared`, () => api.clearFlag(k.key_id), limits.reload)}>
                      Clear flag
                    </Button>
                  </li>
                ))}
              </ul>
            )}
          </div>
        )}
      </section>
    </div>
  );
}
