import { cacheLife, cacheTag } from "next/cache";
import { backendFetch, backendUrl } from "./backend";
import { MAX_REF_LENGTH, parseRef } from "./ref";

/**
 * The inspiration library, read from the backend's public API.
 *
 * Caching: the fetches run inside `use cache` with the tag "library" (the list
 * and every charm page share it), so the backend's POST /api/revalidate
 * refreshes them all at once; `cacheLife("hours")` refreshes them on its own
 * as a fallback.
 *
 * Failures: a `use cache` function must not throw for an expected failure (the
 * error would cross the cache boundary and break the page), so a failed fetch
 * returns `{ ok: false }` and is cached only briefly (`cacheLife("minutes")`)
 * to retry soon. When that happens the wrappers below fall back to the last
 * good answer this server process has seen (kept in memory), or else to an
 * empty list / "unavailable", which the pages render as "Collection is
 * updating" with a 200. /api/revalidate expires the tag immediately
 * (`{ expire: 0 }`), so an edit shows on the next request.
 */

export type Localized = { en: string; vi: string };

export type ImageOut = {
  id: number;
  width: number | null;
  height: number | null;
  alt: Localized;
  label: Localized | null;
  blur: string | null;
  src: { w480: string; w960: string; w1600: string; cutout: string };
};

export type ItemOut = {
  id: number;
  slug: string;
  ref: string;
  name: Localized;
  description: Localized;
  features: { en: string[]; vi: string[] };
  form: string | null;
  colors: string[];
  motifs: string[];
  featured: boolean;
  images: ImageOut[];
};

export type ItemDetail = { item: ItemOut; canonicalRef: string };

/** null: the backend says no such charm. "unavailable": the backend couldn't be reached. */
export type ItemLookup = ItemDetail | null | "unavailable";

type Fetched<T> = { ok: true; data: T } | { ok: false };

const TIMEOUT_MS = 8_000;

async function fetchLibrary(): Promise<Fetched<ItemOut[]>> {
  "use cache";
  cacheTag("library");
  try {
    const res = await backendFetch(`${backendUrl()}/public/items`, { signal: AbortSignal.timeout(TIMEOUT_MS) });
    if (!res.ok) throw new Error(`status ${res.status}`);
    const data = (await res.json()) as ItemOut[];
    cacheLife("hours");
    return { ok: true, data };
  } catch (error) {
    console.error(`[library] list failed: ${(error as Error).message}`);
    cacheLife("minutes");
    return { ok: false };
  }
}

async function fetchItem(ref: string): Promise<Fetched<ItemDetail | null>> {
  "use cache";
  cacheTag("library");
  try {
    const res = await backendFetch(`${backendUrl()}/public/items/${encodeURIComponent(ref)}`, {
      signal: AbortSignal.timeout(TIMEOUT_MS),
    });
    if (res.status === 404) {
      cacheLife("hours");
      return { ok: true, data: null };
    }
    if (!res.ok) throw new Error(`status ${res.status}`);
    const body = (await res.json()) as { item: ItemOut; canonical_ref: string };
    cacheLife("hours");
    return { ok: true, data: { item: body.item, canonicalRef: body.canonical_ref } };
  } catch (error) {
    console.error(`[library] item ${ref} failed: ${(error as Error).message}`);
    cacheLife("minutes");
    return { ok: false };
  }
}

// Last good answers seen by this process, used only while the backend is down.
// Both maps stay bounded no matter which URLs visitors invent: items are keyed
// by charm id (one entry per real charm), and old id-less slugs, the only refs
// without an id, go in a small capped alias map.
let lastLibrary: ItemOut[] | null = null;
const lastItems = new Map<number, ItemDetail>();
const MAX_SLUG_ALIASES = 200;
const slugAliases = new Map<string, number>();

function remember(ref: string, detail: ItemDetail) {
  lastItems.set(detail.item.id, detail);
  if (parseRef(ref) === null && !slugAliases.has(ref)) {
    if (slugAliases.size >= MAX_SLUG_ALIASES) slugAliases.clear();
    slugAliases.set(ref, detail.item.id);
  }
}

function forget(ref: string) {
  const id = parseRef(ref);
  if (id !== null) lastItems.delete(id);
  else slugAliases.delete(ref);
}

/** Every published charm, in the backend's order. Never throws; [] when nothing is known. */
export async function getLibrary(): Promise<ItemOut[]> {
  const result = await fetchLibrary();
  if (result.ok) {
    lastLibrary = result.data;
    return result.data;
  }
  return lastLibrary ?? [];
}

/** One charm by any ref the backend understands (canonical, stale slug or old bare slug). */
export async function getItem(ref: string): Promise<ItemLookup> {
  if (!ref || ref.length > MAX_REF_LENGTH) return null;
  const result = await fetchItem(ref);
  if (result.ok) {
    if (result.data) remember(ref, result.data);
    else forget(ref);
    return result.data;
  }
  const id = parseRef(ref) ?? slugAliases.get(ref) ?? null;
  if (id === null) return "unavailable";
  const remembered = lastItems.get(id);
  if (remembered) return remembered;
  const item = lastLibrary?.find((i) => i.id === id);
  return item ? { item, canonicalRef: item.ref } : "unavailable";
}
