// managed by project-template: change it upstream
/* eslint-disable @typescript-eslint/no-explicit-any -- the builders of any table with the soft-delete columns, so no DB type can name one */
import type {
  DeleteQueryBuilder,
  SelectQueryBuilder,
  UpdateQueryBuilder,
  WhereInterface,
} from "kysely";
import type { Clock } from "../clock.js";

/** The two columns a table opts into soft delete with: `deleted_at timestamptz NULL`, `deleted_by text NULL`. */
export const SOFT_DELETE_COLUMNS = { at: "deleted_at", by: "deleted_by" } as const;

type Filterable =
  | SelectQueryBuilder<any, any, any>
  | UpdateQueryBuilder<any, any, any, any>
  | DeleteQueryBuilder<any, any, any>;

/** Keeps only rows that are not deleted; put it on every read and every update of a soft-delete table (DATA-9). */
export function notDeleted<QB extends Filterable>(qb: QB): QB {
  return (qb as WhereInterface<any, any>).where(SOFT_DELETE_COLUMNS.at, "is", null) as QB;
}

/** What marks a row deleted: the injected clock's time (DATA-5) and the actor, never anything the client sent. */
export function softDeleteValues(
  clock: Clock,
  actorId: string,
): { deleted_at: Date; deleted_by: string } {
  return { [SOFT_DELETE_COLUMNS.at]: clock.now(), [SOFT_DELETE_COLUMNS.by]: actorId };
}
