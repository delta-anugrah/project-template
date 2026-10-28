// managed by project-template: change it upstream
import { currentContext } from "../context.js";
import { isUuid } from "../ids.js";

// Serialized by hand: pg would turn a JS array into a Postgres array, not a jsonb array.
export function toJson(value: unknown): string {
  return JSON.stringify(value ?? null);
}

/** The request id of the current context, or null outside a request or when it is not a UUID. */
export function contextRequestId(): string | null {
  const requestId = currentContext()?.requestId;
  return requestId !== undefined && isUuid(requestId) ? requestId : null;
}
