import type { Localized } from "@/i18n/config";
import {
  colorLabels,
  colors,
  colorSwatches,
  formLabels,
  motifLabels,
  motifs,
  type ColorId,
  type Form,
  type MotifId,
} from "./vocab";

/**
 * Options for the custom request form. These are PREFERENCES the visitor can
 * mention, not confirmed stock. Edit freely.
 */

export type UseOption = { id: Exclude<Form, "other"> | "unsure"; label: Localized };

/** Types RyChi makes (from the vocabulary), plus "not sure". */
export const useOptions: UseOption[] = [
  { id: "clasp", label: formLabels.clasp },
  { id: "strap", label: formLabels.strap },
  { id: "unsure", label: { en: "Not sure yet", vi: "Chưa chắc" } },
];

export type ColorOption = { id: ColorId; label: Localized; swatch: string };

/** Colours seen across RyChi's photographed charms, plus greens. */
export const colorOptions: ColorOption[] = colors.map((id) => ({
  id,
  label: colorLabels[id],
  swatch: colorSwatches[id],
}));

export type { MotifId };

export const motifOptions: { id: MotifId; label: Localized }[] = motifs.map((id) => ({
  id,
  label: motifLabels[id],
}));

export const limits = { quantityMin: 1, quantityMax: 50, short: 200, long: 1000 };
