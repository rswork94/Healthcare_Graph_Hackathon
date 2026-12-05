/**
 * Hash routing: `#/graph?focus=drug:rxnorm:1364430`. The API serves the built UI as static files at
 * `/`, so hash routes make every deep link work without server-side fallbacks.
 */
import { useMemo, useSyncExternalStore } from "react";

export type ScreenId = "query" | "graph" | "dag" | "ops" | "redteam" | "eval" | "admin";

export interface Route {
  screen: ScreenId;
  /** Path segments after the screen, e.g. `#/trace/tr-1` gives screen "query" and rest ["tr-1"]. */
  rest: string[];
  params: URLSearchParams;
  /** `#/trace/<id>`: a trace permalink, shown in the query console. */
  traceId: string | null;
}

const SCREENS: ScreenId[] = ["query", "graph", "dag", "ops", "redteam", "eval", "admin"];

export function parseHash(hash: string): Route {
  const raw = hash.replace(/^#/, "");
  const [pathPart = "", queryPart = ""] = raw.split("?", 2) as [string?, string?];
  const segments = pathPart
    .split("/")
    .filter(Boolean)
    .map((s) => {
      try {
        return decodeURIComponent(s);
      } catch {
        return s;
      }
    });
  const params = new URLSearchParams(queryPart);
  const head = segments[0] ?? "query";
  if (head === "trace") {
    return { screen: "query", rest: segments.slice(1), params, traceId: segments.slice(1).join("/") || null };
  }
  const screen = (SCREENS as string[]).includes(head) ? (head as ScreenId) : "query";
  return { screen, rest: segments.slice(1), params, traceId: null };
}

export function buildHash(screen: ScreenId | "trace", rest: string[] = [], params?: Record<string, string | undefined>): string {
  const path = [screen, ...rest.map((s) => encodeURIComponent(s))].join("/");
  const search = new URLSearchParams();
  for (const [key, value] of Object.entries(params ?? {})) if (value !== undefined && value !== "") search.set(key, value);
  const qs = search.toString();
  return `#/${path}${qs ? `?${qs}` : ""}`;
}

export function navigate(hash: string): void {
  if (window.location.hash === hash) return;
  window.location.hash = hash;
}

export function tracePermalink(traceId: string): string {
  const { origin, pathname } = window.location;
  return `${origin}${pathname}${buildHash("trace", [traceId])}`;
}

function subscribe(callback: () => void): () => void {
  window.addEventListener("hashchange", callback);
  return () => window.removeEventListener("hashchange", callback);
}

function snapshot(): string {
  return window.location.hash;
}

export function useHash(): string {
  return useSyncExternalStore(subscribe, snapshot, () => "");
}

export function useRoute(): Route {
  const hash = useHash();
  return useMemo(() => parseHash(hash), [hash]);
}
