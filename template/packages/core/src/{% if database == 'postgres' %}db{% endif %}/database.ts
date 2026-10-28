// managed by project-template: change it upstream
import { Kysely, PostgresDialect } from "kysely";
import pg from "pg";
import type { DB } from "./schema.gen.js";

const DEFAULT_POOL_MAX = 10;
export const DEFAULT_CONNECTION_TIMEOUT_MS = 5_000;
export const DEFAULT_STATEMENT_TIMEOUT_MS = 15_000;

export type DatabaseOptions = {
  max?: number;
  /** Wait at most this long for a connection, from the pool or a new one (PROD-3). */
  connectionTimeoutMs?: number;
  /** Postgres cancels any statement that runs longer (PROD-3); a long report raises it with `SET LOCAL statement_timeout`. */
  statementTimeoutMs?: number;
  /** Gets errors of idle pooled connections (a DB restart, a dropped socket); without it they crash the process. */
  onPoolError: (error: Error) => void;
};

export function createPool(url: string, opts: DatabaseOptions): pg.Pool {
  const pool = new pg.Pool({
    connectionString: url,
    max: opts.max ?? DEFAULT_POOL_MAX,
    connectionTimeoutMillis: opts.connectionTimeoutMs ?? DEFAULT_CONNECTION_TIMEOUT_MS,
    statement_timeout: opts.statementTimeoutMs ?? DEFAULT_STATEMENT_TIMEOUT_MS,
  });
  pool.on("error", opts.onPoolError);
  return pool;
}

export function createDatabase(url: string, opts: DatabaseOptions): Kysely<DB> {
  return new Kysely<DB>({ dialect: new PostgresDialect({ pool: createPool(url, opts) }) });
}
