"use client";

import Link from "next/link";
import { useState, useTransition } from "react";
import { Sheet } from "@rychi/client/components/Sheet";
import { mergeItems, setFeatured, setItemsHidden } from "@/app/actions";
import type { ActionResult, AdminItem } from "@/lib/types";
import { Thumb } from "./Thumb";

export function LibraryGrid({ items }: { items: AdminItem[] }) {
  const [selected, setSelected] = useState<number[]>([]);
  const [merging, setMerging] = useState(false);
  const [mainId, setMainId] = useState<number | null>(null);
  const [message, setMessage] = useState<{ ok: boolean; text: string } | null>(null);
  const [pending, start] = useTransition();

  // Items can disappear after an action (merge, delete elsewhere): keep only ids still shown.
  const chosen = items.filter((i) => selected.includes(i.id));
  const toggle = (id: number) => setSelected((s) => (s.includes(id) ? s.filter((x) => x !== id) : [...s, id]));

  const act = (label: string, fn: () => Promise<ActionResult>, clear = true) =>
    start(async () => {
      const r = await fn();
      setMessage(r.ok ? { ok: true, text: label } : { ok: false, text: r.error });
      if (r.ok && clear) setSelected([]);
    });

  const ids = chosen.map((i) => i.id);

  if (items.length === 0) return <p className="text-ink-2">No charms match.</p>;

  return (
    <>
      <div
        className="sticky top-0 z-10 -mx-4 mb-4 flex min-h-14 flex-wrap items-center gap-2 border-b border-line bg-canvas/95 px-4 py-2 backdrop-blur"
        aria-label="Selection actions"
        role="toolbar"
      >
        <span className="mr-2 text-sm text-ink-2">
          {chosen.length ? `${chosen.length} selected` : "Select charms to merge, feature or hide"}
        </span>
        <button
          type="button"
          className="btn btn-primary btn-sm"
          disabled={pending || chosen.length < 2}
          onClick={() => {
            setMainId(chosen[0]?.id ?? null);
            setMerging(true);
          }}
        >
          Merge into one charm
        </button>
        <button type="button" className="btn btn-secondary btn-sm" disabled={pending || !chosen.length}
          onClick={() => act("Marked as featured.", () => setFeatured(ids, true))}>
          Feature
        </button>
        <button type="button" className="btn btn-secondary btn-sm" disabled={pending || !chosen.length}
          onClick={() => act("No longer featured.", () => setFeatured(ids, false))}>
          Unfeature
        </button>
        <button type="button" className="btn btn-secondary btn-sm" disabled={pending || !chosen.length}
          onClick={() => act("Hidden from the site.", () => setItemsHidden(ids, true))}>
          Hide
        </button>
        <button type="button" className="btn btn-secondary btn-sm" disabled={pending || !chosen.length}
          onClick={() => act("Shown on the site.", () => setItemsHidden(ids, false))}>
          Unhide
        </button>
        {chosen.length > 0 && (
          <button type="button" className="btn btn-quiet btn-sm" disabled={pending} onClick={() => setSelected([])}>
            Clear
          </button>
        )}
        <span role="status" className={`text-sm ${message?.ok === false ? "text-danger" : "text-ink-2"}`}>
          {pending ? "Working…" : message?.text}
        </span>
      </div>

      <ul className="grid grid-cols-2 gap-4 sm:grid-cols-3 lg:grid-cols-5">
        {items.map((item) => {
          const isSelected = selected.includes(item.id);
          return (
            <li
              key={item.id}
              className={`relative rounded-2xl border bg-surface p-2 ${isSelected ? "border-silver" : "border-line"}`}
            >
              <label className="absolute top-3 left-3 z-[1] grid h-8 w-8 cursor-pointer place-items-center rounded-full bg-canvas/90">
                <input
                  type="checkbox"
                  checked={isSelected}
                  onChange={() => toggle(item.id)}
                  className="h-4 w-4 accent-[var(--emphasis)]"
                />
                <span className="sr-only">Select {item.name.en || `#${item.id}`}</span>
              </label>
              <Link href={`/items/${item.id}`} className="block">
                <Thumb item={item} />
                <div className="mt-2 flex items-center gap-2">
                  <span className="status" data-status={item.status}>
                    {item.status}
                  </span>
                  {item.featured && (
                    <span className="text-xs font-semibold text-lilac" title="Featured">
                      ★ featured
                    </span>
                  )}
                  <span className="ml-auto text-xs text-ink-2">
                    #{item.id} · {item.images.length} photo{item.images.length === 1 ? "" : "s"}
                  </span>
                </div>
                <p className="mt-1 line-clamp-2 text-sm font-semibold">{item.name.en || "(no name yet)"}</p>
                {item.error && <p className="mt-1 line-clamp-2 text-xs text-danger">{item.error}</p>}
              </Link>
            </li>
          );
        })}
      </ul>

      <Sheet open={merging} onClose={() => setMerging(false)} labelledBy="merge-title">
        <div className="space-y-4 p-6">
          <h2 id="merge-title" className="text-2xl">
            Merge into one charm
          </h2>
          <p className="text-sm text-ink-2">
            Choose the main charm. It keeps its name and text; the photos of the others move into it and
            their old links redirect to it.
          </p>
          <fieldset className="space-y-2">
            <legend className="mb-2 text-sm font-semibold">Main charm</legend>
            {chosen.map((item, idx) => (
              <label key={item.id} className="chip w-full">
                <input
                  type="radio"
                  name="main"
                  className="sr-only"
                  checked={mainId === item.id}
                  onChange={() => setMainId(item.id)}
                  data-autofocus={idx === 0 ? true : undefined}
                />
                <span className="chip-check" aria-hidden="true" />
                <Thumb item={item} className="h-12 w-12 rounded-lg" />
                <span>
                  #{item.id} {item.name.en || "(no name yet)"}{" "}
                  <span className="text-ink-2">({item.images.length} photos)</span>
                </span>
              </label>
            ))}
          </fieldset>
          <div className="flex gap-2">
            <button
              type="button"
              className="btn btn-primary"
              disabled={pending || mainId == null}
              onClick={() => {
                const main = mainId!;
                setMerging(false);
                act(`Merged into #${main}.`, () => mergeItems(main, ids.filter((id) => id !== main)));
              }}
            >
              Merge {chosen.length} charms
            </button>
            <button type="button" className="btn btn-quiet" onClick={() => setMerging(false)}>
              Cancel
            </button>
          </div>
        </div>
      </Sheet>
    </>
  );
}
