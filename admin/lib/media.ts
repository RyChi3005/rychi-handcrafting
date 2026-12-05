import type { AdminImage } from "./types";

/**
 * Admin-side URL of an image file. The backend hands out public `/media/{id}/{name}` paths;
 * the admin serves the same paths from its own route handler, which proxies the private
 * `/admin/media` endpoint (any status, original included).
 */
export const mediaUrl = (image: AdminImage, name: "cutout.png" | "original.jpg" | "w480.webp") => {
  if (name === "original.jpg") return `/media/${image.id}/original.jpg`;
  return name === "cutout.png" ? image.src.cutout : image.src.w480;
};

/** Images in their saved order (position, then id). */
export const ordered = (images: AdminImage[]) =>
  [...images].sort((a, b) => a.position - b.position || a.id - b.id);
