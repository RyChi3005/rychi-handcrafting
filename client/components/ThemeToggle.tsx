"use client";

import { useSyncExternalStore } from "react";
import { Icon } from "./Icon";

type Theme = "dark" | "light";
export const THEME_KEY = "rychi-theme";

function subscribe(onChange: () => void) {
  const observer = new MutationObserver(onChange);
  observer.observe(document.documentElement, { attributes: true, attributeFilter: ["data-theme"] });
  return () => observer.disconnect();
}
const getTheme = (): Theme =>
  document.documentElement.getAttribute("data-theme") === "light" ? "light" : "dark";

export function ThemeToggle({
  labels,
  className = "",
  showText,
}: {
  labels: { toDark: string; toLight: string };
  className?: string;
  /** Visible text label (used in the mobile menu). */
  showText?: { dark: string; light: string };
}) {
  const theme = useSyncExternalStore(subscribe, getTheme, () => "dark" as Theme);
  const next: Theme = theme === "dark" ? "light" : "dark";
  const label = next === "light" ? labels.toLight : labels.toDark;

  function toggle() {
    document.documentElement.setAttribute("data-theme", next);
    try {
      localStorage.setItem(THEME_KEY, next);
    } catch {
      /* storage unavailable: theme still switches for this visit */
    }
  }

  return (
    <button
      type="button"
      onClick={toggle}
      aria-label={showText ? undefined : label}
      title={label}
      className={`inline-flex min-h-11 min-w-11 cursor-pointer items-center justify-center gap-2 rounded-full text-ink transition-colors hover:bg-surface ${className}`}
    >
      <Icon name={theme === "dark" ? "sun" : "moon"} />
      {showText && <span>{label}</span>}
    </button>
  );
}
