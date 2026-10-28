import type { AllowlistEntry } from "./auth/policy.js";

const TEST_ONLY = "test-only, registered when APP_ENV=test";

/** Routes without a policy. Each needs a reason a reviewer can check; a GET entry also covers its HEAD. */
export const ROUTE_ALLOWLIST: readonly AllowlistEntry[] = [
  { method: "OPTIONS", url: "*", reason: "CORS preflight, added by @fastify/cors" },
  { method: "GET", url: "/__test/throw", reason: TEST_ONLY },
  { method: "GET", url: "/__test/db-error", reason: TEST_ONLY },
  { method: "POST", url: "/__test/echo", reason: TEST_ONLY },
];
