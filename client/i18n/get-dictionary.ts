import { lang } from "next/root-params";
import { notFound } from "next/navigation";
import { hasLocale, type Locale } from "./config";
import en from "./dictionaries/en";
import vi from "./dictionaries/vi";

const dictionaries = { en, vi } satisfies Record<Locale, typeof en>;

export type Dictionary = typeof en;

/** Resolve the active locale from the [lang] root param. */
export async function getLocale(): Promise<Locale> {
  const value = await lang();
  if (!value || !hasLocale(value)) notFound();
  return value;
}

export async function getDictionary() {
  const locale = await getLocale();
  return { locale, dict: dictionaries[locale] };
}
