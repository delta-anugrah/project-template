// managed by project-template: change it upstream
import { afterAll, describe, expect, it } from "vitest";
import { loadProcessConfig } from "../config/load.js";
import { newId } from "../ids.js";
import { createDatabase } from "./database.js";
import type { DB } from "./schema.gen.js";
import { withRollback } from "./testing.js";
import { forUpdate, withTransaction } from "./transaction.js";
import { sql, type Kysely } from "kysely";

const PARALLEL = 2;
const INCREMENTS = 50;
const config = loadProcessConfig();
const db = createDatabase(config.DATABASE_URL, {
  max: PARALLEL,
  onPoolError: (error) => {
    throw error;
  },
});
const AT = new Date("2026-01-01T00:00:00Z");
const SHORT_STATEMENT_TIMEOUT_MS = 100;
const QUERY_CANCELED = "57014";

afterAll(() => db.destroy());

async function outboxRows(id: string) {
  return db.selectFrom("outbox").select("id").where("id", "=", id).execute();
}

// Any integer column works as the counter; idempotency_keys.response_status is one the app can update.
async function increment(database: Kysely<DB>, scope: string) {
  await withTransaction(database, async (trx) => {
    const row = await forUpdate(
      trx.selectFrom("idempotency_keys").select("response_status").where("scope", "=", scope),
    ).executeTakeFirstOrThrow();
    await trx
      .updateTable("idempotency_keys")
      .set({ response_status: (row.response_status ?? 0) + 1 })
      .where("scope", "=", scope)
      .execute();
  });
}

describe("db", () => {
  it("transaction rolls back on throw", async () => {
    const id = newId();
    await expect(
      withTransaction(db, async (trx) => {
        await trx
          .insertInto("outbox")
          .values({ id, type: "test.rollback", payload: { test: true } })
          .execute();
        throw new Error("boom");
      }),
    ).rejects.toThrow("boom");
    expect(await outboxRows(id)).toEqual([]);
  });

  it("withRollback discards what the test wrote", async () => {
    const id = newId();
    const seen = await withRollback(db, async (trx) => {
      await trx
        .insertInto("outbox")
        .values({ id, type: "test.rollback", payload: { test: true } })
        .execute();
      return trx.selectFrom("outbox").select("id").where("id", "=", id).execute();
    });
    expect(seen).toEqual([{ id }]);
    expect(await outboxRows(id)).toEqual([]);
  });

  it("withTransaction joins the transaction withRollback opened", async () => {
    const id = newId();
    const seen = await withRollback(db, (trx) =>
      withTransaction(trx, async (inner) => {
        await inner
          .insertInto("outbox")
          .values({ id, type: "test.rollback", payload: { test: true } })
          .execute();
        return inner.selectFrom("outbox").select("id").where("id", "=", id).execute();
      }),
    );
    expect(seen).toEqual([{ id }]);
    expect(await outboxRows(id)).toEqual([]);
  });

  it("the statement timeout cancels a query that runs too long", async () => {
    const short = createDatabase(config.DATABASE_URL, {
      max: 1,
      statementTimeoutMs: SHORT_STATEMENT_TIMEOUT_MS,
      onPoolError: (error) => {
        throw error;
      },
    });
    try {
      await expect(sql`select pg_sleep(2)`.execute(short)).rejects.toMatchObject({
        code: QUERY_CANCELED,
      });
    } finally {
      await short.destroy();
    }
  });

  it("runs with APP_ENV=test", () => {
    expect(config.APP_ENV).toBe("test");
  });

  it("forUpdate serializes two parallel updates of one row", async () => {
    const scope = `test-${newId()}`;
    await db
      .insertInto("idempotency_keys")
      .values({
        scope,
        key: "counter",
        request_hash: "-",
        response_status: 0,
        created_at: AT,
        expires_at: AT,
      })
      .execute();
    try {
      const worker = async () => {
        for (let i = 0; i < INCREMENTS; i += 1) await increment(db, scope);
      };
      await Promise.all(Array.from({ length: PARALLEL }, worker));
      const row = await db
        .selectFrom("idempotency_keys")
        .select("response_status")
        .where("scope", "=", scope)
        .executeTakeFirstOrThrow();
      expect(row.response_status).toBe(PARALLEL * INCREMENTS);
    } finally {
      await db.deleteFrom("idempotency_keys").where("scope", "=", scope).execute();
    }
  });
});
