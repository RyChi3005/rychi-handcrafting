import type { NextRequest } from "next/server";
import { backendFetch, backendUrl } from "@/lib/backend";

/**
 * Public window onto the backend's charm photos: /media/{imageId}/{variant}.
 * Only the web variants and the cutout are allowed — never original.jpg.
 * The body is streamed; status and cache headers pass through (the backend sets a day's
 * caching), and conditional requests are forwarded so browsers can get a 304.
 */

const NAMES = new Set(["w480.webp", "w960.webp", "w1600.webp", "cutout.png"]);
const PASS_RESPONSE = ["content-type", "content-length", "cache-control", "etag", "last-modified"];
const PASS_REQUEST = ["if-none-match", "if-modified-since"];
const HEADERS_TIMEOUT_MS = 15_000;
/** Same as the backend's (backend/app/api/public.py); used only if its reply carries none. */
const CACHE_CONTROL = "public, max-age=86400";

const notFound = () => new Response("Not found", { status: 404, headers: { "content-type": "text/plain" } });

export async function GET(request: NextRequest, { params }: RouteContext<"/media/[...path]">) {
  const { path } = await params;
  if (path.length !== 2 || !/^\d{1,9}$/.test(path[0]) || !NAMES.has(path[1])) return notFound();

  const url = new URL(`${backendUrl()}/media/${path[0]}/${path[1]}`);
  const version = request.nextUrl.searchParams.get("v");
  if (version) url.searchParams.set("v", version);

  const headers = new Headers();
  for (const name of PASS_REQUEST) {
    const value = request.headers.get(name);
    if (value) headers.set(name, value);
  }

  // Time out waiting for the backend to answer, but not while the body streams.
  const controller = new AbortController();
  const timer = setTimeout(() => controller.abort(), HEADERS_TIMEOUT_MS);
  let res: Response;
  try {
    res = await backendFetch(url, { headers, cache: "no-store", signal: controller.signal });
  } catch {
    return new Response("Unavailable", { status: 502, headers: { "content-type": "text/plain" } });
  } finally {
    clearTimeout(timer);
  }

  if (res.status === 404) return notFound();
  const out = new Headers();
  for (const name of PASS_RESPONSE) {
    const value = res.headers.get(name);
    if (value) out.set(name, value);
  }
  if (res.ok && !out.has("cache-control")) out.set("cache-control", CACHE_CONTROL);
  return new Response(res.body, { status: res.status, headers: out });
}
