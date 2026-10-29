import type { NextConfig } from "next";

// KENSA_STATIC_EXPORT=1 builds a static site (out/) that the API serves itself, for the
// single-container demo image (Dockerfile at the repo root). Otherwise a standalone Node server.
const staticExport = process.env.KENSA_STATIC_EXPORT === "1";

const nextConfig: NextConfig = {
  output: staticExport ? "export" : "standalone",
  trailingSlash: staticExport,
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
