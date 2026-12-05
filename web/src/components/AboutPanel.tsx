/** About: versions, models, flags (from /api/v1/info) and the system card in brief. */
import type { ReactNode } from "react";
import { humanize } from "../lib/format";
import { hospitalName } from "../lib/personas";
import { useSession } from "../state/session";
import { store, useStore } from "../state/store";
import { Badge, KeyValue, Loading, Modal, Mono, SectionTitle } from "./ui";

export function AboutPanel() {
  const open = useStore((s) => s.aboutOpen);
  const { info, whoami, persona } = useSession();
  return (
    <Modal open={open} onClose={() => store.set({ aboutOpen: false })} title="About hcgraph" width="max-w-2xl">
      {!info ? (
        <Loading />
      ) : (
        <div className="space-y-5">
          <p className="text-sm text-muted">
            A multi-tenant <strong className="text-text">Healthcare Graph RAG</strong> platform: documents become a
            knowledge graph; questions are answered by a cyclic LangGraph that resolves entities, walks the graph through
            MCP servers, prunes and fuses evidence, asks Claude, and verifies every citation before the answer leaves.
            Observability, SRE, RCA and Red Team agents watch it run.
          </p>
          <div className="grid grid-cols-1 gap-4 sm:grid-cols-2">
            <div>
              <SectionTitle>Service</SectionTitle>
              <KeyValue
                rows={[
                  ["App", `${info.app_version} (git ${info.git_sha})`],
                  ["API", `${info.api_version}, record schema v${info.record_schema_version}`],
                  ["Primary model", <Mono key="p">{info.primary_model}</Mono>],
                  ["Fallback model", <Mono key="f">{info.fallback_model}</Mono>],
                  [
                    "LLM mode",
                    info.mock_llm ? (
                      <Badge key="m" tone="info">
                        Mock (deterministic, no cost)
                      </Badge>
                    ) : (
                      <Badge key="m" tone="violet">
                        Live Claude
                      </Badge>
                    ),
                  ],
                  ["Storage", humanize(info.storage_backend)],
                ]}
              />
            </div>
            <div>
              <SectionTitle>Versions</SectionTitle>
              <KeyValue
                rows={[
                  ["Graph", <Mono key="g">{info.graph_version}</Mono>],
                  ["Config snapshot", <Mono key="c">{info.config_snapshot_id}</Mono>],
                  ["Guard rules", <Mono key="r">{info.guard_rules_version}</Mono>],
                  ["Capability table", <Mono key="t">{info.capability_table_version}</Mono>],
                  ...Object.entries(info.prompts).map(
                    ([name, version]) => [`Prompt: ${name}`, <Mono key={name}>{version}</Mono>] as [string, ReactNode],
                  ),
                ]}
              />
            </div>
          </div>
          <div>
            <SectionTitle>You are</SectionTitle>
            <KeyValue
              rows={[
                ["Hospital (tenant)", whoami ? `${hospitalName(whoami.hospital_tenant_id)} (${whoami.hospital_tenant_id})` : persona?.hospital ?? "–"],
                ["Role", humanize(whoami?.role ?? persona?.role)],
                [
                  "Scopes",
                  <span key="s" className="flex flex-wrap gap-1">
                    {(whoami?.scopes ?? []).map((s) => (
                      <Badge key={s}>{s}</Badge>
                    ))}
                  </span>,
                ],
              ]}
            />
          </div>
          <div>
            <SectionTitle>Feature flags</SectionTitle>
            <div className="flex flex-wrap gap-1.5">
              {Object.entries(info.flags).map(([flag, on]) => (
                <Badge key={flag} tone={on ? "ok" : "neutral"} dot>
                  {flag}
                </Badge>
              ))}
            </div>
          </div>
          <div className="rounded-lg border border-amber-200 bg-amber-50 p-3 text-sm text-amber-950 dark:border-amber-900 dark:bg-amber-950/60 dark:text-amber-100">
            <strong>Intended use and limits.</strong> A hackathon demonstration on a synthetic corpus (guidelines,
            formularies, policies and FHIR bundles that describe no real patient or hospital). Answers are protocol-level
            references with citations, never a diagnosis, prescription or medical advice. Not for clinical use.
          </div>
          <div className="flex flex-wrap gap-3 text-sm">
            <a className="text-accent underline underline-offset-2" href="/api/v1/docs" target="_blank" rel="noreferrer">
              API reference (OpenAPI)
            </a>
            <a className="text-accent underline underline-offset-2" href="/readyz" target="_blank" rel="noreferrer">
              Readiness probe
            </a>
          </div>
        </div>
      )}
    </Modal>
  );
}
