import { BackendError, adminHeaders, backendUrl } from "@/lib/backend";

const NAMES = new Set(["original.jpg", "cutout.png", "w480.webp", "w960.webp", "w1600.webp"]);

/**
 * Photo previews for the admin: proxies the backend's private /admin/media (originals and
 * hidden or failed images too) with the admin token added here, so it never reaches the browser.
 */
export async function GET(_request: Request, ctx: RouteContext<"/media/[id]/[name]">) {
  const { id, name } = await ctx.params;
  if (!/^[1-9]\d{0,9}$/.test(id) || !NAMES.has(name)) return new Response("Not found", { status: 404 });
  let headers: Record<string, string>;
  try {
    headers = await adminHeaders();
  } catch (e) {
    // ADMIN_TOKEN unset is a configuration problem (503), not a refused login (403).
    if (e instanceof BackendError) return new Response(e.message, { status: e.status });
    return new Response("Not allowed", { status: 403 });
  }
  let res: Response;
  try {
    res = await fetch(`${backendUrl()}/admin/media/${id}/${name}`, {
      headers,
      cache: "no-store",
      signal: AbortSignal.timeout(15_000),
    });
  } catch {
    return new Response("Backend unavailable", { status: 502 });
  }
  if (!res.ok || !res.body) return new Response("Not found", { status: res.status === 404 ? 404 : 502 });
  return new Response(res.body, {
    headers: {
      "content-type": res.headers.get("content-type") ?? "application/octet-stream",
      "cache-control": "private, no-cache",
    },
  });
}
