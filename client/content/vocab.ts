import type { Localized } from "../i18n/config";

/**
 * VOCABULARY — the fixed tags a charm can carry. The backend stores only the
 * ids; every label and swatch shown on the site comes from here.
 */

export const forms = ["clasp", "strap", "other"] as const;
export type Form = (typeof forms)[number];

export const formLabels: Record<Form, Localized> = {
  clasp: { en: "Bag charm (clasp ring)", vi: "Charm treo túi (móc tròn)" },
  strap: { en: "Phone strap (cord loop)", vi: "Dây đeo điện thoại (vòng dây)" },
  other: { en: "Charm", vi: "Charm" },
};

export const formShortLabels: Record<Form, Localized> = {
  clasp: { en: "Bag charms", vi: "Charm treo túi" },
  strap: { en: "Phone straps", vi: "Dây đeo điện thoại" },
  other: { en: "Other charms", vi: "Charm khác" },
};

export const colors = [
  "lilac",
  "blush",
  "rose",
  "mint",
  "forest",
  "sky",
  "pearl",
  "clear",
  "midnight",
] as const;
export type ColorId = (typeof colors)[number];

export const colorLabels: Record<ColorId, Localized> = {
  lilac: { en: "Lilac", vi: "Tím lilac" },
  blush: { en: "Blush pink", vi: "Hồng phấn" },
  rose: { en: "Rose pink", vi: "Hồng đậm" },
  mint: { en: "Mint", vi: "Xanh mint" },
  forest: { en: "Forest green", vi: "Xanh rừng" },
  sky: { en: "Sky blue", vi: "Xanh da trời" },
  pearl: { en: "Pearl white", vi: "Trắng ngọc trai" },
  clear: { en: "Clear & iridescent", vi: "Trong & ánh xà cừ" },
  midnight: { en: "Midnight", vi: "Tối nửa đêm" },
};

export const colorSwatches: Record<ColorId, string> = {
  lilac: "#c9b3e8",
  blush: "#f2c4d2",
  rose: "#e88aab",
  mint: "#a8e0c4",
  forest: "#3e7a5c",
  sky: "#a9c8ee",
  pearl: "#f1eee6",
  clear: "linear-gradient(135deg,#ffffff 0%,#d7f2ec 30%,#e7dcf6 60%,#fbe3ea 100%)",
  midnight: "#2b2a3d",
};

export const motifs = ["butterfly", "flower", "star", "heart", "bow", "shell", "beads"] as const;
export type MotifId = (typeof motifs)[number];

export const motifLabels: Record<MotifId, Localized> = {
  butterfly: { en: "Butterfly", vi: "Bướm" },
  flower: { en: "Flower", vi: "Hoa" },
  star: { en: "Star", vi: "Sao" },
  heart: { en: "Heart", vi: "Trái tim" },
  bow: { en: "Bow", vi: "Nơ" },
  shell: { en: "Seashell", vi: "Vỏ sò" },
  beads: { en: "Simple beads", vi: "Chỉ hạt cườm" },
};

const isIn =
  <T extends string>(list: readonly T[]) =>
  (value: unknown): value is T =>
    typeof value === "string" && (list as readonly string[]).includes(value);

export const isForm = isIn(forms);
export const isColor = isIn(colors);
export const isMotif = isIn(motifs);
