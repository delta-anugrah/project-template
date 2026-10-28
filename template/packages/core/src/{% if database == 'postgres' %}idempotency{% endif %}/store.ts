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

export type IdempotencyStore = {
  begin(key: string, scope: string, requestHash: string): Promise<IdempotencyBegin>;
  complete(
    key: string,
    scope: string,
    status: number,
    body: unknown,
    trx: Transaction<DB>,
  ): Promise<void>;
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

async function begin(db: Kysely<DB>, attempt: Claim): Promise<IdempotencyBegin> {
  if (await claim(db, attempt)) return { kind: "new" };
  const row = await liveRow(db, attempt);
  // Deleted or expired between the claim and the read: claim again.
  if (row === undefined) return begin(db, attempt);
  if (row.request_hash !== attempt.requestHash) return { kind: "mismatch" };
  if (row.response_status === null) return { kind: "in_progress" };
  return { kind: "replay", status: row.response_status, body: row.response_body };
}

// eslint-disable-next-line max-params -- the plan fixes this signature: key, scope, status, body, trx
async function complete(
  key: string,
  scope: string,
  status: number,
  body: unknown,
  trx: Transaction<DB>,
): Promise<void> {
  const result = await trx
    .updateTable("idempotency_keys")
    .set({ response_status: status, response_body: toJson(body) })
    .where("scope", "=", scope)
    .where("key", "=", key)
    .executeTakeFirst();
  if (Number(result.numUpdatedRows) === 0) {
    throw new Error(`idempotency key ${scope}/${key} was never begun`);
  }
}

export function createIdempotencyStore(db: Kysely<DB>, clock: Clock): IdempotencyStore {
  return {
    begin: (key, scope, requestHash) => begin(db, { key, scope, requestHash, now: clock.now() }),
    complete,
  };
}
