/** @type {import('next').NextConfig} */
/* NexusBridge V2 web config — repo-driven, not CLI.
   output: 'standalone' is REQUIRED by deploy/Dockerfile.web (stage 3 copies only
   .next/standalone + static). IMAGES_UNOPTIMIZED keeps the non-root runtime lean
   (no sharp native deps in the alpine image).
   NEXT_PUBLIC_API_BASE / NEXT_PUBLIC_SIMULATE ship as build-time env (Dockerfile
   sets API_BASE='' → the client falls back to window.location.origin/proxy so
   prod never bakes a wrong host). */
const nextConfig = {
  output: "standalone",
  images: { unoptimized: true },
  eslint: { ignoreDuringBuilds: true },
  env: {
    // Hermetic defaults so `next dev` works with zero env file (SIMULATE demo).
    NEXT_PUBLIC_API_BASE: process.env.NEXT_PUBLIC_API_BASE || "http://localhost:8000",
    NEXT_PUBLIC_SIMULATE: process.env.NEXT_PUBLIC_SIMULATE || "1",
  },
};

export default nextConfig;
