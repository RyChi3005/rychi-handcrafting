import type { ReactNode } from "react";
import { Glint } from "./Glint";

type GlintSpot = { top: string; left: string; size: number; delay: number };

type JewelFrameProps = {
  children: ReactNode;
  /** When the light sweep plays: once on load, on hover, or never. */
  sweep?: "load" | "hover" | "none";
  glints?: GlintSpot[];
  glow?: boolean;
  lift?: boolean;
  className?: string;
  liningClassName?: string;
};

/**
 * The signature "jewelry box" frame: a silver hairline with localized
 * highlights, a velvet lining, and an optional pool of teal light behind.
 * All decoration ignores pointer events and is hidden from assistive tech.
 */
export function JewelFrame({
  children,
  sweep = "hover",
  glints = [],
  glow = true,
  lift = false,
  className = "",
  liningClassName = "",
}: JewelFrameProps) {
  return (
    <div className={`jewel ${className}`}>
      {glow && <div className="jewel-glow" aria-hidden="true" />}
      <div className={lift ? "jewel-lift" : undefined}>
        <div className="jewel-frame">
          <div className={`jewel-lining ${liningClassName}`}>
            {children}
            {sweep !== "none" && (
              <span className="jewel-sweep" data-play={sweep} aria-hidden="true" />
            )}
          </div>
        </div>
      </div>
      {glints.map((g, i) => (
        <Glint
          key={i}
          size={g.size}
          delay={g.delay}
          style={{ top: g.top, left: g.left, zIndex: 4 }}
        />
      ))}
    </div>
  );
}
