// managed by project-template: change it upstream
import { expect, it, vi } from "vitest";
import { createPool } from "./database.js";

it("passes idle connection errors to onPoolError instead of crashing", async () => {
  const onPoolError = vi.fn();
  const pool = createPool("postgres://app:pw@localhost:1/none", { onPoolError });
  const error = new Error("terminating connection");
  pool.emit("error", error);
  expect(onPoolError).toHaveBeenCalledWith(error);
  await pool.end();
});
