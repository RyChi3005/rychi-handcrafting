import type { Provenance } from "@/lib/types";

/** "AI" or "Edited by you" for one field (e.g. `name_en`); nothing when the field was never written. */
export function Badge({ provenance, field }: { provenance: Provenance; field: string }) {
  const by = provenance[field];
  if (by !== "ai" && by !== "owner") return null;
  return (
    <span className="badge" data-by={by}>
      {by === "owner" ? "Edited by you" : "AI"}
    </span>
  );
}
