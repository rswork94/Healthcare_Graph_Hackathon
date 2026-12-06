/**
 * The session: which persona (hospital + role) the console acts as, its key, scopes and the
 * service-wide context (info, SRE state, health) the header shows.
 *
 * Demo mode serves local keys at `/api/v1/demo/keys` (localhost only). They are re-issued at every
 * server start, so they are fetched on load and again on a 401. Only the persona *label* is kept
 * in local storage, never a key. Without demo keys a key can be pasted; it stays in memory.
 */
import { createContext, useCallback, useContext, useEffect, useMemo, useRef, useState, type ReactNode } from "react";
import { isApiError, setApiKey, setUnauthorizedHandler } from "../api/client";
import { api } from "../api/endpoints";
import type { InfoResponse, SreDescribe, WhoAmI } from "../api/types";
import { parsePersona, sortPersonaLabels, type Persona } from "../lib/personas";

const PERSONA_KEY = "hcgraph.persona";
const MANUAL_LABEL = "custom_key";

export interface SreView {
  state: "normal" | "elevated" | "open";
  reason: string;
  effectiveMaxHops: number | null;
  model: string;
  /** Where the state came from: the SRE endpoint, or the last answer (roles without telemetry). */
  source: "sre" | "answer";
  /** A demo drill holds the ladder: only synthetic traffic is degraded, people's answers are not. */
  drill?: boolean;
}

export interface Session {
  status: "loading" | "ready" | "no-keys" | "offline";
  labels: string[];
  label: string | null;
  persona: Persona | null;
  whoami: WhoAmI | null;
  scopes: Set<string>;
  info: InfoResponse | null;
  sre: SreDescribe | null;
  sreView: SreView | null;
  online: boolean;
  demoMode: boolean;
  can: (scope: string) => boolean;
  switchPersona: (label: string) => void;
  connectWithKey: (key: string) => Promise<boolean>;
  reportAnswerSre: (state: string, detail?: { reason?: string; maxHops?: number; model?: string }) => void;
  refreshSre: () => void;
  refreshInfo: () => void;
}

const SessionContext = createContext<Session | null>(null);

function savedLabel(): string | null {
  try {
    return sessionStorage.getItem(PERSONA_KEY);
  } catch {
    return null;
  }
}

function saveLabel(label: string): void {
  try {
    sessionStorage.setItem(PERSONA_KEY, label);
  } catch {
    // ignore
  }
}

function pickDefault(labels: string[]): string | null {
  const saved = savedLabel();
  if (saved && labels.includes(saved)) return saved;
  for (const preferred of ["alpha_admin", "alpha_operator", "alpha_viewer"]) if (labels.includes(preferred)) return preferred;
  return labels[0] ?? null;
}

