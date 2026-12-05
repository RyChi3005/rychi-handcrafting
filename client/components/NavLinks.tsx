"use client";

import Link from "next/link";
import { usePathname } from "next/navigation";

export type NavItem = { href: string; label: string };

/** Primary navigation links with the current page marked. */
export function NavLinks({
  items,
  className = "",
  itemClassName = "",
  onNavigate,
}: {
  items: NavItem[];
  className?: string;
  itemClassName?: string;
  onNavigate?: () => void;
}) {
  const pathname = usePathname();
  return (
    <ul className={className}>
      {items.map((item) => {
        const current =
          pathname === item.href || pathname?.startsWith(`${item.href}/`);
        return (
          <li key={item.href}>
            <Link
              href={item.href}
              aria-current={current ? "page" : undefined}
              onClick={onNavigate}
              className={`group relative inline-flex min-h-11 items-center rounded-md px-1 transition-colors ${
                current ? "text-ink" : "text-ink-2 hover:text-ink"
              } ${itemClassName}`}
            >
              {item.label}
              <span
                aria-hidden="true"
                className={`absolute inset-x-1 bottom-1.5 h-px origin-left bg-silver transition-transform duration-300 ${
                  current ? "scale-x-100" : "scale-x-0 group-hover:scale-x-100"
                }`}
              />
            </Link>
          </li>
        );
      })}
    </ul>
  );
}
