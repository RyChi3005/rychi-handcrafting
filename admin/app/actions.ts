"use server";

import { refresh } from "next/cache";
import { redirect } from "next/navigation";
import { AI_TIMEOUT_MS, BackendError, backend } from "@/lib/backend";
import { sanitizeAltChanges, sanitizeItemChanges, type AltChanges, type ItemChanges } from "@/lib/changes";
import type { ActionResult, AdminItem } from "@/lib/types";

/**
 * Server Actions for the admin. Every one goes through `backend()`, which re-checks the
 * editor's login (lib/auth.ts) — Server Actions are reachable by direct POST, so the proxy
 * alone is not enough. The backend owns every rule and revalidates the public client itself
 * after each write; these actions only refresh the admin page.
 */

const json = (body: unknown) => JSON.stringify(body);

function toId(value: unknown): number {
  const n = Number(value);
  if (!Number.isInteger(n) || n <= 0) throw new BackendError("Invalid id", 400);
  return n;
}

const toIds = (values: unknown): number[] => {
  if (!Array.isArray(values)) throw new BackendError("Invalid ids", 400);
  return [...new Set(values.map(toId))];
};

async function run(fn: () => Promise<unknown>): Promise<ActionResult> {
  try {
    await fn();
    return { ok: true };
  } catch (e) {
    return { ok: false, error: e instanceof Error ? e.message : "Something went wrong" };
  } finally {
    refresh();
  }
}

// --- item fields ---------------------------------------------------------------------

/**
 * Save the editor's changes. The form sends only the fields it changed against what it loaded
 * (lib/changes.ts): the backend marks each field it receives "Edited by you", so nothing else
 * may be sent — not even values that merely differ from the backend's current (newer AI) text.
 */
export async function saveItem(itemId: number, changes: ItemChanges): Promise<ActionResult> {
  return run(async () => {
    const id = toId(itemId);
    const body = sanitizeItemChanges(changes);
    if (Object.keys(body).length === 0) return;
    await backend(`/admin/items/${id}`, { method: "PATCH", body: json(body) });
  });
}

/** Ask the AI to rewrite the other language's text from this one ("Update the other language"). */
export async function translateField(
  itemId: number,
  field: "name" | "description" | "features",
  from: "en" | "vi",
): Promise<ActionResult> {
  return run(() =>
    backend(
      `/admin/items/${toId(itemId)}/translate`,
      { method: "POST", body: json({ field, from }) },
      { timeoutMs: AI_TIMEOUT_MS },
    ),
  );
}

export async function rerunAi(itemId: number): Promise<ActionResult> {
  return run(() => backend(`/admin/items/${toId(itemId)}/rerun-ai`, { method: "POST" }));
}

export async function deleteItem(itemId: number): Promise<ActionResult> {
  const result = await run(() => backend(`/admin/items/${toId(itemId)}`, { method: "DELETE" }));
  if (result.ok) redirect("/");
  return result;
}

// --- library (multi-select) ------------------------------------------------------------

/** Apply one call per item; report the first failures by item id. */
async function each(ids: unknown, call: (id: number) => Promise<unknown>): Promise<ActionResult> {
  return run(async () => {
    const failures: string[] = [];
    for (const id of toIds(ids)) {
      try {
        await call(id);
      } catch (e) {
        failures.push(`#${id}: ${e instanceof Error ? e.message : "failed"}`);
      }
    }
    if (failures.length) throw new Error(failures.join(" · "));
  });
}

export async function setFeatured(itemIds: number[], featured: boolean): Promise<ActionResult> {
  return each(itemIds, (id) =>
    backend(`/admin/items/${id}`, { method: "PATCH", body: json({ featured: featured === true }) }),
  );
}

export async function setItemsHidden(itemIds: number[], hidden: boolean): Promise<ActionResult> {
  return each(itemIds, (id) => backend(`/admin/items/${id}/${hidden ? "hide" : "unhide"}`, { method: "POST" }));
}

export async function mergeItems(mainId: number, otherIds: number[]): Promise<ActionResult> {
  return run(async () => {
    const main = toId(mainId);
    const others = toIds(otherIds).filter((id) => id !== main);
    await backend("/admin/items/merge", { method: "POST", body: json({ main_id: main, other_ids: others }) });
  });
}

export async function syncNow(): Promise<ActionResult> {
  return run(() => backend("/admin/sync-now", { method: "POST" }));
}

// --- photos ----------------------------------------------------------------------------

export async function reorderImages(itemId: number, imageIds: number[]): Promise<ActionResult> {
  return run(() =>
    backend(`/admin/items/${toId(itemId)}/order`, { method: "PUT", body: json({ image_ids: toIds(imageIds) }) }),
  );
}

/** Move a photo into a charm of its own; opens the new charm. */
export async function splitImage(imageId: number): Promise<ActionResult> {
  let newId: number | null = null;
  const result = await run(async () => {
    const item = await backend<AdminItem>(`/admin/images/${toId(imageId)}/split`, { method: "POST" });
    newId = item.id;
  });
  if (result.ok && newId) redirect(`/items/${newId}`);
  return result;
}

export async function setImageHidden(imageId: number, hidden: boolean): Promise<ActionResult> {
  return run(() =>
    backend(`/admin/images/${toId(imageId)}`, { method: "PATCH", body: json({ hidden: hidden === true }) }),
  );
}

/** Save a photo's alt text: only the languages the form changed (see saveItem). */
export async function saveAlt(imageId: number, changes: AltChanges): Promise<ActionResult> {
  return run(async () => {
    const body = sanitizeAltChanges(changes);
    if (Object.keys(body).length === 0) return;
    await backend(`/admin/images/${toId(imageId)}`, { method: "PATCH", body: json(body) });
  });
}

/** Ask the AI to rewrite a photo's alt text in the other language. */
export async function translateAlt(imageId: number, from: "en" | "vi"): Promise<ActionResult> {
  return run(() =>
    backend(
      `/admin/images/${toId(imageId)}/translate`,
      {
        method: "POST",
        body: json({ field: "alt", from: from === "vi" ? "vi" : "en" }),
      },
      { timeoutMs: AI_TIMEOUT_MS },
    ),
  );
}

export async function rerunCutout(imageId: number): Promise<ActionResult> {
  return run(() => backend(`/admin/images/${toId(imageId)}/rerun-cutout`, { method: "POST" }));
}
