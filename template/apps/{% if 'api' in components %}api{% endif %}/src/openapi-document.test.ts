import { expect, it } from "vitest";
import { buildOpenApiDocument } from "./openapi-document.js";

it("documents the app routes without test routes or a database", async () => {
  const document = await buildOpenApiDocument();
  const paths = Object.keys(document.paths ?? {});
  expect(paths).toEqual(expect.arrayContaining(["/health", "/orders", "/orders/{id}"]));
  expect(paths.some((path) => path.startsWith("/__test"))).toBe(false);
});

it("describes the create body and the Idempotency-Key header", async () => {
  const create = (await buildOpenApiDocument()).paths?.["/orders"]?.post;
  expect(create).toHaveProperty("requestBody");
  expect(create?.parameters).toContainEqual(
    expect.objectContaining({ in: "header", name: "idempotency-key", required: true }),
  );
});
