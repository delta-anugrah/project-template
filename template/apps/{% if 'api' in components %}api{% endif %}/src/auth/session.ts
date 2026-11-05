import type { FastifyRequest } from "fastify";
import { isPermission, type Permission } from "./policy.js";

export type Session = {
  userId: string;
  tenantId: string;
  permissions: readonly Permission[];
};

export interface SessionResolver {
  /** Returns the caller's session, or null for an anonymous request. */
  resolve(request: FastifyRequest): Promise<Session | null>;
}

function headerOf(request: FastifyRequest, name: string): string {
  const value = request.headers[name];
  return typeof value === "string" ? value.trim() : "";
}

/** Asks each resolver in order; the first session found wins. */
export function firstOf(...resolvers: readonly SessionResolver[]): SessionResolver {
  return {
    resolve: async (request) => {
      for (const resolver of resolvers) {
        const session = await resolver.resolve(request);
        if (session !== null) return session;
      }
      return null;
    },
  };
}

/** Trusts x-dev-user, x-dev-tenant and x-dev-permissions; main.ts builds it only when AUTH_DEV_SESSIONS is true. */
export function devSessionResolver(): SessionResolver {
  return {
    resolve: (request) => {
      const userId = headerOf(request, "x-dev-user");
      const tenantId = headerOf(request, "x-dev-tenant");
      if (userId === "" || tenantId === "") return Promise.resolve(null);
      const permissions = headerOf(request, "x-dev-permissions")
        .split(",")
        .map((permission) => permission.trim())
        .filter(isPermission);
      return Promise.resolve({ userId, tenantId, permissions });
    },
  };
}
