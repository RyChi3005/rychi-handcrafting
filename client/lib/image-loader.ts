"use client";

/**
 * next/image loader for library photos (configured in next.config.ts).
 * The backend serves fixed WebP widths, so a requested width maps to the
 * smallest variant that is at least that wide (capped at the largest). The
 * cache-busting `?v=` query is kept. Any other src is returned unchanged.
 */

export const VARIANT_WIDTHS = [480, 960, 1600] as const;

const MEDIA = /^\/media\/(\d+)\/w\d+\.webp(\?.*)?$/;

export function variantWidth(width: number): number {
  return VARIANT_WIDTHS.find((w) => w >= width) ?? VARIANT_WIDTHS[VARIANT_WIDTHS.length - 1];
}

export default function libraryImageLoader({ src, width }: { src: string; width: number; quality?: number }): string {
  const match = MEDIA.exec(src);
  if (!match) return src;
  return `/media/${match[1]}/w${variantWidth(width)}.webp${match[2] ?? ""}`;
}
