/** The audit pack: one answer with everything a reviewer needs to check it, as Markdown. */
import type { QueryResponse } from "../api/types";
import { extractCitations } from "./citations";
import { formatDateTime, formatMs, formatPct, formatRatio, humanize } from "./format";

export interface AuditPackInput {
  response: QueryResponse;
  question: string;
  persona: { tenant: string; role: string };
  permalink?: string;
  exportedAt?: Date;
}

function cell(value: string): string {
  return value.replace(/\|/g, "\\|").replace(/\r?\n/g, " ");
}

export function auditPackFilename(traceId: string): string {
  return `hcgraph-audit-${traceId.replace(/[^\w-]/g, "_")}.md`;
}

export function buildAuditPack({ response, question, persona, permalink, exportedAt }: AuditPackInput): string {
  const metrics = response.metrics;
  const provenance = response.provenance;
  const structured = response.structured ?? null;
  const citations = response.citations ?? [];
  const quoteOf = new Map(citations.map((c) => [`${c.doc_id}|${c.ref_id}`, c.quote ?? ""]));
  const numbered = extractCitations(response.answer);
  const lines: string[] = [];

  lines.push(`# hcgraph audit pack: ${response.trace_id}`);
  lines.push("");
  lines.push(`> ${response.disclaimer}`);
  lines.push("");
  lines.push("| Field | Value |");
  lines.push("| --- | --- |");
  lines.push(`| Trace ID | \`${response.trace_id}\` |`);
  lines.push(`| Answered at | ${formatDateTime(provenance.created_at)} |`);
  lines.push(`| Exported at | ${formatDateTime(exportedAt ?? new Date())} |`);
  lines.push(`| Tenant | ${cell(persona.tenant)} |`);
  lines.push(`| Role | ${cell(persona.role)} |`);
  lines.push(`| Answer mode | ${humanize(response.answer_mode)}${response.degraded ? " (degraded)" : ""} |`);
  lines.push(`| Faithfulness | ${formatRatio(metrics?.faithfulness)} |`);
  lines.push(`| Citation coverage | ${formatRatio(metrics?.citation_coverage)} |`);
  lines.push(`| Latency | ${formatMs(metrics?.latency_ms)} |`);
  lines.push(
    `| Context tokens | ${metrics?.sent_context_tokens ?? 0} sent of ${metrics?.baseline_context_tokens ?? 0} baseline (${formatPct(metrics?.token_reduction_pct)} saved) |`,
  );
  if (structured) lines.push(`| Confidence | ${formatRatio(structured.confidence)} |`);
  if (permalink) lines.push(`| Permalink | ${permalink} |`);
  lines.push("");

  lines.push("## Question");
  lines.push("");
  lines.push(question.trim() ? `> ${question.trim().replace(/\r?\n/g, "\n> ")}` : "_Not recorded in this session._");
  lines.push("");

  lines.push("## Answer");
  lines.push("");
  lines.push(response.answer.trim());
  lines.push("");

  if (structured && (structured.risk_flags?.length || structured.caveats?.length)) {
    if (structured.risk_flags?.length) {
      lines.push("### Risk flags");
      lines.push("");
      for (const flag of structured.risk_flags) lines.push(`- ${flag}`);
      lines.push("");
    }
    if (structured.caveats?.length) {
      lines.push("### Caveats");
      lines.push("");
      for (const caveat of structured.caveats) lines.push(`- ${caveat}`);
      lines.push("");
    }
  }

  lines.push("## Citations");
  lines.push("");
  if (numbered.length === 0 && citations.length === 0) {
    lines.push("_No citations._");
  } else {
    lines.push("| # | Document | Node / edge | Supporting text |");
    lines.push("| --- | --- | --- | --- |");
    const rows = numbered.length
      ? numbered.map((ref) => ({ n: ref.n, doc: ref.docId, refId: ref.refId }))
      : citations.map((c, i) => ({ n: i + 1, doc: c.doc_id, refId: c.ref_id }));
    for (const row of rows) {
      const quote = quoteOf.get(`${row.doc}|${row.refId}`) ?? "";
      lines.push(`| ${row.n} | ${cell(row.doc)} | \`${cell(row.refId)}\` | ${cell(quote.slice(0, 240))} |`);
    }
  }
  lines.push("");

  lines.push("## Evidence path");
  lines.push("");
  const path = structured?.evidence_path ?? [];
  if (path.length === 0) {
    lines.push("_No evidence path for this answer._");
  } else {
    path.forEach((hop, index) => {
      lines.push(
        `${index + 1}. **${hop.head_name}** \`${hop.head_id}\` —${hop.relation}→ **${hop.tail_name}** \`${hop.tail_id}\` ` +
          `(edge \`${hop.edge_id}\`, source ${hop.doc_id})`,
      );
    });
  }
  lines.push("");

  lines.push("## Versions");
  lines.push("");
  lines.push("| Component | Version |");
  lines.push("| --- | --- |");
  lines.push(`| App | ${provenance.app_version} (git ${provenance.git_sha}) |`);
  lines.push(`| Model | ${provenance.model || "none (no model call)"} |`);
  lines.push(`| Graph | ${provenance.graph_version || "–"} |`);
  lines.push(`| Config snapshot | ${provenance.config_snapshot_id} |`);
  lines.push(`| Guard rules | ${provenance.guard_rules_version} |`);
  for (const [name, version] of Object.entries(provenance.prompts ?? {})) {
    lines.push(`| Prompt: ${name} | ${version} |`);
  }
  lines.push("");

  lines.push("## Disclaimer");
  lines.push("");
  lines.push(
    `${response.disclaimer} The knowledge graph is built from a synthetic corpus for a hackathon demonstration; ` +
      "it is not a clinical decision support system.",
  );
  lines.push("");
  return lines.join("\n");
}
