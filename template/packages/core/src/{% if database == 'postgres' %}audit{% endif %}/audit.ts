// managed by project-template: change it upstream
import type { Transaction } from "kysely";
import { contextRequestId, toJson } from "../db/columns.js";
import type { DB } from "../db/schema.gen.js";
import { newId } from "../ids.js";

export type AuditEntry = {
  action: string;
  actorId: string;
  /** Null for events that happen before any tenant exists, such as signing in. */
  tenantId: string | null;
  targetType: string;
  targetId: string;
  data?: unknown;
};

/** Appends to the audit log in the caller's transaction; the app role can never change a row. */
export async function writeAudit(trx: Transaction<DB>, entry: AuditEntry): Promise<void> {
  await trx
    .insertInto("audit_log")
    .values({
      id: newId(),
      action: entry.action,
      actor_id: entry.actorId,
      tenant_id: entry.tenantId,
      target_type: entry.targetType,
      target_id: entry.targetId,
      data: entry.data === undefined ? null : toJson(entry.data),
      request_id: contextRequestId(),
    })
    .execute();
}
