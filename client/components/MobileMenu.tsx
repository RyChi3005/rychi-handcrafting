"use client";

import Link from "next/link";
import { useCallback, useId, useState } from "react";
import type { Locale } from "@/i18n/config";
import { Icon } from "./Icon";
import { LocaleSwitch } from "./LocaleSwitch";
import { NavLinks, type NavItem } from "./NavLinks";
import { Sheet } from "./Sheet";
import { ThemeToggle } from "./ThemeToggle";

type Labels = {
  openMenu: string;
  closeMenu: string;
  toDark: string;
  toLight: string;
  language: string;
  menuTitle: string;
  cta: string;
  theme: string;
};

export function MobileMenu({
  items,
  locale,
  ctaHref,
  labels,
}: {
  items: NavItem[];
  locale: Locale;
  ctaHref: string;
  labels: Labels;
}) {
  const [open, setOpen] = useState(false);
  const close = useCallback(() => setOpen(false), []);
  const titleId = useId();

  return (
    <>
      <button
        type="button"
        className="inline-flex min-h-11 min-w-11 cursor-pointer items-center justify-center rounded-full text-ink hover:bg-surface md:hidden"
        aria-label={labels.openMenu}
        aria-haspopup="dialog"
        aria-expanded={open}
        onClick={() => setOpen(true)}
      >
        <Icon name="menu" size={22} />
      </button>
      <Sheet open={open} onClose={close} labelledBy={titleId} side="top">
        <div className="px-4 pt-3 pb-7">
          <div className="flex items-center justify-between">
            <h2 id={titleId} className="font-display text-2xl">
              {labels.menuTitle}
            </h2>
            <button
              type="button"
              className="inline-flex min-h-11 min-w-11 cursor-pointer items-center justify-center rounded-full hover:bg-raised"
              aria-label={labels.closeMenu}
              data-autofocus
              onClick={close}
            >
              <Icon name="close" size={22} />
            </button>
          </div>
          <NavLinks
            items={items}
            onNavigate={close}
            className="mt-3 flex flex-col gap-1"
            itemClassName="font-display text-3xl"
          />
          <Link href={ctaHref} onClick={close} className="btn btn-primary btn-shine mt-6 w-full">
            {labels.cta}
          </Link>
          <div className="silver-rule my-6" aria-hidden="true" />
          <div className="flex flex-wrap items-center justify-between gap-4">
            <LocaleSwitch locale={locale} label={labels.language} />
            <ThemeToggle
              labels={labels}
              className="px-3"
              showText={{ dark: labels.toDark, light: labels.toLight }}
            />
          </div>
        </div>
      </Sheet>
    </>
  );
}
