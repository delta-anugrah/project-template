// managed by project-template: change it upstream
import swagger from "@fastify/swagger";
import type { FastifyInstance } from "fastify";
import { jsonSchemaTransform } from "fastify-type-provider-zod";

/** Collects every route's zod schemas into an OpenAPI document; register it before any route. */
export async function registerOpenApi(
  app: FastifyInstance,
  info: { title: string; version: string },
): Promise<void> {
  await app.register(swagger, {
    openapi: { openapi: "3.1.0", info },
    transform: jsonSchemaTransform,
  });
}
