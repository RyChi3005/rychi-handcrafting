"use client";

import Link from "next/link";
import { usePathname } from "next/navigation";
import { locales, localeNames, type Locale } from "@/i18n/config";

/** Switch language while staying on the same page. */
export function LocaleSwitch({ locale, label }: { locale: Locale; label: string }) {
  const pathname = usePathname() ?? `/${locale}`;
  const rest = pathname.replace(/^\/(en|vi)(?=\/|$)/, "");

  return (
    <nav aria-label={label} className="flex items-center rounded-full border border-line p-0.5 text-sm">
      {locales.map((l) => {
        const active = l === locale;
        return (
          <Link
            key={l}
            href={`/${l}${rest}`}
            hrefLang={l}
            lang={l}
            aria-current={active ? "true" : undefined}
            title={localeNames[l]}
            onClick={() => {
              document.cookie = `rychi-locale=${l}; path=/; max-age=31536000; SameSite=Lax`;
            }}
            className={`inline-flex min-h-10 min-w-10 items-center justify-center rounded-full px-2.5 font-semibold uppercase tracking-wide transition-colors ${
              active ? "bg-raised text-ink" : "text-ink-2 hover:text-ink"
            }`}
          >
            <span aria-hidden="true">{l}</span>
            <span className="sr-only">{localeNames[l]}</span>
          </Link>
        );
      })}
    </nav>
  );
}
