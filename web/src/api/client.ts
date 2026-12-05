/**
 * Thin typed fetch client for the hcgraph API.
 *
 * - Every call carries the current persona's key in `X-API-Key`. The tenant comes from that key on the
 *   server and is never sent in a body.
 * - Demo keys are re-issued at every server start, so a 401 triggers one refresh of the keys
 *   (`setUnauthorizedHandler`) and one retry.
 * - Nothing here logs request or response bodies: query text and answers may carry PHI.
 */

export class ApiError extends Error {
  readonly status: number;
  readonly detail: string;
  readonly path: string;

  constructor(status: number, detail: string, path: string) {
    super(`${status} ${detail}`);
    this.name = "ApiError";
    this.status = status;
    this.detail = detail;
    this.path = path;
  }

  /** The server does not provide this endpoint (yet): render a quiet "not available" state. */
  get unavailable(): boolean {
    if (this.status === 405 || this.status === 501) return true;
    return this.status === 404 && /^not found$/i.test(this.detail.trim());
  }

  /** A feature flag switched off on the server, e.g. `feature 'chaos' is switched off`. */
  get flagOff(): string | null {
    if (this.status !== 404) return null;
    const match = /feature '([\w-]+)' is switched off/i.exec(this.detail);
    return match?.[1] ?? null;
  }

  /** The persona's role lacks a scope, e.g. `role 'viewer' lacks scope 'telemetry:read'`. */
  get missingScope(): string | null {
    if (this.status !== 403) return null;
    const match = /lacks scope '([\w:-]+)'/i.exec(this.detail);
    return match?.[1] ?? "";
  }
}

export function isApiError(error: unknown): error is ApiError {
  return error instanceof ApiError;
}

/** A short, user-facing description of any error thrown by the client. */
export function describeError(error: unknown): string {
  if (isApiError(error)) {
    if (error.unavailable) return "Not available on this server.";
    if (error.flagOff) return `The feature "${error.flagOff}" is switched off on this server.`;
    if (error.status === 403) return error.detail || "Your role does not allow this.";
    if (error.status === 401) return "The API key was not accepted.";
    if (error.status === 422) return `The server rejected the request: ${error.detail}`;
    if (error.status === 429) return "Rate limited. Try again in a moment.";
    if (error.status === 503) return error.detail || "The service is unavailable.";
    return error.detail || `Request failed (${error.status}).`;
  }
  if (error instanceof DOMException && error.name === "AbortError") return "Cancelled.";
  if (error instanceof TypeError) return "The API server cannot be reached.";
  return error instanceof Error ? error.message : "Unexpected error.";
}

let apiKey: string | null = null;
let unauthorizedHandler: (() => Promise<string | null>) | null = null;

export function setApiKey(key: string | null): void {
  apiKey = key;
}

export function getApiKey(): string | null {
  return apiKey;
}

/** Called once per failing request on a 401; returns a fresh key for the same persona, or null. */
export function setUnauthorizedHandler(handler: (() => Promise<string | null>) | null): void {
  unauthorizedHandler = handler;
}

export type QueryParams = Record<string, string | number | boolean | null | undefined>;

export interface RequestOptions {
  method?: "GET" | "POST" | "PUT" | "DELETE";
  query?: QueryParams;
  body?: unknown;
  signal?: AbortSignal;
  /** Skip the API key (public probes, demo keys). */
  anonymous?: boolean;
}

export function buildUrl(path: string, query?: QueryParams): string {
  const params = new URLSearchParams();
  for (const [key, value] of Object.entries(query ?? {})) {
    if (value !== undefined && value !== null && value !== "") params.set(key, String(value));
  }
  const qs = params.toString();
  return qs ? `${path}?${qs}` : path;
}

async function errorFrom(response: Response, path: string): Promise<ApiError> {
  let detail = response.statusText || "error";
  try {
    const text = await response.text();
    if (text) {
      try {
        const parsed: unknown = JSON.parse(text);
        if (parsed && typeof parsed === "object" && "detail" in parsed) {
          const value = (parsed as { detail: unknown }).detail;
          detail = typeof value === "string" ? value : JSON.stringify(value);
        } else {
          detail = text.slice(0, 300);
        }
      } catch {
        detail = text.slice(0, 300);
      }
    }
  } catch {
    // keep the status text
  }
  return new ApiError(response.status, detail, path);
}

/** Low-level request returning the raw Response (used by the SSE stream and file downloads). */
export async function rawRequest(path: string, options: RequestOptions = {}): Promise<Response> {
  const send = (key: string | null): Promise<Response> => {
    const headers: Record<string, string> = { Accept: "application/json" };
    if (!options.anonymous && key) headers["X-API-Key"] = key;
    if (options.body !== undefined) headers["Content-Type"] = "application/json";
    return fetch(buildUrl(path, options.query), {
      method: options.method ?? "GET",
      headers,
      body: options.body === undefined ? undefined : JSON.stringify(options.body),
      signal: options.signal,
      cache: "no-store",
    });
  };
  let response = await send(apiKey);
  if (response.status === 401 && !options.anonymous && unauthorizedHandler) {
    const fresh = await unauthorizedHandler();
    if (fresh) response = await send(fresh);
  }
  if (!response.ok) throw await errorFrom(response, path);
  return response;
}

export async function request<T>(path: string, options: RequestOptions = {}): Promise<T> {
  const response = await rawRequest(path, options);
  if (response.status === 204) return undefined as T;
  const type = response.headers.get("content-type") ?? "";
  if (type.includes("application/json")) return (await response.json()) as T;
  return (await response.text()) as T;
}
