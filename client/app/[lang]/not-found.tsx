import Link from "next/link";
import { getDictionary } from "@/i18n/get-dictionary";
import { localePath } from "@/i18n/config";

export default async function NotFound() {
  const { locale, dict } = await getDictionary();
  return (
    <div className="mx-auto max-w-2xl px-4 py-24 text-center sm:px-6">
      <h1 className="font-display text-5xl">{dict.notFound.title}</h1>
      <p className="mt-4 text-ink-2">{dict.notFound.body}</p>
      <Link href={localePath(locale)} className="btn btn-primary mt-8">
        {dict.notFound.home}
      </Link>
    </div>
  );
}
