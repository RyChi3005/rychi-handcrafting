import Link from "next/link";
import { brand } from "@/content/brand";
import { localePath, type Locale } from "@/i18n/config";
import type { Dictionary } from "@/i18n/get-dictionary";
import { navItems } from "./SiteHeader";
import { GlintMark } from "./Glint";

export function SiteFooter({ locale, dict }: { locale: Locale; dict: Dictionary }) {
  return (
    <footer className="mt-24 border-t border-line">
      <div className="mx-auto flex max-w-7xl flex-col gap-8 px-4 py-12 sm:px-6 md:flex-row md:items-end md:justify-between lg:px-10">
        <div>
          <Link
            href={localePath(locale)}
            className="inline-flex items-center gap-2 font-display text-3xl italic"
            style={{ fontVariationSettings: '"SOFT" 100, "WONK" 1' }}
          >
            {brand.name}
            <GlintMark size={12} className="text-silver" />
          </Link>
          <p className="mt-2 max-w-sm text-sm text-ink-2">{dict.footer.line}</p>
        </div>
        <nav aria-label={dict.a11y.footerNav}>
          <ul className="flex flex-wrap gap-x-6 gap-y-1 text-sm">
            {navItems(locale, dict).map((item) => (
              <li key={item.href}>
                <Link href={item.href} className="inline-flex min-h-11 items-center text-ink-2 hover:text-ink">
                  {item.label}
                </Link>
              </li>
            ))}
          </ul>
        </nav>
      </div>
    </footer>
  );
}
