import type { NextConfig } from "next";

const nextConfig: NextConfig = {
  // The Docker image sets NEXT_OUTPUT_STANDALONE=1 at build time: a self-contained server.js
  // (plus the traced node_modules) instead of `next start` (see client/Dockerfile).
  output: process.env.NEXT_OUTPUT_STANDALONE === "1" ? "standalone" : undefined,
  cacheComponents: true,
  // Off on purpose: Partial Prefetching is enabled per segment instead (see app/[lang]/layout.tsx).
  partialPrefetching: false,
  images: {
    // Library photos come pre-sized from the backend (see lib/image-loader.ts).
    loader: "custom",
    loaderFile: "./lib/image-loader.ts",
    deviceSizes: [480, 960, 1600],
    imageSizes: [80, 160, 320],
  },
  turbopack: {
    rules: {
      "*.css": {
        loaders: ["@tailwindcss/turbopack"],
        as: "*.css",
      },
    },
  },
};

export default nextConfig;
