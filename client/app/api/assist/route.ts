import { connection, type NextRequest } from "next/server";
import { backendFetch, backendUrl } from "@/lib/backend";
import { readTextCapped } from "@/lib/read-capped";

/**
 * Thin proxy to the backend's AI email helper (the backend owns llama-swap).
 *   GET  /api/assist → { enabled }            (the UI hides the AI button when false)
 *   POST /api/assist { locale, message } → { email } | { error }   (status passed through)
 * The visitor's IP is forwarded so the backend's rate limit is per visitor.
 */

const STATUS_TIMEOUT_MS = 5_000;
/**
 * A little above the backend's assist budget (90 s across both attempts, backend/app/api/assist.py),
 * so its own error reply normally wins. On timeout the page falls back to the plain draft.
 */
const ASSIST_TIMEOUT_MS = 100_000;
/** Bytes; far above any valid request. The backend checks the real limit. */
const MAX_BODY = 32_000;

const noStore = { "cache-control": "no-store" };
const fail = (error: string, status: number) => Response.json({ error }, { status, headers: noStore });

export async function GET() {
  await connection(); // ask the backend at request time, not at build time
  let enabled = false;
  try {
    const res = await backendFetch(`${backendUrl()}/assist`, {
      cache: "no-store",
      signal: AbortSignal.timeout(STATUS_TIMEOUT_MS),
    });
    const body = (await res.json().catch(() => null)) as { enabled?: unknown } | null;
    enabled = res.ok && body?.enabled === true;
  } catch {
    enabled = false;
  }
  return Response.json({ enabled }, { headers: noStore });
}

/** Cloudflare Tunnel sets cf-connecting-ip; otherwise trust the first x-forwarded-for hop. */
function visitorIp(request: NextRequest): string | null {
  const cf = !process.env.VERCEL && request.headers.get("cf-connecting-ip")?.trim();
  if (cf) return cf;
  return request.headers.get("x-forwarded-for")?.split(",")[0]?.trim() || null;
}

export async function POST(request: NextRequest) {
  const body = await readTextCapped(request, MAX_BODY).catch(() => null);
  if (body === null) return fail("invalid_input", 400);

  const headers: Record<string, string> = { "content-type": "application/json" };
  const ip = visitorIp(request);
  if (ip) headers[process.env.BACKEND_GATEWAY_TOKEN ? "x-rychi-visitor" : "x-forwarded-for"] = ip;

  let res: Response;
  try {
    res = await backendFetch(`${backendUrl()}/assist`, {
      method: "POST",
      headers,
      body,
      cache: "no-store",
      signal: AbortSignal.timeout(ASSIST_TIMEOUT_MS),
    });
  } catch (e) {
    const timedOut = e instanceof DOMException && e.name === "TimeoutError";
    return timedOut ? fail("timeout", 504) : fail("unavailable", 503);
  }
  const payload = (await res.json().catch(() => null)) as unknown;
  if (payload === null || typeof payload !== "object") return fail("unavailable", res.ok ? 502 : res.status);
  return Response.json(payload, { status: res.status, headers: noStore });
}
