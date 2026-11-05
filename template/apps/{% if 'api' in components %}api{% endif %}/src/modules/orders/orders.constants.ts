import type { Permission } from "../../auth/policy.js";

export const ORDER_PERMISSIONS = {
  create: "orders:create",
  read: "orders:read",
  delete: "orders:delete",
} as const satisfies Record<string, Permission>;

export const ORDER_CREATED_EVENT = "order.created";
export const ORDER_DELETED_EVENT = "order.deleted";
export const ORDER_CREATE_ACTION = "order.create";
export const ORDER_DELETE_ACTION = "order.deleted";
export const ORDER_AUDIT_TARGET = "order";
export const NEW_ORDER_STATUS = "pending";
/** Idempotency keys are scoped per route and tenant, so tenants never share a key. */
export const CREATE_IDEMPOTENCY_ROUTE = "POST /orders";
export const IDEMPOTENCY_KEY_HEADER = "idempotency-key";
export const IDEMPOTENT_REPLAYED_HEADER = "idempotent-replayed";
export const IDEMPOTENCY_KEY_MAX_LENGTH = 255;
export const CREATED = 201;
export const NO_CONTENT = 204;
