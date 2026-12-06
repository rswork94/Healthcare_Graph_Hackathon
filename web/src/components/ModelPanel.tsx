/**
 * Bottom of the sidebar: which Claude model answers, through which provider, and its key.
 *
 * A key can come from `.env` (HCGRAPH_OPENROUTER_API_KEY or HCGRAPH_ANTHROPIC_API_KEY, kept across
 * restarts) or be pasted here. A pasted key goes to the server once (PUT /llm) and is held there
 * in memory only; this component keeps it in local state just until it is sent, never in the
 * store, local storage or the URL. The server never sends a key back: the panel shows only where
 * the key comes from.
 */
import { useEffect, useId, useState } from "react";
import { describeError } from "../api/client";
import { api, type LlmChange } from "../api/endpoints";
import type { LlmStatus } from "../api/types";
import { useSession } from "../state/session";
import { store, toast, useStore } from "../state/store";
import { Icon } from "./Icon";
import { Button, cx, Input, Segmented, Select } from "./ui";

type ProviderId = LlmStatus["provider"];

const KEY_HINT: Record<ProviderId, string> = { openrouter: "sk-or-…", anthropic: "sk-ant-…" };

const usd = (value: number) => (value < 0.01 ? `$${value.toFixed(4)}` : `$${value.toFixed(3)}`);

export async function refreshLlm(): Promise<LlmStatus | null> {
  try {
    const status = await api.llm();
    store.set({ llm: status });
    return status;
  } catch {
    return null;
  }
}

/** The label of the model that answers now, for text elsewhere in the console. */
export function useModelLabel(): string {
  const llm = useStore((s) => s.llm);
  if (!llm) return "Claude";
  if (llm.mode === "mock") return "the mock model";
  return llm.models.find((m) => m.id === llm.model)?.label ?? llm.model;
}

function Status({ llm }: { llm: LlmStatus }) {
  const live = llm.mode === "live";
  const tone = llm.last_error ? "error" : live ? "live" : "mock";
  const title = llm.last_error
    ? `The last live call failed (${llm.last_error}); questions are answered extractively until it works`
    : live
      ? "Questions reach Claude"
      : "No usable key: a deterministic mock model answers from the retrieved evidence, at no cost";
  return (
    <span
      title={title}
      className={cx(
        "inline-flex items-center gap-1.5 font-medium",
        tone === "error" && "text-rose-700 dark:text-rose-300",
        tone === "live" && "text-emerald-700 dark:text-emerald-300",
        tone === "mock" && "text-muted",
      )}
    >
      <span
        className={cx(
          "h-1.5 w-1.5 rounded-full",
          tone === "error" ? "bg-rose-500" : tone === "live" ? "bg-emerald-500" : "bg-slate-400",
        )}
      />
      {tone === "error" ? "Error" : tone === "live" ? "Live" : "Mock"}
    </span>
  );
}

