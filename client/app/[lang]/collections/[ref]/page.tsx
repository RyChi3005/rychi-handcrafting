import type { Metadata } from "next";
import Link from "next/link";
import { notFound, redirect } from "next/navigation";
import { Icon } from "@/components/Icon";
import { LibraryUpdating } from "@/components/LibraryUpdating";
import { ProductCard } from "@/components/ProductCard";
import { ProductGallery, type GalleryItem } from "@/components/ProductGallery";
import { ProductInquiry } from "@/components/ProductInquiry";
import { brand } from "@/content/brand";
import { contactChannels } from "@/content/contact";
import { colorLabels, colorSwatches, formLabels, motifLabels } from "@/content/vocab";
import { localePath, locales } from "@/i18n/config";
import { getDictionary } from "@/i18n/get-dictionary";
import { reviewLabels } from "@/lib/labels";
import { getItem, getLibrary } from "@/lib/library";
import { colorsOf, formOf, motifsOf, productPath, toCard, toPhoto } from "@/lib/view";

/** Prerendered when the library is empty at build time; always a 404 (see Next's empty-generate-static-params). */
const PLACEHOLDER_REF = "0-placeholder";

export async function generateStaticParams() {
  const items = await getLibrary();
  if (process.env.VERCEL && !items.length) throw new Error("Cannot deploy without published charms");
  const refs = items.length ? items.map((item) => item.ref) : [PLACEHOLDER_REF];
  return locales.flatMap((lang) => refs.map((ref) => ({ lang, ref })));
}

export async function generateMetadata({ params }: PageProps<"/[lang]/collections/[ref]">): Promise<Metadata> {
  const { ref } = await params;
  const { locale } = await getDictionary();
  const found = ref === PLACEHOLDER_REF ? null : await getItem(ref);
  if (!found || found === "unavailable") return {};
  const { item } = found;
  return {
    title: item.name[locale],
    description: item.description[locale],
    alternates: { canonical: productPath(locale, found.canonicalRef) },
    openGraph: item.images[0] ? { images: [item.images[0].src.w1600] } : undefined,
  };
}

