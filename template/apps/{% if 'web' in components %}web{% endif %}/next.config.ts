import { fileURLToPath } from "node:url";
import type { NextConfig } from "next";
import createNextIntlPlugin from "next-intl/plugin";

const withNextIntl = createNextIntlPlugin("./src/i18n/request.ts");

const nextConfig: NextConfig = {
  poweredByHeader: false,
  reactStrictMode: true,
  // Maps let the frontend reporter resolve browser stack traces.
  productionBrowserSourceMaps: true,
  // The Docker image runs the standalone server; tracing from the repo root keeps packages/core in it.
  output: "standalone",
  outputFileTracingRoot: fileURLToPath(new URL("../..", import.meta.url)),
};

export default withNextIntl(nextConfig);
