import { colorLabels, colorSwatches, formLabels, formShortLabels, isColor, isForm, motifLabels, isMotif, type ColorId, type Form, type MotifId } from "@/content/vocab";
import { localePath, type Locale } from "@/i18n/config";
import type { ImageOut, ItemOut } from "./library";

export const productPath = (locale: Locale, ref: string) =>
  localePath(locale, `/collections/${ref}`);

/** A library photo, ready for next/image (the loader picks the variant). */
export type PhotoData = {
  src: string;
  width: number;
  height: number;
  blur: string | null;
  alt: string;
};

/** Fallback proportions when the backend doesn't know a photo's size. */
const DEFAULT_SIZE = { width: 1600, height: 2000 };

export function toPhoto(image: ImageOut, locale: Locale, fallbackAlt: string): PhotoData {
  return {
    src: image.src.w1600,
    width: image.width ?? DEFAULT_SIZE.width,
    height: image.height ?? DEFAULT_SIZE.height,
    blur: image.blur,
    alt: image.alt[locale] || fallbackAlt,
  };
}

export const formOf = (item: ItemOut): Form => (isForm(item.form) ? item.form : "other");
export const colorsOf = (item: ItemOut): ColorId[] => item.colors.filter(isColor);
export const motifsOf = (item: ItemOut): MotifId[] => item.motifs.filter(isMotif);

/** Plain, already-localized data for a charm card (safe to pass to client components). */
export type CardData = {
  ref: string;
  href: string;
  name: string;
  image: PhotoData | null;
  form: Form;
  formLabel: string;
  formShort: string;
  colors: ColorId[];
  motifs: MotifId[];
};

export function toCard(item: ItemOut, locale: Locale): CardData {
  const form = formOf(item);
  const name = item.name[locale];
  return {
    ref: item.ref,
    href: productPath(locale, item.ref),
    name,
    image: item.images[0] ? toPhoto(item.images[0], locale, name) : null,
    form,
    formLabel: formLabels[form][locale],
    formShort: formShortLabels[form][locale],
    colors: colorsOf(item),
    motifs: motifsOf(item),
  };
}

/** Filter chips for the tags that at least one charm actually carries, in vocabulary order. */
export function usedFilters(items: ItemOut[], locale: Locale) {
  const forms = new Set(items.map(formOf));
  const colors = new Set(items.flatMap(colorsOf));
  const motifs = new Set(items.flatMap(motifsOf));
  return {
    forms: (Object.keys(formShortLabels) as Form[])
      .filter((id) => forms.has(id))
      .map((id) => ({ id, label: formShortLabels[id][locale] })),
    colors: (Object.keys(colorLabels) as ColorId[])
      .filter((id) => colors.has(id))
      .map((id) => ({ id, label: colorLabels[id][locale], swatch: colorSwatches[id] })),
    motifs: (Object.keys(motifLabels) as MotifId[])
      .filter((id) => motifs.has(id))
      .map((id) => ({ id, label: motifLabels[id][locale] })),
  };
}
