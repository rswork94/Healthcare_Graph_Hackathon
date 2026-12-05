/** "Why this answer?": seeds, hop radius and expansions, edges kept vs pruned, loops, caches, verification. */
import { useEffect, useState } from "react";
import { api } from "../../api/endpoints";
import type { QueryResponse, TraceDetail, TraceEvent } from "../../api/types";
import { entityColor, typeFromId } from "../../lib/colors";
import { formatInt, formatMs, formatRatio, humanize, relationLabel } from "../../lib/format";
import { nodeLabel } from "../../lib/evidence";
import { useSession } from "../../state/session";
import { Icon, type IconName } from "../Icon";
import { Badge, cx, ErrorState, Loading, Meter } from "../ui";
import { EntityPill } from "./sources";

function num(detail: Record<string, unknown> | undefined, key: string): number | null {
  const value = detail?.[key];
  return typeof value === "number" ? value : null;
}

function str(detail: Record<string, unknown> | undefined, key: string): string | null {
  const value = detail?.[key];
  return typeof value === "string" ? value : typeof value === "boolean" ? String(value) : null;
}

function Fact({ icon, title, children }: { icon: IconName; title: string; children: React.ReactNode }) {
  return (
    <div className="rounded-lg border border-line bg-surface p-3">
      <div className="mb-1.5 flex items-center gap-1.5 text-xs font-semibold text-muted uppercase">
        <Icon name={icon} size={13} /> {title}
      </div>
      <div className="text-sm text-text">{children}</div>
    </div>
  );
}

export function Waterfall({ events }: { events: TraceEvent[] }) {
  if (events.length === 0) return null;
  const end = Math.max(...events.map((e) => e.started_ms + e.duration_ms), 1);
  const slowest = Math.max(...events.map((e) => e.duration_ms), 0.001);
  return (
    <div className="space-y-1" role="list" aria-label="Time per graph node">
      {events.map((event, i) => {
        const left = (event.started_ms / end) * 100;
        const width = Math.max(0.6, (event.duration_ms / end) * 100);
        const heat = event.duration_ms / slowest;
        return (
          <div key={i} role="listitem" className="grid grid-cols-[8.5rem_1fr_4.5rem] items-center gap-2 text-xs">
            <span className="truncate text-muted" title={event.node}>
              {nodeLabel(event.node)}
            </span>
            <span className="relative h-3 rounded bg-surface-2">
              <span
                className={cx(
                  "absolute inset-y-0 rounded",
                  event.status !== "ok" ? "bg-rose-500" : heat > 0.6 ? "bg-amber-500" : "bg-accent",
                )}
                style={{ left: `${left}%`, width: `${width}%` }}
              />
            </span>
            <span className="text-right tabular-nums text-text">{formatMs(event.duration_ms)}</span>
          </div>
        );
      })}
    </div>
  );
}

