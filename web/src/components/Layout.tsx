/** App shell: header, side navigation (a drawer below lg), degraded banner, disclaimer and overlays. */
import { useEffect, useState, type ReactNode } from "react";
import { buildHash, navigate, type ScreenId } from "../lib/router";
import { useSession } from "../state/session";
import { store, useStore } from "../state/store";
import { Header } from "./Header";
import { Icon } from "./Icon";
import { ModelPanel } from "./ModelPanel";
import { NAV } from "./nav";
import { cx, IconButton } from "./ui";

function SideNav({ current, onNavigate }: { current: ScreenId; onNavigate?: () => void }) {
  return (
    <nav aria-label="Main" className="flex flex-col gap-0.5 p-2" data-tour="nav">
      {NAV.map((item, index) => {
        const active = item.id === current;
        return (
          <a
            key={item.id}
            href={buildHash(item.id)}
            onClick={onNavigate}
            aria-current={active ? "page" : undefined}
            title={`${item.label} (Alt+${index + 1})`}
            className={cx(
              "group flex items-center gap-2.5 rounded-lg px-2.5 py-2 text-sm transition-colors",
              active ? "bg-accent-soft font-semibold text-text" : "text-muted hover:bg-surface-2 hover:text-text",
            )}
          >
            <span
              className={cx(
                "inline-flex h-7 w-7 shrink-0 items-center justify-center rounded-md",
                active ? "bg-accent text-accent-fg" : "bg-surface-2 text-muted group-hover:text-text",
              )}
            >
              <Icon name={item.icon} size={15} />
            </span>
            <span className="min-w-0">
              <span className="block truncate">{item.label}</span>
              <span className="block truncate text-[11px] font-normal text-subtle">{item.description}</span>
            </span>
          </a>
        );
      })}
    </nav>
  );
}

function DegradedBanner() {
  const { sreView } = useSession();
  // A demo drill degrades synthetic traffic only: people's answers are unaffected, so no banner.
  if (!sreView || sreView.state === "normal" || sreView.drill) return null;
  const open = sreView.state === "open";
  return (
    <div
      role="status"
      className={cx(
        "flex flex-wrap items-center gap-x-3 gap-y-1 border-b px-4 py-2 text-sm",
        open
          ? "border-rose-200 bg-rose-50 text-rose-900 dark:border-rose-900 dark:bg-rose-950/70 dark:text-rose-100"
          : "border-amber-200 bg-amber-50 text-amber-950 dark:border-amber-900 dark:bg-amber-950/70 dark:text-amber-100",
      )}
    >
      <Icon name="alert" size={16} />
      <strong className="font-semibold">Answers are degraded.</strong>
      <span>
        {open
          ? "The circuit breaker is open: answers are cache hits and extractive summaries only."
          : `The SRE ladder is elevated: ${sreView.effectiveMaxHops ?? 1}-hop retrieval${sreView.model ? `, ${sreView.model}` : ""}.`}
        {sreView.reason ? ` Reason: ${sreView.reason}.` : ""}
      </span>
      <a href={buildHash("ops")} className="ml-auto font-medium underline underline-offset-2">
        Open operations
      </a>
    </div>
  );
}

function Toasts() {
  const toasts = useStore((s) => s.toasts);
  return (
    <div className="pointer-events-none fixed right-3 bottom-12 z-[70] flex w-[min(24rem,calc(100vw-1.5rem))] flex-col gap-2" aria-live="polite">
      {toasts.map((t) => (
        <div
          key={t.id}
          className={cx(
            "pointer-events-auto flex items-start gap-2 rounded-lg border px-3 py-2 text-sm shadow-lg animate-fade-in",
            t.tone === "ok" && "border-emerald-200 bg-emerald-50 text-emerald-900 dark:border-emerald-800 dark:bg-emerald-950 dark:text-emerald-100",
            t.tone === "bad" && "border-rose-200 bg-rose-50 text-rose-900 dark:border-rose-800 dark:bg-rose-950 dark:text-rose-100",
            t.tone === "info" && "border-line bg-surface text-text",
          )}
        >
          <Icon name={t.tone === "ok" ? "check" : t.tone === "bad" ? "alert" : "info"} size={16} className="mt-0.5 shrink-0" />
          <span className="min-w-0 flex-1">{t.text}</span>
          <button
            type="button"
            aria-label="Dismiss"
            className="text-current opacity-60 hover:opacity-100"
            onClick={() => store.set((s) => ({ toasts: s.toasts.filter((x) => x.id !== t.id) }))}
          >
            <Icon name="x" size={14} />
          </button>
        </div>
      ))}
    </div>
  );
}

