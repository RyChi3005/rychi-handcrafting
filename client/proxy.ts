import { NextResponse, type NextRequest } from "next/server";
import { defaultLocale, hasLocale, locales, type Locale } from "./i18n/config";

/** Pick the visitor's language: saved choice → browser preference → default. */
function preferredLocale(request: NextRequest): Locale {
  const saved = request.cookies.get("rychi-locale")?.value;
  if (saved && hasLocale(saved)) return saved;
  const header = request.headers.get("accept-language") ?? "";
  const ranked = header
    .split(",")
    .map((part) => {
      const [tag, q] = part.trim().split(";q=");
      return { tag: tag.toLowerCase().split("-")[0], q: q ? Number(q) : 1 };
    })
    .sort((a, b) => b.q - a.q);
  return (ranked.find((r) => hasLocale(r.tag))?.tag as Locale) ?? defaultLocale;
}

export function proxy(request: NextRequest) {
  const { pathname } = request.nextUrl;
  const hasPrefix = locales.some(
    (l) => pathname === `/${l}` || pathname.startsWith(`/${l}/`),
  );
  if (hasPrefix) return;
  const url = request.nextUrl.clone();
  // "vn" is the everyday short form for Vietnamese; send it to the real /vi pages.
  if (pathname === "/vn" || pathname.startsWith("/vn/")) {
    url.pathname = `/vi${pathname.slice(3)}`;
    return NextResponse.redirect(url, 308);
  }
  url.pathname = `/${preferredLocale(request)}${pathname === "/" ? "" : pathname}`;
  return NextResponse.redirect(url);
}

export const config = {
  // Skip API routes, Next internals, media and any file with an extension (icons, images).
  matcher: ["/((?!api|_next|media|.*\\..*).*)"],
};
