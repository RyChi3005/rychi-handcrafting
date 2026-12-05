"use client";

import { useState } from "react";
import { ordered } from "@/lib/media";
import type { AdminItem } from "@/lib/types";
import { DangerZone } from "./DangerZone";
import { ImagePreview } from "./ImagePreview";
import { ItemFields } from "./ItemFields";
import { PhotoStrip } from "./PhotoStrip";

export function ItemEditor({ item }: { item: AdminItem }) {
  const images = ordered(item.images);
  const [selectedId, setSelectedId] = useState<number | null>(images[0]?.id ?? null);
  const selected = images.find((i) => i.id === selectedId) ?? images[0] ?? null;

  return (
    <div className="space-y-10">
      <section aria-labelledby="photos-title">
        <h2 id="photos-title" className="mb-3 text-xl">
          Photos
        </h2>
        <PhotoStrip
          itemId={item.id}
          images={images}
          selectedId={selected?.id ?? null}
          onSelect={setSelectedId}
        />
        {selected && (
          <ImagePreview key={selected.id} image={selected} />
        )}
      </section>
      <ItemFields item={item} />
      <DangerZone itemId={item.id} />
    </div>
  );
}
