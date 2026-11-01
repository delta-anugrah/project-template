# Project template plan 4: Worker, web, e2e Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Generated repos with `worker` get a Postgres-backed job runner with the outbox relay, and repos with `web` get a Next.js app with safe error pages, i18n, a typed API client, a frontend error reporter and Playwright e2e tests; k6 scripts and the web-only to full upgrade path ship too.

**Architecture:** `apps/worker` and `apps/web` render only when chosen and reuse `packages/core`, which stays free of Next and pg-boss imports. Jobs run on pg-boss; its schema is installed by the migrator role, never by the app role. The frontend reporter posts to a Next route handler in `apps/web`, so it works in web-only projects too.

**Tech Stack:** Node 26.12.1, pg-boss 12.38.0, Next 16.4.3, React 19.3.1, Tailwind 4.3.3, shadcn/ui (`class-variance-authority` 0.7.1, `clsx` 2.1.1, `tailwind-merge` 3.7.0), `next-intl` 4.14.9, `openapi-fetch` 0.17.0, `openapi-typescript` 7.13.0, `source-map-js` 1.2.2, `@playwright/test` 1.64.1, `@axe-core/playwright` 4.14.0, k6. Versions were read from npm on 2026-11-01; each must pass `minimumReleaseAge` when installed.

**Spec:** `docs/superpowers/specs/2026-10-26-project-template-design.md` sections 6.1, 6.3 and 8. Roadmap: `docs/superpowers/plans/2026-10-26-roadmap.md` row 4, the logging split and the alerts list.

## Global Constraints

Everything in the Global Constraints of plans 1 to 3 applies unchanged, including `CLAUDE.md` section 4 of this repo (English only; bash 3.2 and make 3.81; exact pins; workflow policy; `{% raw %}` around `${{ }}` in `.jinja`; TSX/JSX never `.jinja`; the `managed by project-template` header; one-line comments; a render test with every template change).

Added by this plan:

