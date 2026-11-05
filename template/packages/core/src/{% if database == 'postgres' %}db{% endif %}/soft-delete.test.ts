// managed by project-template: change it upstream
import {
  DummyDriver,
  Kysely,
  PostgresAdapter,
  PostgresIntrospector,
  PostgresQueryCompiler,
} from "kysely";
import { describe, expect, it } from "vitest";
import { fixedClock } from "../clock.js";
import { notDeleted, SOFT_DELETE_COLUMNS, softDeleteValues } from "./soft-delete.js";

type Rows = { things: { id: string; tenant_id: string; deleted_at: Date | null } };

const db = new Kysely<Rows>({
  dialect: {
    createAdapter: () => new PostgresAdapter(),
    createDriver: () => new DummyDriver(),
    createIntrospector: (kysely) => new PostgresIntrospector(kysely),
    createQueryCompiler: () => new PostgresQueryCompiler(),
  },
});

describe("soft delete", () => {
  it("notDeleted adds deleted_at is null", () => {
    const compiled = notDeleted(
      db.selectFrom("things").select("id").where("tenant_id", "=", "t-1"),
    ).compile();
    expect(compiled.sql).toBe(
      'select "id" from "things" where "tenant_id" = $1 and "deleted_at" is null',
    );
    expect(compiled.parameters).toEqual(["t-1"]);
  });

  it("notDeleted also guards an update", () => {
    const compiled = notDeleted(
      db.updateTable("things").set({ deleted_at: new Date(0) }),
    ).compile();
    expect(compiled.sql).toBe('update "things" set "deleted_at" = $1 where "deleted_at" is null');
  });

  it("softDeleteValues uses the clock and the actor", () => {
    const clock = fixedClock("2026-03-01T12:00:00.000Z");
    expect(softDeleteValues(clock, "user-1")).toEqual({
      deleted_at: new Date("2026-03-01T12:00:00.000Z"),
      deleted_by: "user-1",
    });
  });

  it("names the two columns a table opts in with", () => {
    expect(SOFT_DELETE_COLUMNS).toEqual({ at: "deleted_at", by: "deleted_by" });
  });
});
