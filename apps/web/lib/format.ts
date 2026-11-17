/*
 * lib/format.ts — tiny display helpers shared across pages.
 * Owner: SHIVAM ITCS · keeps currency/date/token output consistent; all pure
 * functions so they're trivially testable and SSR-safe (no window/Date.now).
 */

/** Format USD cost (0.0032 → "$0.0032", 12.5 → "$12.50"). */
export function fmtUsd(v?: number | null): string {
  if (v === undefined || v === null || Number.isNaN(v)) return "–";
  // money with 4 decimals up to 0.01, else 2 — avoids "$0.00" for micro amounts.
  const s = v < 1 ? v.toFixed(4) : v.toFixed(2);
  return `$${s}`;
}

/** Compact integer (12000 → "12k"). */
export function fmtNum(n: number | undefined | null): string {
  if (n === undefined || n === null || Number.isNaN(n)) return "–";
  if (Math.abs(n) >= 1e6) return `${(n / 1e6).toFixed(1)}M`;
  if (Math.abs(n) >= 1e3) return `${(n / 1e3).toFixed(1)}k`;
  return String(n);
}

/** Unix ms epoch → local date-time ("Nov 17, 09:41"). Safer than toLocaleString
 * default across browsers; memo not needed at these counts. */
export function fmtDate(epochMs?: number | null): string {
  if (!epochMs) return "–";
  const d = new Date(epochMs);
  if (Number.isNaN(d.getTime())) return "–";
  return d.toLocaleString(undefined, {
    month: "short", day: "numeric", hour: "2-digit", minute: "2-digit",
  });
}

/** Footprint/human latency: 342 → "342 ms", 2100 → "2.1 s". */
export function fmtMs(ms?: number | null): string {
  if (ms === undefined || ms === null || Number.isNaN(ms)) return "–";
  if (ms >= 1000) return `${(ms / 1000).toFixed(1)} s`;
  return `${Math.round(ms)} ms`;
}
