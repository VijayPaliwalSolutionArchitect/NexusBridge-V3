/*
 * components/ui/spinner.tsx — CSS-only spinner. Owner: SHIVAM ITCS · no SVG lib;
 * a bordered ring animating with Tailwind `animate-spin` (v3 ships the keyframes).
 */
import * as React from "react";

export function Spinner({ size = 16, className = "", label = "Loading…" }: {
  size?: number; className?: string; label?: string;
}) {
  return (
    <span role="status" aria-label={label} className={`inline-flex items-center gap-2 ${className}`}>
      <span
        className="inline-block animate-spin rounded-full border-2 border-fg-muted border-t-transparent"
        style={{ width: size, height: size }}
      />
    </span>
  );
}
