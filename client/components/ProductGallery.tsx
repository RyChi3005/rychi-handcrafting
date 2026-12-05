"use client";

import Image from "next/image";
import { useState } from "react";
import { fmt } from "@/lib/format";
import type { PhotoData } from "@/lib/view";
import { JewelFrame } from "./JewelFrame";

export type GalleryItem = PhotoData & { label: string };

/** Charm photos on velvet. The first photo is the main view of the charm. */
export function ProductGallery({
  items,
  name,
  labels,
}: {
  items: GalleryItem[];
  name: string;
  labels: { galleryLabel: string; showImage: string };
}) {
  const [index, setIndex] = useState(0);
  const active = items[index];
  const first = items[0];
  const tall = first ? first.height / first.width > 1.2 : true;

  return (
    <section aria-label={fmt(labels.galleryLabel, { name })} className="lg:sticky lg:top-24 lg:self-start">
      <JewelFrame
        sweep="load"
        glints={[
          { top: "-2%", left: "10%", size: 18, delay: 0.8 },
          { top: "30%", left: "98%", size: 13, delay: 1.4 },
          { top: "94%", left: "70%", size: 15, delay: 2 },
        ]}
      >
        <div className={`relative w-full ${tall ? "aspect-[4/5]" : "aspect-square"}`}>
          {active && (
            <Image
              key={`${index}`}
              src={active.src}
              alt={active.alt}
              fill
              preload={index === 0}
              sizes="(min-width: 1024px) 50vw, 94vw"
              placeholder={active.blur ? "blur" : "empty"}
              blurDataURL={active.blur ?? undefined}
              className="animate-[settle_0.45s_var(--ease-out-soft)] object-contain p-[5%]"
            />
          )}
        </div>
      </JewelFrame>

      {items.length > 1 && (
        <ul className="mt-5 flex flex-wrap gap-3">
          {items.map((item, i) => {
            const selected = i === index;
            return (
              <li key={i}>
                <button
                  type="button"
                  onClick={() => setIndex(i)}
                  aria-pressed={selected}
                  aria-label={fmt(labels.showImage, { n: i + 1, label: item.label })}
                  className={`group flex cursor-pointer flex-col items-center gap-1.5 rounded-xl p-1 text-xs ${
                    selected ? "text-ink" : "text-ink-2 hover:text-ink"
                  }`}
                >
                  <span
                    className={`relative block size-16 overflow-hidden rounded-lg ring-1 transition sm:size-20 ${
                      selected ? "ring-2 ring-[var(--silver)]" : "ring-[var(--silver-dim)] group-hover:ring-[var(--field-line)]"
                    }`}
                  >
                    <Image src={item.src} alt="" fill sizes="80px" className="object-contain p-1" />
                  </span>
                  <span className={`max-w-20 text-center leading-tight ${selected ? "font-semibold" : ""}`}>
                    {item.label}
                  </span>
                </button>
              </li>
            );
          })}
        </ul>
      )}
    </section>
  );
}
