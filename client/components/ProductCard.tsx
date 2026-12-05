import Image from "next/image";
import Link from "next/link";
import type { CardData } from "@/lib/view";

/**
 * A design in the collection: the photo sits on velvet like a print in a
 * jewelry box, so square and tall photos keep their real proportions.
 */
export function ProductCard({
  card,
  priority = false,
  sizes = "(min-width: 1024px) 30vw, (min-width: 640px) 45vw, 92vw",
}: {
  card: CardData;
  priority?: boolean;
  sizes?: string;
}) {
  return (
    <article className="jewel group relative">
      <div className="jewel-lift">
        <div className="jewel-frame !rounded-[1.4rem] !shadow-none">
          <div className="jewel-lining !rounded-[calc(1.4rem-1px)] relative aspect-[4/5]">
            {card.image && (
              <Image
                src={card.image.src}
                width={card.image.width}
                height={card.image.height}
                alt={card.image.alt}
                sizes={sizes}
                preload={priority}
                className="absolute inset-[7%] h-[86%] w-[86%] rounded-lg object-contain drop-shadow-[0_14px_24px_rgb(0_0_0/0.35)]"
                placeholder={card.image.blur ? "blur" : "empty"}
                blurDataURL={card.image.blur ?? undefined}
              />
            )}
            <span className="jewel-sweep" data-play="hover" aria-hidden="true" />
          </div>
        </div>
      </div>
      <div className="mt-4 px-1">
        <div className="min-w-0">
          <h3 className="font-display text-xl leading-snug">
            <Link
              href={card.href}
              className="after:absolute after:inset-0 after:z-[6] after:rounded-[1.4rem] focus-visible:outline-none focus-visible:after:outline-2 focus-visible:after:outline-offset-4 focus-visible:after:outline-[var(--focus)]"
            >
              {card.name}
            </Link>
          </h3>
          <p className="mt-0.5 text-sm text-ink-2">{card.formLabel}</p>
        </div>
      </div>
    </article>
  );
}
