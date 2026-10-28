// managed by project-template: change it upstream
import type { Kysely, Transaction } from "kysely";
import type { DB } from "./schema.gen.js";

export async function withRollback<T>(
  db: Kysely<DB>,
  fn: (trx: Transaction<DB>) => Promise<T>,
): Promise<T> {
  const trx = await db.startTransaction().execute();
  try {
    return await fn(trx);
  } finally {
    await trx.rollback().execute();
  }
}
