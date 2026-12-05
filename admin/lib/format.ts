/**
 * "5 Dec, 14:03": en-GB day/month/time in ADMIN_TIME_ZONE (default Asia/Ho_Chi_Minh);
 * "never" when missing, "unknown" when unparseable.
 */
export function when(iso: string | null): string {
  if (!iso) return "never";
  const d = new Date(iso);
  if (Number.isNaN(d.getTime())) return "unknown";
  return d.toLocaleString("en-GB", {
    day: "numeric",
    month: "short",
    hour: "2-digit",
    minute: "2-digit",
    timeZone: process.env.ADMIN_TIME_ZONE || "Asia/Ho_Chi_Minh",
  });
}
