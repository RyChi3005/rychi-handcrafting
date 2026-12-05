import Link from "next/link";
import { brand } from "@/content/brand";
import { localePath, type Locale } from "@/i18n/config";
import type { Dictionary } from "@/i18n/get-dictionary";
import { GlintMark } from "./Glint";
import { LocaleSwitch } from "./LocaleSwitch";
import { MobileMenu } from "./MobileMenu";
import { NavLinks } from "./NavLinks";
import { ThemeToggle } from "./ThemeToggle";

export function navItems(locale: Locale, dict: Dictionary) {
  return [
    { href: localePath(locale, "/collections"), label: dict.nav.collections },
    { href: localePath(locale, "/customize"), label: dict.nav.customize },
    { href: localePath(locale, "/about"), label: dict.nav.about },
    { href: localePath(locale, "/contact"), label: dict.nav.contact },
  ];
}

export function Wordmark({ locale, label }: { locale: Locale; label: string }) {
  return (
    <Link
      href={localePath(locale)}
      aria-label={label}
      className="group relative inline-flex min-h-11 items-center font-display text-[1.7rem] leading-none tracking-tight"
      style={{ fontVariationSettings: '"SOFT" 100, "WONK" 1' }}
    >
      <span className="italic">{brand.name}</span>
      <GlintMark
        size={11}
        className="absolute -top-0.5 -right-3 text-silver transition-transform duration-500 group-hover:rotate-45"
      />
    </Link>
  );
}

export function SiteHeader({ locale, dict }: { locale: Locale; dict: Dictionary }) {
  const items = navItems(locale, dict);
  const customizeHref = localePath(locale, "/customize");
  return (
    <header className="sticky top-0 z-40 border-b border-line bg-canvas/85 backdrop-blur-md supports-[not(backdrop-filter:blur(1px))]:bg-canvas">
      <div className="mx-auto flex h-16 max-w-7xl items-center justify-between gap-4 px-4 sm:px-6 lg:px-10">
        <Wordmark locale={locale} label={dict.a11y.home} />
        <nav aria-label={dict.a11y.mainNav} className="hidden md:block">
          <NavLinks items={items} className="flex items-center gap-6 text-[0.95rem]" />
        </nav>
        <div className="flex items-center gap-1.5 sm:gap-3">
          <div className="hidden items-center gap-2 md:flex">
            <LocaleSwitch locale={locale} label={dict.a11y.language} />
            <ThemeToggle labels={dict.a11y} />
          </div>
          <Link href={customizeHref} className="btn btn-primary btn-shine min-h-11 px-4 text-sm">
            <span className="sm:hidden">{dict.nav.customize}</span>
            <span className="hidden sm:inline">{dict.nav.customizeCta}</span>
          </Link>
          <MobileMenu
            items={items}
            locale={locale}
            ctaHref={customizeHref}
            labels={{
              ...dict.a11y,
              menuTitle: brand.name,
              cta: dict.nav.customizeCta,
              theme: dict.footer.theme,
            }}
          />
        </div>
      </div>
    </header>
  );
}
