import { z } from "zod";

export const fieldErrorSchema = z.strictObject({ path: z.string(), code: z.string() });

export const errorEnvelopeSchema = z.strictObject({
  error: z.strictObject({
    code: z.string().min(1),
    message: z.string(),
    requestId: z.string().min(1),
    fields: z.array(fieldErrorSchema).optional(),
  }),
});

export type ErrorEnvelope = z.infer<typeof errorEnvelopeSchema>;
