import type { Metadata } from "next";
import Image from "next/image";
import Link from "next/link";
import { JewelFrame } from "@/components/JewelFrame";
import { localePath } from "@/i18n/config";
import { getDictionary } from "@/i18n/get-dictionary";
import { getLibrary } from "@/lib/library";
import { toPhoto } from "@/lib/view";

export async function generateMetadata(): Promise<Metadata> {
  const { dict } = await getDictionary();
  return { title: dict.about.title, description: dict.about.lead };
}

export default async function AboutPage() {
  const { locale, dict } = await getDictionary();
  const a = dict.about;
  const withPhotos = (await getLibrary()).filter((item) => item.images.length > 0);
  // Two charms from a little further down the library than the home page shows first.
  const pair = (withPhotos.length >= 4 ? withPhotos.slice(2, 4) : withPhotos.slice(0, 2)).map((item) =>
    toPhoto(item.images[0], locale, item.name[locale]),
  );

  return (
    <div className="mx-auto max-w-7xl px-4 pt-12 sm:px-6 lg:px-10 lg:pt-20">
      <div className="grid gap-12 lg:grid-cols-[minmax(0,1.2fr)_minmax(0,1fr)] lg:items-start">
        <div>
          <h1 className="font-display text-5xl sm:text-7xl">{a.title}</h1>
          <p className="mt-8 max-w-2xl font-display text-2xl leading-snug sm:text-3xl" style={{ fontVariationSettings: '"SOFT" 100' }}>
            {a.lead}
          </p>
          <p className="mt-6 max-w-xl text-lg text-ink-2">{a.body}</p>
        </div>
        {pair.length > 0 && (
          <div className="grid grid-cols-2 gap-4 sm:gap-6">
            {pair.map((photo, i) => (
              <JewelFrame
                key={photo.src}
                glow={i === 1}
                glints={i === 1 ? [{ top: "-4%", left: "80%", size: 16, delay: 0.6 }] : undefined}
                className={i === 0 ? "mt-12" : undefined}
              >
                <div className="relative aspect-[4/5] w-full">
                  <Image
                    src={photo.src}
                    alt={photo.alt}
                    fill
                    sizes="(min-width:1024px) 22vw, 45vw"
                    placeholder={photo.blur ? "blur" : "empty"}
                    blurDataURL={photo.blur ?? undefined}
                    className="object-contain p-[6%]"
                  />
                </div>
              </JewelFrame>
            ))}
          </div>
        )}
      </div>

      <section aria-labelledby="how" className="mt-24 grid gap-10 border-t border-line pt-12 lg:grid-cols-[minmax(0,1fr)_minmax(0,1.5fr)]">
        <h2 id="how" className="font-display text-3xl sm:text-4xl">
          {a.howTitle}
        </h2>
        <div className="flex max-w-2xl flex-col gap-4 text-lg text-ink-2">
          {a.howBody.map((p) => (
            <p key={p}>{p}</p>
          ))}
          <div className="mt-4 flex flex-col gap-3 sm:flex-row">
            <Link href={localePath(locale, "/collections")} className="btn btn-primary btn-shine">
              {dict.hero.explore}
            </Link>
            <Link href={localePath(locale, "/customize")} className="btn btn-secondary">
              {dict.nav.customizeCta}
            </Link>
          </div>
        </div>
      </section>
    </div>
  );
}