export function SessionProvider({ children }: { children: ReactNode }) {
  const [status, setStatus] = useState<Session["status"]>("loading");
  const [keys, setKeys] = useState<Record<string, string>>({});
  const [label, setLabel] = useState<string | null>(null);
  const [whoami, setWhoami] = useState<WhoAmI | null>(null);
  const [info, setInfo] = useState<InfoResponse | null>(null);
  const [sre, setSre] = useState<SreDescribe | null>(null);
  const [answerSre, setAnswerSre] = useState<SreView | null>(null);
  const [online, setOnline] = useState(true);
  const [demoMode, setDemoMode] = useState(false);
  const labelRef = useRef<string | null>(null);
  labelRef.current = label;
  const keysRef = useRef<Record<string, string>>({});
  keysRef.current = keys;

  const loadKeys = useCallback(async (): Promise<Record<string, string> | null> => {
    try {
      const result = await api.demoKeys();
      setKeys(result.keys);
      setDemoMode(true);
      return result.keys;
    } catch (error) {
      if (isApiError(error)) {
        setDemoMode(false);
        return null;
      }
      throw error;
    }
  }, []);

  // First load: demo keys, then the default persona.
  useEffect(() => {
    let cancelled = false;
    const start = async () => {
      try {
        const loaded = await loadKeys();
        if (cancelled) return;
        if (!loaded || Object.keys(loaded).length === 0) {
          setStatus("no-keys");
          return;
        }
        const chosen = pickDefault(sortPersonaLabels(Object.keys(loaded)));
        setLabel(chosen);
        setApiKey(chosen ? (loaded[chosen] ?? null) : null);
        setStatus("ready");
      } catch {
        if (!cancelled) {
          setStatus("offline");
          setOnline(false);
        }
      }
    };
    void start();
    return () => {
      cancelled = true;
    };
  }, [loadKeys]);

  // A 401 means the server restarted and re-issued its demo keys: fetch them once and retry.
  useEffect(() => {
    setUnauthorizedHandler(async () => {
      const current = labelRef.current;
      if (!current || current === MANUAL_LABEL) return null;
      const fresh = await loadKeys().catch(() => null);
      const key = fresh?.[current] ?? null;
      setApiKey(key);
      return key;
    });
    return () => setUnauthorizedHandler(null);
  }, [loadKeys]);

  // Who am I, and the service info, whenever the persona changes.
  useEffect(() => {
    if (status !== "ready" || !label) return;
    let cancelled = false;
    setWhoami(null);
    setSre(null);
    setAnswerSre(null);
    api
      .whoami()
      .then((me) => !cancelled && setWhoami(me))
      .catch(() => !cancelled && setWhoami(null));
    api
      .info()
      .then((value) => !cancelled && setInfo(value))
      .catch(() => undefined);
    return () => {
      cancelled = true;
    };
  }, [status, label]);

  const scopes = useMemo(() => new Set(whoami?.scopes ?? []), [whoami]);
  const can = useCallback((scope: string) => scopes.has(scope), [scopes]);

  // SRE state for roles that may read telemetry; others see the state reported by their answers.
  const pollSre = useCallback(() => {
    if (!scopes.has("telemetry:read")) return;
    api
      .sre()
      .then((value) => setSre(value))
      .catch(() => undefined);
  }, [scopes]);

  useEffect(() => {
    if (!scopes.has("telemetry:read")) return;
    pollSre();
    const timer = window.setInterval(pollSre, 5000);
    return () => window.clearInterval(timer);
  }, [scopes, pollSre]);

  // Health probe: the header shows when the API is unreachable.
  useEffect(() => {
    const check = () =>
      api
        .health()
        .then(() => setOnline(true))
        .catch(() => setOnline(false));
    const timer = window.setInterval(check, 15000);
    return () => window.clearInterval(timer);
  }, []);

  const switchPersona = useCallback((next: string) => {
    const key = keysRef.current[next];
    if (!key) return;
    setApiKey(key);
    saveLabel(next);
    setLabel(next);
  }, []);

  const connectWithKey = useCallback(async (key: string) => {
    setApiKey(key.trim());
    try {
      const me = await api.whoami();
      setKeys({ [MANUAL_LABEL]: key.trim() });
      setLabel(MANUAL_LABEL);
      setWhoami(me);
      setStatus("ready");
      return true;
    } catch {
      setApiKey(null);
      return false;
    }
  }, []);

  const reportAnswerSre = useCallback<Session["reportAnswerSre"]>((state, detail) => {
    if (state !== "normal" && state !== "elevated" && state !== "open") return;
    setAnswerSre({
      state,
      reason: detail?.reason ?? "",
      effectiveMaxHops: detail?.maxHops ?? null,
      model: detail?.model ?? "",
      source: "answer",
    });
  }, []);

  const refreshInfo = useCallback(() => {
    api
      .info()
      .then(setInfo)
      .catch(() => undefined);
  }, []);

  const persona = useMemo(() => {
    if (!label) return null;
    if (label === MANUAL_LABEL && whoami) {
      const parsed = parsePersona(`${whoami.hospital_tenant_id.replace(/^hosp_/, "")}_${whoami.role}`);
      return { ...parsed, label };
    }
    return parsePersona(label);
  }, [label, whoami]);

  const sreView = useMemo<SreView | null>(() => {
    if (sre) {
      return {
        state: sre.state.state,
        reason: sre.state.reason,
        effectiveMaxHops: sre.state.effective_max_hops,
        model: sre.state.model,
        source: "sre",
        drill: Boolean(sre.drill),
      };
    }
    return answerSre;
  }, [sre, answerSre]);

  const value = useMemo<Session>(
    () => ({
      status,
      labels: sortPersonaLabels(Object.keys(keys)),
      label,
      persona,
      whoami,
      scopes,
      info,
      sre,
      sreView,
      online,
      demoMode,
      can,
      switchPersona,
      connectWithKey,
      reportAnswerSre,
      refreshSre: pollSre,
      refreshInfo,
    }),
    [status, keys, label, persona, whoami, scopes, info, sre, sreView, online, demoMode, can, switchPersona, connectWithKey, reportAnswerSre, pollSre, refreshInfo],
  );

  return <SessionContext.Provider value={value}>{children}</SessionContext.Provider>;
}

export function useSession(): Session {
  const session = useContext(SessionContext);
  if (!session) throw new Error("useSession outside SessionProvider");
  return session;
}
