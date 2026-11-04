// managed by project-template: change it upstream
import { afterAll, describe, expect, it } from "vitest";
import { loadProcessConfig } from "../config/load.js";
import { runWithContext } from "../context.js";
import { createDatabase } from "../db/database.js";
import { withRollback } from "../db/testing.js";
import { newId } from "../ids.js";
import { writeAudit } from "./audit.js";

const db = createDatabase(loadProcessConfig().DATABASE_URL, {
  onPoolError: (error) => {
    throw error;
  },
});

afterAll(() => db.destroy());

function rowsOf(targetId: string) {
  return db.selectFrom("audit_log").selectAll().where("target_id", "=", targetId).execute();
}

describe("audit", () => {
  it("audit row is written in the caller's transaction", async () => {
    const requestId = newId();
    const targetId = newId();
    const seen = await runWithContext({ requestId }, () =>
      withRollback(db, async (trx) => {
        await writeAudit(trx, {
          action: "order.created",
          actorId: "user-1",
          tenantId: "tenant-1",
          targetType: "order",
          targetId,
          data: { total: 100 },
        });
        await writeAudit(trx, {
          action: "order.viewed",
          actorId: "user-1",
          tenantId: "tenant-1",
          targetType: "order",
          targetId,
        });
        return trx
          .selectFrom("audit_log")
          .select(["action", "actor_id", "tenant_id", "target_type", "data", "request_id"])
          .where("target_id", "=", targetId)
          .orderBy("action")
          .execute();
      }),
    );
    const base = {
      actor_id: "user-1",
      tenant_id: "tenant-1",
      target_type: "order",
      request_id: requestId,
    };
    expect(seen).toEqual([
      { ...base, action: "order.created", data: { total: 100 } },
      { ...base, action: "order.viewed", data: null },
    ]);
    expect(await rowsOf(targetId)).toEqual([]);
  });

  it("audit row with a null tenant is written", async () => {
    const targetId = newId();
    const seen = await withRollback(db, async (trx) => {
      await writeAudit(trx, {
        action: "auth.sign_in_failed",
        actorId: "anonymous",
        tenantId: null,
        targetType: "user",
        targetId,
        data: { reason: "INVALID_EMAIL_OR_PASSWORD" },
      });
      return trx
        .selectFrom("audit_log")
        .select(["action", "actor_id", "tenant_id", "data"])
        .where("target_id", "=", targetId)
        .execute();
    });
    expect(seen).toEqual([
      {
        action: "auth.sign_in_failed",
        actor_id: "anonymous",
        tenant_id: null,
        data: { reason: "INVALID_EMAIL_OR_PASSWORD" },
      },
    ]);
  });
});
