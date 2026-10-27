// managed by project-template: change it upstream
import type { Kysely, SelectQueryBuilder, Transaction } from "kysely";
import type { DB } from "./schema.gen.js";

export function withTransaction<T>(
  db: Kysely<DB>,
  fn: (trx: Transaction<DB>) => Promise<T>,
): Promise<T> {
  if (db.isTransaction) return fn(db as Transaction<DB>);
  return db.transaction().execute(fn);
}

export function forUpdate<QB extends SelectQueryBuilder<DB, keyof DB, unknown>>(qb: QB): QB {
  return qb.forUpdate() as QB;
}
