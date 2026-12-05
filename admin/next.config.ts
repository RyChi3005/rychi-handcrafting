import type { NextConfig } from "next";

/**
 * Hosts allowed to call Server Actions (comma-separated host[:port]), e.g.
 * "hpe-ubuntu.tail4ed3a9.ts.net:8443". Next rejects an action whose Origin host differs from
 * X-Forwarded-Host (or Host). Behind `tailscale serve --https=8443` this is required: the
 * browser's Origin host includes ":8443", which the forwarded host may not, and entries match
 * the port exactly. Read when the app is BUILT: the standalone output freezes this config into
 * server.js, so rebuild the admin image after a change.
 */
const allowedOrigins = (process.env.ADMIN_ALLOWED_ORIGINS ?? "")
  .split(",")
  .map((host) => host.trim())
  .filter(Boolean);

const nextConfig: NextConfig = {
  // The Docker image sets NEXT_OUTPUT_STANDALONE=1 at build time (see admin/Dockerfile).
  output: process.env.NEXT_OUTPUT_STANDALONE === "1" ? "standalone" : undefined,
  experimental: allowedOrigins.length > 0 ? { serverActions: { allowedOrigins } } : undefined,
  // Shared design (tokens, Sheet, Icon, ThemeToggle, vocabularies) comes from the client workspace.
  transpilePackages: ["@rychi/client"],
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