export default async function ProductPage({ params }: PageProps<"/[lang]/collections/[ref]">) {
  const { ref } = await params;
  const { locale, dict } = await getDictionary();
  if (ref === PLACEHOLDER_REF) notFound();

  const found = await getItem(ref);
  if (found === null) notFound();
  const t = dict.product;

  if (found === "unavailable") {
    return (
      <div className="mx-auto max-w-7xl px-4 pt-6 sm:px-6 lg:px-10 lg:pt-10">
        <Link href={localePath(locale, "/collections")} className="btn-quiet inline-flex items-center gap-1 text-sm no-underline">
          <Icon name="arrowLeft" size={16} />
          {t.back}
        </Link>
        <div className="mt-6">
          <LibraryUpdating locale={locale} dict={dict} />
        </div>
      </div>
    );
  }

  // Old slugs and renamed charms resolve to the same id: send them to the one canonical URL.
  // 307, not 308: browsers cache a permanent redirect, so renaming a charm back to an old name
  // would loop (old -> new cached, new -> old served). Costs a slightly weaker SEO signal.
  if (found.canonicalRef !== ref) redirect(productPath(locale, found.canonicalRef));

  const { item } = found;
  const name = item.name[locale];
  const form = formOf(item);
  const colors = colorsOf(item);
  const motifs = motifsOf(item);
  const features = item.features[locale];

  const gallery: GalleryItem[] = item.images.map((image) => ({
    ...toPhoto(image, locale, name),
    label: image.label?.[locale] || t.fullView,
  }));

  const related = (await getLibrary())
    .filter((other) => other.id !== item.id)
    .sort((a, b) => Number(formOf(b) === form) - Number(formOf(a) === form))
    .slice(0, 3);

  return (
    <div className="mx-auto max-w-7xl px-4 pt-6 sm:px-6 lg:px-10 lg:pt-10">
      <Link href={localePath(locale, "/collections")} className="btn-quiet inline-flex items-center gap-1 text-sm no-underline">
        <Icon name="arrowLeft" size={16} />
        {t.back}
      </Link>

      <div className="mt-6 grid gap-x-14 gap-y-10 lg:grid-cols-[minmax(0,1.1fr)_minmax(0,1fr)]">
        {gallery.length > 0 ? (
          <ProductGallery
            items={gallery}
            name={name}
            labels={{ galleryLabel: t.galleryLabel, showImage: t.showImage }}
          />
        ) : (
          <div aria-hidden="true" />
        )}

        <div className="lg:pt-4">
          <p className="text-sm text-ink-2">{formLabels[form][locale]}</p>
          <h1 className="mt-2 font-display text-4xl sm:text-6xl">{name}</h1>
          {item.description[locale] && (
            <p className="mt-5 max-w-prose text-lg text-ink-2">{item.description[locale]}</p>
          )}

          <div className="mt-8">
            <ProductInquiry
              name={name}
              path={productPath(locale, found.canonicalRef)}
              siteUrl={brand.siteUrl}
              channels={contactChannels}
              labels={{
                ...reviewLabels(dict),
                quantity: t.quantity,
                quantityHelp: t.quantityHelp,
                decrease: t.decrease,
                increase: t.increase,
                ask: t.ask,
                drawerTitle: dict.inquiry.drawerTitle,
                drawerIntro: dict.inquiry.drawerIntro,
                question: dict.inquiry.question,
                questionPlaceholder: dict.inquiry.questionPlaceholder,
                close: dict.inquiry.close,
                template: {
                  greeting: dict.inquiry.templateGreeting,
                  design: dict.inquiry.templateDesign,
                  link: dict.inquiry.templateLink,
                  quantity: dict.inquiry.templateQuantity,
                  question: dict.inquiry.templateQuestion,
                  close: dict.inquiry.templateClose,
                },
              }}
            />
            <Link
              href={`${localePath(locale, "/customize")}?from=${found.canonicalRef}`}
              className="btn-quiet mt-4 inline-flex items-center"
            >
              {t.inspire}
            </Link>
          </div>

          <div className="silver-rule my-10" aria-hidden="true" />

          {features.length > 0 && (
            <>
              <h2 className="text-lg font-semibold" style={{ fontFamily: "var(--font-sans)" }}>
                {t.seen}
              </h2>
              <ul className="mt-3 mb-8 flex flex-col gap-2">
                {features.map((feature) => (
                  <li key={feature} className="flex gap-3 text-ink-2">
                    <span aria-hidden="true" className="mt-[0.6em] size-1.5 shrink-0 rotate-45 bg-silver" />
                    {feature}
                  </li>
                ))}
              </ul>
            </>
          )}
          {colors.length > 0 && (
            <>
              <h2 className="text-lg font-semibold" style={{ fontFamily: "var(--font-sans)" }}>
                {t.tones}
              </h2>
              <ul className="mt-3 mb-8 flex flex-wrap gap-2">
                {colors.map((color) => (
                  <li key={color} className="inline-flex items-center gap-2 rounded-full border border-line px-3 py-1.5 text-sm">
                    <span aria-hidden="true" className="size-3.5 rounded-full" style={{ background: colorSwatches[color] }} />
                    {colorLabels[color][locale]}
                  </li>
                ))}
              </ul>
            </>
          )}
          {motifs.length > 0 && (
            <>
              <h2 className="text-lg font-semibold" style={{ fontFamily: "var(--font-sans)" }}>
                {t.motifs}
              </h2>
              <ul className="mt-3 mb-8 flex flex-wrap gap-2">
                {motifs.map((motif) => (
                  <li key={motif} className="rounded-full border border-line px-3 py-1.5 text-sm">
                    {motifLabels[motif][locale]}
                  </li>
                ))}
              </ul>
            </>
          )}
          <p className="text-sm text-ink-2">{t.note}</p>
        </div>
      </div>

      {related.length > 0 && (
        <section aria-labelledby="related-title" className="mt-24">
          <h2 id="related-title" className="font-display text-3xl sm:text-4xl">
            {t.related}
          </h2>
          <ul className="mt-8 grid gap-x-6 gap-y-12 sm:grid-cols-2 lg:grid-cols-3">
            {related.map((other) => (
              <li key={other.id}>
                <ProductCard card={toCard(other, locale)} />
              </li>
            ))}
          </ul>
        </section>
      )}
    </div>
  );
}
