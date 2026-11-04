// managed by project-template: change it upstream
import cors from "@fastify/cors";
import helmet from "@fastify/helmet";
import rateLimit from "@fastify/rate-limit";
import type { FastifyInstance } from "fastify";

const RATE_LIMIT_PER_MINUTE = 300;
const ONE_MINUTE_MS = 60_000;

/** Headers, CORS and the rate limit; the body limit is Fastify's bodyLimit option, set in buildApp. */
export async function registerSecurity(
  app: FastifyInstance,
  config: { API_CORS_ORIGINS: readonly string[] },
  options: { credentials: boolean } = { credentials: false },
): Promise<void> {
  await app.register(helmet);
  const origins = [...config.API_CORS_ORIGINS];
  await app.register(cors, {
    origin: origins.length > 0 ? origins : false,
    credentials: options.credentials,
  });
  await app.register(rateLimit, { max: RATE_LIMIT_PER_MINUTE, timeWindow: ONE_MINUTE_MS });
}
