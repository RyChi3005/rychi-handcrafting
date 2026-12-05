/**
 * What an editor form sends. The backend marks every field it receives as "Edited by you", so
 * only fields the editor actually changed against what the form loaded may be sent: comparing
 * with the backend's current values instead would send stale text back over a newer AI rewrite.
 */

export type ItemValues = {
  name_en: string;
  name_vi: string;
  description_en: string;
  description_vi: string;
  features_en: string[];
  features_vi: string[];
  form: string;
  colors: string[];
  motifs: string[];
  featured: boolean;
  /** Lower comes first on the site. */
  sort_order: number;
};

export type ItemChanges = Partial<ItemValues>;
export type AltChanges = Partial<{ alt_en: string; alt_vi: string }>;

const same = (a: unknown, b: unknown) => JSON.stringify(a) === JSON.stringify(b);

/** The keys of `draft` whose values differ from `loaded`, with the draft's values. */
export function changedFields<T extends Record<string, unknown>>(loaded: T, draft: T): Partial<T> {
  const out: Partial<T> = {};
  for (const key of Object.keys(draft) as (keyof T)[]) {
    if (!same(draft[key], loaded[key])) out[key] = draft[key];
  }
  return out;
}

const TEXT = ["name_en", "name_vi", "description_en", "description_vi", "form"] as const;
const LISTS = ["features_en", "features_vi", "colors", "motifs"] as const;

const text = (v: unknown) => (typeof v === "string" ? v.trim() : "");
const list = (v: unknown) => (Array.isArray(v) ? v.map(text).filter(Boolean) : []);

/** Server-side guard for a Server Action's input: known keys only, trimmed and typed. */
export function sanitizeItemChanges(input: unknown): ItemChanges {
  if (!input || typeof input !== "object") throw new Error("Invalid changes");
  const raw = input as Record<string, unknown>;
  const out: ItemChanges = {};
  for (const key of TEXT) if (key in raw) out[key] = text(raw[key]);
  for (const key of LISTS) if (key in raw) out[key] = list(raw[key]);
  if ("featured" in raw) out.featured = raw.featured === true;
  if ("sort_order" in raw) {
    const n = Number(raw.sort_order);
    if (!Number.isInteger(n)) throw new Error("Sort order must be a whole number");
    out.sort_order = n;
  }
  return out;
}

export function sanitizeAltChanges(input: unknown): AltChanges {
  if (!input || typeof input !== "object") throw new Error("Invalid changes");
  const raw = input as Record<string, unknown>;
  const out: AltChanges = {};
  if ("alt_en" in raw) out.alt_en = text(raw.alt_en);
  if ("alt_vi" in raw) out.alt_vi = text(raw.alt_vi);
  return out;
}
