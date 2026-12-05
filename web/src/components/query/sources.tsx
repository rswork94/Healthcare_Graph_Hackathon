/** Citation sources: hover cards and the source drawer for edges, passages (chunks) and entities. */
import { useEffect, useState, type ReactNode } from "react";
import { getApiKey } from "../../api/client";
import { api } from "../../api/endpoints";
import type { ChunkDetail, EdgeDetail, EntityDetail } from "../../api/types";
import type { RefKind } from "../../lib/citations";
import { entityColor, typeFromId } from "../../lib/colors";
import { relationLabel } from "../../lib/format";
import { buildHash } from "../../lib/router";
import { Icon } from "../Icon";
import { Badge, ErrorState, Loading, Mono, SectionTitle } from "../ui";

export type Source =
  | { kind: "edge"; data: EdgeDetail }
  | { kind: "chunk"; data: ChunkDetail }
  | { kind: "node"; data: EntityDetail };

const cache = new Map<string, Promise<Source>>();

export function loadSource(kind: RefKind, id: string): Promise<Source> {
  const key = `${getApiKey() ?? ""}|${kind}|${id}`;
  let found = cache.get(key);
  if (!found) {
    found =
      kind === "edge"
        ? api.graphEdge(id).then((data) => ({ kind: "edge" as const, data }))
        : kind === "chunk"
          ? api.graphChunk(id).then((data) => ({ kind: "chunk" as const, data }))
          : api.graphEntity(id).then((data) => ({ kind: "node" as const, data }));
    found.catch(() => cache.delete(key));
    cache.set(key, found);
  }
  return found;
}

export function useSource(kind: RefKind, id: string, enabled = true) {
  const [source, setSource] = useState<Source | null>(null);
  const [error, setError] = useState<unknown>(null);
  useEffect(() => {
    if (!enabled) return;
    let cancelled = false;
    setSource(null);
    setError(null);
    loadSource(kind, id)
      .then((s) => !cancelled && setSource(s))
      .catch((e: unknown) => !cancelled && setError(e));
    return () => {
      cancelled = true;
    };
  }, [kind, id, enabled]);
  return { source, error };
}

/** Wrap occurrences of `terms` in <mark> (case-insensitive), for passage highlighting. */
export function Highlight({ text, terms }: { text: string; terms: string[] }) {
  const clean = terms.map((t) => t.trim()).filter((t) => t.length >= 3);
  if (clean.length === 0) return <>{text}</>;
  const escaped = clean.map((t) => t.replace(/[.*+?^${}()|[\]\\]/g, "\\$&"));
  const pattern = new RegExp(`(${escaped.join("|")})`, "gi");
  const parts = text.split(pattern);
  return (
    <>
      {parts.map((part, i) =>
        i % 2 === 1 ? (
          <mark key={i} className="rounded bg-amber-200/70 px-0.5 text-inherit dark:bg-amber-500/30">
            {part}
          </mark>
        ) : (
          <span key={i}>{part}</span>
        ),
      )}
    </>
  );
}

export function EntityPill({ id, name, type }: { id: string; name: string; type?: string | null }) {
  const color = entityColor(type ?? typeFromId(id));
  return (
    <a
      href={buildHash("graph", [], { focus: id })}
      title={`${name} (${id}) — open in the graph explorer`}
      className="inline-flex max-w-full items-center gap-1.5 rounded-md border border-line bg-surface px-1.5 py-0.5 text-xs font-medium text-text hover:border-line-strong"
    >
      <span className="h-2 w-2 shrink-0 rounded-full" style={{ background: color }} />
      <span className="truncate">{name}</span>
    </a>
  );
}

function Attributes({ attributes }: { attributes?: Record<string, string | number | boolean> }) {
  const entries = Object.entries(attributes ?? {}).filter(([k]) => k !== "source");
  if (entries.length === 0) return null;
  return (
    <dl className="mt-2 grid grid-cols-[auto_1fr] gap-x-2 gap-y-0.5 text-xs">
      {entries.map(([k, v]) => (
        <div key={k} className="contents">
          <dt className="text-muted">{relationLabel(k)}</dt>
          <dd className="text-text">{String(v)}</dd>
        </div>
      ))}
    </dl>
  );
}

function Passage({ title, path, text, terms, limit }: { title?: string; path?: string[]; text: string; terms: string[]; limit?: number }) {
  const shown = limit && text.length > limit ? `${text.slice(0, limit)}…` : text;
  return (
    <div className="rounded-lg border border-line bg-surface-2 p-2.5">
      {title || path?.length ? (
        <div className="mb-1 truncate text-[11px] text-muted" title={path?.join(" › ")}>
          {title ? <span className="font-semibold text-text">{title}</span> : null}
          {path?.length ? ` ${title ? "› " : ""}${path.slice(title ? 1 : 0).join(" › ")}` : null}
        </div>
      ) : null}
      <p className="text-xs leading-relaxed whitespace-pre-wrap text-text">
        <Highlight text={shown} terms={terms} />
      </p>
    </div>
  );
}

