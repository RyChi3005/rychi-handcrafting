import type { Metadata } from "next";
import { Be_Vietnam_Pro, Fraunces } from "next/font/google";
import Link from "next/link";
import { Suspense } from "react";
import { ThemeToggle } from "@rychi/client/components/ThemeToggle";
import { StatusLine } from "@/components/StatusLine";
import "./globals.css";

const display = Fraunces({
  subsets: ["latin", "latin-ext", "vietnamese"],
  axes: ["SOFT", "WONK", "opsz"],
  variable: "--font-fraunces",
  display: "swap",
});

const sans = Be_Vietnam_Pro({
  subsets: ["latin", "latin-ext", "vietnamese"],
  weight: ["400", "500", "600"],
  variable: "--font-be-vietnam",
  display: "swap",
});

export const metadata: Metadata = {
  title: { default: "RyChi admin", template: "%s · RyChi admin" },
  robots: { index: false, follow: false },
};

/** Applies the saved theme before first paint (same key as the public site). */
const themeScript = `(function(){try{var t=localStorage.getItem("rychi-theme");if(t==="light"||t==="dark")document.documentElement.setAttribute("data-theme",t)}catch(e){}})()`;

export default function RootLayout({ children }: LayoutProps<"/">) {
  return (
    <html lang="en" data-theme="dark" suppressHydrationWarning className={`${display.variable} ${sans.variable}`}>
      <head>
        <script dangerouslySetInnerHTML={{ __html: themeScript }} />
      </head>
      <body className="min-h-dvh antialiased">
        <header className="border-b border-line bg-surface">
          <div className="mx-auto flex max-w-7xl items-center justify-between gap-4 px-4 py-3">
            <Link href="/" className="font-display text-xl font-semibold">
              RyChi <span className="text-ink-2">admin</span>
            </Link>
            <ThemeToggle labels={{ toDark: "Switch to dark theme", toLight: "Switch to light theme" }} />
          </div>
          <Suspense fallback={<div className="mx-auto max-w-7xl px-4 pb-3 text-sm text-ink-2">Loading status…</div>}>
            <StatusLine />
          </Suspense>
        </header>
        <main className="mx-auto max-w-7xl px-4 py-6">{children}</main>
      </body>
    </html>
  );
}
