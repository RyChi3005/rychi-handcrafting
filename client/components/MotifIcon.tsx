import type { MotifId } from "@/content/customize";

/** Fine-line motif glyphs used as preference indicators (not product photos). */
const paths: Record<MotifId, string> = {
  butterfly:
    "M12 7v11M12 9c-2-4-7-5-8-2-1 3 2 5 5 5-3 0-5 2-4 4s5 0 7-4M12 9c2-4 7-5 8-2 1 3-2 5-5 5 3 0 5 2 4 4s-5 0-7-4",
  flower:
    "M12 9.5a2.5 2.5 0 1 0 0 5 2.5 2.5 0 0 0 0-5ZM12 9.5C10 5 14 5 12 9.5ZM14.4 11.2c3.9-2.8 5.2 1 .1.8M13.5 14.2c2 4.4-2 5.4-1.6.4M10.5 14.2c-2 4.4 2 5.4 1.6.4M9.6 11.2c-3.9-2.8-5.2 1-.1.8",
  star: "M12 3l2.6 5.6 6 .7-4.5 4.1 1.2 6L12 16.4 6.7 19.4l1.2-6L3.4 9.3l6-.7L12 3Z",
  heart: "M12 20s-7.5-4.6-7.5-10A4.2 4.2 0 0 1 12 7.6 4.2 4.2 0 0 1 19.5 10c0 5.4-7.5 10-7.5 10Z",
  bow: "M12 11.5 4 7v9l8-4.5ZM12 11.5 20 7v9l-8-4.5ZM12 11.5l-3 8M12 11.5l3 8M10.6 11.5a1.4 1.4 0 1 0 2.8 0 1.4 1.4 0 0 0-2.8 0Z",
  shell:
    "M12 20 4 11.5C4 7 7.6 4 12 4s8 3 8 7.5L12 20ZM12 20V4M12 20 7.5 5.2M12 20l4.5-14.8M12 20 4.6 9M12 20l7.4-11",
  beads:
    "M3 12h18M6.5 12a2 2 0 1 0 .01 0M12 12a2.4 2.4 0 1 0 .01 0M17.5 12a2 2 0 1 0 .01 0",
};

export function MotifIcon({ id, size = 22, className = "" }: { id: MotifId; size?: number; className?: string }) {
  return (
    <svg
      aria-hidden="true"
      focusable="false"
      viewBox="0 0 24 24"
      width={size}
      height={size}
      fill="none"
      stroke="currentColor"
      strokeWidth={1.3}
      strokeLinecap="round"
      strokeLinejoin="round"
      className={className}
    >
      <path d={paths[id]} />
    </svg>
  );
}
