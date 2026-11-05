// managed by project-template: change it upstream
import type {
  DeleteQueryBuilder,
  SelectQueryBuilder,
  UpdateQueryBuilder,
  WhereInterface,
} from "kysely";
import type { Clock } from "../clock.js";

/** The two columns a table opts into soft delete with: `deleted_at timestamptz NULL`, `deleted_by text NULL`. */
export const SOFT_DELETE_COLUMNS = { at: "deleted_at", by: "deleted_by" } as const;

export type SoftDeleteValues = { deleted_at: Date; deleted_by: string };

// The builders of any table with the soft-delete columns: no DB type can name one, hence the any.
type Filterable =
  // eslint-disable-next-line @typescript-eslint/no-explicit-any -- see above
  | SelectQueryBuilder<any, any, any>
  // eslint-disable-next-line @typescript-eslint/no-explicit-any -- see above
  | UpdateQueryBuilder<any, any, any, any>
  // eslint-disable-next-line @typescript-eslint/no-explicit-any -- see above
  | DeleteQueryBuilder<any, any, any>;

/** Keeps only rows that are not deleted; put it on every read and every update of a soft-delete table (DATA-9). */
export function notDeleted<QB extends Filterable>(qb: QB): QB {
  // eslint-disable-next-line @typescript-eslint/no-explicit-any -- the same any as Filterable
  return (qb as WhereInterface<any, any>).where(SOFT_DELETE_COLUMNS.at, "is", null) as QB;
}

/** What marks a row deleted: the injected clock's time (DATA-5) and the actor, never anything the client sent. */
export function softDeleteValues(clock: Clock, actorId: string): SoftDeleteValues {
  return { [SOFT_DELETE_COLUMNS.at]: clock.now(), [SOFT_DELETE_COLUMNS.by]: actorId };
}
