# TODO

Open work only. Finished items move to `docs/PROGRESS.md`. Roadmap: `docs/superpowers/plans/2026-10-26-roadmap.md`.

## Now

- [ ] P5 Docker and supply chain (`v0.5.0`)

## Next

- [ ] P3/P5: rate limit counts per client IP with Fastify `trustProxy` off; behind a reverse proxy all clients share one bucket (needs a `TRUST_PROXY` config key); the web's `POST /client-errors` per-client limiter (30 a minute) keys on the last `X-Forwarded-For` address, which a client can set when no trusted proxy sits in front, so it needs the same key; its global cap (120 well-formed reports a minute across all clients, charged after the per-client check) is per process, and a client that spoofs the header can rotate keys and still fill it
- [ ] P3/P5: `bash_guard` cannot see files a command reaches without naming them: `grep -r x .` (also reads `.env`) and `find . | xargs cat`; decide whether recursive grep without `--exclude=.env*` should ask
- [ ] P3/P5: more `bash_guard` reader gaps (`readonly_bash` denies them): a redirect before the command (`< .env cat`), `diff`, `cut`, `wc`, `paste`, `tr a b < .env`, `dd if=.env`, `git grep x -- .env`, `find -exec cat`, `mv .env n && cat n`; and `cat ".e"*` only asks (quoting hides the prefix) where `cat .e*` denies
- [ ] P3: known limit: Claude Code's `Glob` and `Grep` may reach dotfiles through a bare `*` or a Grep over the project root (depends on the tool's hidden-file and ignore rules); `file_guard` only judges the names it is given
- [ ] P3 (owner decision): `remove-example` leaves the template-owned `docs/CODING-STANDARD.md` and `.claude/rules/api.md` citing orders files, and `copier update` brings them back together with the skill itself and its lines in `CLAUDE.md` and `.claude/README.md`; decide an upstream fix (for example a copier answer that drops the example and its citations)
- [ ] Unplanned enforcers marked `(planned)` in the generated `docs/CODING-STANDARD.md`: SEC-3 raw-SQL lint ban, SEC-6 webhook example and tests, DATA-3 route policy requiring `Idempotency-Key`, DATA-4 float-money lint, EFF-1 N+1 integration test; assign each to a plan (this line names no plan yet)
- [ ] P3/P5: more `bash_guard` gaps: interpreter reads (`python3 -c 'open(".env")'`, `node -e 'readFileSync(".env")'`) and `git show HEAD:.env` / `git show :.env` are allowed
- [ ] P5: the web Dockerfile and deploy must ship the private source-maps folder `apps/web/.sourcemaps` (never served) next to the build, build `packages/core` before `next build`, and set `APP_ENV` (the reporter reads only `APP_ENV`, `APP_VERSION`, `GIT_SHA` and `LOG_LEVEL`; a bad key takes its default with a warning, and a missing `APP_ENV` is labeled `local`)
- [ ] P5: the migrator image or target must run `scripts/boss-migrate.mjs` (after dbmate, as `make db-migrate` does), or the worker cannot start: it runs pg-boss with `migrate: false`
- [ ] P6: the web image bakes in `NEXT_PUBLIC_API_URL` at build time (`_image.yml` passes none, so the Dockerfile default `http://localhost:3000` is used), which conflicts with promoting one digest by retag from staging to production; decide per-environment API URLs at runtime or same-origin
- [ ] P6: `_image.yml` uploads artifacts named `digest-<target>`, so a caller that invokes it twice in one run collides on the names; add a caller-unique suffix before plan 6 calls it more than once

### Plan 3 deferred minors

Found in the plan 3 task reviews and the final review; none blocks a generated project today.

