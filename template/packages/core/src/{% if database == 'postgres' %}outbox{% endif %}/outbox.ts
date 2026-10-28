// managed by project-template: change it upstream
import type { Transaction } from "kysely";
import { contextRequestId, toJson } from "../db/columns.js";
import type { DB } from "../db/schema.gen.js";
import { newId } from "../ids.js";

export type OutboxEvent = { type: string; payload: unknown };

/** Stores the event in the caller's transaction, so it ships only if the business write commits. */
export async function enqueueOutbox(trx: Transaction<DB>, event: OutboxEvent): Promise<void> {
  await trx
    .insertInto("outbox")
    .values({
      id: newId(),
      type: event.type,
      payload: toJson(event.payload),
      request_id: contextRequestId(),
    })
    .execute();
}