export function Layout({ current, children, overlays }: { current: ScreenId; children: ReactNode; overlays: ReactNode }) {
  const [menuOpen, setMenuOpen] = useState(false);

  // Global shortcuts: Ctrl/Cmd+K palette, Alt+1..7 screens.
  useEffect(() => {
    const onKey = (event: KeyboardEvent) => {
      if ((event.metaKey || event.ctrlKey) && event.key.toLowerCase() === "k") {
        event.preventDefault();
        store.set((s) => ({ paletteOpen: !s.paletteOpen }));
        return;
      }
      if (event.altKey && !event.metaKey && !event.ctrlKey && /^Digit[1-7]$/.test(event.code)) {
        const item = NAV[Number(event.code.slice(5)) - 1];
        if (item) {
          event.preventDefault();
          navigate(buildHash(item.id));
        }
      }
    };
    window.addEventListener("keydown", onKey);
    return () => window.removeEventListener("keydown", onKey);
  }, []);

  useEffect(() => {
    if (!menuOpen) return;
    const onKey = (event: KeyboardEvent) => event.key === "Escape" && setMenuOpen(false);
    window.addEventListener("keydown", onKey);
    return () => window.removeEventListener("keydown", onKey);
  }, [menuOpen]);

  return (
    <div className="flex min-h-full flex-col">
      <a
        href="#main"
        onClick={(e) => {
          e.preventDefault();
          document.getElementById("main")?.focus();
        }}
        className="sr-only z-50 rounded-md bg-accent px-3 py-2 text-accent-fg focus:not-sr-only focus:fixed focus:top-2 focus:left-2"
      >
        Skip to content
      </a>
      <Header onMenu={() => setMenuOpen(true)} />
      <div className="flex min-h-0 flex-1">
        <aside className="sticky top-14 hidden h-[calc(100vh-3.5rem-2rem)] w-64 shrink-0 flex-col overflow-y-auto border-r border-line bg-surface lg:flex">
          <SideNav current={current} />
          <div className="mx-3 mt-2 rounded-lg border border-line bg-surface-2 p-3 text-xs text-muted">
            <div className="mb-1 flex items-center gap-1.5 font-semibold text-text">
              <Icon name="command" size={13} /> Shortcuts
            </div>
            <div>Ctrl/Cmd+K: command palette</div>
            <div>Alt+1 to Alt+7: switch screen</div>
            <div>/ : focus the question box</div>
          </div>
          <ModelPanel className="mx-3 mt-auto mb-3 pt-3" />
        </aside>
        {menuOpen ? (
          <div className="fixed inset-0 z-50 lg:hidden" role="dialog" aria-modal="true" aria-label="Navigation">
            <div className="absolute inset-0 bg-slate-950/40" onClick={() => setMenuOpen(false)} />
            <div className="absolute inset-y-0 left-0 flex w-72 max-w-[85vw] flex-col bg-surface shadow-2xl animate-fade-in">
              <div className="flex h-14 items-center justify-between border-b border-line px-3">
                <span className="text-sm font-semibold">hcgraph</span>
                <IconButton icon="x" label="Close navigation" onClick={() => setMenuOpen(false)} />
              </div>
              <div className="flex flex-1 flex-col overflow-y-auto">
                <SideNav current={current} onNavigate={() => setMenuOpen(false)} />
                <ModelPanel className="mx-3 mt-auto mb-3" />
              </div>
            </div>
          </div>
        ) : null}
        <div className="flex min-w-0 flex-1 flex-col">
          <DegradedBanner />
          <main id="main" tabIndex={-1} className="min-w-0 flex-1 px-3 py-4 outline-none sm:px-5 lg:px-6">
            {children}
          </main>
        </div>
      </div>
      <footer className="sticky bottom-0 z-30 flex h-8 items-center gap-2 border-t border-amber-200 bg-amber-50 px-3 text-[11px] text-amber-950 sm:text-xs dark:border-amber-900/60 dark:bg-amber-950 dark:text-amber-100">
        <Icon name="alert" size={13} className="shrink-0" />
        <span className="truncate">
          <strong>Synthetic data, not for clinical use.</strong> Protocol-level reference only; not a diagnosis,
          prescription or medical advice.
        </span>
      </footer>
      <Toasts />
      {overlays}
    </div>
  );
}
