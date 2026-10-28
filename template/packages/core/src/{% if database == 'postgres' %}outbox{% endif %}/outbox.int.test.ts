// managed by project-template: change it upstream
import { afterAll, describe, expect, it } from "vitest";
import { loadProcessConfig } from "../config/load.js";
import { runWithContext } from "../context.js";
import { createDatabase } from "../db/database.js";
import { withRollback } from "../db/testing.js";
import { withTransaction } from "../db/transaction.js";
import { newId } from "../ids.js";
import { enqueueOutbox } from "./outbox.js";

const db = createDatabase(loadProcessConfig().DATABASE_URL, {
  onPoolError: (error) => {
    throw error;
  },
});
const types: string[] = [];

afterAll(async () => {
  if (types.length > 0) await db.deleteFrom("outbox").where("type", "in", types).execute();
  await db.destroy();
});

function newType(): string {
  const type = `test.${newId()}`;
  types.push(type);
  return type;
}

function rowsOf(type: string) {
  return db
    .selectFrom("outbox")
    .select(["type", "payload", "request_id"])
    .where("type", "=", type)
    .execute();
}

describe("outbox", () => {
  it("outbox row only exists if the transaction commits", async () => {
    const failed = newType();
    await expect(
      withTransaction(db, async (trx) => {
        await enqueueOutbox(trx, { type: failed, payload: { n: 1 } });
        throw new Error("boom");
      }),
    ).rejects.toThrow("boom");
    expect(await rowsOf(failed)).toEqual([]);

    const committed = newType();
    await withTransaction(db, (trx) =>
      enqueueOutbox(trx, { type: committed, payload: [1, "two"] }),
    );
    expect(await rowsOf(committed)).toEqual([
      { type: committed, payload: [1, "two"], request_id: null },
    ]);
  });

  it("outbox row carries the request id", async () => {
    const requestId = newId();
    const type = `test.${newId()}`;
    const rows = await runWithContext({ requestId }, () =>
      withRollback(db, async (trx) => {
        await enqueueOutbox(trx, { type, payload: { n: 1 } });
        return trx
          .selectFrom("outbox")
          .select(["payload", "request_id"])
          .where("type", "=", type)
          .execute();
      }),
    );
    expect(rows).toEqual([{ payload: { n: 1 }, request_id: requestId }]);
  });
});
