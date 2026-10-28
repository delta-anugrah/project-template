import type { FastifyRequest } from "fastify";

export type Session = {
  userId: string;
  tenantId: string;
};

export interface SessionResolver {
  /** Returns the caller's session, or null for an anonymous request. */
  resolve(request: FastifyRequest): Promise<Session | null>;
}
