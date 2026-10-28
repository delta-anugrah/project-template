// managed by project-template: change it upstream
import { afterAll, describe, expect, it } from "vitest";
import type { Clock } from "../clock.js";
import { fixedClock } from "../clock.js";
import { loadProcessConfig } from "../config/load.js";
import { createDatabase } from "../db/database.js";
import { withTransaction } from "../db/transaction.js";
import { newId } from "../ids.js";
import { createIdempotencyStore, IDEMPOTENCY_TTL_MS } from "./store.js";

const PARALLEL = 20;
const START = "2026-01-01T00:00:00Z";
const db = createDatabase(loadProcessConfig().DATABASE_URL, {
  max: PARALLEL,
  onPoolError: (error) => {
    throw error;
  },
});
const scopes: string[] = [];

afterAll(async () => {
  if (scopes.length > 0)
    await db.deleteFrom("idempotency_keys").where("scope", "in", scopes).execute();
  await db.destroy();
});

function newScope(): string {
  const scope = `test-${newId()}`;
  scopes.push(scope);
  return scope;
}

function movableClock(iso: string): Clock & { set(iso: string): void } {
  let current = fixedClock(iso);
  return { now: () => current.now(), set: (next) => (current = fixedClock(next)) };
}

describe("idempotency store", () => {
  it("same key same body replays", async () => {
    const store = createIdempotencyStore(db, fixedClock(START));
    const scope = newScope();
    expect(await store.begin("k", scope, "hash-a")).toEqual({ kind: "new" });
    expect(await store.begin("k", scope, "hash-a")).toEqual({ kind: "in_progress" });
    await withTransaction(db, (trx) =>
      store.complete("k", scope, 201, { id: "order-1", items: [1, 2] }, trx),
    );
    expect(await store.begin("k", scope, "hash-a")).toEqual({
      kind: "replay",
      status: 201,
      body: { id: "order-1", items: [1, 2] },
    });
  });

  it("same key other body is mismatch", async () => {
    const store = createIdempotencyStore(db, fixedClock(START));
    const scope = newScope();
    await store.begin("k", scope, "hash-a");
    expect(await store.begin("k", scope, "hash-b")).toEqual({ kind: "mismatch" });
    await withTransaction(db, (trx) => store.complete("k", scope, 200, "done", trx));
    expect(await store.begin("k", scope, "hash-b")).toEqual({ kind: "mismatch" });
  });

  it("parallel begin gives exactly one new", async () => {
    const store = createIdempotencyStore(db, fixedClock(START));
    const scope = newScope();
    const results = await Promise.all(
      Array.from({ length: PARALLEL }, () => store.begin("k", scope, "hash-a")),
    );
    expect(results.filter((r) => r.kind === "new")).toHaveLength(1);
    expect(results.filter((r) => r.kind === "in_progress")).toHaveLength(PARALLEL - 1);
  });

  it("expired key starts fresh", async () => {
    const clock = movableClock(START);
    const store = createIdempotencyStore(db, clock);
    const scope = newScope();
    await store.begin("k", scope, "hash-a");
    await withTransaction(db, (trx) => store.complete("k", scope, 200, { ok: true }, trx));

    clock.set(new Date(Date.parse(START) + IDEMPOTENCY_TTL_MS - 1).toISOString());
    expect(await store.begin("k", scope, "hash-b")).toEqual({ kind: "mismatch" });

    clock.set(new Date(Date.parse(START) + IDEMPOTENCY_TTL_MS).toISOString());
    const results = await Promise.all(
      Array.from({ length: PARALLEL }, () => store.begin("k", scope, "hash-b")),
    );
    expect(results.filter((r) => r.kind === "new")).toHaveLength(1);
    expect(results.filter((r) => r.kind === "in_progress")).toHaveLength(PARALLEL - 1);
  });

  it("complete rolls back with the caller's transaction", async () => {
    const store = createIdempotencyStore(db, fixedClock(START));
    const scope = newScope();
    await store.begin("k", scope, "hash-a");
    await expect(
      withTransaction(db, async (trx) => {
        await store.complete("k", scope, 201, { id: "order-1" }, trx);
        throw new Error("boom");
      }),
    ).rejects.toThrow("boom");
    expect(await store.begin("k", scope, "hash-a")).toEqual({ kind: "in_progress" });
    await expect(
      withTransaction(db, (trx) => store.complete("other", scope, 201, null, trx)),
    ).rejects.toThrow("never begun");
  });

  it("keeps keys for 24 hours", () => {
    expect(IDEMPOTENCY_TTL_MS).toBe(24 * 60 * 60 * 1000);
  });
});
