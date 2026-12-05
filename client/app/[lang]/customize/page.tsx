import type { Metadata } from "next";
import { CustomizeFlow } from "@/components/CustomizeFlow";
import { brand, currencyByLocale } from "@/content/brand";
import { contactChannels } from "@/content/contact";
import { colorOptions, motifOptions, useOptions } from "@/content/customize";
import { getDictionary } from "@/i18n/get-dictionary";
import { reviewLabels } from "@/lib/labels";
import { getLibrary } from "@/lib/library";
import { productPath } from "@/lib/view";

export async function generateMetadata(): Promise<Metadata> {
  const { dict } = await getDictionary();
  return { title: dict.custom.title, description: dict.custom.intro };
}

export default async function CustomizePage() {
  const { locale, dict } = await getDictionary();
  const c = dict.custom;
  const items = await getLibrary();
  return (
    <div className="mx-auto max-w-7xl px-4 pt-12 sm:px-6 lg:px-10 lg:pt-20">
      <header className="max-w-2xl">
        <h1 className="font-display text-5xl sm:text-7xl">{c.title}</h1>
        <p className="mt-5 text-lg text-ink-2">{c.intro}</p>
      </header>
      <div className="silver-rule my-10" aria-hidden="true" />
      <CustomizeFlow
        uses={useOptions.map((u) => ({ id: u.id, label: u.label[locale] }))}
        colors={colorOptions.map((o) => ({ id: o.id, label: o.label[locale], swatch: o.swatch }))}
        motifs={motifOptions.map((m) => ({ id: m.id, label: m.label[locale] }))}
        inspirations={items.map((item) => ({
          slug: item.ref,
          name: item.name[locale],
          image: item.images[0]?.src.w1600 ?? null,
          path: productPath(locale, item.ref),
        }))}
        channels={contactChannels}
        siteUrl={brand.siteUrl}
        labels={{
          ...c,
          review: reviewLabels(dict),
          currencyLabel: currencyByLocale[locale].label,
          template: {
            greeting: c.templateGreeting,
            type: c.templateType,
            colors: c.templateColors,
            motifs: c.templateMotifs,
            inspiration: c.templateInspiration,
            quantity: c.templateQuantity,
            budget: c.templateBudget,
            personal: c.templatePersonal,
            notes: c.templateNotes,
            close: c.templateClose,
          },
        }}
      />
    </div>
  );
}
