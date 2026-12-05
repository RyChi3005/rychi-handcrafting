import "server-only";
import { currentLogin } from "./auth";

/** Base URL of the private backend API (tailnet / compose network only). */
export const backendUrl = () => (process.env.BACKEND_URL || "http://127.0.0.1:8000").replace(/\/+$/, "");

const TIMEOUT_MS = 15_000;
/**
 * For calls that wait on the model (translate): above LLAMA_SWAP_TIMEOUT_MS (300 s; a cold model
 * load alone took 2m18s), so the backend's own timeout error wins.
 */
export const AI_TIMEOUT_MS = 330_000;

export class BackendError extends Error {
  constructor(
    message: string,
    readonly status: number,
  ) {
    super(message);
    this.name = "BackendError";
  }
}

/** Headers that authenticate the admin app and name the editor (server only). */
export async function adminHeaders(): Promise<Record<string, string>> {
  const token = process.env.ADMIN_TOKEN;
  if (!token) throw new BackendError("ADMIN_TOKEN is not set for the admin app", 503);
  return { "x-admin-token": token, "x-admin-user": await currentLogin() };
}

/**
 * Call the backend admin API. Throws BackendError with the backend's `detail` message.
 * `timeoutMs` (default 15 s) is ignored when `init.signal` is given.
 */
export async function backend<T>(
  path: string,
  init: RequestInit = {},
  { timeoutMs = TIMEOUT_MS }: { timeoutMs?: number } = {},
): Promise<T> {
  const headers = new Headers(init.headers);
  for (const [k, v] of Object.entries(await adminHeaders())) headers.set(k, v);
  if (init.body !== undefined && !headers.has("content-type")) headers.set("content-type", "application/json");
  let res: Response;
  try {
    res = await fetch(`${backendUrl()}${path}`, {
      ...init,
      headers,
      cache: "no-store",
      signal: init.signal ?? AbortSignal.timeout(timeoutMs),
    });
  } catch (e) {
    if (e instanceof DOMException && e.name === "TimeoutError") {
      throw new BackendError("The backend took too long to answer", 504);
    }
    throw new BackendError("The backend could not be reached", 502);
  }
  if (!res.ok) throw new BackendError(await errorMessage(res), res.status);
  if (res.status === 204) return undefined as T;
  return (await res.json()) as T;
}

async function errorMessage(res: Response): Promise<string> {
  try {
    const body = await res.json();
    const detail = body?.detail;
    if (typeof detail === "string") return detail;
    if (Array.isArray(detail) && detail[0]?.msg) return String(detail[0].msg);
  } catch {
    // not JSON
  }
  return `Backend error ${res.status}`;
}
