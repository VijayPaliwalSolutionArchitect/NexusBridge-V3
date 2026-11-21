/*
 * components/logo.tsx — brand mark. Owner: SHIVAM ITCS · a pure-CSS hexagon
 * (two ~rotated squares) + wordmark so there's no binary asset to maintain in
 * the container build. Used by the sidebar and the landing hero.
 */
export function Logo({ size = 28 }: { size?: number }) {
  return (
    <span className="inline-flex items-center gap-2.5">
      <span
        aria-hidden
        className="relative inline-flex items-center justify-center rounded bg-brand shadow-sm shadow-brand/30"
        style={{ width: size, height: size }}
      >
        {/* two stacked rotated squares → hexagon-ish mark */}
        <span className="absolute h-[55%] w-[55%] rotate-45 border-2 border-brand-fg/90" />
        <span className="absolute h-[55%] w-[55%] -rotate-45 border-2 border-brand-fg/90 opacity-50" />
      </span>
      <span className="text-sm font-bold tracking-tight text-fg-strong">
        NexusBridge
        <span className="ml-1.5 rounded bg-brand/20 px-1 py-0.5 text-brand font-semibold text-[10px] tracking-wide">V3</span>
      </span>
    </span>
  );
}
