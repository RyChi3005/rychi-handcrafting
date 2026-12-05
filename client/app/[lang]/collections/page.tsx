import type { Metadata } from "next";
import { CollectionBrowser } from "@/components/CollectionBrowser";
import { LibraryUpdating } from "@/components/LibraryUpdating";
import { getDictionary } from "@/i18n/get-dictionary";
import { getLibrary } from "@/lib/library";
import { toCard, usedFilters } from "@/lib/view";

export async function generateMetadata(): Promise<Metadata> {
  const { dict } = await getDictionary();
  return { title: dict.catalog.title, description: dict.catalog.intro };
}

export default async function CollectionsPage() {
  const { locale, dict } = await getDictionary();
  const items = await getLibrary();
  const filters = usedFilters(items, locale);

  return (
    <div className="mx-auto max-w-7xl px-4 pt-12 sm:px-6 lg:px-10 lg:pt-20">
      <header className="max-w-2xl">
        <h1 className="font-display text-5xl sm:text-7xl">{dict.catalog.title}</h1>
        <p className="mt-5 text-lg text-ink-2">{dict.catalog.intro}</p>
      </header>
      <div className="silver-rule my-10" aria-hidden="true" />
      {items.length === 0 ? (
        <LibraryUpdating locale={locale} dict={dict} />
      ) : (
        <CollectionBrowser
          cards={items.map((item) => toCard(item, locale))}
          forms={filters.forms}
          colors={filters.colors}
          motifs={filters.motifs}
          labels={{
            filterLabel: dict.catalog.filterLabel,
            formLegend: dict.product.form,
            colorLegend: dict.product.tones,
            motifLegend: dict.product.motifs,
            formAll: dict.catalog.formAll,
            colorAll: dict.catalog.colorAll,
            motifAll: dict.catalog.motifAll,
            showing: dict.catalog.showing,
            empty: dict.catalog.empty,
            clearFilters: dict.catalog.clearFilters,
          }}
        />
      )}
    </div>
  );
}
