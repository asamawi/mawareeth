import { PHASE_DEVELOPMENT_SERVER } from "next/constants.js";
import type { NextConfig } from "next";
import { readFileSync } from "node:fs";

// The release number the footer shows, by the same rule as Django's settings.APP_VERSION:
// the publish workflow passes APP_VERSION; otherwise the repository's VERSION (major.minor) + ".0-dev".
function appVersion(): string {
  const released = process.env.APP_VERSION?.trim();
  if (released) return released;
  const base = readFileSync(new URL("../VERSION", import.meta.url), "utf8").trim();
  if (!/^(0|[1-9][0-9]*)\.(0|[1-9][0-9]*)$/.test(base)) throw new Error("The VERSION file must contain major.minor.");
  return `${base}.0-dev`;
}

const shared: NextConfig = {
  trailingSlash: true,
  env: { APP_VERSION: appVersion() },
  turbopack: {
    rules: {
      "*.css": {
        loaders: ["@tailwindcss/turbopack"],
        as: "*.css",
      },
    },
  },
};

export default function config(phase: string): NextConfig {
  if (phase === PHASE_DEVELOPMENT_SERVER) {
    return {
      ...shared,
      // In production Django answers / (Arabic unless the language cookie says otherwise).
      async redirects() {
        return [{ source: "/", destination: "/ar/", permanent: false }];
      },
      // The local-only live run (`npm run test:e2e:live`) keeps its own build directory, so it never
      // shares a lock or a cache with a `next dev` you already run, and may point at another Django port.
      ...(process.env.E2E_LIVE_DIST ? { distDir: process.env.E2E_LIVE_DIST } : {}),
      // Production is same-origin; in development Django runs on its own port.
      async rewrites() {
        return [
          {
            source: "/api/:path*/",
            destination: `${process.env.E2E_LIVE_API ?? "http://localhost:8000"}/api/:path*/`,
          },
        ];
      },
    };
  }
  return { ...shared, output: "export" };
}
