---
name: new-migration
description: Adds a database migration the safe way (new file, expand-only SQL, migrate, regenerate types, drift check). Use when a change needs a new table, column, index or grant. Argument is the migration name in snake_case.
argument-hint: "<name>"
---

<!-- managed by project-template: change it upstream -->

# New migration

`<name>` is snake_case (`^[a-z0-9_]+$`), for example `add_invoices`. `db/README.md` explains the roles and the make targets.

1. Run `make db-new-migration NAME=<name>`. It creates an empty `<timestamp>_<name>.sql` under `db/migrations/` with a `-- migrate:up` and a `-- migrate:down` section.
2. Write the SQL under `-- migrate:up`. Keep it expand-only, so code that is already deployed keeps working while the migration runs:
   - Add tables, nullable columns, columns with a default, indexes, constraints on new columns.
   - Never drop, rename or retype a column or table that running code still uses. Do that later in a separate contract migration, once no deployed code reads it.
   - The `app` role gets `SELECT`, `INSERT`, `UPDATE` and `DELETE` on new tables by default; `REVOKE` what the table does not need (see the roles section of `db/README.md`).
   - A soft-deleted table (DATA-9, with `deleted_at`) takes `REVOKE DELETE, UPDATE ON <table> FROM app;` then a `GRANT UPDATE` on only the columns the app may change, `deleted_at` and `deleted_by` included (see "Soft delete" in `db/README.md`).
   - Leave `-- migrate:down` empty unless the down step is safe and tested; forward fixes are the norm.
3. Run `make db-migrate`. It applies the migration to the local database and rewrites `db/schema.sql`.
4. Run `make db-types`. It regenerates `packages/core/src/db/schema.gen.ts` from the local database.
5. Commit the migration, `db/schema.sql` and `packages/core/src/db/schema.gen.ts` together, then run `make db-check`. It migrates a scratch database from empty and compares the result with the committed `db/schema.sql`, so it only means something after the commit.
6. When queries or migrations change, ask the `db-reviewer` agent to review the diff before the PR.

Never edit a migration that is committed or applied (DATA-7): the file guard denies it, and every database that already ran it would drift. Fix a mistake with a new migration.
