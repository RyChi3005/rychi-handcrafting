/**
 * Public charm URLs look like /{lang}/collections/{id}-{slug}. The id decides
 * which charm it is; the slug is only there to read nicely and may go stale.
 * No framework imports, so this can be unit-tested with `node --test`.
 */

/** Longest ref worth asking the backend about; anything longer is a 404. */
export const MAX_REF_LENGTH = 200;

/** The charm id at the front of a ref ("12-mint-bear" → 12), or null. */
export function parseRef(ref: string): number | null {
  const match = /^(\d{1,9})(?:-[\s\S]*)?$/.exec(ref);
  if (!match) return null;
  const id = Number(match[1]);
  return id > 0 ? id : null;
}

/** The canonical ref for a charm: "{id}-{slug}". */
export function formatRef(id: number, slug: string): string {
  return `${id}-${slug}`;
}
