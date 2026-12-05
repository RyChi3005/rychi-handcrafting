import type { Metadata, Viewport } from "next";
import { Be_Vietnam_Pro, Fraunces } from "next/font/google";
import { brand } from "@/content/brand";
import { locales } from "@/i18n/config";
import { getDictionary } from "@/i18n/get-dictionary";
import { SiteFooter } from "@/components/SiteFooter";
import { SiteHeader } from "@/components/SiteHeader";
import "./globals.css";

const display = Fraunces({
  subsets: ["latin", "latin-ext", "vietnamese"],
  axes: ["SOFT", "WONK", "opsz"],
  style: ["normal", "italic"],
  variable: "--font-fraunces",
  display: "swap",
});

const sans = Be_Vietnam_Pro({
  subsets: ["latin", "latin-ext", "vietnamese"],
  weight: ["400", "500", "600"],
  variable: "--font-be-vietnam",
  display: "swap",
});

export function generateStaticParams() {
  return locales.map((lang) => ({ lang }));
}

/**
 * Links prefetch only each route's App Shell (Partial Prefetching), set per
 * segment rather than with the global `partialPrefetching` flag: the global
 * flag would also answer the first visit to an unlisted charm ref with the
 * shell (HTTP 200), so old slugs couldn't get a real redirect or unknown refs a 404.
 */
export const prefetch = "partial";

export async function generateMetadata(): Promise<Metadata> {
  const { dict, locale } = await getDictionary();
  return {
    // Makes relative metadata URLs (canonical, alternates, Open Graph images) absolute.
    // While brand.siteUrl is null, Next uses its fallback origin (and may warn): set siteUrl.
    metadataBase: brand.siteUrl ? new URL(brand.siteUrl) : undefined,
    title: { default: `${brand.name} — ${dict.meta.title}`, template: `%s · ${brand.name}` },
    description: dict.meta.description,
    alternates: { languages: Object.fromEntries(locales.map((l) => [l, `/${l}`])) },
    openGraph: { siteName: brand.name, locale: locale === "vi" ? "vi_VN" : "en_US" },
  };
}

export const viewport: Viewport = {
  themeColor: "#081f1b",
};

/** Applies the saved theme before first paint (dark is the brand default). */
const themeScript = `(function(){try{var t=localStorage.getItem("rychi-theme");if(t==="light"||t==="dark")document.documentElement.setAttribute("data-theme",t)}catch(e){}})()`;

export default async function RootLayout({ children }: LayoutProps<"/[lang]">) {
  const { locale, dict } = await getDictionary();
  return (
    <html
      lang={locale}
      data-theme="dark"
      suppressHydrationWarning
      className={`${display.variable} ${sans.variable}`}
    >
      <head>
        <script dangerouslySetInnerHTML={{ __html: themeScript }} />
      </head>
      <body className="min-h-dvh antialiased">
        <a
          href="#main"
          className="sr-only-focusable fixed top-2 left-2 z-50 rounded-full bg-emphasis px-4 py-2 font-semibold text-on-emphasis"
        >
          {dict.a11y.skip}
        </a>
        <SiteHeader locale={locale} dict={dict} />
        <main id="main" tabIndex={-1} className="outline-none">
          {children}
        </main>
        <SiteFooter locale={locale} dict={dict} />
      </body>
    </html>
  );
}
