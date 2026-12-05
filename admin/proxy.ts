import { NextResponse, type NextRequest } from "next/server";
import { isAllowed, trustedUserFromEnv } from "./lib/allowed";

const LOGIN_HEADER = "tailscale-user-login";

const NOT_ALLOWED = `<!doctype html><html lang="en"><head><meta charset="utf-8"><title>Not allowed</title>
<meta name="viewport" content="width=device-width,initial-scale=1"></head>
<body style="font-family:system-ui,sans-serif;background:#081f1b;color:#f4f6ef;display:grid;place-items:center;min-height:100vh;margin:0">
<main style="text-align:center"><h1>Not allowed</h1><p>This account can't open the RyChi admin.</p></main></body></html>`;

/**
 * Only tailnet logins on ADMIN_ALLOWED_LOGINS get in. `tailscale serve` sets the
 * Tailscale-User-Login header; ADMIN_DEV_USER stands in for it outside production, and with
 * ADMIN_TRUST_TAILNET=true a header-less request is let in as ADMIN_TRUSTED_USER (lib/allowed.ts).
 * Pages, Server Actions and the media route check again on their own (lib/auth.ts).
 */
export function proxy(request: NextRequest) {
  const login = request.headers.get(LOGIN_HEADER);
  if (isAllowed(login, process.env.ADMIN_ALLOWED_LOGINS, process.env.ADMIN_DEV_USER, trustedUserFromEnv())) return;
  return new NextResponse(NOT_ALLOWED, {
    status: 403,
    headers: { "content-type": "text/html; charset=utf-8", "cache-control": "no-store" },
  });
}

export const config = {
  // Everything except Next's own static assets and the Docker health check (app/healthz).
  matcher: ["/((?!_next/static|_next/image|favicon.ico|healthz).*)"],
};
