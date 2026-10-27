// managed by project-template: change it upstream
import { Kysely, PostgresDialect } from "kysely";
import pg from "pg";
import type { DB } from "./schema.gen.js";

const DEFAULT_POOL_MAX = 10;

export type DatabaseOptions = { max?: number };

export function createDatabase(url: string, opts: DatabaseOptions = {}): Kysely<DB> {
  const pool = new pg.Pool({ connectionString: url, max: opts.max ?? DEFAULT_POOL_MAX });
  return new Kysely<DB>({ dialect: new PostgresDialect({ pool }) });
}
