"use client";

import { useState } from "react";
import { useSynced } from "../useSynced";
import { Icon } from "@rychi/client/components/Icon";
import { rerunCutout, reorderImages, setImageHidden, splitImage } from "@/app/actions";
import { mediaUrl } from "@/lib/media";
import type { AdminImage } from "@/lib/types";
import { ActionStatus, useAction } from "../useAction";

type Props = {
  itemId: number;
  images: AdminImage[];
  selectedId: number | null;
  onSelect: (id: number) => void;
};

const move = (ids: number[], from: number, to: number) => {
  const next = [...ids];
  const [id] = next.splice(from, 1);
  next.splice(to, 0, id);
  return next;
};

/**
 * Photo order: drag a photo, or use the arrow buttons. The first photo is the main one
 * (the site shows the first ready, visible photo).
 */
export function PhotoStrip({ itemId, images, selectedId, onSelect }: Props) {
  const [order, setOrder] = useSynced(images.map((i) => i.id));
  const [dragged, setDragged] = useState<number | null>(null);
  const { pending, message, run } = useAction();
  const byId = new Map(images.map((i) => [i.id, i]));

  const saveOrder = (next: number[]) => {
    const previous = order;
    setOrder(next);
    run("Order saved.", async () => {
      const r = await reorderImages(itemId, next);
      if (!r.ok) setOrder(previous);
      return r;
    });
  };

  return (
    <div>
      <ol className="flex gap-3 overflow-x-auto pb-3" aria-label="Photos in order; the first is the main photo">
        {order.map((id, index) => {
          const image = byId.get(id);
          if (!image) return null;
          const isSelected = id === selectedId;
          return (
            <li
              key={id}
              draggable={!pending}
              onDragStart={(e) => {
                setDragged(id);
                e.dataTransfer.effectAllowed = "move";
              }}
              onDragEnd={() => setDragged(null)}
              onDragOver={(e) => {
                if (dragged !== null) e.preventDefault();
              }}
              onDrop={(e) => {
                e.preventDefault();
                if (dragged === null || dragged === id) return;
                saveOrder(move(order, order.indexOf(dragged), index));
                setDragged(null);
              }}
              className={`w-44 flex-none rounded-2xl border bg-surface p-2 ${
                isSelected ? "border-silver" : "border-line"
              } ${dragged === id ? "opacity-50" : ""} ${image.hidden ? "opacity-70" : ""}`}
            >
              <button
                type="button"
                onClick={() => onSelect(id)}
                aria-pressed={isSelected}
                className="checker block aspect-square w-full cursor-grab overflow-hidden rounded-xl"
              >
                <img
                  src={image.status === "ready" ? mediaUrl(image, "cutout.png") : mediaUrl(image, "original.jpg")}
                  alt={`Photo ${index + 1}${image.alt.en ? `: ${image.alt.en}` : ""}`}
                  className="h-full w-full object-contain"
                  draggable={false}
                />
              </button>
              <div className="mt-2 flex flex-wrap items-center gap-1">
                {index === 0 && <span className="text-xs font-semibold text-emphasis">Main</span>}
                <span className="status" data-status={image.status}>
                  {image.status}
                </span>
                {image.hidden && (
                  <span className="status" data-status="hidden">
                    hidden
                  </span>
                )}
              </div>
              {image.error && <p className="mt-1 line-clamp-3 text-xs text-danger">{image.error}</p>}
              <div className="mt-2 flex items-center gap-1">
                <button
                  type="button"
                  className="btn btn-quiet btn-sm !min-h-9 !px-2"
                  disabled={pending || index === 0}
                  onClick={() => saveOrder(move(order, index, index - 1))}
                  aria-label={`Move photo ${index + 1} earlier`}
                >
                  <Icon name="arrowLeft" size={16} />
                </button>
                <button
                  type="button"
                  className="btn btn-quiet btn-sm !min-h-9 !px-2"
                  disabled={pending || index === order.length - 1}
                  onClick={() => saveOrder(move(order, index, index + 1))}
                  aria-label={`Move photo ${index + 1} later`}
                >
                  <Icon name="arrowLeft" size={16} className="rotate-180" />
                </button>
              </div>
              <div className="mt-1 flex flex-col items-start gap-0.5 text-sm">
                {index !== 0 && (
                  <button type="button" className="underline-offset-2 hover:underline" disabled={pending}
                    onClick={() => saveOrder(move(order, index, 0))}>
                    Set as main photo
                  </button>
                )}
                <button type="button" className="underline-offset-2 hover:underline" disabled={pending}
                  onClick={() => run(image.hidden ? "Photo shown." : "Photo hidden.", () => setImageHidden(id, !image.hidden))}>
                  {image.hidden ? "Show photo" : "Hide photo"}
                </button>
                {order.length > 1 && (
                  <button type="button" className="underline-offset-2 hover:underline" disabled={pending}
                    onClick={() => run("Split into a new charm.", () => splitImage(id))}>
                    Split into its own charm
                  </button>
                )}
                <button type="button" className="underline-offset-2 hover:underline" disabled={pending}
                  onClick={() => run("Cutout queued; it updates when the worker finishes.", () => rerunCutout(id))}>
                  Re-run cutout
                </button>
              </div>
            </li>
          );
        })}
      </ol>
      <ActionStatus pending={pending} message={message} />
    </div>
  );
}
