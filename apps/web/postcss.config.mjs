/* NexusBridge V2 — PostCSS wiring for Tailwind v3 (postcss-load-config).
   Kept minimal; Tailwind v4's new `@import "tailwindcss"` CSS-first setup is
   intentionally NOT used so the config stays on the pinned v3.4 (classic). */
/** @type {import('postcss-load-config').Config} */
const config = {
  plugins: { tailwindcss: {}, autoprefixer: {} },
};
export default config;
