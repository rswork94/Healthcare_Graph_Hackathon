/** Header: brand, persona switcher, SRE status pill, theme, palette, tour and about. */
import { useEffect, useRef, useState, type KeyboardEvent as ReactKeyboardEvent } from "react";
import { breakerTone } from "../lib/colors";
import { humanize } from "../lib/format";
import { parsePersona, ROLE_DESCRIPTIONS } from "../lib/personas";
import { buildHash, navigate } from "../lib/router";
import { useSession } from "../state/session";
import { store, toggleTheme, useStore } from "../state/store";
import { Icon } from "./Icon";
import { Badge, cx, DOT, IconButton, Kbd } from "./ui";

export function PersonaSwitcher() {
  const { labels, label, persona, switchPersona, whoami, can } = useSession();
  const [open, setOpen] = useState(false);
  const root = useRef<HTMLDivElement>(null);
  const items = useRef<(HTMLButtonElement | null)[]>([]);

  useEffect(() => {
    if (!open) return;
    const onDown = (event: MouseEvent) => {
      if (!root.current?.contains(event.target as Node)) setOpen(false);
    };
    const onKey = (event: KeyboardEvent) => {
      if (event.key === "Escape") setOpen(false);
    };
    window.addEventListener("mousedown", onDown);
    window.addEventListener("keydown", onKey);
    const selected = Math.max(0, labels.indexOf(label ?? ""));
    window.setTimeout(() => items.current[selected]?.focus(), 10);
    return () => {
      window.removeEventListener("mousedown", onDown);
      window.removeEventListener("keydown", onKey);
    };
  }, [open, labels, label]);

  const onMenuKey = (event: ReactKeyboardEvent) => {
    if (event.key !== "ArrowDown" && event.key !== "ArrowUp") return;
    event.preventDefault();
    const index = items.current.findIndex((el) => el === document.activeElement);
    const next = (index + (event.key === "ArrowDown" ? 1 : -1) + labels.length) % labels.length;
    items.current[next]?.focus();
  };

  if (!persona) return null;
  let lastTenant = "";
  return (
    <div className="relative" ref={root} data-tour="persona">
      <button
        type="button"
        aria-haspopup="menu"
        aria-expanded={open}
        onClick={() => setOpen((v) => !v)}
        className="inline-flex h-9 max-w-[16rem] items-center gap-2 rounded-lg border border-line bg-surface px-2.5 text-left text-sm hover:border-line-strong"
      >
        <span className="inline-flex h-6 w-6 shrink-0 items-center justify-center rounded-md bg-accent-soft text-xs font-bold text-accent">
          {persona.short.charAt(0)}
        </span>
        <span className="hidden min-w-0 flex-col leading-tight sm:flex">
          <span className="truncate text-xs font-semibold text-text">{persona.hospital}</span>
          <span className="truncate text-[11px] text-muted">
            {humanize(whoami?.role ?? persona.role)}
            {can("query:all_hospitals") ? " · all hospitals" : ""}
          </span>
        </span>
        <Icon name="chevronDown" size={14} className="shrink-0 text-muted" />
      </button>
      {open ? (
        <div
          role="menu"
          aria-label="Switch persona"
          onKeyDown={onMenuKey}
          className="absolute right-0 z-50 mt-1.5 w-80 overflow-hidden rounded-xl border border-line bg-surface py-1 shadow-xl animate-fade-in sm:left-0 sm:right-auto"
        >
          <div className="px-3 pt-1.5 pb-1 text-[11px] text-muted">
            Each persona is a demo API key: one hospital (tenant) and one role. The tenant always comes from the key.
          </div>
          {labels.map((l, index) => {
            const p = parsePersona(l);
            const header = p.tenantId !== lastTenant ? p.hospital : null;
            lastTenant = p.tenantId;
            return (
              <div key={l}>
                {header ? (
                  <div className="mt-1 border-t border-line px-3 pt-2 pb-1 text-[11px] font-semibold tracking-wide text-subtle uppercase">
                    {header}
                  </div>
                ) : null}
                <button
                  ref={(el) => {
                    items.current[index] = el;
                  }}
                  role="menuitemradio"
                  aria-checked={l === label}
                  type="button"
                  onClick={() => {
                    switchPersona(l);
                    setOpen(false);
                  }}
                  className={cx(
                    "flex w-full items-start gap-2 px-3 py-1.5 text-left hover:bg-surface-2 focus:bg-surface-2",
                    l === label && "bg-accent-soft/50",
                  )}
                >
                  <span className="mt-0.5 w-4 shrink-0 text-accent">{l === label ? <Icon name="check" size={14} /> : null}</span>
                  <span className="min-w-0">
                    <span className="block text-sm font-medium text-text">{humanize(p.role)}</span>
                    <span className="block text-xs text-muted">{ROLE_DESCRIPTIONS[p.role] ?? "Custom role"}</span>
                  </span>
                </button>
              </div>
            );
          })}
        </div>
      ) : null}
    </div>
  );
}

