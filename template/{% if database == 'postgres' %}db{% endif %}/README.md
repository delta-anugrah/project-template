# Database

Postgres 18, plain SQL migrations run by [dbmate](https://github.com/amacneil/dbmate), and two roles.

## Layout

| Path            | What it is                                                                |
| --------------- | ------------------------------------------------------------------------- |
| `db/migrations` | One SQL file per change, named `<timestamp>_<name>.sql`                   |
| `db/schema.sql` | The schema after every migration, dumped by `make db-migrate`; committed  |
| `db/init`       | Runs once when the compose volume is empty: creates the roles and the DBs |

## Roles

- `migrator` owns the schema and runs every migration (DDL).
- `app` is what the running app uses. It gets `SELECT`, `INSERT`, `UPDATE` and `DELETE` only, through `ALTER DEFAULT PRIVILEGES` in the base migration, so every table the migrator creates later is covered. A migration revokes what a table does not need: the app cannot change `audit_log` rows, and with the api it can only insert and read `orders` (the example module's table).

Locally, `compose.yml` creates both roles with the placeholder password `change-me` and the databases for the app and for the tests. In staging and prod the roles come from `infra` (ROOM-6) or the managed database, with real secrets; nothing in this repo creates them there.

## Make targets

| Target                         | What it does                                                                                            |
| ------------------------------ | ------------------------------------------------------------------------------------------------------- |
| `make db-up`                   | Starts the compose Postgres and waits until it is healthy                                               |
| `make db-migrate`              | Applies new migrations with `MIGRATOR_DATABASE_URL`, then dumps the schema                              |
| `make db-new-migration NAME=x` | Creates an empty migration; the name must match `^[a-z0-9_]+$`                                          |
| `make db-reset`                | Drops and rebuilds the local database from the migrations                                               |
| `make db-check`                | Migrates a scratch database from empty and fails if its schema differs from `db/schema.sql` in `HEAD`   |
| `make db-types`                | Migrates, then regenerates the Kysely types in `packages/core/src/db/schema.gen.ts`; commit them        |
| `make test-integration`        | Migrates the test database (`<db>_test`) and runs every `*.int.test.ts` file against it                 |
| `make coverage`                | Like `test-integration`, but runs unit and integration tests together and fails below the coverage gate |

`make ci` runs `db-check` and `coverage` too; `test-integration` and `coverage` set `APP_ENV=test`. `packages/core/src/db/schema.gen.ts` belongs to the project once generated: `make db-types` rewrites it and template updates leave it alone. So when you add the api later with `make configure` (which brings the orders migration and `db/schema.sql` along), run `make db-types` to add the new tables to it. `make test` skips the `*.int.test.ts` files; wrap a test's writes in `withRollback` from the `core/testing` export (`packages/core/src/db/testing.ts`) so each test leaves the test database as it found it.

The targets take each variable from the shell or the make command line first, then `.env`, then `.env.example` (`scripts/db-env.mjs` parses the files as dotenv, never as shell). So `make db-migrate MIGRATOR_DATABASE_URL=...` works. `make db-check` leaves your working copy alone: commit `db/schema.sql` before you run it. Set `DB_PORT` (and the port in both URLs) when 5432 is taken. The schema dump runs `pg_dump` inside the container, so you need no Postgres client on your machine.

## In code

`createDatabase(url, { onPoolError })` from `packages/core` returns a Kysely instance typed by `schema.gen.ts`. `onPoolError` gets errors of idle pooled connections (a DB restart, a dropped socket); log them there, because without a handler they crash the process. The pool waits at most 5 s for a connection (`connectionTimeoutMs`) and Postgres cancels any statement after 15 s (`statementTimeoutMs`, error code `57014`), so a hung database cannot hang the app (PROD-3); pass either option to change it, or run `SET LOCAL statement_timeout` inside a transaction for one long query. `withTransaction` runs a function in one transaction and joins the caller's transaction when it is given one; `forUpdate` adds `FOR UPDATE` to a select.

Three more helpers cover idempotency, the outbox and the audit log. Their writes join the caller's transaction, and outbox and audit rows take the request ID from the request context (null outside a request):

- `createIdempotencyStore(db, clock)` backs `Idempotency-Key` (DATA-3). `begin(key, scope, requestHash)` returns `new`, `in_progress`, `replay` (stored status and body) or `mismatch` (same key, other request); only one of many parallel callers gets `new`. `complete(key, scope, { status, body }, trx)` stores the response in the business transaction and fails on a key that is not open (unknown, completed or expired). `release(key, scope)` frees a key whose request failed, so a retry can begin again; a completed key stays. Keys live `IDEMPOTENCY_TTL_MS` (24 hours); an expired key starts fresh.
- `enqueueOutbox(trx, { type, payload })` stores an event that ships only if the transaction commits (DATA-1); the relay that publishes it comes later.
- `writeAudit(trx, { action, actorId, tenantId, targetType, targetId, data })` appends to `audit_log` (DATA-8).

## Safety

Every target that writes runs `scripts/db-safety.mjs` first. It refuses a URL whose host is not `localhost`, `127.0.0.1` or `::1`, and a server whose `cluster_name` is not the compose one (`<project>-local`). It never prints the URL.

## Rules

- Migrations are forward-only and follow expand/contract (DATA-7). Leave `-- migrate:down` empty.
- Never edit a committed migration: write a new one. The Claude file guard blocks edits to committed files under `db/migrations/`.
- Commit `db/schema.sql` with the migration that changed it, and run `make db-check` before a PR.
- The `new-migration` Claude skill walks through these steps.
