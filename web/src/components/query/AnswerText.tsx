/** An answer rendered as paragraphs and lists, with each [Source: Doc | Ref] marker as a numbered chip. */
import { useMemo } from "react";
import type { Citation } from "../../api/types";
import { citationKey, splitCitations, toBlocks, type CitationRef } from "../../lib/citations";
import { middleTruncate } from "../../lib/format";
import { Icon } from "../Icon";
import { cx, HoverCard } from "../ui";
import { SourceLoader } from "./sources";

export interface OpenSource {
  kind: CitationRef["kind"];
  id: string;
  docId: string;
  quote?: string;
}

function Chip({ cite, quote, onOpen }: { cite: CitationRef; quote?: string; onOpen: (s: OpenSource) => void }) {
  return (
    <HoverCard
      width={380}
      trigger={(props) => (
        <button
          type="button"
          ref={props.ref}
          onMouseEnter={props.onMouseEnter}
          onMouseLeave={props.onMouseLeave}
          onFocus={props.onFocus}
          onBlur={props.onBlur}
          aria-expanded={props["aria-expanded"]}
          aria-label={`Source ${cite.n}: ${cite.docId}, ${cite.refId}`}
          onClick={() => onOpen({ kind: cite.kind, id: cite.refId, docId: cite.docId, quote })}
          className="mx-0.5 inline-flex h-[1.15rem] min-w-[1.15rem] -translate-y-px items-center justify-center rounded-md bg-accent-soft px-1 align-middle text-[11px] font-semibold text-accent ring-1 ring-inset ring-accent/30 hover:bg-accent hover:text-accent-fg"
        >
          {cite.n}
        </button>
      )}
    >
      <div className="mb-2 flex items-center justify-between gap-2">
        <span className="inline-flex items-center gap-1.5 text-xs font-semibold text-text">
          <span className="inline-flex h-5 min-w-5 items-center justify-center rounded bg-accent px-1 text-[11px] text-accent-fg">
            {cite.n}
          </span>
          {cite.docId}
        </span>
        <span className="font-mono text-[10px] text-subtle">{middleTruncate(cite.refId, 26)}</span>
      </div>
      <SourceLoader
        kind={cite.kind}
        id={cite.refId}
        quote={quote}
        fallback={quote ? <p className="text-xs text-muted">{quote}</p> : undefined}
      />
      <div className="mt-2 flex items-center gap-1 text-[11px] text-subtle">
        <Icon name="eye" size={12} /> Click the chip to open the full source.
      </div>
    </HoverCard>
  );
}

export function AnswerText({
  text,
  citations,
  onOpenSource,
  className,
}: {
  text: string;
  citations: Citation[];
  onOpenSource: (source: OpenSource) => void;
  className?: string;
}) {
  const quotes = useMemo(() => new Map(citations.map((c) => [citationKey(c.doc_id, c.ref_id), c.quote ?? ""])), [citations]);
  const rendered = useMemo(() => {
    const numbering = new Map<string, number>();
    return toBlocks(text).map((block) =>
      block.type === "paragraph"
        ? { type: "paragraph" as const, segments: splitCitations(block.lines.join(" "), numbering) }
        : { type: "list" as const, items: block.items.map((item) => splitCitations(item, numbering)) },
    );
  }, [text]);

  const renderSegments = (segments: ReturnType<typeof splitCitations>) =>
    segments.map((segment, i) =>
      segment.type === "text" ? (
        <span key={i}>{segment.text}</span>
      ) : (
        <Chip
          key={i}
          cite={segment.ref}
          quote={quotes.get(citationKey(segment.ref.docId, segment.ref.refId))}
          onOpen={onOpenSource}
        />
      ),
    );

  return (
    <div className={cx("space-y-2.5 text-[0.94rem] leading-relaxed text-text", className)}>
      {rendered.map((block, i) =>
        block.type === "paragraph" ? (
          <p key={i}>{renderSegments(block.segments)}</p>
        ) : (
          <ul key={i} className="space-y-1.5 pl-1">
            {block.items.map((segments, j) => (
              <li key={j} className="flex gap-2">
                <span className="mt-2 h-1.5 w-1.5 shrink-0 rounded-full bg-accent/70" />
                <span className="min-w-0">{renderSegments(segments)}</span>
              </li>
            ))}
          </ul>
        ),
      )}
    </div>
  );
}
