import { mediaUrl, ordered } from "@/lib/media";
import type { AdminItem } from "@/lib/types";

/** The charm's first photo (any status), cutout over a checkerboard. */
export function Thumb({ item, className = "" }: { item: AdminItem; className?: string }) {
  const image = ordered(item.images).find((i) => !i.hidden && i.status === "ready") ?? ordered(item.images)[0];
  return (
    <div className={`checker grid aspect-square place-items-center overflow-hidden rounded-xl ${className}`}>
      {image ? (
        <img
          src={image.status === "ready" ? mediaUrl(image, "cutout.png") : mediaUrl(image, "original.jpg")}
          alt=""
          loading="lazy"
          className="h-full w-full object-contain"
        />
      ) : (
        <span className="text-sm text-ink-2">No photo</span>
      )}
    </div>
  );
}
