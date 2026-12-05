/** "Ask the graph": a plain-language question becomes restricted Cypher, run through the MCP graph server. */
import { useState } from "react";
import { describeError } from "../../api/client";
import { api } from "../../api/endpoints";
import type { CypherResult } from "../../api/types";
import { entityColor } from "../../lib/colors";
import { CYPHER_TEMPLATES, looksLikeCypher, toCypher } from "../../lib/cypher";
import { formatMs, relationLabel } from "../../lib/format";
import { Icon } from "../Icon";
import { Badge, Button, Card, CardHeader, Input } from "../ui";

export function AskTheGraph({
  onHighlight,
  onSelect,
}: {
  onHighlight: (result: CypherResult) => void;
  onSelect: (id: string) => void;
}) {
  const [question, setQuestion] = useState("");
  const [cypher, setCypher] = useState(CYPHER_TEMPLATES[7]?.build("CYP2C19") ?? "");
  const [note, setNote] = useState<string | null>(null);
  const [result, setResult] = useState<CypherResult | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);

  const translate = (text: string) => {
    setQuestion(text);
    if (looksLikeCypher(text)) {
      setCypher(text);
      setNote("Already Cypher: run as written.");
      return true;
    }
    const translated = toCypher(text);
    if (translated) {
      setCypher(translated.cypher);
      setNote(`Matched the template "${translated.template.label}".`);
      return true;
    }
    setNote("No template matches that question. Try one of the examples, or edit the Cypher directly.");
    return false;
  };

  const run = async (query = cypher) => {
    setBusy(true);
    setError(null);
    try {
      const out = await api.cypher(query);
      setResult(out);
      if (out.error) setError(out.detail ?? out.error);
      else onHighlight(out);
    } catch (err) {
      setError(describeError(err));
      setResult(null);
    } finally {
      setBusy(false);
    }
  };

  const rows = result?.rows ?? [];
  return (
    <Card data-tour="cypher">
      <CardHeader
        title="Ask the graph"
        subtitle="Plain language to read-only Cypher, executed by mcp-azure-cosmos-graph for your tenant only"
        icon="database"
      />
      <div className="space-y-3 p-4">
        <form
          className="flex flex-col gap-2 sm:flex-row"
          onSubmit={(e) => {
            e.preventDefault();
            if (translate(question)) void run(looksLikeCypher(question) ? question : (toCypher(question)?.cypher ?? cypher));
          }}
        >
          <label htmlFor="ask-graph" className="sr-only">
            Question for the graph
          </label>
          <Input
            id="ask-graph"
            value={question}
            onChange={(e) => setQuestion(e.target.value)}
            placeholder="e.g. Which drugs interact with warfarin?"
            className="h-9 flex-1"
          />
          <Button type="submit" variant="primary" icon="sparkle" busy={busy} disabled={!question.trim()}>
            Translate and run
          </Button>
        </form>
        <div className="flex flex-wrap gap-1.5">
          {CYPHER_TEMPLATES.map((t) => (
            <button
              key={t.id}
              type="button"
              onClick={() => {
                translate(t.example);
                void run(t.pattern.exec(t.example) ? t.build(t.pattern.exec(t.example)?.[1] ?? "") : cypher);
              }}
              className="rounded-full border border-line px-2.5 py-1 text-xs text-muted hover:border-accent hover:text-text"
            >
              {t.example}
            </button>
          ))}
        </div>
        {note ? <p className="text-xs text-muted">{note}</p> : null}
        <div>
          <label htmlFor="cypher-text" className="mb-1 flex items-center justify-between text-xs font-medium text-text">
            <span>Cypher (editable)</span>
            <span className="font-normal text-subtle">MATCH chain · WHERE id/name/type · RETURN · LIMIT</span>
          </label>
          <textarea
            id="cypher-text"
            value={cypher}
            onChange={(e) => setCypher(e.target.value)}
            rows={3}
            spellCheck={false}
            className="w-full rounded-lg border border-line bg-surface-2 p-2 font-mono text-xs text-text"
          />
          <div className="mt-1.5 flex flex-wrap items-center gap-2">
            <Button size="sm" icon="play" busy={busy} onClick={() => void run()} disabled={!cypher.trim()}>
              Run Cypher
            </Button>
            {result?.mcp ? (
              <Badge tone="accent" title={`${result.mcp.server} · ${result.mcp.tool}`}>
                MCP {result.mcp.tool} · {formatMs(result.mcp.duration_ms)}
              </Badge>
            ) : null}
            {result && !result.error ? <Badge>{rows.length} match(es)</Badge> : null}
          </div>
        </div>
        {error ? (
          <div className="flex items-start gap-2 rounded-lg border border-rose-200 bg-rose-50 p-2.5 text-sm text-rose-900 dark:border-rose-900 dark:bg-rose-950/50 dark:text-rose-100" role="alert">
            <Icon name="shield" size={15} className="mt-0.5 shrink-0" />
            <span>
              <strong>Refused by the read-only guard:</strong> {error}
            </span>
          </div>
        ) : null}
        {rows.length ? (
          <div className="max-h-72 overflow-auto rounded-lg border border-line">
            <table className="w-full text-xs">
              <thead className="sticky top-0 bg-surface-2 text-left text-muted">
                <tr>
                  <th className="px-2 py-1.5 font-medium">#</th>
                  <th className="px-2 py-1.5 font-medium">Match</th>
                  <th className="px-2 py-1.5 font-medium">Sources</th>
                </tr>
              </thead>
              <tbody>
                {rows.map((row, i) => {
                  const names = new Map(row.nodes.map((n) => [n.id, n]));
                  return (
                    <tr key={i} className="border-t border-line align-top">
                      <td className="px-2 py-1.5 text-subtle tabular-nums">{i + 1}</td>
                      <td className="px-2 py-1.5">
                        <div className="space-y-0.5">
                          {row.edges.map((edge) => {
                            const head = names.get(edge.head_id);
                            const tail = names.get(edge.tail_id);
                            return (
                              <div key={edge.edge_id} className="flex flex-wrap items-center gap-1">
                                <button type="button" onClick={() => onSelect(edge.head_id)} className="inline-flex items-center gap-1 font-medium hover:underline">
                                  <span className="h-1.5 w-1.5 rounded-full" style={{ background: entityColor(head?.type) }} />
                                  {head?.name ?? edge.head_id}
                                </button>
                                <span className="text-muted">{relationLabel(edge.relation)}</span>
                                <button type="button" onClick={() => onSelect(edge.tail_id)} className="inline-flex items-center gap-1 font-medium hover:underline">
                                  <span className="h-1.5 w-1.5 rounded-full" style={{ background: entityColor(tail?.type) }} />
                                  {tail?.name ?? edge.tail_id}
                                </button>
                              </div>
                            );
                          })}
                        </div>
                      </td>
                      <td className="px-2 py-1.5 text-muted">{[...new Set(row.edges.flatMap((e) => e.doc_ids ?? []))].join(", ")}</td>
                    </tr>
                  );
                })}
              </tbody>
            </table>
          </div>
        ) : null}
      </div>
    </Card>
  );
}
