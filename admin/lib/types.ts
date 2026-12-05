/** Shapes of the backend admin API (backend/app/schemas.py, backend/app/api/admin.py). */

export type Localized = { en: string; vi: string };

export const itemStatuses = ["new", "processing", "published", "hidden", "failed"] as const;
export type ItemStatus = (typeof itemStatuses)[number];
export type ImageStatus = "new" | "processing" | "ready" | "failed";
/** Who last wrote a field: AI or the owner. Keys are field names such as `name_en`. */
export type Provenance = Record<string, string>;

export type AdminImage = {
  id: number;
  width: number | null;
  height: number | null;
  alt: Localized;
  label: Localized | null;
  blur: string | null;
  src: { w480: string; w960: string; w1600: string; cutout: string };
  status: ImageStatus;
  hidden: boolean;
  position: number;
  error: string | null;
  provenance: Provenance;
};

export type AdminItem = {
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
  status: ItemStatus;
  provenance: Provenance;
  error: string | null;
  sort_order: number;
  images: AdminImage[];
};

export type RecentError = {
  source: "job" | "image" | "item";
  kind: string | null;
  target_id: number;
  item_id: number | null;
  error: string | null;
  attempts: number | null;
};

export type Status = {
  last_checked_at: string | null;
  last_new_item_at: string | null;
  last_error: string | null;
  queue: { queued: number; running: number; failed: number };
  ai_enabled: boolean;
  vision_enabled: boolean;
  recent_errors: RecentError[];
  /** IMMICH_POLL_SECONDS: how often the worker checks the album. */
  poll_seconds: number;
  /** The backend saw no Immich check for over 2 poll intervals. */
  worker_stale: boolean;
};

/** Result of a Server Action: the UI shows `error` when it fails. */
export type ActionResult = { ok: true } | { ok: false; error: string };