export function WhyPanel({ response, events }: { response: QueryResponse; events: TraceEvent[] }) {
  const { can } = useSession();
  const [detail, setDetail] = useState<TraceDetail | null>(null);
  const [error, setError] = useState<unknown>(null);
  const [loading, setLoading] = useState(false);
  const allowed = can("telemetry:read");

  useEffect(() => {
    if (!allowed) return;
    let cancelled = false;
    setLoading(true);
    api
      .trace(response.trace_id)
      .then((d) => !cancelled && setDetail(d))
      .catch((e: unknown) => !cancelled && setError(e))
      .finally(() => !cancelled && setLoading(false));
    return () => {
      cancelled = true;
    };
  }, [allowed, response.trace_id]);

  const by = (node: string) => events.filter((e) => e.node === node);
  const gate = by("sre_gate")[0]?.detail;
  const guard = by("red_team_guard")[0]?.detail;
  const understand = by("understand_query")[0]?.detail;
  const resolve = by("entity_resolve")[0]?.detail;
  const cache = by("cache_lookup")[0]?.detail;
  const retrieves = by("hybrid_retrieve");
  const checks = by("sufficiency_check");
  const reasons = by("reason");
  const verify = by("citation_verify");
  const lastRetrieve = retrieves[retrieves.length - 1]?.detail;
  const lastVerify = verify[verify.length - 1]?.detail;
  const expansions = checks.filter((c) => str(c.detail, "decision") === "expand").length;
  const metrics = response.metrics;
  const baseline = metrics?.baseline_context_tokens ?? 0;
  const sent = metrics?.sent_context_tokens ?? 0;
  const plan = detail?.trace?.plan;
  const loops = detail?.trace?.loops;
  const seeds = detail?.seed_entity_ids ?? plan?.seed_entity_ids ?? [];
  const nameOf = new Map<string, string>();
  for (const edge of detail?.edges ?? []) {
    nameOf.set(edge.head_id, edge.head_name);
    nameOf.set(edge.tail_id, edge.tail_name);
  }
  for (const hop of response.structured?.evidence_path ?? []) {
    nameOf.set(hop.head_id, hop.head_name);
    nameOf.set(hop.tail_id, hop.tail_name);
  }
  const hit = str(cache, "hit");

  return (
    <div className="space-y-3">
      <div className="grid grid-cols-1 gap-2.5 sm:grid-cols-2 xl:grid-cols-3">
        <Fact icon="target" title="Seeds">
          {seeds.length ? (
            <div className="flex flex-wrap gap-1">
              {seeds.map((id) => (
                <EntityPill key={id} id={id} name={nameOf.get(id) ?? id} type={typeFromId(id)} />
              ))}
            </div>
          ) : (
            <span>
              {num(resolve, "resolved") ?? num(lastRetrieve, "seeds") ?? 0} entities resolved
              {num(resolve, "ambiguous") ? `, ${num(resolve, "ambiguous")} ambiguous` : ""}
            </span>
          )}
          <div className="mt-1 text-xs text-muted">
            Mode {humanize(str(understand, "mode") ?? plan?.retrieval_mode ?? "auto")}
            {str(understand, "rewritten") === "true" ? " · follow-up rewritten into a standalone question" : ""}
          </div>
        </Fact>
        <Fact icon="graph" title="Hop radius">
          <span className="text-lg font-semibold tabular-nums">{num(lastRetrieve, "hops") ?? plan?.hop_radius ?? "–"}</span>
          <span className="text-muted"> hop(s) · SRE cap {num(gate, "max_hops") ?? "–"}</span>
          <div className="mt-1 text-xs text-muted">
            {expansions > 0
              ? `Expanded ${expansions} time(s): the sufficiency check asked for more evidence.`
              : retrieves.length
                ? "One retrieval round was enough."
                : "No retrieval (answered before the graph walk)."}
          </div>
        </Fact>
        <Fact icon="filter" title="Edges kept vs pruned">
          {lastRetrieve ? (
            <>
              <span className="text-lg font-semibold tabular-nums">{num(lastRetrieve, "kept")}</span>
              <span className="text-muted"> kept of {formatInt(num(lastRetrieve, "candidates") ?? plan?.edges_expanded)}</span>
              <div className="mt-1.5">
                <Meter
                  value={(num(lastRetrieve, "kept") ?? 0) / Math.max(1, num(lastRetrieve, "candidates") ?? 1)}
                  label="Share of candidate edges kept"
                />
              </div>
              <div className="mt-1 text-xs text-muted">
                {formatInt((num(lastRetrieve, "candidates") ?? 0) - (num(lastRetrieve, "kept") ?? 0))} pruned by RRF and
                top-k · {num(lastRetrieve, "passages") ?? 0} passage(s) injected
              </div>
            </>
          ) : (
            <span className="text-muted">No graph walk for this answer.</span>
          )}
        </Fact>
        <Fact icon="refresh" title="Loops">
          <div className="flex flex-wrap gap-1.5">
            <Badge tone={expansions ? "info" : "neutral"}>hop expansions {loops?.hop_expansions ?? expansions}</Badge>
            <Badge tone={(loops?.tool_rounds ?? 0) > 0 ? "info" : "neutral"}>
              tool rounds {loops?.tool_rounds ?? by("tools").length}
            </Badge>
            <Badge tone={(loops?.verify_retries ?? 0) > 0 ? "warn" : "neutral"}>
              verify retries {loops?.verify_retries ?? Math.max(0, reasons.length - 1)}
            </Badge>
          </div>
        </Fact>
        <Fact icon="database" title="Caches">
          <div className="flex flex-wrap gap-1.5">
            <Badge tone={hit && hit !== "miss" ? "ok" : "neutral"}>answer {hit ?? "–"}</Badge>
            <Badge tone={str(lastRetrieve, "subgraph_cache") === "true" ? "ok" : "neutral"}>
              subgraph {str(lastRetrieve, "subgraph_cache") === "true" ? "hit" : "miss"}
            </Badge>
            {detail?.trace ? (
              <Badge tone={detail.trace.cache.embedding_hit ? "ok" : "neutral"}>
                embedding {detail.trace.cache.embedding_hit ? "hit" : "miss"}
              </Badge>
            ) : null}
          </div>
        </Fact>
        <Fact icon="check" title="Verification">
          {lastVerify ? (
            <>
              <div className="flex flex-wrap gap-1.5">
                <Badge tone="accent">{num(lastVerify, "claims")} claims</Badge>
                <Badge tone={(num(lastVerify, "faithfulness") ?? 0) >= 0.95 ? "ok" : "warn"}>
                  faithful {formatRatio(num(lastVerify, "faithfulness"))}
                </Badge>
                <Badge tone={(num(lastVerify, "coverage") ?? 0) >= 1 ? "ok" : "warn"}>
                  cited {formatRatio(num(lastVerify, "coverage"))}
                </Badge>
              </div>
              <div className="mt-1 text-xs text-muted">
                Decision: {humanize(str(lastVerify, "decision"))}
                {num(lastVerify, "removed") ? ` · ${num(lastVerify, "removed")} unsupported sentence(s) removed` : ""}
              </div>
            </>
          ) : (
            <span className="text-muted">Not verified (cache hit, refusal or abstention).</span>
          )}
        </Fact>
      </div>

      <div className="grid grid-cols-1 gap-2.5 lg:grid-cols-2">
        <div className="rounded-lg border border-line bg-surface p-3">
          <div className="mb-2 flex items-center justify-between text-xs font-semibold text-muted uppercase">
            <span className="flex items-center gap-1.5">
              <Icon name="clock" size={13} /> Time per node
            </span>
            <span className="tabular-nums normal-case">{formatMs(metrics?.latency_ms)} total</span>
          </div>
          <Waterfall events={events} />
        </div>
        <div className="rounded-lg border border-line bg-surface p-3">
          <div className="mb-2 flex items-center gap-1.5 text-xs font-semibold text-muted uppercase">
            <Icon name="zap" size={13} /> Context tokens
          </div>
          <div className="space-y-2 text-sm">
            <div>
              <div className="flex justify-between text-xs text-muted">
                <span>Unpruned k-hop baseline</span>
                <span className="tabular-nums">{formatInt(baseline)}</span>
              </div>
              <div className="mt-1 h-2.5 rounded bg-slate-300 dark:bg-slate-600" />
            </div>
            <div>
              <div className="flex justify-between text-xs text-muted">
                <span>Sent to the model</span>
                <span className="tabular-nums">{formatInt(sent)}</span>
              </div>
              <div className="mt-1 h-2.5 rounded bg-surface-2">
                <div className="h-full rounded bg-accent" style={{ width: `${baseline ? Math.max(0.5, (sent / baseline) * 100) : 0}%` }} />
              </div>
            </div>
            <div className="text-xs text-muted">
              {metrics?.token_reduction_pct !== undefined ? `${metrics.token_reduction_pct.toFixed(1)}% fewer context tokens` : ""}
              {detail?.trace
                ? ` · provider ${formatInt(detail.trace.tokens.provider_input)} in / ${formatInt(detail.trace.tokens.provider_output)} out` +
                  (detail.trace.tokens.provider_cache_read ? ` · ${formatInt(detail.trace.tokens.provider_cache_read)} cached` : "")
                : ""}
            </div>
            <div className="flex flex-wrap gap-1.5 pt-1">
              <Badge>guard {str(guard, "verdict") ?? "–"}</Badge>
              <Badge tone={str(gate, "state") === "normal" ? "ok" : "warn"}>SRE {str(gate, "state") ?? "–"}</Badge>
              <Badge>model {str(reasons[reasons.length - 1]?.detail, "model") ?? response.provenance.model ?? "–"}</Badge>
              <Badge>path {str(reasons[reasons.length - 1]?.detail, "path") ?? "–"}</Badge>
            </div>
          </div>
        </div>
      </div>

      {allowed ? (
        loading && !detail ? (
          <Loading label="Loading the stored trace…" className="py-3" />
        ) : error ? (
          <ErrorState error={error} what="the stored trace" compact />
        ) : detail && detail.edges.length ? (
          <div className="rounded-lg border border-line bg-surface p-3">
            <div className="mb-2 flex items-center justify-between gap-2 text-xs font-semibold text-muted uppercase">
              <span className="flex items-center gap-1.5">
                <Icon name="layers" size={13} /> Edges kept for the context
              </span>
              <span className="normal-case">
                {detail.edges.filter((e) => e.on_path).length} on a path between seeds · ranked by RRF score
              </span>
            </div>
            <div className="max-h-64 overflow-y-auto">
              <table className="w-full text-xs">
                <thead className="sticky top-0 bg-surface text-left text-muted">
                  <tr>
                    <th className="py-1 pr-2 font-medium">#</th>
                    <th className="py-1 pr-2 font-medium">Fact</th>
                    <th className="py-1 pr-2 font-medium">Source</th>
                    <th className="py-1 text-right font-medium">Score</th>
                  </tr>
                </thead>
                <tbody>
                  {detail.edges.map((edge, i) => (
                    <tr key={edge.edge_id} className="border-t border-line">
                      <td className="py-1 pr-2 text-subtle tabular-nums">{i + 1}</td>
                      <td className="py-1 pr-2">
                        <span className="inline-flex flex-wrap items-center gap-1">
                          <span className="h-1.5 w-1.5 rounded-full" style={{ background: entityColor(typeFromId(edge.head_id)) }} />
                          <span className="font-medium">{edge.head_name}</span>
                          <span className="text-muted">{relationLabel(edge.relation)}</span>
                          <span className="font-medium">{edge.tail_name}</span>
                          {edge.on_path ? <Badge tone="accent">path</Badge> : null}
                        </span>
                      </td>
                      <td className="py-1 pr-2 text-muted">{edge.doc_id}</td>
                      <td className="py-1 text-right tabular-nums">{edge.score.toFixed(4)}</td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
            {detail.trace?.mcp_calls.length ? (
              <div className="mt-2 flex flex-wrap gap-1.5 border-t border-line pt-2">
                {detail.trace.mcp_calls.map((call, i) => (
                  <Badge key={i} tone={call.status === "ok" ? "neutral" : "bad"} title={call.server}>
                    MCP {call.tool} · {formatMs(call.duration_ms)}
                    {call.model_initiated ? " · model" : ""}
                  </Badge>
                ))}
              </div>
            ) : null}
          </div>
        ) : null
      ) : (
        <p className="text-xs text-muted">
          The kept edges, MCP calls and provider tokens come from the stored trace, which needs the telemetry:read scope
          (auditor, curator, operator or admin).
        </p>
      )}
    </div>
  );
}
