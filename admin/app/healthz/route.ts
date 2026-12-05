/**
 * Liveness check for Docker: 200 without calling the backend. proxy.ts skips this path, so it
 * needs no Tailscale header; it reveals nothing but "ok".
 */
export function GET() {
  return new Response("ok", { headers: { "content-type": "text/plain", "cache-control": "no-store" } });
}
