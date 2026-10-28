import { describe, expect, it } from "vitest";
import { errorEnvelopeSchema } from "./errors.js";

const error = { code: "NOT_FOUND", message: "The resource was not found.", requestId: "r1" };

describe("error envelope", () => {
  it("accepts the envelope with and without fields", () => {
    expect(errorEnvelopeSchema.parse({ error })).toEqual({ error });
    const fields = [{ path: "amount", code: "too_small" }];
    expect(errorEnvelopeSchema.parse({ error: { ...error, fields } }).error.fields).toEqual(fields);
  });

  it("rejects extra keys anywhere", () => {
    expect(errorEnvelopeSchema.safeParse({ error, stack: "x" }).success).toBe(false);
    expect(errorEnvelopeSchema.safeParse({ error: { ...error, detail: "x" } }).success).toBe(false);
    const fields = [{ path: "a", code: "b", message: "secret" }];
    expect(errorEnvelopeSchema.safeParse({ error: { ...error, fields } }).success).toBe(false);
  });
});
