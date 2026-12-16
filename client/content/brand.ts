import type { Locale } from "@/i18n/config";

/**
 * Central brand configuration. Change the name here and it updates everywhere.
 */
export const brand = {
  name: "RyChi",
  /**
   * Public site origin used in inquiry links, e.g. "https://rychi.example".
   * Leave null to use the visitor's current origin.
   */
  siteUrl: process.env.NEXT_PUBLIC_SITE_URL || null,
};

/** Currency suggested for a custom request budget, chosen by language. */
export const currencyByLocale: Record<
  Locale,
  { code: string; symbol: string; label: string }
> = {
  en: { code: "USD", symbol: "$", label: "US dollars ($)" },
  vi: { code: "VND", symbol: "đ", label: "đồng (đ)" },
};
