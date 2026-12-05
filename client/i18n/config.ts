export const locales = ["en", "vi"] as const;
export type Locale = (typeof locales)[number];
export const defaultLocale: Locale = "en";

export const localeNames: Record<Locale, string> = {
  en: "English",
  vi: "Tiếng Việt",
};

export const hasLocale = (value: string): value is Locale =>
  (locales as readonly string[]).includes(value);

/** A string supplied in every supported language. */
export type Localized = Record<Locale, string>;

export const pick = (value: Localized, locale: Locale) => value[locale];

/** Prefix an app path ("/collections") with the locale ("/vi/collections"). */
export const localePath = (locale: Locale, path = "/") =>
  `/${locale}${path === "/" ? "" : path}`;
