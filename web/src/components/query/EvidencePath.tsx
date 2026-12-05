/** The evidence path under an answer: Drug -> Enzyme -> Drug -> Dose rule -> Prior-auth rule, clickable. */
import type { EvidenceHop } from "../../api/types";
import { entityColor, typeFromId } from "../../lib/colors";
import { evidenceChains } from "../../lib/evidence";
import { relationLabel } from "../../lib/format";
import { buildHash, navigate } from "../../lib/router";
import { store } from "../../state/store";
import { Icon } from "../Icon";
import { Button } from "../ui";
import type { OpenSource } from "./AnswerText";

export function EvidencePath({
  hops,
  traceId,
  onOpenSource,
}: {
  hops: EvidenceHop[];
  traceId: string;
  onOpenSource: (source: OpenSource) => void;
}) {
  if (hops.length === 0) return null;
  const chains = evidenceChains(hops);
  const showInGraph = (focus?: string) => {
    store.set({ evidence: { traceId, hops, extraEdgeIds: [] } });
    navigate(buildHash("graph", [], { evidence: traceId, focus }));
  };
  return (
    <div className="rounded-lg border border-line bg-surface-2/60 p-2.5" data-tour="evidence">
      <div className="mb-2 flex flex-wrap items-center justify-between gap-2">
        <div className="flex items-center gap-1.5 text-xs font-semibold text-muted uppercase">
          <Icon name="branch" size={13} /> Evidence path · {hops.length} hop{hops.length === 1 ? "" : "s"}
        </div>
        <Button size="xs" variant="ghost" icon="graph" onClick={() => showInGraph()}>
          Show in graph
        </Button>
      </div>
      <div className="space-y-1.5">
        {chains.map((chain, ci) => (
          <div key={ci} className="flex flex-wrap items-center gap-y-1.5">
            {chain.nodes.map((node, ni) => {
              const link = ni > 0 ? chain.links[ni - 1] : undefined;
              const type = typeFromId(node.id);
              return (
                <span key={`${node.id}-${ni}`} className="inline-flex items-center">
                  {link ? (
                    <button
                      type="button"
                      onClick={() => onOpenSource({ kind: "edge", id: link.edgeId, docId: link.docId })}
                      title={`${link.relation} (source ${link.docId}): open the edge`}
                      className="group mx-1 inline-flex items-center gap-0.5 rounded px-1 py-0.5 text-[11px] text-muted hover:bg-surface-3 hover:text-text"
                    >
                      {!link.forward ? <Icon name="chevronLeft" size={12} /> : null}
                      <span className="max-w-[9rem] truncate font-medium">{relationLabel(link.relation)}</span>
                      {link.forward ? <Icon name="chevronRight" size={12} /> : null}
                    </button>
                  ) : null}
                  <button
                    type="button"
                    onClick={() => showInGraph(node.id)}
                    title={`${node.name} (${type ?? "entity"}): open in the explorer`}
                    className="inline-flex max-w-[14rem] items-center gap-1.5 rounded-md border border-line bg-surface px-2 py-1 text-xs font-medium text-text shadow-sm hover:border-line-strong"
                  >
                    <span className="h-2 w-2 shrink-0 rounded-full" style={{ background: entityColor(type) }} />
                    <span className="truncate">{node.name}</span>
                    {type ? <span className="hidden text-[10px] font-normal text-subtle sm:inline">{type}</span> : null}
                  </button>
                </span>
              );
            })}
          </div>
        ))}
      </div>
    </div>
  );
}
