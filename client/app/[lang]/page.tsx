import Image from "next/image";
import Link from "next/link";
import { JewelFrame } from "@/components/JewelFrame";
import { ProductCard } from "@/components/ProductCard";
import { Glint } from "@/components/Glint";
import { colorOptions } from "@/content/customize";
import { localePath } from "@/i18n/config";
import { getDictionary } from "@/i18n/get-dictionary";
import { fmt } from "@/lib/format";
import { getLibrary } from "@/lib/library";
import { productPath, toCard, toPhoto } from "@/lib/view";

export default async function HomePage() {
  const { locale, dict } = await getDictionary();
  const items = await getLibrary();
  const withPhotos = items.filter((item) => item.images.length > 0);
  const featured = withPhotos.filter((item) => item.featured);
  const showcase = featured.length ? featured : withPhotos;
  // The library is ordered featured-first; the hero and the custom-request
  // panel each borrow a different charm from the top of it.
  const heroItem = showcase[0];
  const hero = heroItem && toPhoto(heroItem.images[0], locale, heroItem.name[locale]);
  const customItem = showcase[1] ?? showcase[0];
  const customPhoto = customItem && toPhoto(customItem.images[0], locale, customItem.name[locale]);

  return (
    <>
      {/* ——— Hero ——— */}
      <section className="relative overflow-hidden">
        <div className="mx-auto grid max-w-7xl items-center gap-x-12 gap-y-6 px-4 pt-6 pb-16 sm:px-6 md:pt-14 lg:grid-cols-[minmax(0,5fr)_minmax(0,6fr)] lg:px-10 lg:pt-20 lg:pb-28">
          <div className="rise relative z-10 lg:-mr-24">
            <h1 className="font-display text-[clamp(2.6rem,9vw,6rem)] leading-[0.98] font-[380]">
              <span className="block">{dict.hero.titleA}</span>
              <span
                className="block italic text-emphasis"
                style={{ fontVariationSettings: '"SOFT" 100, "WONK" 1' }}
              >
                {dict.hero.titleB}
              </span>
            </h1>
            <p className="mt-6 hidden max-w-[34rem] text-lg text-ink-2 lg:block">{dict.hero.body}</p>
            <div className="mt-8 hidden flex-wrap gap-3 lg:flex">
              <Link href={localePath(locale, "/collections")} className="btn btn-primary btn-shine">
                {dict.hero.explore}
              </Link>
              <Link href={localePath(locale, "/customize")} className="btn btn-secondary">
                {dict.hero.customize}
              </Link>
            </div>
          </div>

          {hero && (
            <figure className="relative mx-auto w-full max-w-[40rem]">
              <JewelFrame
                sweep="load"
                glints={[
                  { top: "-3%", left: "8%", size: 22, delay: 0.9 },
                  { top: "18%", left: "97%", size: 14, delay: 1.5 },
                  { top: "88%", left: "-2.5%", size: 12, delay: 2.1 },
                  { top: "96%", left: "78%", size: 18, delay: 1.2 },
                ]}
              >
                <div className="relative aspect-square w-full">
                  <Image
                    src={hero.src}
                    alt={hero.alt}
                    fill
                    preload
                    sizes="(min-width: 1024px) 640px, 94vw"
                    className="object-contain p-[6%]"
                    placeholder={hero.blur ? "blur" : "empty"}
                    blurDataURL={hero.blur ?? undefined}
                  />
                </div>
              </JewelFrame>
              <figcaption className="mt-4 flex items-center justify-between gap-4 text-sm text-ink-2">
                <span>{dict.hero.caption}</span>
                <Link
                  href={productPath(locale, heroItem.ref)}
                  className="btn-quiet inline-flex shrink-0 items-center"
                >
                  {heroItem.name[locale]}
                </Link>
              </figcaption>
            </figure>
          )}

          <div className="flex flex-col gap-3 lg:hidden">
            <p className="max-w-[34rem] text-[1.05rem] text-ink-2">{dict.hero.body}</p>
          </div>
          <div className="-mt-2 flex flex-col gap-3 min-[400px]:flex-row lg:hidden">
            <Link href={localePath(locale, "/collections")} className="btn btn-primary btn-shine flex-1">
              {dict.hero.explore}
            </Link>
            <Link href={localePath(locale, "/customize")} className="btn btn-secondary flex-1">
              {dict.hero.customize}
            </Link>
          </div>
        </div>
      </section>

      {/* ——— Featured designs ——— */}
      {showcase.length > 0 && (
        <section aria-labelledby="featured-title" className="mx-auto max-w-7xl px-4 py-16 sm:px-6 lg:px-10">
          <div className="flex flex-col gap-4 md:flex-row md:items-end md:justify-between">
            <div className="max-w-xl">
              <h2 id="featured-title" className="font-display text-4xl sm:text-5xl">
                {dict.home.collectionTitle}
              </h2>
              <p className="mt-3 text-ink-2">{dict.home.collectionBody}</p>
            </div>
            <Link href={localePath(locale, "/collections")} className="btn btn-secondary self-start md:self-auto">
              {fmt(dict.home.viewAll, { count: items.length })}
            </Link>
          </div>
          <ul className="mt-12 grid gap-x-6 gap-y-12 sm:grid-cols-2 lg:grid-cols-3">
            {showcase.slice(0, 6).map((item) => (
              <li key={item.id}>
                <ProductCard card={toCard(item, locale)} />
              </li>
            ))}
          </ul>
        </section>
      )}

      {/* ——— Custom request invitation ——— */}
      <section aria-labelledby="custom-title" className="relative my-12 overflow-hidden border-y border-line bg-surface">
        <div aria-hidden="true" className="pointer-events-none absolute -top-40 -left-40 size-[36rem] rounded-full bg-[radial-gradient(closest-side,var(--glow),transparent)]" />
        <div className="relative mx-auto grid max-w-7xl items-center gap-12 px-4 py-20 sm:px-6 lg:grid-cols-2 lg:px-10 lg:py-28">
          {customPhoto && (
            <div className="order-2 lg:order-1">
              <JewelFrame glints={[{ top: "6%", left: "92%", size: 16, delay: 0.4 }]} className="mx-auto max-w-md">
                <div className="relative aspect-square w-full">
                  <Image
                    src={customPhoto.src}
                    alt={customPhoto.alt}
                    fill
                    sizes="(min-width: 1024px) 448px, 90vw"
                    className="object-contain p-[6%]"
                    placeholder={customPhoto.blur ? "blur" : "empty"}
                    blurDataURL={customPhoto.blur ?? undefined}
                  />
                </div>
              </JewelFrame>
            </div>
          )}
          <div className="order-1 lg:order-2">
            <h2 id="custom-title" className="font-display text-4xl sm:text-6xl">
              {dict.home.customTitle}
            </h2>
            <p className="mt-5 max-w-lg text-lg text-ink-2">{dict.home.customBody}</p>
            <ol className="mt-10 grid gap-4 sm:grid-cols-3">
              {dict.home.customSteps.map((step, i) => (
                <li key={step} className="flex items-center gap-3 sm:flex-col sm:items-start">
                  <span className="grid size-9 shrink-0 place-items-center rounded-full border border-[var(--silver-dim)] font-display text-lg text-silver">
                    {i + 1}
                  </span>
                  <span className="font-medium">{step}</span>
                </li>
              ))}
            </ol>
            <ul aria-hidden="true" className="mt-10 flex flex-wrap gap-2">
              {colorOptions.map((c) => (
                <li key={c.id} className="size-6 rounded-full ring-1 ring-[var(--silver-dim)]" style={{ background: c.swatch }} />
              ))}
            </ul>
            <Link href={localePath(locale, "/customize")} className="btn btn-primary btn-shine mt-10">
              {dict.home.customCta}
            </Link>
          </div>
        </div>
      </section>

      {/* ——— Closing invitation ——— */}
      <section aria-labelledby="closing-title" className="relative mx-auto max-w-4xl px-4 pt-16 text-center sm:px-6">
        <Glint size={20} delay={0.3} style={{ position: "relative", display: "inline-block" }} />
        <h2 id="closing-title" className="mt-4 font-display text-4xl sm:text-6xl">
          {dict.home.closingTitle}
        </h2>
        <p className="mx-auto mt-4 max-w-md text-ink-2">{dict.home.closingBody}</p>
        <div className="mt-8 flex flex-col justify-center gap-3 sm:flex-row">
          <Link href={localePath(locale, "/customize")} className="btn btn-primary btn-shine">
            {dict.nav.customizeCta}
          </Link>
          <Link href={localePath(locale, "/contact")} className="btn btn-secondary">
            {dict.nav.contact}
          </Link>
        </div>
      </section>
    </>
  );
}
