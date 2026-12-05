import type { CSSProperties } from "react";

type GlintProps = {
  size?: number;
  style?: CSSProperties;
  className?: string;
  /** Delay in seconds so a group of glints twinkle irregularly. */
  delay?: number;
};

/** Four-point silver glint. Purely decorative: hidden from assistive tech. */
export function Glint({ size = 18, style, className = "", delay = 0 }: GlintProps) {
  return (
    <svg
      aria-hidden="true"
      focusable="false"
      viewBox="0 0 24 24"
      width={size}
      height={size}
      className={`glint ${className}`}
      style={{ animationDelay: `${delay}s`, ...style }}
    >
      <path
        d="M12 0c.7 5.6 5.4 10.3 11 11-5.6.7-10.3 5.4-11 11-.7-5.6-5.4-10.3-11-11C6.6 10.3 11.3 5.6 12 0Z"
        fill="currentColor"
      />
    </svg>
  );
}

/** A static (non-animated) glint for inline use, e.g. beside the wordmark. */
export function GlintMark({ size = 12, className = "" }: { size?: number; className?: string }) {
  return (
    <svg aria-hidden="true" focusable="false" viewBox="0 0 24 24" width={size} height={size} className={className}>
      <path
        d="M12 0c.7 5.6 5.4 10.3 11 11-5.6.7-10.3 5.4-11 11-.7-5.6-5.4-10.3-11-11C6.6 10.3 11.3 5.6 12 0Z"
        fill="currentColor"
      />
    </svg>
  );
}
