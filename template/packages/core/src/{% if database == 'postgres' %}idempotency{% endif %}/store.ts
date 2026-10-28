// managed by project-template: change it upstream
import type { Kysely, Transaction } from "kysely";
import type { Clock } from "../clock.js";
import { toJson } from "../db/columns.js";
import type { DB } from "../db/schema.gen.js";

/** 24 hours. */
export const IDEMPOTENCY_TTL_MS = 86_400_000;

export type IdempotencyBegin =
  | { kind: "new" }
  | { kind: "replay"; status: number; body: unknown }
  | { kind: "in_progress" }
  | { kind: "mismatch" };

export type IdempotencyResponse = { status: number; body: unknown };

export type IdempotencyStore = {
  begin(key: string, scope: string, requestHash: string): Promise<IdempotencyBegin>;
  complete(
    key: string,
    scope: string,
    response: IdempotencyResponse,
    trx: Transaction<DB>,
  ): Promise<void>;
  /** Frees a key whose request failed, so a retry can begin again; a completed key stays. */
  release(key: string, scope: string): Promise<void>;
};

type Claim = { key: string; scope: string; requestHash: string; now: Date };

async function claim(db: Kysely<DB>, { key, scope, requestHash, now }: Claim): Promise<boolean> {
  const fresh = {
    request_hash: requestHash,
    created_at: now,
    expires_at: new Date(now.getTime() + IDEMPOTENCY_TTL_MS),
  };
  // A live row is left alone (like DO NOTHING) and an expired one is taken over, so one racer wins.
  const claimed = await db
    .insertInto("idempotency_keys")
    .values({ scope, key, ...fresh })
    .onConflict((oc) =>
      oc
        .columns(["scope", "key"])
        .doUpdateSet({ ...fresh, response_status: null, response_body: null })
        .where("idempotency_keys.expires_at", "<=", now),
    )
    .returning("key")
    .executeTakeFirst();
  return claimed !== undefined;
}

function liveRow(db: Kysely<DB>, { key, scope, now }: Claim) {
  return db
    .selectFrom("idempotency_keys")
    .select(["request_hash", "response_status", "response_body"])
    .where("scope", "=", scope)
    .where("key", "=", key)
    .where("expires_at", ">", now)
    .executeTakeFirst();
}

async function begin(db: Kysely<DB>, attempt: Claim, retried = false): Promise<IdempotencyBegin> {
  if (await claim(db, attempt)) return { kind: "new" };
  const row = await liveRow(db, attempt);
  if (row === undefined) {
    // Released or deleted between the claim and the read: claim once more.
    if (retried) throw new Error(`idempotency key ${attempt.scope}/${attempt.key} keeps vanishing`);
    return begin(db, attempt, true);
  }
  if (row.request_hash !== attempt.requestHash) return { kind: "mismatch" };
  if (row.response_status === null) return { kind: "in_progress" };
  return { kind: "replay", status: row.response_status, body: row.response_body };
}

type Completion = { key: string; scope: string; response: IdempotencyResponse; now: Date };

async function complete(
  trx: Transaction<DB>,
  { key, scope, response, now }: Completion,
): Promise<void> {
  const result = await trx
    .updateTable("idempotency_keys")
    .set({ response_status: response.status, response_body: toJson(response.body) })
    .where("scope", "=", scope)
    .where("key", "=", key)
    .where("response_status", "is", null)
    .where("expires_at", ">", now)
    .executeTakeFirst();
  if (Number(result.numUpdatedRows) === 0) {
    throw new Error(`idempotency key ${scope}/${key} is not open`);
  }
}

async function release(db: Kysely<DB>, key: string, scope: string): Promise<void> {
  await db
    .deleteFrom("idempotency_keys")
    .where("scope", "=", scope)
    .where("key", "=", key)
    .where("response_status", "is", null)
    .execute();
}

export function createIdempotencyStore(db: Kysely<DB>, clock: Clock): IdempotencyStore {
  return {
    begin: (key, scope, requestHash) => begin(db, { key, scope, requestHash, now: clock.now() }),
    complete: (key, scope, response, trx) =>
      complete(trx, { key, scope, response, now: clock.now() }),
    release: (key, scope) => release(db, key, scope),
  };
}