/** Compact view for hover cards; `full` for the drawer. */
export function SourceView({ source, full = false, quote }: { source: Source; full?: boolean; quote?: string }) {
  if (source.kind === "edge") {
    const e = source.data;
    const terms = [e.head_name, e.tail_name];
    return (
      <div className="space-y-2">
        <div className="flex flex-wrap items-center gap-1.5 text-sm">
          <EntityPill id={e.head_id} name={e.head_name} type={e.head_type} />
          <span className="inline-flex items-center gap-1 text-xs font-medium text-muted">
            {relationLabel(e.relation)} <Icon name="arrowRight" size={12} />
          </span>
          <EntityPill id={e.tail_id} name={e.tail_name} type={e.tail_type} />
        </div>
        <Attributes attributes={e.attributes} />
        <div className="flex flex-wrap gap-1">
          {(e.doc_ids ?? []).map((d) => (
            <Badge key={d} icon="file">
              {d}
            </Badge>
          ))}
          {typeof e.confidence === "number" ? <Badge tone="accent">confidence {e.confidence.toFixed(2)}</Badge> : null}
          {typeof e.weight === "number" ? <Badge>weight {e.weight.toFixed(2)}</Badge> : null}
        </div>
        {e.passages.length === 0 && quote ? <Passage text={quote} terms={terms} /> : null}
        {(full ? e.passages : e.passages.slice(0, 1)).map((p) => (
          <Passage key={p.chunk_id} title={p.doc_id} path={p.header_path} text={p.text} terms={terms} limit={full ? undefined : 520} />
        ))}
        {!full && e.passages.length > 1 ? (
          <div className="text-[11px] text-muted">+{e.passages.length - 1} more supporting passage(s): click the chip to open.</div>
        ) : null}
        <div className="text-[11px] text-subtle">
          Edge <Mono>{e.edge_id}</Mono>
        </div>
      </div>
    );
  }
  if (source.kind === "chunk") {
    const c = source.data;
    return (
      <div className="space-y-2">
        <Passage title={c.title} path={c.header_path} text={c.text} terms={[]} limit={full ? undefined : 600} />
        <div className="text-[11px] text-subtle">
          Passage <Mono>{c.chunk_id}</Mono> · {c.kind}
        </div>
      </div>
    );
  }
  const n = source.data;
  return (
    <div className="space-y-2">
      <div className="flex items-center gap-2">
        <EntityPill id={n.entity_id} name={n.name} type={n.type} />
        <Badge>{n.type}</Badge>
      </div>
      {n.description ? <p className="text-xs text-muted">{n.description}</p> : null}
      <div className="text-[11px] text-subtle">
        {n.edges.length} relation(s) · {n.chunk_ids?.length ?? 0} passage(s)
      </div>
    </div>
  );
}

export function SourceLoader({
  kind,
  id,
  full,
  quote,
  fallback,
}: {
  kind: RefKind;
  id: string;
  full?: boolean;
  quote?: string;
  fallback?: ReactNode;
}) {
  const { source, error } = useSource(kind, id);
  if (error) return fallback ? <>{fallback}</> : <ErrorState error={error} what="the source" compact />;
  if (!source) return <Loading label="Loading source…" className="py-3" />;
  return <SourceView source={source} full={full} quote={quote} />;
}

/** Drawer body: the full source, plus where to go next. */
export function SourceDetails({ kind, id, docId, quote }: { kind: RefKind; id: string; docId?: string; quote?: string }) {
  const { source, error } = useSource(kind, id);
  if (error)
    return (
      <div className="space-y-3">
        <ErrorState error={error} what="the source" />
        {quote ? (
          <div>
            <SectionTitle>Quoted support</SectionTitle>
            <Passage title={docId} text={quote} terms={[]} />
          </div>
        ) : null}
      </div>
    );
  if (!source) return <Loading label="Loading source…" />;
  return (
    <div className="space-y-4">
      <SourceView source={source} full quote={quote} />
      {source.kind === "node" ? (
        <div>
          <SectionTitle>Relations</SectionTitle>
          <ul className="space-y-1 text-xs">
            {source.data.edges.slice(0, 30).map((e) => (
              <li key={e.edge_id} className="flex flex-wrap items-center gap-1">
                <span className="font-medium">{e.head_name}</span>
                <span className="text-muted">{relationLabel(e.relation)}</span>
                <span className="font-medium">{e.tail_name}</span>
              </li>
            ))}
          </ul>
        </div>
      ) : null}
      {quote && source.kind === "edge" ? (
        <div>
          <SectionTitle>Text the verifier matched</SectionTitle>
          <p className="rounded-lg border border-dashed border-line p-2 font-mono text-[11px] leading-relaxed text-muted">{quote}</p>
        </div>
      ) : null}
    </div>
  );
}