- [ ] Logger: redact paths (`*.password` and the rest) cover one level only, so `err.*.password` is effectively dead
- [ ] Logger: `{ err: undefined }` logs `errorCode` INTERNAL; a runtime `logger.level = "debug"` is not refused in prod
- [ ] Logger: the `FRAME` regex skips stack paths with spaces; no test runs from a sub-package cwd, and the cwd fallback without `pnpm-workspace.yaml` is undocumented (matters for the plan 5 Dockerfile)
- [ ] Config: the prod placeholder check is a substring match on every key; `check-env-example` misses duplicate keys and `export FOO=`
- [ ] Config: an empty shell variable overrides the file value in `db-env.mjs`; the Date ban misses `globalThis.Date`; `no-restricted-syntax: off` in the test and clock overrides would also drop later bans that use that rule
- [ ] DATA-5: `outbox.created_at` and `audit_log.created_at` default to the DB's `now()`, so the injected clock does not reach them; pass `clock.now()` or note the exception in DATA-5
- [ ] HTTP client: 408 and 429 count as breaker success; the backoff sleep ignores the caller's abort signal
- [ ] HTTP client: a malformed `Location` throws a raw TypeError (500, not VALIDATION); 307/308 reuse a one-shot stream body
- [ ] HTTP client: the npm undici 8.12.3 Agent is handed to Node's bundled fetch; a custom `fetchImpl` or `dispatcher` silently disables DNS pinning (say so in SEC-7)
- [ ] HTTP client: `2001:db8::/32` and other reserved IPv6 ranges are not blocked
- [ ] PROD-3: the fetch ban covers bare `fetch` in `apps/api` only, not `undici`'s `fetch`, `node:http(s)` or axios (the spec names axios); note the narrower scope in the CODING-STANDARD row until it lands
- [ ] DB: `db-dump-schema.sh` takes the DB name from the URL tail and always dumps the compose container (ignores URL host and port); `db/schema.sql` has a stray double blank line
- [ ] DB: the `forUpdate` generic rejects widened DB types; a `withRollback` rollback error masks the original error
- [ ] DB: the `*.int.test.ts` glob is repeated in two vitest presets
- [ ] DB: `docs/DOCS-MAP.md` maps `db/**` to `db/README.md`, so every migration PR must touch it or say "Docs: not needed"; narrow the row or say so in `db/README.md`
- [ ] Idempotency: the begin "keeps vanishing" throw is untested; the 24 h test compares a constant to itself
- [ ] Idempotency: `store.ts` puts the client's key and the scope (tenant id) into thrown `Error` messages that reach the logs; log the scope only or a hash of the key
- [ ] API: unmapped 4xx (405, 415) become 400 VALIDATION; body validation runs before `permit`, so an anonymous bad body is 400, not 401
- [ ] API: 400, 413 and parse-error log lines lack `userId`/`tenantId` (the session resolves in a preHandler; say so in `docs/api.md`)
- [ ] API: the 5xx `status` and the 404 `request rejected` lines have no direct test; the 429 test depends on the 300/min count
- [ ] API: a GET allowlist entry also covers a hand-declared HEAD; the layering lint has no dynamic `import()` check; the route-coverage test parses the `printRoutes` format
- [ ] API: `testing/test-app.ts` compiles into `dist`; the `forUpdate` parallel test flaked once at 5 s
- [ ] API and web: `ROUTE_ALLOWLIST` keeps the three `/__test/*` entries in every build, and the web's `test-only/throw` route and the layout-throw header (`x-test-throw-layout`) ship in every build too; all of them work whenever `APP_ENV=test`, and nothing refuses `APP_ENV=test` on a deployed host; add one line to `docs/api.md`
- [ ] API docs and CI: `exampleOf` ignores `$ref`/`anyOf`/`oneOf`/`allOf`; the OpenAPI document lists only success responses (no error envelope, no 4xx)
- [ ] API docs and CI: one blanket 20 s integration `testTimeout`; `make ci` runs the unit tests twice
- [ ] Guards: `cat .env\.example` is over-denied
- [ ] Ownership: `scripts/*.test.ts` fall under template-owned `scripts/**` but carry no header; add it or note the exemption in `.claude/README.md`
- [ ] Ownership: `.template-owned` lists paths that never render in some sets: web-only and worker-only list `apps/api/**` and `make/**` paths that never render there; web-only and api-only list `apps/worker/src/runtime/**`; api-only and worker-only list `apps/web/src/platform/**`, `apps/web/scripts/**` and `e2e/fixtures.ts`; so `file_guard` asks before creating a file on those paths

## Later

- [ ] P6 Release and deploy (`v0.6.0`), including the `release` skill and 🚀 DEPLOY notifications to `#<project>-deploy`
- [ ] Flaky test: `flow-guard` exited with git status 128 once in a test run; capture output next time
- [ ] Flaky test: prettier/eslint failed once in a test run and passed on rerun; capture output next time
- [ ] P7 GitHub setup, mirror, acceptance (`v0.9.0`)
- [ ] P8 Phase 2: DigitalOcean final check (`v1.0.0`)
