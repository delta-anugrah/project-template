import { z } from "zod";

export const ORDER_PAGE_LIMIT = { default: 20, max: 100 } as const;
const CUSTOMER_REF_MAX_LENGTH = 100;
export const ORDER_STATUSES = ["pending"] as const;

const customerRef = z.string().trim().min(1).max(CUSTOMER_REF_MAX_LENGTH);
// Minor units (cents): a positive safe integer, never a float (DATA-4).
const amountMinor = z.number().int().positive();
const currency = z.string().regex(/^[A-Z]{3}$/, "ISO 4217 code in capitals");

export const createOrderSchema = z.strictObject({ customerRef, amountMinor, currency });

export const orderSchema = z.strictObject({
  id: z.uuid(),
  customerRef,
  amountMinor,
  currency,
  status: z.enum(ORDER_STATUSES),
  createdAt: z.iso.datetime(),
});

export const orderPageSchema = z.strictObject({
  items: z.array(orderSchema),
  nextCursor: z.string().nullable(),
});

export const listOrdersQuerySchema = z.strictObject({
  cursor: z.string().min(1).optional(),
  limit: z.coerce.number().int().min(1).max(ORDER_PAGE_LIMIT.max).default(ORDER_PAGE_LIMIT.default),
});

export const orderParamsSchema = z.strictObject({ id: z.uuid() });

export type CreateOrder = z.infer<typeof createOrderSchema>;
export type Order = z.infer<typeof orderSchema>;
export type OrderPage = z.infer<typeof orderPageSchema>;
export type ListOrdersQuery = z.infer<typeof listOrdersQuerySchema>;
