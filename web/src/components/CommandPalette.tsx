/** Ctrl/Cmd+K: jump to screens, switch persona, run sample questions, search graph entities. */
import { useEffect, useMemo, useRef, useState, type KeyboardEvent as ReactKeyboardEvent } from "react";
import { api } from "../api/endpoints";
import type { GraphNode } from "../api/types";
import { entityColor } from "../lib/colors";
import { humanize } from "../lib/format";
import { parsePersona, sampleQuestions } from "../lib/personas";
import { buildHash, navigate } from "../lib/router";
import { useSession } from "../state/session";
import { store, toggleTheme, useStore } from "../state/store";
import { Icon, type IconName } from "./Icon";
import { NAV } from "./nav";
import { cx, Kbd } from "./ui";

interface Command {
  id: string;
  group: string;
  label: string;
  hint?: string;
  icon: IconName;
  color?: string;
  keywords?: string;
  run: () => void;
}

function score(text: string, query: string): number {
  if (!query) return 1;
  const hay = text.toLowerCase();
  const needle = query.toLowerCase().trim();
  if (hay.includes(needle)) return 2 - hay.indexOf(needle) / Math.max(1, hay.length);
  // all words present, in any order
  const words = needle.split(/\s+/).filter(Boolean);
  return words.every((w) => hay.includes(w)) ? 0.5 : 0;
}

export function askQuestion(text: string): void {
  store.set({ draft: text });
  navigate(buildHash("query", [], { ask: "1" }));
}

