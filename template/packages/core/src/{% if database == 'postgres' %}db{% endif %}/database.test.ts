// managed by project-template: change it upstream
import { expect, it, vi } from "vitest";
import {
  DEFAULT_CONNECTION_TIMEOUT_MS,
  DEFAULT_STATEMENT_TIMEOUT_MS,
  createPool,
} from "./database.js";

it("passes idle connection errors to onPoolError instead of crashing", async () => {
  const onPoolError = vi.fn();
  const pool = createPool("postgres://app:pw@localhost:1/none", { onPoolError });
  const error = new Error("terminating connection");
  pool.emit("error", error);
  expect(onPoolError).toHaveBeenCalledWith(error);
  await pool.end();
});

it("sets connection and statement timeouts by default", async () => {
  const pool = createPool("postgres://app:pw@localhost:1/none", { onPoolError: vi.fn() });
  expect(pool.options).toMatchObject({
    connectionTimeoutMillis: DEFAULT_CONNECTION_TIMEOUT_MS,
    statement_timeout: DEFAULT_STATEMENT_TIMEOUT_MS,
  });
  await pool.end();
});

it("lets callers override the timeouts", async () => {
  const pool = createPool("postgres://app:pw@localhost:1/none", {
    connectionTimeoutMs: 1_000,
    statementTimeoutMs: 2_000,
    onPoolError: vi.fn(),
  });
  expect(pool.options).toMatchObject({ connectionTimeoutMillis: 1_000, statement_timeout: 2_000 });
  await pool.end();
});
