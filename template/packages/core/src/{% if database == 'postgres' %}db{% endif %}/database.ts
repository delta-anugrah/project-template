// managed by project-template: change it upstream
import { Kysely, PostgresDialect } from "kysely";
import pg from "pg";
import type { DB } from "./schema.gen.js";

const DEFAULT_POOL_MAX = 10;

export type DatabaseOptions = {
  max?: number;
  /** Gets errors of idle pooled connections (a DB restart, a dropped socket); without it they crash the process. */
  onPoolError: (error: Error) => void;
};

export function createPool(url: string, opts: DatabaseOptions): pg.Pool {
  const pool = new pg.Pool({ connectionString: url, max: opts.max ?? DEFAULT_POOL_MAX });
  pool.on("error", opts.onPoolError);
  return pool;
}

export function createDatabase(url: string, opts: DatabaseOptions): Kysely<DB> {
  return new Kysely<DB>({ dialect: new PostgresDialect({ pool: createPool(url, opts) }) });
}
