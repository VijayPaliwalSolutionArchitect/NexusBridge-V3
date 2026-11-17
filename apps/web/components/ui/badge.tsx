/*
 * components/ui/badge.tsx — tiny status chip. Owner: SHIVAM ITCS · the tone map
 * maps status words (ok/warn/danger/neutral/info) to the semantic theme vars.
 * Used for approval status, doc visibility, connector health, etc.
 */
import * as React from "react";

export type BadgeTone = "neutral" | "ok" | "warn" | "danger" | "info" | "brand";

const toneClass: Record<BadgeTone, string> = {
  neutral: "bg-surface2 text-fg-muted border border-border",
  ok: "bg-ok/10 text-ok border border-ok/30",
  warn: "bg-warn/10 text-warn border border-warn/30",
  danger: "bg-danger/10 text-danger border border-danger/30",
  info: "bg-brand/10 text-brand border border-brand/30",
  brand: "bg-brand text-brand-fg",
};

export function Badge({
  tone = "neutral", className = "", children, ...props
}: React.HTMLAttributes<HTMLSpanElement> & { tone?: BadgeTone }) {
  return (
    <span
      className={`inline-flex items-center gap-1 rounded-full px-2 py-0.5 text-[11px] font-medium ${toneClass[tone]} ${className}`}
      {...props}
    >
      {children}
    </span>
  );
}