export function ModelPanel({ className }: { className?: string }) {
  const llm = useStore((s) => s.llm);
  const { can, refreshInfo, label } = useSession();
  const [key, setKey] = useState("");
  const [changingKey, setChangingKey] = useState(false);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const modelId = useId();
  const keyId = useId();
  const editable = can("config:write");

  useEffect(() => {
    void refreshLlm();
    const timer = window.setInterval(() => {
      if (document.visibilityState === "visible") void refreshLlm();
    }, 30_000);
    return () => window.clearInterval(timer);
  }, [label]);

  const apply = async (change: LlmChange, done: string) => {
    setBusy(true);
    setError(null);
    try {
      store.set({ llm: await api.setLlm(change) });
      toast(done, "ok");
      void refreshInfo();
      return true;
    } catch (err) {
      setError(describeError(err));
      return false;
    } finally {
      setBusy(false);
    }
  };

  if (!llm) return null;

  const provider = llm.providers.find((p) => p.id === llm.provider);
  const providerLabel = provider?.label ?? llm.provider;
  const selected = llm.models.find((m) => m.id === llm.model);
  const askForKey = editable && (changingKey || !llm.key_source);

  const saveKey = async () => {
    const value = key.trim();
    if (!value) return;
    if (await apply({ provider: llm.provider, api_key: value }, `${providerLabel} key saved for this run.`)) {
      setKey("");
      setChangingKey(false);
    }
  };

  return (
    <section
      aria-label="Model and API key"
      className={cx("rounded-lg border border-line bg-surface-2 p-3 text-xs", className)}
      data-tour="model-panel"
    >
      <div className="mb-2 flex items-center justify-between gap-2">
        <label htmlFor={modelId} className="font-semibold text-text">
          Model
        </label>
        <Status llm={llm} />
      </div>

      <Select
        id={modelId}
        value={llm.model}
        disabled={!editable || busy}
        onChange={(e) => {
          const option = llm.models.find((m) => m.id === e.target.value);
          void apply({ model: e.target.value }, `${option?.label ?? e.target.value} now answers questions.`);
        }}
        className="h-7! w-full text-xs!"
        title={selected ? `${selected.note}. $${selected.usd_per_mtok_input} / $${selected.usd_per_mtok_output} per million input / output tokens` : undefined}
      >
        {llm.models.map((m, index) => (
          <option key={m.id} value={m.id}>
            {m.label}
            {index === 0 ? " (default)" : ""}
          </option>
        ))}
      </Select>

      <div className="mt-2 flex items-center justify-between gap-2">
        <span className="text-muted">Key</span>
        <Segmented<ProviderId>
          size="xs"
          label="API key provider"
          value={llm.provider}
          disabled={!editable || busy}
          options={llm.providers.map((p) => ({
            value: p.id,
            label: p.label,
            title: p.key_source === "env" ? "Key from .env" : p.key_source === "console" ? "Key set in the app" : "No key yet",
          }))}
          onChange={(next) => {
            if (next === llm.provider) return;
            setKey("");
            setChangingKey(false);
            const name = llm.providers.find((p) => p.id === next)?.label ?? next;
            void apply({ provider: next }, `${name} selected.`);
          }}
        />
      </div>

      {askForKey ? (
        <form
          className="mt-2 flex gap-1.5"
          onSubmit={(e) => {
            e.preventDefault();
            void saveKey();
          }}
        >
          <label htmlFor={keyId} className="sr-only">
            {providerLabel} API key
          </label>
          <Input
            id={keyId}
            type="password"
            value={key}
            onChange={(e) => setKey(e.target.value)}
            placeholder={`Paste ${KEY_HINT[llm.provider]} key`}
            autoComplete="off"
            spellCheck={false}
            disabled={busy}
            className="h-7! min-w-0 flex-1 px-2! font-mono text-xs!"
            data-1p-ignore
            data-lpignore="true"
          />
          <Button type="submit" size="xs" variant="primary" busy={busy} disabled={!key.trim()}>
            Save
          </Button>
        </form>
      ) : null}

      <div className="mt-2 flex items-center gap-1.5 text-[11px] text-muted">
        <Icon name={llm.key_source ? "lock" : "info"} size={12} className="shrink-0" />
        <span className="min-w-0 flex-1 truncate">
          {llm.key_source === "console"
            ? "Key set in app (memory only)"
            : llm.key_source === "env"
              ? "Key from .env"
              : "No key: mock answers"}
        </span>
        {editable && llm.key_source && !changingKey ? (
          <button type="button" className="font-medium text-accent hover:underline" onClick={() => setChangingKey(true)}>
            Change
          </button>
        ) : null}
        {editable && changingKey ? (
          <button
            type="button"
            className="font-medium text-muted hover:text-text hover:underline"
            onClick={() => {
              setKey("");
              setChangingKey(false);
            }}
          >
            Cancel
          </button>
        ) : null}
        {editable && llm.key_source === "console" && !changingKey ? (
          <button
            type="button"
            className="font-medium text-muted hover:text-rose-600 hover:underline"
            onClick={() => void apply({ clear_api_key: true }, `${providerLabel} key removed.`)}
          >
            Remove
          </button>
        ) : null}
      </div>

      <p className="mt-1 text-[11px] text-subtle" role={error ? "alert" : undefined}>
        {error ? (
          <span className="text-rose-700 dark:text-rose-300">{error}</span>
        ) : llm.last_error ? (
          <span className="text-rose-700 dark:text-rose-300">Last call failed: {llm.last_error}</span>
        ) : !editable ? (
          "Admin persona can change these."
        ) : selected ? (
          `≈ ${usd(selected.usd_per_question)} per new answer`
        ) : null}
      </p>
    </section>
  );
}