export function CommandPalette() {
  const open = useStore((s) => s.paletteOpen);
  const session = useSession();
  const [query, setQuery] = useState("");
  const [active, setActive] = useState(0);
  const [entities, setEntities] = useState<GraphNode[]>([]);
  const input = useRef<HTMLInputElement>(null);
  const list = useRef<HTMLDivElement>(null);
  const canGraph = session.can("graph:read");

  const close = () => store.set({ paletteOpen: false });

  useEffect(() => {
    if (open) {
      setQuery("");
      setActive(0);
      setEntities([]);
      window.setTimeout(() => input.current?.focus(), 10);
    }
  }, [open]);

  // Entity search (debounced) once the query is long enough.
  useEffect(() => {
    if (!open || query.trim().length < 3 || !canGraph) {
      setEntities([]);
      return;
    }
    const controller = new AbortController();
    const timer = window.setTimeout(() => {
      api
        .graphSearch(query.trim(), controller.signal)
        .then((r) => setEntities(r.results.slice(0, 6)))
        .catch(() => setEntities([]));
    }, 220);
    return () => {
      window.clearTimeout(timer);
      controller.abort();
    };
  }, [open, query, canGraph]);

  const commands = useMemo<Command[]>(() => {
    const out: Command[] = NAV.map((item, index) => ({
      id: `nav:${item.id}`,
      group: "Go to",
      label: item.label,
      hint: `Alt+${index + 1}`,
      icon: item.icon,
      keywords: item.description,
      run: () => navigate(buildHash(item.id)),
    }));
    out.push(
      { id: "theme", group: "Actions", label: "Toggle light / dark theme", icon: "moon", run: toggleTheme },
      { id: "tour", group: "Actions", label: "Start the guided tour", icon: "help", run: () => store.set({ tourStep: 0 }) },
      { id: "about", group: "Actions", label: "About this system (versions, models, flags)", icon: "info", run: () => store.set({ aboutOpen: true }) },
      {
        id: "new-thread",
        group: "Actions",
        label: "New conversation thread",
        icon: "thread",
        run: () => {
          store.set({ threadId: null, turns: [] });
          navigate(buildHash("query"));
        },
      },
    );
    for (const label of session.labels) {
      const p = parsePersona(label);
      out.push({
        id: `persona:${label}`,
        group: "Switch persona",
        label: `${p.hospital} · ${humanize(p.role)}`,
        icon: "user",
        hint: label === session.label ? "current" : undefined,
        run: () => session.switchPersona(label),
      });
    }
    if (session.persona) {
      for (const sample of sampleQuestions(session.persona)) {
        out.push({
          id: `ask:${sample.text}`,
          group: "Ask a sample question",
          label: sample.text,
          hint: sample.tag,
          icon: "chat",
          run: () => askQuestion(sample.text),
        });
      }
    }
    return out;
  }, [session]);

  const results = useMemo(() => {
    const ranked = commands
      .map((c) => ({ c, s: score(`${c.label} ${c.keywords ?? ""} ${c.group}`, query) }))
      .filter((x) => x.s > 0)
      .sort((a, b) => b.s - a.s)
      .map((x) => x.c);
    const entityCommands: Command[] = entities.map((e) => ({
      id: `entity:${e.id}`,
      group: "Knowledge graph",
      label: e.name,
      hint: e.type,
      icon: "target",
      color: entityColor(e.type),
      run: () => navigate(buildHash("graph", [], { focus: e.id })),
    }));
    const all = [...entityCommands, ...ranked];
    return query ? all.slice(0, 40) : all;
  }, [commands, entities, query]);

  useEffect(() => setActive(0), [query, entities.length]);

  useEffect(() => {
    list.current?.querySelector(`[data-index="${active}"]`)?.scrollIntoView({ block: "nearest" });
  }, [active]);

  if (!open) return null;

  const onKey = (event: ReactKeyboardEvent) => {
    if (event.key === "ArrowDown") {
      event.preventDefault();
      setActive((i) => Math.min(results.length - 1, i + 1));
    } else if (event.key === "ArrowUp") {
      event.preventDefault();
      setActive((i) => Math.max(0, i - 1));
    } else if (event.key === "Enter") {
      event.preventDefault();
      const command = results[active];
      if (command) {
        close();
        command.run();
      }
    } else if (event.key === "Escape") {
      close();
    }
  };

  let lastGroup = "";
  return (
    <div className="fixed inset-0 z-[80] flex items-start justify-center p-3 pt-[12vh]" role="presentation">
      <div className="absolute inset-0 bg-slate-950/50 backdrop-blur-[1px]" onClick={close} />
      <div
        role="dialog"
        aria-modal="true"
        aria-label="Command palette"
        className="relative w-full max-w-xl overflow-hidden rounded-xl border border-line bg-surface shadow-2xl animate-fade-in"
      >
        <div className="flex items-center gap-2 border-b border-line px-3">
          <Icon name="search" size={16} className="text-muted" />
          <input
            ref={input}
            value={query}
            onChange={(e) => setQuery(e.target.value)}
            onKeyDown={onKey}
            placeholder="Jump to a screen, switch persona, ask a sample, find an entity…"
            aria-label="Command"
            aria-controls="palette-results"
            aria-activedescendant={results[active] ? `cmd-${active}` : undefined}
            className="h-12 flex-1 bg-transparent text-sm text-text outline-none placeholder:text-subtle"
          />
          <Kbd>Esc</Kbd>
        </div>
        <div ref={list} id="palette-results" role="listbox" className="max-h-[55vh] overflow-y-auto py-1">
          {results.length === 0 ? (
            <div className="px-4 py-6 text-center text-sm text-muted">No matches.</div>
          ) : (
            results.map((command, index) => {
              const header = command.group !== lastGroup ? command.group : null;
              lastGroup = command.group;
              return (
                <div key={command.id}>
                  {header ? (
                    <div className="px-3 pt-2 pb-1 text-[11px] font-semibold tracking-wide text-subtle uppercase">{header}</div>
                  ) : null}
                  <div
                    id={`cmd-${index}`}
                    data-index={index}
                    role="option"
                    aria-selected={index === active}
                    onMouseMove={() => setActive(index)}
                    onClick={() => {
                      close();
                      command.run();
                    }}
                    className={cx(
                      "mx-1 flex cursor-pointer items-center gap-2.5 rounded-lg px-2.5 py-2 text-sm",
                      index === active ? "bg-accent-soft text-text" : "text-text",
                    )}
                  >
                    {command.color ? (
                      <span className="h-2.5 w-2.5 shrink-0 rounded-full" style={{ background: command.color }} />
                    ) : (
                      <Icon name={command.icon} size={15} className="shrink-0 text-muted" />
                    )}
                    <span className="min-w-0 flex-1 truncate">{command.label}</span>
                    {command.hint ? <span className="shrink-0 text-xs text-subtle">{command.hint}</span> : null}
                  </div>
                </div>
              );
            })
          )}
        </div>
        <div className="flex items-center gap-3 border-t border-line px-3 py-2 text-[11px] text-subtle">
          <span className="flex items-center gap-1">
            <Kbd>↑</Kbd>
            <Kbd>↓</Kbd> move
          </span>
          <span className="flex items-center gap-1">
            <Kbd>Enter</Kbd> run
          </span>
          <span className="ml-auto">Type 3+ letters to search the knowledge graph</span>
        </div>
      </div>
    </div>
  );
}
