# Project template plan 3: Core, API, database Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Generated repos with `api` and `postgres` get a working backend: `packages/core` (config, logger, errors, request context, ids, money, http client, db, idempotency, outbox, audit), `packages/contracts`, `apps/api` (Fastify) with the authorization framework and one example module, SQL migrations with two DB roles, a compose Postgres, every test layer from spec section 8 that needs no browser, OpenAPI + Postman, the `.env.example` check, and the `new-migration` and `remove-example` skills; the template is released as `v0.3.0`.

**Architecture:** All generated content lives under `template/`. `packages/core` stays framework-free (no Fastify import) so `apps/worker` (plan 4) and `apps/web` reuse it; DB-backed modules sit in conditional folders that render only when `database == 'postgres'`. `apps/api` is the only Fastify code: one composition root (`src/app.ts`) wires core services into feature modules that follow route → controller → service → repository. Make targets for the database and the API live in conditional `make/*.mk` files that the template-owned `Makefile` includes, so the `Makefile` itself never needs Jinja.

**Tech Stack:** Node 26.12.1, TypeScript 6, Fastify 5 + `fastify-type-provider-zod`, zod 4, pino, Kysely + `pg`, dbmate (npm package), `kysely-codegen`, `uuid` (v7), `@fastify/{rate-limit,cors,helmet,swagger}`, `openapi-to-postmanv2`, `@vitest/coverage-v8`, Postgres 18 in compose, pytest for the template repo. Exact versions: the latest stable at build time, pinned (spec section 19); record them in Execution notes.

**Spec:** `docs/superpowers/specs/2026-10-26-project-template-design.md` sections 6 (6.2, 6.4 to 6.7), 7, 8, 9 (compose and the database targets) and 16 (error log fields). Roadmap: `docs/superpowers/plans/2026-10-26-roadmap.md` row 3, the logging split and the alerts note. Format and constraints follow plans 1 and 2.

## Global Constraints

Everything in plan 1's and plan 2's Global Constraints and Execution notes applies unchanged (English only; bash 3.2 and make 3.81; exact pins, no corepack; workflow policy; `{% raw %}` around `${{ }}` in `.jinja`; TSX/JSX never `.jinja`; header `managed by project-template: change it upstream` on template-owned files; MAINT-8/9/10; Conventional Commits with no AI attribution; owner go-ahead for pushes and tags; every hook stays Python 3.9).

Added by this plan:

- **Conditional rendering:** `apps/api/` and `packages/contracts/` render only when `'api' in components`. DB folders and files (`db/`, `compose.yml`, `packages/core/src/db/`, `idempotency/`, `outbox/`, `audit/`, `make/db.mk`) render only when `database == 'postgres'`. Use Copier conditional names (`{% if database == 'postgres' %}db{% endif %}`), as plan 2 did for path rules. Files that only differ by an export list (`packages/core/src/index.ts`) become `.jinja`.
- **Core never imports Fastify or Next.** Core takes its dependencies as parameters (clock, logger, db) and exports factories, never module-level singletons, except `systemClock`.
- **`process.env` is read in exactly one file:** `packages/core/src/config/load.ts`. The existing `no-restricted-properties` rule gets one file override for it.
- **No `new Date()` outside `packages/core/src/clock.ts` and tests** (DATA-5): add the lint ban in `packages/tooling/eslint.mjs`.
- **No bare `fetch` in `apps/api`** (SEC-7, PROD-3): lint ban; outbound calls go through `createHttpClient` from core.
- **Error envelope is exactly** `{ error: { code, message, requestId } }` (PROD-1). Validation errors add `fields: [{ path, code }]` inside `error`, nothing else.
- **Error log fields** (spec 16, PROD-2): every log line carries `time`, `level`, `msg`, `project`, `env`, `release`, `source`, and inside a request also `requestId`, `method`, `route`, `status`, `durationMs`, `userId`, `tenantId`. Error lines add `errorCode` and `err: { type, message, stack, at, cause }`, where `at` is the first stack frame outside `node_modules` and `node:` as `<path relative to repo root>:<line>`. Names must match the `infra` plan 7 Grafana rule, which groups by `project`, `env` and `err.type`.
- **DB safety (spec 8):** every test and every make target that writes to a DB refuses a host other than `localhost`, `127.0.0.1` or `::1`, and refuses a DB whose `cluster_name` is not `<project_slug>-local`. DB URLs are never printed, including in thrown errors.
- **Integration needs Docker.** `make test-integration` in a generated repo starts compose Postgres itself. The template repo's own `make test-integration` therefore needs Docker too; template CI already has it.

## Decisions (confirmed by the owner on 2026-10-27)