- **Conditional rendering:** `apps/worker/` only when `'worker' in components`; `apps/web/`, `e2e/` and `make/web.mk` only when `'web' in components`. `tests/load/` only when `'api' in components`.
- **Ownership:** `apps/*` is project-owned (spec 4). Template-owned exceptions, listed in `.template-owned` with the header: `apps/worker/src/runtime/**`, `apps/web/src/platform/**`, `e2e/fixtures.ts`.
- **Env keys:** new keys go in `coreEnvSchema` groups in `schema.ts.jinja`, conditional on the component, and in `.env.example`.
- **Log source:** the worker logs `source=worker`; the reporter logs `source=frontend`, with the plan 3 fields unchanged.
- **Request ID (PROD-2):** the outbox row's `request_id` travels in the job payload and is restored into the request context while a job runs.
- **A web `error.tsx` never renders `error.message`** (spec 6.1). It shows a translated generic message plus the request ID or Next's digest.
- **CSP:** nonce-based, set in the Next proxy (`src/proxy.ts`, Next 16's middleware); no `unsafe-inline` for scripts in production.
- **e2e rules (spec 8):** production build, desktop and mobile, page guard, outbound requests blocked, no fixed sleeps, trace kept on failure, axe on key pages.
- **No skips:** `.only`, `.skip` and `--passWithNoTests` stay banned in Playwright too (`forbidOnly`, lint).

## Decisions (the builder's, spec 19; the owner can overrule at plan review)

1. **Queue: pg-boss.** Retries with backoff, dead-letter queues and graceful `stop()` are built in, and it is past 1.0, while graphile-worker is still 0.x.
2. **Dead letters:** spec 6.3 asks for a table, so exhausted jobs are moved by a dead-letter handler into a dbmate-managed `dead_letter_jobs` table (`id`, `queue`, `payload`, `error`, `request_id`, `failed_at`).
3. **pg-boss schema:** installed by `make db-migrate` with `MIGRATOR_DATABASE_URL` after dbmate, then `app` gets grants on schema `pgboss`. The worker starts pg-boss with `migrate: false`. Task 1 verifies pg-boss 12 can run this way; if it cannot, stop and ask the owner, because the fallback (app role owns the schema) weakens the DB role split.
4. **Reporter endpoint:** `POST /client-errors` as a Next route handler, not in `apps/api`, so web-only projects have it. Limits: 16 KiB body, 30 reports a minute per IP in memory (one process; plan 5 and the `TRUST_PROXY` TODO revisit it), emails and long digit runs scrubbed.
5. **Source maps:** `productionBrowserSourceMaps: true`, then a post-build script moves every `.next/static/**/*.map` to `apps/web/.sourcemaps/`, so they are never served. The proxy also returns 404 for `*.map`.
6. **`worker-only` answer set** joins template CI, which also closes the TODO item on an automated worker+postgres `make ci`.

## Review Focus

1. **A job crashes after publishing but before marking the outbox row, so the relay sends it twice.** Expected: consumers see the same event ID and dedupe. Test: `redelivered outbox event runs its handler once` (Task 2).
2. **Two workers run the relay at once.** Expected: each outbox row is enqueued once (`FOR UPDATE SKIP LOCKED`). Test: `parallel relays publish each row once` (Task 2).
3. **A reporter post with a huge body, a fake stack path such as `../../etc/passwd`, an email in the message, or log-breaking newlines.** Expected: 413 for size; the map lookup never leaves `.sourcemaps/`; PII is scrubbed; the JSON log line stays one line. Test: `reporter rejects hostile input` (Task 5).
4. **A server component throws an error whose message holds a canary.** Expected: the page shows only the generic text and digest, in production build. Test: `error page hides the canary` (Task 6).
5. **A locale file misses a key, or `default_locale` is `id` and a page falls back to raw keys.** Expected: the parity test fails, and e2e sees translated text. Tests: `every locale has the same keys` (Task 4), `home page shows translated text` (Task 6).

---

### Task 1: Worker runtime and pg-boss install

**Files:**
- Create: `template/apps/{% if 'worker' in components %}worker{% endif %}/package.json.jinja`, `tsconfig.json`, `src/main.ts.jinja`, `src/runtime/boss.ts`, `src/runtime/run-job.ts`
- Create: `template/scripts/{% if 'worker' in components %}boss-migrate.mjs{% endif %}`, migration `template/{% if database == 'postgres' %}db{% endif %}/migrations/20261101000000_dead_letter_jobs.sql`
- Create: `tests/answers/worker-only.yml`, `tests/test_worker_layout.py`
- Modify: `template/make/{% if database == 'postgres' %}db.mk{% endif %}`, `template/.template-owned`, `.github/workflows/template-ci.yml`, `tests/test_integration_ci.py`

**Interfaces:**
- Produces: `createBoss(config: AppConfig): PgBoss`; `defineJob<T>(def: { queue: string; schema: z.ZodType<T>; retryLimit?: number; handler: (data: T, ctx: JobContext) => Promise<void> }): JobDefinition<T>`; `runJob(def, raw, deps): Promise<void>`, which validates the payload, restores the request ID and logs one line per run; `startWorker(deps: { boss; db; logger; jobs: JobDefinition<unknown>[] }): Promise<{ stop(): Promise<void> }>`.
- Defaults: `retryLimit` 5, `retryBackoff` true, `retryDelay` 5 s; every queue has `deadLetter` set to `<queue>.dead`.

- [ ] **Step 1: Write failing render tests:** `test_worker_renders_only_when_chosen`, `test_worker_pins_pg_boss` (`"pg-boss": "12.38.0"`), `test_dead_letter_migration_exists_with_postgres`, `test_worker_only_set_has_no_web_or_api`.
- [ ] **Step 2: Run** `uv run pytest tests/test_worker_layout.py -v`. Expected: FAIL.
- [ ] **Step 3: Prove decision 3 by hand:** render `worker-only`, run `boss-migrate.mjs` with the migrator URL, then start pg-boss as `app` with `migrate: false`. Expected: it starts and can send and fetch a job. If not, stop and ask the owner.
- [ ] **Step 4: Implement** the files above; `make db-migrate` calls `boss-migrate.mjs` only when worker is rendered. Integration tests in `run-job.int.test.ts`: `runs a job with its request id in the logs`, `invalid payload goes to dead letter without retries`, `exhausted job lands in dead_letter_jobs`, `stop waits for the running job`.
- [ ] **Step 5: Run** `uv run pytest tests/test_worker_layout.py -v` and `make test-integration ANSWERS=worker-only`. Expected: PASS.
- [ ] **Step 6: Commit** `feat: add the worker runtime on pg-boss`.

### Task 2: Outbox relay

**Files:**
- Create: `template/apps/{% if 'worker' in components %}worker{% endif %}/src/runtime/outbox-relay.ts`, `outbox-relay.int.test.ts`
- Modify: `tests/test_worker_layout.py`

**Interfaces:**
- Consumes: `startWorker`, `outbox` table (`id`, `type`, `payload`, `request_id`, `created_at`, `published_at`; partial index on unpublished rows).
- Produces: `relayOutboxBatch(deps: { db; boss; clock; batchSize: number }): Promise<number>`, returning the rows published; `startOutboxRelay(deps & { intervalMs: number }): { stop(): Promise<void> }`. Defaults: batch 100, interval 1000 ms. The job key is the outbox `id` (pg-boss `singletonKey`), and the queue name is the event `type`.

- [ ] **Step 1: Write failing tests:** `publishes unpublished rows in created order`, `parallel relays publish each row once`, `redelivered outbox event runs its handler once`, `request id reaches the job`, `a broker failure leaves published_at empty`.
- [ ] **Step 2: Run** `make test-integration ANSWERS=worker-only`. Expected: FAIL.
- [ ] **Step 3: Implement** with `SELECT ... FOR UPDATE SKIP LOCKED` in one transaction that sends the job and sets `published_at` from the injected clock.
- [ ] **Step 4: Run** the same command, then `make test-integration ANSWERS=full`. Expected: PASS. Update SCALE-4 and PROD-2 in `CODING-STANDARD.md.jinja` (drop `planned: plan 4`, name these tests) and add the `apps/worker` row to `docs/DOCS-MAP.md.jinja`.
- [ ] **Step 5: Commit** `feat: add the outbox relay`.

### Task 3: Web app skeleton with safe errors and security headers

**Files:**
- Create under `template/apps/{% if 'web' in components %}web{% endif %}/`: `package.json.jinja`, `tsconfig.json`, `next.config.ts`, `postcss.config.mjs`, `components.json`, `src/app/layout.tsx`, `src/app/page.tsx`, `src/app/error.tsx`, `src/app/global-error.tsx`, `src/app/not-found.tsx`, `src/app/globals.css`, `src/components/ui/button.tsx`, `src/lib/utils.ts`, `src/platform/headers.ts`, `src/proxy.ts`
- Create: `template/make/{% if 'web' in components %}web.mk{% endif %}`, `tests/test_web_layout.py`
- Modify: `template/Makefile`, `template/package.json.jinja`, `packages/tooling` eslint config, `template/.template-owned`, `docs/DOCS-MAP.md.jinja`

**Interfaces:**
- Produces: `securityHeaders(nonce: string): Record<string, string>`, `make web-dev`, `make web-build`; `dev` also starts web when rendered.
- Next config pins: `poweredByHeader: false`, `productionBrowserSourceMaps: true`, `typescript.ignoreBuildErrors` absent.

- [ ] **Step 1: Write failing render tests:** `test_web_renders_only_when_chosen`, `test_web_never_ignores_build_errors`, `test_error_pages_never_read_error_message` (`error.message` absent from both error files), `test_tsx_files_are_not_jinja`, `test_server_modules_import_server_only`.
- [ ] **Step 2: Run** `uv run pytest tests/test_web_layout.py -v`. Expected: FAIL.
- [ ] **Step 3: Implement.** Unit tests: `csp holds the nonce and no unsafe-inline`, `sets the standard security headers`. The eslint config gets `react-hooks` 7.1.1 and bans `dangerouslySetInnerHTML` in `apps/web`.
- [ ] **Step 4: Run** `make test-integration ANSWERS=web-only`. Expected: PASS, including `next build`.
- [ ] **Step 5: Commit** `feat: add the next.js web app with safe error pages`.

### Task 4: i18n and the typed API client

**Files:**
- Create under `apps/web`: `src/i18n/request.ts.jinja`, `messages/en.json`, `messages/id.json`, `src/i18n/messages.test.ts`, `src/lib/api-client.ts` and `src/lib/api-error.ts` (both only with `api`)
- Create: `template/packages/{% if 'api' in components %}contracts{% endif %}/src/api-types.gen.ts`
- Modify: `template/make/{% if 'api' in components %}api.mk{% endif %}` (`api-docs` also runs `openapi-typescript`), `tests/test_web_layout.py`, `tests/test_api_contract.py`

**Interfaces:**
- Produces: `createApiClient(opts: { baseUrl: string; requestId?: string }): ApiClient`, from `openapi-fetch`; `errorMessageKey(code: ErrorCode): string`, which returns a key under `errors.*`. Every `ErrorCode` has a key in every locale.
- Env: `NEXT_PUBLIC_API_URL`, with api only.

- [ ] **Step 1: Write failing tests:** `every locale has the same keys`, `every error code has a message`, `unknown error code falls back to the generic key`, and render tests `test_default_locale_is_rendered`, `test_web_only_has_no_api_client`, `test_api_types_are_generated_and_guarded` (the path falls under `**/*.gen.ts`).
- [ ] **Step 2: Run** `uv run pytest tests/test_web_layout.py -v`. Expected: FAIL.
- [ ] **Step 3: Implement.** Use `next-intl` without locale routing; the locale comes from `default_locale`.
- [ ] **Step 4: Run** `make test-integration ANSWERS=full` and `ANSWERS=web-only`. Expected: PASS; `make check-api-docs` covers the new types.
- [ ] **Step 5: Commit** `feat: add i18n parity and the typed api client`.

### Task 5: Frontend error reporter

**Files:**
- Create under `apps/web`: `src/platform/report-client.ts`, `src/components/error-reporter.tsx`, `src/app/client-errors/route.ts`, `src/platform/report-server.ts`, `src/platform/map-stack.ts`, `scripts/move-source-maps.mjs`, and their tests
- Modify: `src/app/error.tsx`, `src/app/global-error.tsx`, `package.json.jinja`, `.gitignore`, `template/docs/CODING-STANDARD.md.jinja`

**Interfaces:**
- Consumes: `createLogger({ config, source: "frontend" })`.
- Produces: `reportClientError(input: { message: string; stack?: string; digest?: string }): void` (uses `sendBeacon`); `handleClientError(req: Request, deps: { logger; mapsDir: string; limiter: Limiter }): Promise<Response>` answering 204, 400, 413 or 429; `mapStack(stack: string, mapsDir: string): Promise<{ stack: string; at?: string }>`.
- Log line: `level=error`, `source=frontend`, `err.type`, `err.message`, `err.stack`, `err.at` as `<path from repo root>:<line>`; the Grafana labels stay as plan 3 named them.

- [ ] **Step 1: Write failing tests:** `reporter rejects hostile input` (413, bad JSON 400, 429 over the limit, a path outside `mapsDir` ignored, newlines escaped), `scrubs emails and long digit runs`, `maps a minified frame to source file and line`, `logs the plan 3 fields`, `missing map keeps the raw stack`; render test `test_source_maps_are_moved_after_build`.
- [ ] **Step 2: Run** `pnpm exec vitest run apps/web` in a rendered `web-only`. Expected: FAIL.
- [ ] **Step 3: Implement.** `window.onerror`, `unhandledrejection` and the error boundaries all call `reportClientError`. `next build` is followed by `move-source-maps.mjs`, which fails if a `.map` stays under `.next/static`.
- [ ] **Step 4: Run** `make test-integration ANSWERS=web-only`. Expected: PASS. Update PROD-1 and PROD-2 in `CODING-STANDARD.md.jinja`.
- [ ] **Step 5: Commit** `feat: add the frontend error reporter with private source maps`.

### Task 6: Playwright e2e

**Files:**
- Create: `template/{% if 'web' in components %}e2e{% endif %}/fixtures.ts`, `home.spec.ts`, `errors.spec.ts`, `security.spec.ts`, `orders.spec.ts.jinja` (with api), `template/playwright.config.ts` conditionally
- Create under `apps/web`: `src/app/test-only/throw/page.tsx`, always in the build; it answers 404 unless `APP_ENV=test`
- Create: `.github/workflows` change in `template/.github/workflows/` for the e2e job
- Modify: `template/make/{% if 'web' in components %}web.mk{% endif %}` (`e2e`), `tests/test_web_layout.py`, `tests/test_workflows.py`, `template/docs/CODING-STANDARD.md.jinja`

**Interfaces:**
- Produces: the `test` fixture from `e2e/fixtures.ts`, whose page guard fails on console errors and failed requests and aborts any request not on the app's or API's origin; `make e2e`.
- Config: projects `desktop` (Desktop Chrome) and `mobile` (Pixel 7); `forbidOnly: true`; `trace: "retain-on-failure"`; `webServer` runs the production build.

- [ ] **Step 1: Write failing tests:** render tests `test_e2e_renders_with_web`, `test_playwright_forbids_only`, `test_e2e_job_triggers` (`promote-staging`, nightly on `dev`, PRs touching `apps/web`); specs `home page shows translated text`, `key pages pass axe`, `error page hides the canary`, `reported error reaches the log with source frontend`, `security headers and csp are set`, `source maps are not served`, `test route is absent outside the test env`.
- [ ] **Step 2: Run** `uv run pytest tests/test_web_layout.py tests/test_workflows.py -v`. Expected: FAIL.
- [ ] **Step 3: Implement.** With api, `make e2e` starts compose Postgres and the API against a test DB under the plan 3 DB safety checks. Ban `waitForTimeout` by lint in `e2e/`.
- [ ] **Step 4: Run** `make e2e` in rendered `web-only` and `full`. Expected: every spec passes on both projects. Add a template CI step that installs Chromium and runs `make e2e` for `web-only` and `full`. Update SEC-5 and PROD-1.
- [ ] **Step 5: Commit** `feat: add playwright e2e with page guard and axe`.

### Task 7: k6 scripts and the component upgrade path

**Files:**
- Create: `template/{% if 'api' in components %}tests{% endif %}/load/orders.js`, `health.js`, `README.md`
- Create: `tests/test_upgrade.py`
- Modify: `template/make/{% if 'api' in components %}api.mk{% endif %}` (`load SCRIPT=`), `.claude/agents/qa-explorer` docs if its paths changed

**Interfaces:**
- Produces: `make load SCRIPT=<name> BASE_URL=<url>`, which refuses a missing `BASE_URL` and defaults to no production host.

- [ ] **Step 1: Write failing tests:** `test_load_refuses_without_base_url`, `test_k6_scripts_have_thresholds`, and integration `test_web_only_upgrades_to_full`: render `web-only` at a local tag, `copier update` with `components: [web, api, worker]` and `database: postgres`, then assert no `.rej` files and `make ci` passes. Include `test_update_keeps_project_extension_files`: edits to `project-schema.ts` and `project-codes.ts` survive.
- [ ] **Step 2: Run** `uv run pytest tests/test_upgrade.py -v`. Expected: FAIL.
- [ ] **Step 3: Implement.** Fix whatever the upgrade test exposes in the template.
- [ ] **Step 4: Run** `uv run pytest tests/test_upgrade.py -v`. Expected: PASS. k6 itself runs on demand only (spec 8).
- [ ] **Step 5: Commit** `feat: add k6 scripts and test the component upgrade path`.

### Task 8: Docs sweep, release `v0.4.0` (owner go-ahead for push and tag)

**Files:**
- Modify: `CHANGELOG.md`, `docs/PROGRESS.md`, `docs/TODO.md`, `docs/superpowers/plans/2026-10-26-roadmap.md`, `template/README.md.jinja`, `template/CLAUDE.md.jinja`

- [ ] **Step 1: Run** the `docs-sweep` agent over the branch diff and fix each finding.
- [ ] **Step 2: Run** `make lint`, `make test`, `make test-integration`. Expected: all pass; record the counts.
- [ ] **Step 3: Write** `v0.4.0` in `CHANGELOG.md`, the `docs/PROGRESS.md` entry, and move P5 to "Now" in `docs/TODO.md`.
- [ ] **Step 4: Ask the owner,** then push, open the PR (assignee `marcoabelz`, reviewer `supportusahaai`), and after approval squash-merge and tag `v0.4.0`.
