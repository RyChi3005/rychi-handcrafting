import Link from "next/link";
import { localePath, type Locale } from "@/i18n/config";
import type { Dictionary } from "@/i18n/get-dictionary";

/** Shown while the backend can't be reached and nothing is cached yet. */
export function LibraryUpdating({ locale, dict }: { locale: Locale; dict: Dictionary }) {
  return (
    <div role="status" className="rounded-3xl border border-line p-10 text-center">
      <p className="font-display text-3xl">{dict.catalog.updatingTitle}</p>
      <p className="mx-auto mt-3 max-w-md text-ink-2">{dict.catalog.updatingBody}</p>
      <Link href={localePath(locale, "/customize")} className="btn btn-secondary mt-6">
        {dict.nav.customizeCta}
      </Link>
    </div>
  );
}