1. **One name per log field.** Spec 16 says `release` and `source`; PROD-2 says `version` and `service`. Use `release` (`<version>+<short sha>`) and `source` (`api`, `worker`, `frontend`) only, and update PROD-2 in the spec and in the generated `docs/CODING-STANDARD.md` in Task 3. Reason: two names for one value break the Grafana rule.
2. **`api` requires `postgres`.** Add a Copier validator ("The api needs postgres, choose database postgres"), like the existing worker one. Reason: the example module, idempotency, outbox and audit all need the DB; an api without a DB would need a second, untested shape of every api file.
3. **Example domain: `orders`.** Create (POST with `Idempotency-Key`, amount in minor units, outbox event `order.created`, audit entry), list (cursor pagination) and get (tenant-scoped, another tenant's order is 404). It shows every item in spec 6.7 with one table.
4. **Postman CLI is not run in CI.** It needs a Postman account login. The collection is generated from OpenAPI and committed; response validation against the zod schemas in integration tests is the contract gate (spec 8 allows this).
5. **`make ci` runs the integration tests** when `database == 'postgres'`, using the compose Postgres (not a GitHub `services:` container, which cannot set `cluster_name`). `_verify.yml` stays `make setup` + `make ci`; only its timeout grows.

## Review Focus

1. **A hostile `x-request-id`** (not a UUID, 10 kB long, contains a newline) ends up in logs and responses. Expected: it is ignored and a fresh UUIDv7 is used. Test: `rejects non-uuid request ids` (Task 8).
2. **Two parallel requests with the same `Idempotency-Key` and body** both create an order. Expected: exactly one order and one outbox row; the second gets 409 while the first runs, or the stored response after. Test: `parallel same key creates one order` (Task 10).
3. **Secrets and PII in an error or request** (`authorization` header, `password`, `token`, `email` in a body or in an error's message object) reach the log. Expected: redacted to `[REDACTED]`. Test: `redacts secrets in nested objects and errors` (Task 3).
4. **A tampered cursor** (bad base64, valid base64 of junk, a cursor from another tenant) causes a 500. Expected: 400 `VALIDATION` for malformed, and an empty or own-tenant page otherwise. Test: `tampered cursor is a validation error` (Task 10).
5. **The dev session resolver is left on in production.** Expected: the process refuses to start when `APP_ENV=prod` and `AUTH_DEV_SESSIONS=true`, and prod also refuses default credentials (SEC-4). Test: `prod refuses dev sessions and default credentials` (Task 1).

---

### Task 1: Core config, ids and money, plus the `.env.example` check

**Files:**

- Create: `template/packages/core/src/config/schema.ts`, `template/packages/core/src/config/load.ts`, `template/packages/core/src/config/project.ts.jinja`, `template/packages/core/src/config/config.test.ts`, `template/packages/core/src/ids.ts`, `template/packages/core/src/ids.test.ts`, `template/packages/core/src/money.ts`, `template/packages/core/src/money.test.ts`, `template/scripts/check-env-example.mjs`, `template/scripts/check-env-example.test.ts`
- Modify: `template/packages/core/package.json.jinja` (deps `zod`, `uuid`), `template/packages/core/src/index.ts` → `index.ts.jinja`, `template/.env.example`, `template/Makefile` (`check-env-example` in `check`), `template/packages/tooling/eslint.mjs` (allow `process.env` in `config/load.ts` only; ban `new Date()` outside `clock.ts` and tests), `copier.yml` (api needs postgres, decision 2)
- Test: `tests/test_core.py` (render checks), `tests/test_questions.py` (validator)

**Interfaces:**

- Produces `envSchema` (zod object) in `config/schema.ts`, which imports only `zod`, so `check-env-example.mjs` can import it with Node's type stripping. Keys: `APP_ENV` (`local|test|staging|prod`), `APP_VERSION` (default `0.0.0`), `GIT_SHA` (default `unknown`), `LOG_LEVEL` (`debug|info|warn|error`, default `info`), and when postgres: `DATABASE_URL`, `MIGRATOR_DATABASE_URL`; when api: `API_PORT` (default `3000`), `API_CORS_ORIGINS` (comma list), `API_BODY_LIMIT_BYTES` (default `1048576`), `AUTH_DEV_SESSIONS` (bool, default `false`). The api/postgres keys live in conditional schema parts merged in `schema.ts`; if that needs Jinja, make it `schema.ts.jinja` and keep it import-free except `zod`.
- Produces `type AppConfig = z.infer<typeof envSchema> & { project: string; release: string }` and `loadConfig(env: Record<string, string | undefined>): AppConfig`, which throws `ConfigError` listing only the bad key names (never values). `release` is `${APP_VERSION}+${GIT_SHA.slice(0, 7)}`.
- Produces `PROJECT` constant (`"{{ project_slug }}"`) in `config/project.ts`.
- Produces `newId(): string` (UUIDv7) and `isUuid(value: string): boolean` in `ids.ts`.
- Produces `type Minor = number & { readonly __brand: "Minor" }`, `toMinor(value: number): Minor` (throws on non-integer or unsafe integer) in `money.ts`.

- [ ] **Step 1: Write the failing tests.** `config.test.ts`: `parses a minimal local env`, `lists bad keys without values` (assert the message contains `DATABASE_URL` and not the URL), `builds release from version and sha` (`1.2.3` + `abcdef123` → `1.2.3+abcdef1`), `prod refuses dev sessions and default credentials` (`APP_ENV=prod` with `AUTH_DEV_SESSIONS=true` throws; `APP_ENV=prod` with a `DATABASE_URL` whose password is the `.env.example` placeholder throws). `ids.test.ts`: v7 format, monotonic order of 1000 ids, `isUuid` false for `"x"` and for a 10 kB string. `money.test.ts`: `toMinor(1.5)` and `toMinor(2 ** 53)` throw. `check-env-example.test.ts`: fails when a schema key is missing from the file, fails on an extra key, passes on an exact match. `tests/test_questions.py`: `test_api_requires_postgres`. `tests/test_core.py`: `test_core_renders_without_db` (web-only render has no `packages/core/src/db/` and its `index.ts` exports no db symbols).
- [ ] **Step 2: Run** `make render ANSWERS=full && cd .render/full && make setup && pnpm vitest run packages/core scripts` and `uv run pytest tests/test_questions.py tests/test_core.py`. Expected: FAIL (modules missing).
- [ ] **Step 3: Implement** the files above. `check-env-example.mjs` imports `packages/core/src/config/schema.ts`, reads `.env.example` keys (ignoring comments), prints `check-env-example: ok (<n> keys)` or the missing/extra keys and exits 1. `.env.example` placeholders are obviously fake (`postgres://app:change-me@localhost:5432/<slug>`); prod refuses the literal `change-me`.
- [ ] **Step 4: Run** the same commands. Expected: PASS; `make check` green in `.render/full` and `.render/web-only`.
- [ ] **Step 5: Commit** `feat: add core config, ids, money and the env-example check`.

### Task 2: Core errors and request context

**Files:**

- Create: `template/packages/core/src/errors/codes.ts`, `errors/app-error.ts`, `errors/mapper.ts`, `errors/errors.test.ts`, `template/packages/core/src/context.ts`, `context.test.ts`
- Modify: `index.ts.jinja`

**Interfaces:**

- Produces `ERROR_CODES` (as const): `VALIDATION` 400, `UNAUTHENTICATED` 401, `FORBIDDEN` 403, `NOT_FOUND` 404, `CONFLICT` 409, `IDEMPOTENCY_IN_PROGRESS` 409, `IDEMPOTENCY_MISMATCH` 422, `PAYLOAD_TOO_LARGE` 413, `RATE_LIMITED` 429, `INTERNAL` 500, `UNAVAILABLE` 503; `type ErrorCode`.
- Produces `class AppError extends Error` with `code: ErrorCode`, optional `fields: { path: string; code: string }[]`, optional `cause`; branded with `Symbol.for("<slug>.AppError")`; `isAppError(value: unknown): value is AppError` (brand check, no `instanceof`).
- Produces `toErrorResponse(err: unknown, requestId: string): { status: number; body: { error: { code: ErrorCode; message: string; requestId: string; fields?: … } } }`. Message text comes from a fixed `SAFE_MESSAGES: Record<ErrorCode, string>`, never from `err.message`. Postgres errors map by SQLSTATE: `23505` → `CONFLICT`, `23503` → `CONFLICT`, `57P01`/`08*` → `UNAVAILABLE`; anything else → `INTERNAL`.
- Produces `requestContext` on `AsyncLocalStorage<RequestContext>`; `type RequestContext = { requestId: string; route?: string; method?: string; userId?: string; tenantId?: string }`; `runWithContext<T>(ctx, fn: () => T): T`; `currentContext(): RequestContext | undefined`.

- [ ] **Step 1: Write the failing tests:** `brand survives a second copy of the module` (construct an object with the symbol from a fake module, `isAppError` true), `unknown error becomes generic 500 without its message` (message `"canary-123"` absent from body), `pg unique violation maps to 409`, `validation lists fields only`, `context is isolated between parallel async calls`.
- [ ] **Step 2: Run** `pnpm vitest run packages/core` in `.render/full`. Expected: FAIL.
- [ ] **Step 3: Implement.**
- [ ] **Step 4: Run.** Expected: PASS.
- [ ] **Step 5: Commit** `feat: add core errors, the error mapper and request context`.

### Task 3: Core logger with the Grafana error fields

**Files:**

- Create: `template/packages/core/src/logger/logger.ts`, `logger/err-serializer.ts`, `logger/redact.ts`, `logger/logger.test.ts`
- Modify: `index.ts.jinja`, `docs/superpowers/specs/2026-10-26-project-template-design.md` (PROD-2 field names, decision 1), `template/docs/CODING-STANDARD.md` (PROD-2)

**Interfaces:**

- Consumes: `AppConfig` (Task 1), `currentContext()` (Task 2).
- Produces `createLogger(opts: { config: AppConfig; source: "api" | "worker" | "frontend"; destination?: pino.DestinationStream; repoRoot?: string }): Logger` (pino). Base fields `project`, `env`, `release`, `source`; a `mixin` adds the current `requestId`, `route`, `method`, `userId`, `tenantId`. `level` is printed as the label (`"error"`), not the number, so Grafana can filter `level=error`. `debug` is refused (raised to `info`) when `env` is `prod`.
- Produces `serializeError(err: unknown, repoRoot: string): { type; message; stack; at?; cause? }`: `type` is the class name or the `AppError` code-qualified name (`AppError:CONFLICT`), `at` is the first frame outside `node_modules` and `node:` relative to `repoRoot`, `cause` recurses up to 5 levels.
- Produces `REDACT_PATHS` covering `req.headers.authorization`, `req.headers.cookie`, `*.password`, `*.token`, `*.secret`, `*.email`, `*.phone`, `err.*.password` (censor `[REDACTED]`).

- [ ] **Step 1: Write the failing tests** (destination = in-memory stream): `every line has project env release source`, `request lines carry requestId and route from context`, `error line has err.type err.message err.stack and at file:line` (assert `at` matches `/^packages\/core\/src\/logger\/logger\.test\.ts:\d+$/`), `cause chain is serialized`, `redacts secrets in nested objects and errors`, `level is the label`, `prod never logs debug`.
- [ ] **Step 2: Run.** Expected: FAIL.
- [ ] **Step 3: Implement**, then update PROD-2 in both docs to the field list in Global Constraints.
- [ ] **Step 4: Run.** Expected: PASS; `make check` green.
- [ ] **Step 5: Commit** `feat: add the core logger with error location fields`.

### Task 4: Core HTTP client

**Files:**

- Create: `template/packages/core/src/http/client.ts`, `http/breaker.ts`, `http/ssrf.ts`, `http/http.test.ts`
- Modify: `index.ts.jinja`, `template/packages/tooling/eslint.mjs` (ban global `fetch` in `apps/api/**` except tests)

**Interfaces:**

- Consumes: `currentContext()`, `Clock`.
- Produces `createHttpClient(opts: { timeoutMs: number; retries: number; breaker?: { failures: number; resetMs: number }; clock: Clock; fetchImpl?: typeof fetch }): HttpClient` with `request(url: string, init: RequestInit & { idempotent?: boolean }): Promise<Response>`. Retries only when `idempotent` (default true for GET/HEAD, false otherwise), with exponential backoff and full jitter; sends `x-request-id` from context; an open breaker throws `AppError("UNAVAILABLE")`.
- Produces `assertPublicUrl(url: string, resolve?: (host: string) => Promise<string[]>): Promise<void>` that rejects non-http(s) schemes and private, loopback, link-local and metadata addresses (SEC-7); `request(..., { userSupplied: true })` calls it.

- [ ] **Step 1: Write the failing tests** with a fake `fetchImpl`: `times out`, `retries GET with jitter but never POST`, `breaker opens after N failures and half-opens after reset`, `propagates request id`, `blocks 169.254.169.254 and 10.0.0.1 and file urls`.
- [ ] **Step 2: Run.** Expected: FAIL.
- [ ] **Step 3: Implement.**
- [ ] **Step 4: Run.** Expected: PASS.
- [ ] **Step 5: Commit** `feat: add the core http client with timeouts, retries and a breaker`.

### Task 5: Database: compose Postgres, roles, dbmate migrations, make targets

**Files:**

- Create: `template/{% if database == 'postgres' %}compose.yml{% endif %}.jinja`, `template/{% if database == 'postgres' %}db{% endif %}/init/00-roles.sh`, `db/migrations/<ts>_base.sql` (tables `idempotency_keys`, `outbox`, `audit_log`, `ALTER DEFAULT PRIVILEGES` granting DML to `app`), `db/schema.sql` (dbmate dump), `db/README.md`, `template/make/{% if database == 'postgres' %}db.mk{% endif %}`, `template/scripts/db-safety.mjs`, `template/scripts/db-safety.test.ts`
- Modify: `template/Makefile` (`-include make/*.mk` before `project.mk`), `template/package.json.jinja` (dbmate), `template/.gitignore`, `template/.template-owned` (`make/**`, `db/init/**`, `compose.yml`), `template/docs/DOCS-MAP.md` (rows `db/**` → `db/README.md`; `compose.yml` → `README.md`), `template/.claude/hooks/file_guard.py` only if the real layout differs from `db/migrations/` (plan 2 note)
- Test: `tests/test_db_layout.py`

**Interfaces:**

- Produces compose service `postgres`: image `postgres:18.<x>@sha256:…`, `command: ["postgres", "-c", "cluster_name={{ project_slug }}-local"]`, port `127.0.0.1:${DB_PORT:-5432}:5432`, healthcheck `pg_isready`, init script that creates roles `migrator` (owns the schema, DDL) and `app` (DML only) and the databases `<slug>` and `<slug>_test`.
- Produces make targets: `db-up` (compose up and wait healthy), `db-migrate` (`dbmate up` with `MIGRATOR_DATABASE_URL`, then dump `db/schema.sql`), `db-new-migration NAME=` (rejects names not matching `^[a-z0-9_]+$`), `db-reset` (refuses unless `scripts/db-safety.mjs` passes), `db-check` (migrations from empty into a scratch DB, then `git diff --exit-code db/schema.sql`: the drift check).
- Produces `scripts/db-safety.mjs <ENV_VAR_NAME>`: exit 1 unless the URL's host is local and `SHOW cluster_name` returns `<slug>-local`; never prints the URL.

- [ ] **Step 1: Write the failing tests.** `tests/test_db_layout.py`: `test_db_files_only_with_postgres` (web-only render has no `db/`, no `compose.yml`, no `make/db.mk`), `test_compose_binds_localhost_and_pins_digest`, `test_migrations_never_drop_in_base`. `db-safety.test.ts`: refuses `db.example.com`, refuses a wrong `cluster_name` (fake query fn), error text has no URL.
- [ ] **Step 2: Run** `uv run pytest tests/test_db_layout.py` and the vitest file. Expected: FAIL.
- [ ] **Step 3: Implement.** `migrator` and `app` passwords in `00-roles.sh` come from compose env with local-only placeholders; staging and prod roles are created by `infra` (ROOM-6) or the managed DB, documented in `db/README.md`.
- [ ] **Step 4: Run** the tests, then in `.render/full`: `make db-up && make db-migrate && make db-check`. Expected: PASS, no drift.
- [ ] **Step 5: Commit** `feat: add compose postgres, db roles and dbmate migrations`.

### Task 6: Core db: Kysely, transactions, row locks, integration test project

**Files:**

- Create: `template/packages/core/src/{% if database == 'postgres' %}db{% endif %}/database.ts`, `db/transaction.ts`, `db/schema.gen.ts` (kysely-codegen output), `db/db.int.test.ts`, `template/packages/tooling/vitest-integration.mjs`, `template/packages/tooling/int-global-setup.mjs`
- Modify: `template/vitest.config.ts` → `vitest.config.ts.jinja` (integration project when postgres), `make/db.mk` (`db-types` runs kysely-codegen after `db-migrate`), `template/Makefile`/`make/db.mk` (`test-integration`: `db-up`, safety check, migrate the test DB, `vitest run --project '*-int'`), `ci` includes `test-integration` when postgres

**Interfaces:**

- Produces `createDatabase(url: string, opts?: { max?: number }): Kysely<DB>` and `type DB` from `schema.gen.ts`.
- Produces `withTransaction<T>(db: Kysely<DB>, fn: (trx: Transaction<DB>) => Promise<T>): Promise<T>` and `forUpdate<QB extends SelectQueryBuilder<…>>(qb: QB): QB`.
- Produces `integrationProject(name: string, root: string)` (files `**/*.int.test.ts`, `globalSetup` = `int-global-setup.mjs`, which runs `scripts/db-safety.mjs DATABASE_URL` and refuses to start otherwise).
- Produces test helper `withRollback(db, fn)` in `db/testing.ts` (exported from a `@<slug>/core/testing` subpath, never from the main index).

- [ ] **Step 1: Write the failing tests:** `transaction rolls back on throw`, `forUpdate serializes two parallel updates of one row` (two transactions increment the same counter 50 times each; result is 100), `refuses a non-local database` (globalSetup with `DATABASE_URL` host `db.example.com` exits non-zero without printing it).
- [ ] **Step 2: Run** `make test-integration` in `.render/full`. Expected: FAIL.
- [ ] **Step 3: Implement.**
- [ ] **Step 4: Run.** Expected: PASS.
- [ ] **Step 5: Commit** `feat: add kysely, transactions and the integration test project`.

### Task 7: Core idempotency, outbox and audit

**Files:**

- Create: `template/packages/core/src/{% if database == 'postgres' %}idempotency{% endif %}/store.ts`, `idempotency/idempotency.int.test.ts`, `…outbox…/outbox.ts`, `outbox/outbox.int.test.ts`, `…audit…/audit.ts`, `audit/audit.int.test.ts`

**Interfaces:**

- Consumes: `withTransaction`, `Clock`, `currentContext()`, `newId()`.
- Produces `createIdempotencyStore(db, clock)` with `begin(key: string, scope: string, requestHash: string): Promise<{ kind: "new" } | { kind: "replay"; status: number; body: unknown } | { kind: "in_progress" } | { kind: "mismatch" }>`, `complete(key, scope, response: { status: number; body: unknown }, trx)` (one response object to satisfy the max-params lint: controller ruling) that only updates an open key, `release(key, scope): Promise<void>` that deletes a key while `response_status IS NULL` so the API can free it when the handler fails (controller ruling), and expiry 24h (`IDEMPOTENCY_TTL_MS`). `begin` uses `INSERT … ON CONFLICT (scope, key) DO UPDATE … WHERE idempotency_keys.expires_at <= now` (controller ruling): a live row is left alone like `DO NOTHING`, so two racers cannot both get `new`, and an expired row is taken over atomically.
- Produces `enqueueOutbox(trx, event: { type: string; payload: unknown }): Promise<void>` that stores `request_id` from context; the relay ships in plan 4.
- Produces `writeAudit(trx, entry: { action: string; actorId: string; tenantId: string; targetType: string; targetId: string; data?: unknown }): Promise<void>`.

- [ ] **Step 1: Write the failing tests:** `same key same body replays`, `same key other body is mismatch`, `parallel begin gives exactly one new` (20 parallel calls), `expired key starts fresh` (fixed clock), `outbox row only exists if the transaction commits`, `outbox row carries the request id`, `audit row is written in the caller's transaction`.
- [ ] **Step 2: Run** `make test-integration`. Expected: FAIL.
- [ ] **Step 3: Implement.**
- [ ] **Step 4: Run.** Expected: PASS; coverage for `packages/core` ≥ 80% lines, 75% branches (thresholds set in Task 11).
- [ ] **Step 5: Commit** `feat: add idempotency, outbox and audit to core`.

### Task 8: `apps/api` skeleton and `packages/contracts`

**Files:**

- Create under `template/apps/{% if 'api' in components %}api{% endif %}/`: `package.json.jinja`, `tsconfig.json`, `src/main.ts`, `src/app.ts` (composition root), `src/plugins/request-id.ts`, `src/plugins/errors.ts`, `src/plugins/security.ts` (helmet, CORS, rate limit, body limit), `src/plugins/shutdown.ts`, `src/health/health.routes.ts`, `src/testing/error-leak.routes.ts`, `src/app.int.test.ts`, `src/error-leak.int.test.ts`
- Create under `template/packages/{% if 'api' in components %}contracts{% endif %}/`: `package.json.jinja`, `tsconfig.json`, `src/errors.ts` (error envelope schema), `src/health.ts`, `src/index.ts`
- Modify: `template/tsconfig.json` → `.jinja` (references), `template/vitest.config.ts.jinja`, `template/.template-owned` (api plugins, health, testing), `template/docs/DOCS-MAP.md` (rows `apps/api/**`, `packages/contracts/**` → `docs/api.md`), create `template/docs/api.md`, `template/make/{% if 'api' in components %}api.mk{% endif %}` (`dev`: `db-up` then the api in watch mode)

**Interfaces:**

- Consumes: `loadConfig`, `createLogger`, `toErrorResponse`, `runWithContext`, `createDatabase`, `isUuid`, `newId`.
- Produces `buildApp(deps: { config: AppConfig; logger: Logger; db: Kysely<DB>; clock: Clock; sessions: SessionResolver }): Promise<FastifyInstance>`; `main.ts` is the only file that calls `loadConfig(process.env)` (through core) and `listen`.
- Request ID: accepted from `x-request-id` only when `isUuid` and ≤ 36 chars, else `newId()`; echoed on every response, including errors and 404.
- Health: `GET|HEAD /health` → 200 `{ status: "ok", release }`; `GET|HEAD /health/ready` → 200, or 503 with the error envelope when `SELECT 1` fails within 1 s.
- Errors: `setErrorHandler` and `setNotFoundHandler` both use `toErrorResponse`; 5xx logs at `error` with the full `err`, 4xx at `info`. Fastify's default error serializer never runs.
- `error-leak.routes.ts` registers `GET /__test/throw` and `GET /__test/db-error` only when `config.APP_ENV === "test"`.
- Shutdown: on `SIGTERM`/`SIGINT` stop accepting, finish in-flight requests within 10 s, close the DB pool, exit 0.

- [ ] **Step 1: Write the failing tests** (using `app.inject`): `health answers HEAD with 200`, `ready is 503 when the db is down` (db stub), `rejects non-uuid request ids` (`"abc"`, a 10 kB string, `"a\nb"` → response id is a fresh v7), `request id is echoed on 404`, `unknown keys and big bodies are rejected with the envelope` (400 `VALIDATION`, 413 `PAYLOAD_TOO_LARGE`), `security headers present and x-powered-by absent`, `cors allows only configured origins`. `error-leak.int.test.ts`: `thrown canary never reaches the response` and `db error is mapped`, each asserting the body has only `code`, generic `message`, `requestId`, no canary/stack/SQL/path, and that the captured log line with that `requestId` contains the canary and `err.at`.
- [ ] **Step 2: Run** `make test-integration` and `pnpm vitest run apps/api` in `.render/full`. Expected: FAIL.
- [ ] **Step 3: Implement.**
- [ ] **Step 4: Run.** Expected: PASS; `make check` green for `full`, `api-only` and `free`.
- [ ] **Step 5: Commit** `feat: add the api skeleton with health, request ids and error handling`.

### Task 9: Authorization framework and layering lint

**Files:**

- Create: `apps/api/src/auth/policy.ts`, `auth/permit.ts`, `auth/session.ts` (interface + `devSessionResolver`), `auth/tenant.ts`, `auth/auth.test.ts`, `src/route-coverage.int.test.ts`, `src/route-allowlist.ts`
- Modify: `apps/api/src/app.ts`, `template/packages/tooling/eslint.mjs` (layering for `apps/*/src/modules/*`: `*.routes.ts` → `*.controller.ts` → `*.service.ts` → `*.repository.ts`, no skipping, no import of another module's repository), `template/.claude/rules/{% if 'api' in components %}api.md{% endif %}`

**Interfaces:**

- Produces `type RoutePolicy = { kind: "public"; rateLimit: { max: number; timeWindowMs: number } } | { kind: "auth"; permission: Permission }`, declared as Fastify route `config.policy`; an `onRoute` hook throws at startup when a route has no policy and is not in `ROUTE_ALLOWLIST` (each entry `{ method, url, reason }`).
- Produces `type Session = { userId: string; tenantId: string; permissions: readonly Permission[] }`, `interface SessionResolver { resolve(req: FastifyRequest): Promise<Session | null> }`, `devSessionResolver` (reads `x-dev-user`, `x-dev-tenant`, `x-dev-permissions`; only constructed when `AUTH_DEV_SESSIONS` is true, which config forbids in prod).
- Produces `permit(session: Session | null, permission: Permission): Session` (throws `UNAUTHENTICATED` or `FORBIDDEN`) and `type TenantScoped<T> = T & { tenantId: string }`.

- [ ] **Step 1: Write the failing tests:** `route without policy fails startup`, `public route without rate limit fails startup`, `auth route without session is 401`, `missing permission is 403`, `route coverage: every registered route has a policy or an allowlist reason`, and an ESLint fixture test in `packages/tooling/eslint.test.mjs`: `route importing a repository is an error`.
- [ ] **Step 2: Run.** Expected: FAIL.
- [ ] **Step 3: Implement.**
- [ ] **Step 4: Run.** Expected: PASS.
- [ ] **Step 5: Commit** `feat: add route policies, sessions and layering lint`.

### Task 10: Example module `orders`

**Files:**

- Create: `db/migrations/<ts>_orders.sql` (table `orders`: `id uuid` v7, `tenant_id`, `customer_ref`, `amount_minor bigint check (amount_minor > 0)`, `currency char(3)`, `status`, `created_at timestamptz`, index `(tenant_id, created_at desc, id desc)`), `apps/api/src/modules/orders/{orders.routes.ts, orders.controller.ts, orders.service.ts, orders.repository.ts, orders.constants.ts, orders.service.test.ts, orders.int.test.ts, orders.concurrency.int.test.ts, orders.idor.int.test.ts}`, `packages/contracts/src/orders.ts`, `apps/api/src/pagination.ts`
- Modify: `apps/api/src/app.ts`, `db/schema.sql`, `packages/core/src/db/schema.gen.ts`

**Interfaces:**

- Consumes: Tasks 6, 7, 9.
- Produces routes: `POST /orders` (policy `auth`, permission `orders:create`, header `Idempotency-Key` required, else 400), `GET /orders?cursor&limit` (`orders:read`, `limit` default 20, max 100), `GET /orders/:id` (`orders:read`; another tenant's id → 404).
- Produces `encodeCursor({ createdAt, id }): string` and `decodeCursor(s: string): { createdAt; id }` (base64url JSON; throws `AppError("VALIDATION")` on any malformed input).
- Create runs in one transaction: insert order, `enqueueOutbox({ type: "order.created" })`, `writeAudit({ action: "order.create" })`, `idempotency.complete`.

- [ ] **Step 1: Write the failing tests:** service unit tests with fake repository and fixed clock; `orders.int.test.ts`: `create returns 201 and matches the contract schema`, `list pages with a stable cursor`, `tampered cursor is a validation error`, `limit above 100 is rejected`; `orders.concurrency.int.test.ts`: `parallel same key creates one order` (10 parallel POSTs: one 201, others 201-replay or 409; exactly one row in `orders` and in `outbox`), `same key other body is 422`; `orders.idor.int.test.ts`: `other tenant's order is 404`, `other tenant's cursor yields only own rows`.
- [ ] **Step 2: Run** `make db-migrate && make test-integration`. Expected: FAIL.
- [ ] **Step 3: Implement.**
- [ ] **Step 4: Run.** Expected: PASS; `make db-check` shows no drift.
- [ ] **Step 5: Commit** `feat: add the orders example module`.

### Task 11: OpenAPI, Postman, coverage gates and CI

**Files:**

- Create: `template/scripts/gen-openapi.mjs`, `template/scripts/gen-postman.mjs`, `template/packages/contracts/openapi.json`, `template/postman/collections/<slug>/` in the Postman v3 format, one YAML file per request with saved examples, per spec sec 15 (both generated, committed, matched by `file_guard`'s `GENERATED` globs), `template/postman/environments/{local,staging,prod}.yaml` (placeholders only, user-owned), `tests/test_api_contract.py`
- Modify: `make/api.mk` (`api-docs`: regenerate both; `check-api-docs`: regenerate then `git diff --exit-code`, added to `check` when api), `template/vitest.config.ts.jinja` (v8 coverage thresholds 80% lines / 75% branches for `packages/core/src` and `apps/*/src/modules/**/*.service.ts`), `template/package.json.jinja` (`@vitest/coverage-v8`), `template/.github/workflows/_verify.yml` (`timeout-minutes: 30`; it already was, so no change), `template/README.md.jinja` and `template/CONTRIBUTING.md` (new targets, Docker needed for integration)
- Also changed in the build: `make/db.mk` (new `coverage` target, `ci: db-check coverage`), `copier.yml` (`_skip_if_exists` for `packages/contracts/openapi.json`, `postman/collections/**`, `postman/environments/*.yaml`), `template/.template-owned` (`apps/api/src/openapi-document.ts`), `template/.jscpd.json` (ignores the generated files), `apps/api/src/openapi-document.ts` and `plugins/openapi.ts` (new), `scripts/write-formatted.mjs` (new), `@fastify/swagger` in `apps/api/package.json.jinja`, the root `test` script (`vitest run --coverage` without postgres), `packages/tooling/vitest-integration.mjs` (20 s int-test timeout), and the repo skill `.claude/skills/regen-api-docs`

**Interfaces:**

- Consumes: `buildApp` with stub deps (no DB) to read the swagger document.
- Produces `pnpm exec node scripts/gen-openapi.mjs` → `packages/contracts/openapi.json` (stable key order, trailing newline) and `gen-postman.mjs` → the v3 YAML collection (per spec sec 15) with `{{baseUrl}}` and an `Idempotency-Key` pre-request example.

- [ ] **Step 1: Write the failing tests:** `tests/test_api_contract.py`: `test_openapi_committed_and_current` (integration: render full, `make setup`, `make check-api-docs` exits 0; edit a schema, it exits 1), `test_coverage_thresholds_configured`, `test_verify_timeout_fits_integration`.
- [ ] **Step 2: Run** `uv run pytest tests/test_api_contract.py`. Expected: FAIL.
- [ ] **Step 3: Implement.**
- [ ] **Step 4: Run** it plus `make test-integration` in the template repo. Expected: PASS for all four answer sets.
- [ ] **Step 5: Commit** `feat: generate openapi and postman and gate coverage`.

### Task 12: Skills `new-migration` and `remove-example`, and the guard glob gap

**Files:**

- Create: `template/.claude/skills/new-migration/SKILL.md`, `template/.claude/skills/remove-example/SKILL.md` (both conditional on postgres / api, via conditional folder names)
- Modify: `template/.template-owned`, `template/CLAUDE.md.jinja` (section 7 "When to read what"), `template/.claude/hooks/bash_guard.py`, `readonly_bash.py` and their table tests (TODO item: reader commands whose args contain `*`, `?`, `[` or `$` are asked, `cat .e*` denied)

**Interfaces:**

- `new-migration`: model-invocable; steps: `make db-new-migration NAME=`, write expand-only SQL, `make db-migrate`, `make db-types`, `make db-check`, never edit an applied file; names DATA-7.
- `remove-example`: `disable-model-invocation: true`; lists every `orders` file, the migration to add (a new `drop table` migration, never deleting the applied one), the contract, Postman and DOCS-MAP entries, then `make check` and `make test-integration`.

- [ ] **Step 1: Write the failing tests:** new rows in `test_bash_guard.py` and `test_readonly_bash.py` (`cat .e*` deny, `cat $F` ask, `cat src/*.ts` ask in readonly), and `make ai-lint` must see both skills (it fails on backticked paths that do not exist, so run it on `full` and `api-only`).
- [ ] **Step 2: Run** `make test-hooks && make ai-lint` in `.render/full`. Expected: FAIL.
- [ ] **Step 3: Implement.**
- [ ] **Step 4: Run.** Expected: PASS on `full`, `api-only`, `free`, `web-only`.
- [ ] **Step 5: Commit** `feat: add db skills and close the guard glob gap`.

### Task 13: Docs sweep, release `v0.3.0` (owner go-ahead for push and tag)

- [ ] **Step 1:** Run the `docs-sweep` agent with the changed file list; fix what it finds (README, CONTRIBUTING, generated `docs/`, `.claude/README.md`, roadmap notes, spec PROD-2).
- [ ] **Step 2:** `make lint && make test && make test-integration` in the template repo; record counts.
- [ ] **Step 3:** `CHANGELOG.md` (Unreleased), `docs/PROGRESS.md` entry, `docs/TODO.md` (P3 done, P4 now), Execution notes below.
- [ ] **Step 4:** Ask the owner, then push and open the PR; after merge and the owner's go-ahead, tag `v0.3.0` with the `tagging-a-release` skill.

## Execution notes (where the build differs from the text above)

- Pins: zod 4.6.7, uuid 14.0.3, @types/node 26.6.5, pino 10.4.0, undici 8.12.3, pg 8.23.1, @types/pg 8.23.1, dbmate 2.37.0, kysely 0.29.7, kysely-codegen 0.20.0, `postgres:18.6@sha256:edb0c08dc33befd0262ab3b5cf1c4f3f8cfd8b09e88c05b45adee29d6761ddb6`.
- The env file source is `template/{{'.env.example'}}.jinja`: `template/.gitignore` ignores `.env.*`, so Copier's dirty-tree draft commit would drop `.env.example.jinja`.
- Task 4: user-supplied URLs use manual redirects re-checked per hop (max 5), an undici Agent pinned to the vetted address, every IPv4-embedding IPv6 range blocked, and skip the circuit breaker.
- Task 5: the schema is dumped by `scripts/db-dump-schema.sh` (pg_dump inside the container); make db targets read env through `scripts/db-env.mjs` (shell and make vars > `.env` > `.env.example`, no shell eval); `db-check` diffs against `HEAD`.
- Task 6: `withTransaction` joins an open transaction; `createDatabase` requires `onPoolError`; `schema.gen.ts` is project-owned (`_skip_if_exists`); `test-integration` runs with `APP_ENV=test`.
- More pins: fastify 5.12.7, fastify-type-provider-zod 7.0.0, @fastify/helmet 13.2.0, @fastify/cors 11.3.1, @fastify/rate-limit 11.2.1, tsx 4.23.15, @fastify/swagger 9.9.2, @vitest/coverage-v8 5.0.5.
- Task 7: idempotency `complete(key, scope, { status, body }, trx)` takes an object (max-params 4) and only closes an open key; new `release(key, scope)` deletes a key still in progress so a failed request does not lock it for 24 h; `db/columns.ts` stores a non-UUID request id as null.
- Task 8: `buildApp` takes `sessions` (a `SessionResolver` type in `auth/session.ts`), and the session is resolved once per request after the rate limit, skipping health probes; test-only `POST /__test/echo` exists when `APP_ENV=test`; shutdown exits 1 when requests outlast the 10 s grace; `workspace-source` export condition; rate limit per IP with `trustProxy` off (behind a proxy is in `docs/TODO.md`).
- Task 8 fix round: `docs/CODING-STANDARD.md` became `.jinja` so a web-only render cites no postgres-only paths (its `make check` failed at `check-docs` since Task 7).
- Task 9: `Permission` is `${string}:${string}` and each module declares its own; health routes are `public` with 600/min; `__test/*` and CORS `OPTIONS *` routes have `ROUTE_ALLOWLIST` entries; `permit` runs before a route's own preHandlers; `auth/policy.ts`, `permit.ts`, `tenant.ts` and the route-coverage test are template-owned, `session.ts` and `route-allowlist.ts` project-owned.
- Task 10: the orders migration, `db/schema.sql` and `schema.gen.ts` include orders only with the api; idempotency scope is `POST /orders <tenantId>`; in progress is 409, another body 422, a replay returns the stored response; the cursor is base64url JSON checked by zod.
- Task 11: Postman follows spec section 15 (v3 YAML, one file per request, `postman/environments/`) from an own deterministic converter, not `openapi-to-postmanv2` and v2.1 JSON; generator scripts and generated files render only with the api, and `openapi.json` and the collection are project-owned; coverage is gated in `make coverage` (unit + integration, run by `make ci` when postgres); repo skill `regen-api-docs`.
- Task 11 also: `make api-docs` runs `scripts/gen-openapi.mjs` through the api package's tsx (`pnpm --dir apps/api exec tsx --conditions=workspace-source`), and integration tests get one `testTimeout` of 20_000 ms.
- Task 12: `readonly_bash` denies `cat src/*.ts` (the plan said ask): read-only agents must name files; `bash_guard` denies a secret name anywhere after `grep`/`rg`/`awk`/`sed`, the pattern included (escape the dot to search for the name), secret names match in any letter case and through wildcards, braces and backslashes, and a brace pattern past the expansion cap counts as a secret; `file_guard` also covers `Grep` and `Glob`, paths outside the project and symlinks.
- Task 12 known limit: Claude Code's `Glob` and `Grep` may still reach dotfiles through a bare `*` or a Grep over the project root (the tool's hidden-file rules); `file_guard` only judges the names it is given (in `docs/TODO.md`).
- Final review fixes: core config refuses `AUTH_DEV_SESSIONS` unless `APP_ENV` is `local` or `test` (the plan's Review Focus 5 said prod only; staging is a public host); the DB pool gets a 5 s `connectionTimeoutMillis` and a 15 s server-side `statement_timeout` (PROD-3), callers can override both; the remaining deferred minors are in `docs/TODO.md`.
