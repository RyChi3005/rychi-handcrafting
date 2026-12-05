import { createHash, timingSafeEqual } from "node:crypto";
import { revalidateTag } from "next/cache";
import type { NextRequest } from "next/server";

/**
 * Called by the backend after a charm changes:
 *   POST /api/revalidate   header x-revalidate-token: $REVALIDATE_TOKEN
 *   body {"item_id": n} | {"all": true} | empty
 * The list and every charm page share the "library" tag, so any body refreshes
 * them all. `{ expire: 0 }` expires them immediately (the docs' choice for
 * webhook-style Route Handlers), so the very next request shows the change. A
 * backend hiccup during that refresh still never blanks the site: the fetchers
 * never throw and fall back to the last good data (see lib/library.ts).
 */

const digest = (value: string) => createHash("sha256").update(value).digest();

/** Constant-time comparison that doesn't leak the token's length. */
function tokenMatches(given: string, expected: string): boolean {
  return timingSafeEqual(digest(given), digest(expected));
}

export async function POST(request: NextRequest) {
  const expected = process.env.REVALIDATE_TOKEN;
  if (!expected) return Response.json({ error: "not_configured" }, { status: 503 });
  const given = request.headers.get("x-revalidate-token") ?? "";
  if (!tokenMatches(given, expected)) return Response.json({ error: "unauthorized" }, { status: 401 });

  revalidateTag("library", { expire: 0 });
  return Response.json({ revalidated: true });
}
