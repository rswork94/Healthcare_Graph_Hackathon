import { useCallback, useEffect, useRef, useState } from "react";
import { isApiError } from "../api/client";
import { useSession } from "./session";

export interface ApiState<T> {
  data: T | null;
  error: unknown;
  loading: boolean;
  reload: () => void;
  setData: (value: T | null) => void;
}

/**
 * Fetch on mount, when `deps` change, when the persona changes, and every `poll` ms.
 * Pass `enabled: false` to skip the call (for example when the persona lacks the scope, so the
 * server does not record an access denial for a request the UI never needed to make).
 */
export function useApi<T>(
  fetcher: () => Promise<T>,
  deps: unknown[] = [],
  options: { poll?: number; enabled?: boolean; keepPrevious?: boolean } = {},
): ApiState<T> {
  const { poll, enabled = true, keepPrevious = true } = options;
  const { label, status } = useSession();
  const [data, setData] = useState<T | null>(null);
  const [error, setError] = useState<unknown>(null);
  const [loading, setLoading] = useState<boolean>(enabled);
  const [tick, setTick] = useState(0);
  const fetcherRef = useRef(fetcher);
  fetcherRef.current = fetcher;
  const active = enabled && status === "ready";

  useEffect(() => {
    if (!active) {
      setLoading(false);
      return;
    }
    let cancelled = false;
    setLoading(true);
    if (!keepPrevious) setData(null);
    fetcherRef
      .current()
      .then((value) => {
        if (cancelled) return;
        setData(value);
        setError(null);
      })
      .catch((err: unknown) => {
        if (cancelled) return;
        setError(err);
        if (!keepPrevious) setData(null);
      })
      .finally(() => {
        if (!cancelled) setLoading(false);
      });
    return () => {
      cancelled = true;
    };
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [active, label, tick, ...deps]);

  // Persona changed: drop data that belonged to the previous tenant.
  useEffect(() => {
    setData(null);
    setError(null);
  }, [label]);

  // A missing endpoint, a switched-off feature or a missing scope will not fix itself between polls:
  // stop polling until something calls reload() (for example after switching the flag on).
  const settled = isApiError(error) && (error.unavailable || error.flagOff !== null || error.status === 403);

  useEffect(() => {
    if (!poll || !active || settled) return;
    const timer = window.setInterval(() => {
      if (document.visibilityState === "visible") setTick((t) => t + 1);
    }, poll);
    return () => window.clearInterval(timer);
  }, [poll, active, settled]);

  const reload = useCallback(() => setTick((t) => t + 1), []);
  return { data, error, loading, reload, setData };
}
