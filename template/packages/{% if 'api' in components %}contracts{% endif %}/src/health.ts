import { z } from "zod";

export const healthSchema = z.strictObject({ status: z.literal("ok"), release: z.string() });

export const readySchema = z.strictObject({ status: z.literal("ok") });

export type Health = z.infer<typeof healthSchema>;
