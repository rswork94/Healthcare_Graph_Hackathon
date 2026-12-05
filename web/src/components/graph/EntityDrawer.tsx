/** Node drawer: an entity with its relations, provenance (documents and passages) and a source viewer. */
import { useMemo, useState } from "react";
import { api } from "../../api/endpoints";
import type { EdgeView } from "../../api/types";
import { askQuestion } from "../CommandPalette";
import { entityColor } from "../../lib/colors";
import { relationLabel } from "../../lib/format";
import { useApi } from "../../state/useApi";
import { Icon } from "../Icon";
import { SourceLoader } from "../query/sources";
import { Badge, Button, cx, Drawer, ErrorState, KeyValue, Loading, Mono, SectionTitle } from "../ui";

export function EntityDrawer({
  entityId,
  onClose,
  onFocus,
  onSelect,
}: {
  entityId: string | null;
  onClose: () => void;
  onFocus: (id: string) => void;
  onSelect: (id: string) => void;
}) {
  const { data, error, loading, reload } = useApi(
    () => (entityId ? api.graphEntity(entityId) : Promise.resolve(null)),
    [entityId],
    { enabled: Boolean(entityId), keepPrevious: false },
  );
  const [openEdge, setOpenEdge] = useState<string | null>(null);
  const [openChunk, setOpenChunk] = useState<string | null>(null);

  const grouped = useMemo(() => {
    const out = new Map<string, EdgeView[]>();
    for (const edge of data?.edges ?? []) {
      const list = out.get(edge.relation) ?? [];
      list.push(edge);
      out.set(edge.relation, list);
    }
    return [...out.entries()].sort((a, b) => b[1].length - a[1].length);
  }, [data]);

  const documents = useMemo(() => {
    const counts = new Map<string, number>();
    for (const edge of data?.edges ?? []) for (const d of edge.doc_ids ?? []) counts.set(d, (counts.get(d) ?? 0) + 1);
    for (const chunk of data?.chunk_ids ?? []) {
      const doc = chunk.split("::")[0] ?? chunk;
      if (!counts.has(doc)) counts.set(doc, 0);
    }
    return [...counts.entries()].sort((a, b) => b[1] - a[1]);
  }, [data]);

  return (
    <Drawer
      open={entityId !== null}
      onClose={onClose}
      width="max-w-lg"
      title={
        data ? (
          <span className="flex items-center gap-2">
            <span className="h-2.5 w-2.5 rounded-full" style={{ background: entityColor(data.type) }} />
            {data.name}
          </span>
        ) : (
          "Entity"
        )
      }
      subtitle={entityId ?? ""}
    >
      {loading && !data ? (
        <Loading />
      ) : error ? (
        <ErrorState error={error} what="this entity" onRetry={reload} />
      ) : data ? (
        <div className="space-y-5">
          <div className="flex flex-wrap gap-2">
            <Button size="xs" variant="primary" icon="target" onClick={() => onFocus(data.entity_id)}>
              Focus neighbourhood
            </Button>
            <Button size="xs" icon="chat" onClick={() => askQuestion(`What should I know about ${data.name}?`)}>
              Ask about it
            </Button>
          </div>
          {data.description ? <p className="text-sm text-muted">{data.description}</p> : null}
          <KeyValue
            rows={[
              ["Type", <Badge key="t">{data.type}</Badge>],
              ["Degree", String(data.degree ?? data.edges.length)],
              ...(data.aliases?.length ? ([["Also called", data.aliases.join(", ")]] as [string, string][]) : []),
              ...Object.entries(data.codes ?? {}).map(([system, code]) => [system.toUpperCase(), <Mono key={system}>{code}</Mono>] as [string, React.ReactNode]),
              ...(data.community_ids?.length
                ? ([["Communities", <span key="c" className="font-mono text-xs">{data.community_ids.join(", ")}</span>]] as [string, React.ReactNode][])
                : []),
            ]}
          />

          <div>
            <SectionTitle>Relations ({data.edges.length})</SectionTitle>
            <div className="space-y-3">
              {grouped.map(([relation, edges]) => (
                <div key={relation}>
                  <div className="mb-1 text-xs font-medium text-muted">
                    {relationLabel(relation)} · {edges.length}
                  </div>
                  <ul className="space-y-1">
                    {edges.map((edge) => {
                      const outgoing = edge.head_id === data.entity_id;
                      const otherId = outgoing ? edge.tail_id : edge.head_id;
                      const otherName = outgoing ? edge.tail_name : edge.head_name;
                      const otherType = outgoing ? edge.tail_type : edge.head_type;
                      return (
                        <li key={edge.edge_id} className="rounded-lg border border-line">
                          <div className="flex items-center gap-2 px-2 py-1.5 text-sm">
                            <Icon name={outgoing ? "arrowRight" : "chevronLeft"} size={12} className="shrink-0 text-subtle" />
                            <button
                              type="button"
                              onClick={() => onSelect(otherId)}
                              className="inline-flex min-w-0 items-center gap-1.5 text-left hover:underline"
                            >
                              <span className="h-2 w-2 shrink-0 rounded-full" style={{ background: entityColor(otherType) }} />
                              <span className="truncate">{otherName}</span>
                            </button>
                            <button
                              type="button"
                              className="ml-auto shrink-0 text-xs text-accent hover:underline"
                              onClick={() => setOpenEdge(openEdge === edge.edge_id ? null : edge.edge_id)}
                              aria-expanded={openEdge === edge.edge_id}
                            >
                              {openEdge === edge.edge_id ? "Hide source" : "Source"}
                            </button>
                          </div>
                          {openEdge === edge.edge_id ? (
                            <div className="border-t border-line p-2">
                              <SourceLoader kind="edge" id={edge.edge_id} full />
                            </div>
                          ) : null}
                        </li>
                      );
                    })}
                  </ul>
                </div>
              ))}
            </div>
          </div>

          <div>
            <SectionTitle>Provenance</SectionTitle>
            <div className="mb-2 flex flex-wrap gap-1">
              {documents.map(([doc, n]) => (
                <Badge key={doc} icon="file" title={`${n} relation(s) extracted from ${doc}`}>
                  {doc}
                  {n ? ` · ${n}` : ""}
                </Badge>
              ))}
            </div>
            <div className="text-xs text-muted">Passages that mention this entity:</div>
            <ul className="mt-1 space-y-1">
              {(data.chunk_ids ?? []).map((chunk) => (
                <li key={chunk}>
                  <button
                    type="button"
                    onClick={() => setOpenChunk(openChunk === chunk ? null : chunk)}
                    aria-expanded={openChunk === chunk}
                    className={cx(
                      "flex w-full items-center gap-1.5 rounded-md px-2 py-1 text-left font-mono text-xs hover:bg-surface-2",
                      openChunk === chunk && "bg-surface-2",
                    )}
                  >
                    <Icon name="file" size={12} className="text-subtle" />
                    {chunk}
                  </button>
                  {openChunk === chunk ? (
                    <div className="mt-1 mb-2">
                      <SourceLoader kind="chunk" id={chunk} full />
                    </div>
                  ) : null}
                </li>
              ))}
            </ul>
          </div>
        </div>
      ) : null}
    </Drawer>
  );
}
