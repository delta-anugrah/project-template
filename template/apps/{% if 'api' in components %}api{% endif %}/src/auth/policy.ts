// managed by project-template: change it upstream
import type { FastifyInstance, RouteOptions } from "fastify";
import { permit } from "./permit.js";

/** `<resource>:<action>`, for example `orders:read`; each module declares its own. */
export type Permission = `${string}:${string}`;

export type RoutePolicy =
  | { kind: "public"; rateLimit: { max: number; timeWindowMs: number } }
  | { kind: "auth"; permission: Permission };

export type AllowlistEntry = { method: string; url: string; reason: string };

export type CoveredRoute = { method: string; url: string; policy?: RoutePolicy; reason?: string };

declare module "fastify" {
  interface FastifyContextConfig {
    /** Every route declares one, or has a ROUTE_ALLOWLIST entry; startup fails otherwise. */
    policy?: RoutePolicy;
  }
  interface FastifyInstance {
    /** What covered each registered route, read by the route-coverage test. */
    routeCoverage: readonly CoveredRoute[];
  }
}

const PERMISSION_SHAPE = /^[^\s:]+:[^\s:]+$/;

export function isPermission(value: unknown): value is Permission {
  return typeof value === "string" && PERMISSION_SHAPE.test(value);
}

function isPositiveInteger(value: unknown): boolean {
  return Number.isInteger(value) && (value as number) > 0;
}

function checkPublic(route: RouteOptions, rateLimit: unknown, label: string): void {
  const limit = rateLimit as { max?: unknown; timeWindowMs?: unknown } | undefined;
  if (!limit || !isPositiveInteger(limit.max) || !isPositiveInteger(limit.timeWindowMs))
    throw new Error(
      `${label}: a public policy needs rateLimit with a positive max and timeWindowMs`,
    );
  if (route.config?.rateLimit !== undefined)
    throw new Error(`${label}: set the limit in policy.rateLimit, not config.rateLimit`);
}

function checkAuth(route: RouteOptions, permission: unknown, label: string): void {
  if (!isPermission(permission))
    throw new Error(`${label}: permission must look like resource:action`);
  if (route.config?.skipSession) throw new Error(`${label}: an auth route cannot skip the session`);
}

function checkPolicy(value: unknown, route: RouteOptions, label: string): RoutePolicy {
  if (typeof value !== "object" || value === null)
    throw new Error(`${label}: policy must be a RoutePolicy object`);
  const policy = value as RoutePolicy;
  switch (policy.kind) {
    case "public":
      checkPublic(route, policy.rateLimit, label);
      return policy;
    case "auth":
      checkAuth(route, policy.permission, label);
      return policy;
    default:
      throw new Error(`${label}: unknown policy kind`);
  }
}

function applyPolicy(route: RouteOptions, policy: RoutePolicy): void {
  if (policy.kind === "public") {
    const { max, timeWindowMs } = policy.rateLimit;
    // A new object: the HEAD route Fastify adds for a GET shares the original config.
    route.config = { ...route.config, rateLimit: { max, timeWindow: timeWindowMs } };
    return;
  }
  const { permission } = policy;
  const existing = route.preHandler === undefined ? [] : [route.preHandler].flat();
  // First, so no route code runs for a caller who is not allowed (SEC-2).
  route.preHandler = [
    (request, _reply, done) => {
      permit(request.session, permission);
      done();
    },
    ...existing,
  ];
}

function allowlistReason(
  allowlist: readonly AllowlistEntry[],
  method: string,
  url: string,
): string | undefined {
  // Fastify adds a HEAD route for every GET, so a GET entry also covers its HEAD.
  const methods = method === "HEAD" ? ["HEAD", "GET"] : [method];
  return allowlist.find((entry) => entry.url === url && methods.includes(entry.method))?.reason;
}

/** Call before registerSecurity: the rate limiter reads the limit this hook sets on public routes. */
export function registerRoutePolicies(
  app: FastifyInstance,
  allowlist: readonly AllowlistEntry[],
): void {
  const covered: CoveredRoute[] = [];
  app.decorate("routeCoverage", covered);
  app.addHook("onRoute", (route) => {
    const methods = [route.method].flat();
    const declared: unknown = route.config?.policy;
    const policy =
      declared === undefined
        ? undefined
        : checkPolicy(declared, route, `${methods.join(",")} ${route.url}`);
    for (const method of methods) {
      if (policy !== undefined) {
        covered.push({ method, url: route.url, policy });
        continue;
      }
      const reason = allowlistReason(allowlist, method, route.url);
      if (reason === undefined || reason.trim() === "")
        throw new Error(`${method} ${route.url} has no policy and no ROUTE_ALLOWLIST entry`);
      covered.push({ method, url: route.url, reason });
    }
    if (policy !== undefined) applyPolicy(route, policy);
  });
}