export function SrePill() {
  const { sreView, can } = useSession();
  const drill = Boolean(sreView?.drill) && sreView?.state !== "normal";
  const state = drill ? "normal" : (sreView?.state ?? "normal");
  const tone = breakerTone(sreView ? state : null);
  const detail = sreView
    ? drill
      ? "Demo drill · your answers unaffected"
      : state === "normal"
        ? "All answers at full depth"
        : `${sreView.effectiveMaxHops ?? "?"} hop${sreView.effectiveMaxHops === 1 ? "" : "s"} · ${sreView.model || "fallback"}`
    : "No reading yet";
  const title = sreView
    ? drill
      ? `A demo drill is running: injected faults degrade synthetic demo traffic only (the ladder is ${sreView.state} for it). Your questions are answered normally.`
      : `SRE ladder: ${state}${sreView.reason ? ` (${sreView.reason})` : ""}. ${
          sreView.source === "answer" ? "Reported by your last answer." : "Live from the SRE agent."
        }`
    : "SRE state appears after the first answer (this role cannot read telemetry).";
  return (
    <button
      type="button"
      title={title}
      data-tour="sre-pill"
      onClick={() => (can("telemetry:read") ? navigate(buildHash("ops")) : undefined)}
      className="hidden h-9 items-center gap-2 rounded-lg border border-line bg-surface px-2.5 text-xs hover:border-line-strong md:inline-flex"
    >
      <span className="relative flex h-2.5 w-2.5">
        {state !== "normal" ? (
          <span className={cx("absolute inline-flex h-full w-full animate-ping rounded-full opacity-60", DOT[tone])} />
        ) : null}
        <span className={cx("relative inline-flex h-2.5 w-2.5 rounded-full", DOT[tone])} />
      </span>
      <span className="flex flex-col items-start leading-tight">
        <span className="font-semibold text-text">SRE {sreView ? state : "–"}</span>
        <span className="text-[11px] text-muted">{detail}</span>
      </span>
    </button>
  );
}

export function Header({ onMenu }: { onMenu: () => void }) {
  const { info, online } = useSession();
  const theme = useStore((s) => s.theme);
  const isMac = typeof navigator !== "undefined" && /Mac|iPhone|iPad/.test(navigator.platform);
  return (
    <header className="sticky top-0 z-40 border-b border-line bg-surface/90 backdrop-blur supports-[backdrop-filter]:bg-surface/75">
      <div className="flex h-14 items-center gap-2 px-3 sm:px-4">
        <IconButton icon="menu" label="Open navigation" className="lg:hidden" onClick={onMenu} />
        <a href={buildHash("query")} className="flex shrink-0 items-center gap-2" aria-label="hcgraph home">
          <img src="/favicon.svg" alt="" width={28} height={28} className="rounded-lg" />
          <span className="hidden flex-col leading-tight sm:flex">
            <span className="text-sm font-semibold tracking-tight text-text">hcgraph</span>
            <span className="text-[11px] text-muted">Healthcare Graph RAG</span>
          </span>
        </a>
        <div className="ml-1 hidden items-center gap-1.5 xl:flex">
          <Badge tone="warn" icon="alert" title="Every document is synthetic. Not for clinical use.">
            Synthetic data
          </Badge>
          {info?.mock_llm ? (
            <Badge tone="info" title="Mock mode: a deterministic stand-in answers instead of Claude. No API key, no cost.">
              Mock LLM
            </Badge>
          ) : info ? (
            <Badge tone="violet" title={`Primary ${info.primary_model}, fallback ${info.fallback_model}`}>
              {info.primary_model}
            </Badge>
          ) : null}
          {!online ? (
            <Badge tone="bad" dot>
              API unreachable
            </Badge>
          ) : null}
        </div>
        <div className="ml-auto flex items-center gap-1.5">
          <button
            type="button"
            onClick={() => store.set({ paletteOpen: true })}
            className="hidden h-9 items-center gap-2 rounded-lg border border-line bg-surface-2 px-2.5 text-sm text-muted hover:text-text md:inline-flex"
            aria-label="Open the command palette"
            data-tour="palette"
          >
            <Icon name="search" size={14} />
            <span className="hidden lg:inline">Search or jump to…</span>
            <span className="flex items-center gap-0.5">
              <Kbd>{isMac ? "⌘" : "Ctrl"}</Kbd>
              <Kbd>K</Kbd>
            </span>
          </button>
          <IconButton icon="search" label="Command palette" className="md:hidden" onClick={() => store.set({ paletteOpen: true })} />
          <SrePill />
          <PersonaSwitcher />
          <IconButton
            icon={theme === "dark" ? "sun" : "moon"}
            label={theme === "dark" ? "Switch to light theme" : "Switch to dark theme"}
            onClick={toggleTheme}
          />
          <IconButton icon="help" label="Guided tour" onClick={() => store.set({ tourStep: 0 })} className="hidden sm:inline-flex" />
          <IconButton icon="info" label="About this system" onClick={() => store.set({ aboutOpen: true })} />
        </div>
      </div>
    </header>
  );
}
