# TODO

Open work only. Finished items move to `docs/PROGRESS.md`. Roadmap: `docs/superpowers/plans/2026-10-26-roadmap.md`.

## Now

- [ ] Slim-down (v0.8.0, owner): all 9 tasks done on `feat/slim-down`; the PR merge and the `v0.8.0` tag wait for the owner. Release and deploy, Grype and the k6 load tests left the generated project; the `release-deploy` and `load-test` skills keep the rules. The `release-deploy` skill points at tag `v0.7.0` (the owner creates it; until then the code is on `main` at `0ff2d66`). The osv-scanner ignore for GHSA-g3hv-75wg-m249 expires on 2026-12-04: the owner approves it in the PR and renews or drops it by that date (new projects inherit it)
- [ ] Rebuild deploy as an opt-in Copier question in phase 2 (the real-GitHub checks listed under P7 below apply to that rebuilt flow, not to the template today)
- [ ] Auth plan (`v0.7.0`): done and on `main`; the `v0.7.0` tag waits for the owner. The v0.8.0 slim-down cut auth to email and password only
- [ ] Switch the upgrade test from commit `0ff2d66` to tag `v0.7.0` once the owner creates it: change `V0_7_REF` in `tests/test_upgrade.py` to `"v0.7.0"`. Creating the tag first breaks nothing, because `tag_at` in `tests/conftest.py` accepts a tag that already points at the ref
- [ ] P7 GitHub setup, mirror, acceptance (end of phase 1, `v0.9.0`), including the real-GitHub checks plan 6 deferred (roadmap, "Notes carried forward from plan 6"): `gh workflow run` dispatch and run id lookup, App-token ref moves under the rulesets, the annotated tag and `gh release create`, the GHCR retag keeping the digest (all of these belong to the flow phase 2 rebuilds), the cross-run download of `staging-digests-<sha>` and its expiry, and the real check-run name `verify / verify`
  - [ ] P7 Guards: `bash_guard` allows `gh api -X POST/PUT/DELETE` and `gh api --method PATCH` without asking (pre-existing, found in plan 6); so a write through `gh api` goes unasked, for example `gh api --method PATCH repos/<o>/<r>/git/refs/heads/main` moves `main` and a POST to a workflow's dispatches starts a workflow
  - [ ] P7 requirement (owner): GitHub setup is optional at `new-project` (it can be skipped) and runs later as one command (for example `make github-setup`); local development through `make build` and `make start` needs no GitHub; `make doctor` lists what is not set up yet
  - [ ] P7 input (owner): `new-project` audit from scratch (2026-11-04, plan 6 HEAD, quick mode, web+api, warm Docker cache): copier 11s, `make setup` 3s, first commit 15s, `make doctor` 3s, `make check` 58s, `make build` 50s, `make up` 14s, `make smoke` 18s; about 3 minutes in all. Friction points:
    - [ ] Quick mode still asks the visibility when the repo does not exist yet; default it to `private` (Enter)
    - [ ] Quick mode asks four questions (mode, owner, repo, components) plus visibility, and no GitHub plan any more; with GitHub setup optional, owner and visibility can move to `make github-setup`
    - [ ] Measure a cold run (no pnpm store, no Docker cache) on a clean machine; the warm run hides the download time
    - Fixed in plan 6 (found by this audit): the first commit failed (gitleaks flagged the fake keys in the masker tests; lint-staged counted eslint-ignored generated files as warnings), and `make build` before the first commit broke on `GIT_SHA=HEAD unknown`

## Next

- [ ] Drop or repurpose the `free` answer set: it now equals `full` (only `github_plan` differed), so template CI runs one duplicate integration job; removing it touches the CI matrix and about 10 test files
- [ ] Find the slow tests with `--durations=20`: `make test` still takes about 35 to 55 minutes with `-n auto`
- [ ] Web: `readCapped` in the `/client-errors` route has no try/catch around `reader.read()`, so a client abort gives a 500
- [ ] Api: when the after-commit heal in sign-up fails, sign-up returns 500 after the commit (it recovers on the next sign-in); document it and add a test
- [ ] P3/P5: `bash_guard` cannot see files a command reaches without naming them: `grep -r x .` (also reads `.env`) and `find . | xargs cat`; decide whether recursive grep without `--exclude=.env*` should ask; the same holds for `rg -uu`, `rg --hidden --no-ignore` and a search of `~` (reaches `~/.ssh`, `~/.aws`, `~/.config/gh/hosts.yml`), and `rg --type-add 'e:.env' -te` values are never checked
- [ ] P3/P5: more `bash_guard` reader gaps (`readonly_bash` denies them): a redirect before the command (`< .env cat`), `diff`, `cmp`, `cut`, `wc`, `paste`, `tr a b < .env`, `dd if=.env`, `git grep x -- .env`, `find -exec cat`, `mv .env n && cat n`; and `cat ".e"*` only asks (quoting hides the prefix) where `cat .e*` denies
- [ ] P3: known limit: Claude Code's `Glob` and `Grep` may reach dotfiles through a bare `*` or a Grep over the project root (depends on the tool's hidden-file and ignore rules); `file_guard` only judges the names it is given
- [ ] P3 (owner decision): `remove-example` leaves the template-owned `docs/CODING-STANDARD.md` and `.claude/rules/api.md` citing orders files, and `copier update` brings them back together with the skill itself and its lines in `CLAUDE.md` and `.claude/README.md`; decide an upstream fix (for example a copier answer that drops the example and its citations)
- [ ] Unplanned enforcers marked `(planned)` in the generated `docs/CODING-STANDARD.md`: SEC-3 raw-SQL lint ban, SEC-6 webhook example and tests, DATA-3 route policy requiring `Idempotency-Key`, DATA-4 float-money lint, EFF-1 N+1 integration test; assign each to a plan (this line names no plan yet)
- [ ] P3/P5: more `bash_guard` gaps: interpreter reads (`python3 -c 'open(".env")'`, `node -e 'readFileSync(".env")'`) and `git show HEAD:.env` / `git show :.env` are allowed
- [ ] P8 (server deploy): the deploy config must set `APP_ENV` (the web's logging route reads only `APP_ENV`, `APP_VERSION`, `GIT_SHA` and `LOG_LEVEL`; a bad key takes its default with a warning, and a missing `APP_ENV` is labeled `local`) and `TRUST_PROXY` per environment; set `APP_VERSION` at runtime (the image keeps the `package.json` version it was built with); add the server steps to the rebuilt release flow (the `release-deploy` skill lists what it had: deploy, smoke, record the deployed digests, notify); the images are `linux/amd64` only, so decide on multi-arch before an arm64 server; maybe record the deployed digest through the GitHub Deployments API

### Plan 3 deferred minors

Found in the plan 3 task reviews and the final review; none blocks a generated project today.

- [ ] Logger: redact paths (`*.password` and the rest) cover one level only, so `err.*.password` is effectively dead
- [ ] Logger: `{ err: undefined }` logs `errorCode` INTERNAL; a runtime `logger.level = "debug"` is not refused in prod
- [ ] Logger: the `FRAME` regex skips stack paths with spaces; no test runs from a sub-package cwd, and the cwd fallback without `pnpm-workspace.yaml` is undocumented (the images copy that file, so they resolve the repo root)
- [ ] Config: the prod placeholder check is a substring match on every key; `check-env-example` misses duplicate keys and `export FOO=`
- [ ] Config: an empty shell variable overrides the file value in `db-env.mjs`; the Date ban misses `globalThis.Date`; `no-restricted-syntax: off` in the test and clock overrides would also drop later bans that use that rule
- [ ] DATA-5: `outbox.created_at` and `audit_log.created_at` default to the DB's `now()`, so the injected clock does not reach them; pass `clock.now()` or note the exception in DATA-5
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
- [ ] API: `ROUTE_ALLOWLIST` keeps the three `/__test/*` entries in every build, and they work whenever `APP_ENV=test`, and nothing refuses `APP_ENV=test` on a deployed host; add one line to `docs/api.md`
- [ ] API docs and CI: `exampleOf` ignores `$ref`/`anyOf`/`oneOf`/`allOf`; the OpenAPI document lists only success responses (no error envelope, no 4xx)
- [ ] API docs and CI: one blanket 20 s integration `testTimeout`; `make ci` runs the unit tests twice
- [ ] Guards: `cat .env\.example` is over-denied
- [ ] Ownership: `scripts/*.test.ts` fall under template-owned `scripts/**` but carry no header; add it or note the exemption in `.claude/README.md`
- [ ] Ownership: `.template-owned` lists paths that never render in some sets: web-only and worker-only list `apps/api/**` and `make/**` paths that never render there; web-only and api-only list `apps/worker/src/runtime/**` and `apps/worker/src/healthcheck.ts`; api-only and worker-only list `apps/web/src/platform/**`, `apps/web/src/app/health/**` and `e2e/fixtures.ts`; so `file_guard` asks before creating a file on those paths

### Plan 5 deferred minors

Found in the plan 5 task reviews; none blocks a generated project today.

- [ ] Docker: the deps-stage manifest `find` is untested on a real project tree; `.npmrc` and `patches/` do not reach the deps stage; no test asserts the absence of `chown -R`
- [ ] Worker: the heartbeat stops first during shutdown, so it goes stale during a drain longer than 30 s (consider stopping it last); the `heartbeat.ts` mention is asserted only in the README
- [ ] Smoke: `imageConfig` says "run make build first" for any `docker inspect` failure
- [ ] osv-scanner: the dbmate license overrides apply to every version (registry-dependent); SPDX `WITH` expressions fail closed and need an override; `make audit` needs network (deps.dev)
- [ ] gitleaks: the checksum comes from the same release as the binary, so it proves integrity, not authenticity (plan 5 decision 10)
- [ ] Guards: `readonly_bash` `TARGETS` lacks `audit`
- [ ] Guards: push routing can still be changed without a prompt through `git config include.path` or `--edit`, `GIT_CONFIG_COUNT`/`GIT_CONFIG_KEY_n` env vars or a direct `.git/config` edit; settings also over-ask on every `git -c` and on reads of `remote.*` config
- [ ] TRUST_PROXY: `trustProxyHops` is untested for 2 or more hops; `app.int.test.ts` is near the 300-line lint cap, so the next api integration test must split it

## Later

- [ ] Auth: SSO as a Better Auth plugin (owner, 2026-11-04); passkeys and 2FA after it
- [ ] Auth: add mail back (email verification and password reset, sent through the outbox and the worker so a failed send retries) before going live; invitations are accepted without email verification today (Ruling T1-inv: the invite id is the bearer secret)
- [ ] Auth: web server-side page gating (it needs `AUTH_COOKIE_DOMAIN` so the web server sees the session cookie); today the account page checks in the browser
- [ ] Auth: audit a member leaving an organization and an organization being deleted (outside decision 16 of the auth plan)
- [ ] Auth: split the config so the worker does not need `AUTH_SECRET` (every process that loads the config needs it today)
- [ ] Auth: CSRF hardening for unsafe methods on cookie sessions, refusing a foreign `Origin` on the app's own routes (not exploitable today: JSON bodies and the `Idempotency-Key` header force a preflight)
- [ ] Auth: move `AuthProvider` and the session refresh into the root layout without making a TSX file `.jinja` (a conditional file pair), so the cookie is renewed on every page (Ruling 14)
- [ ] Auth: prune `auth."rateLimit"` rows with a periodic job (database rate-limit storage keeps one row per IP and path)
- [ ] Auth: audit rate-limited sign-ins (429) and stop counting malformed bodies as `sign_in_failed` (DATA-8 brute-force visibility)
- [ ] Auth tests: share the `post` wrapper and `AuthRows` type
- [ ] Flaky test: web `client-errors/route.test.ts` times out at 5 s under coverage on a slow host, and the late log line spills into the next test (seen once in `test_web_only_upgrades_to_full`, passed on rerun)
- [ ] Soft delete: a retention job under the migrator role that purges rows deleted long ago (the app role cannot hard-delete)
- [ ] P8 Server deploy (phase 2, `v0.10.0` proposed): `deploy/`, compose policy, `infra` pinned tag, throwaway-server test, rollback, scan-deployed, restore-drill, 🚀 DEPLOY Discord notify, `make logs`, runbooks
- [ ] P9 DigitalOcean final check (phase 2, `v1.0.0`)
- [ ] Future plans in the roadmap's "Later" section: edge mode and multi-language
- [ ] After phase 1 and 2 (owner): split repos (`repo_layout: monorepo | split`; a Next.js frontend repo and a TypeScript or Python/FastAPI backend repo; the backend's committed OpenAPI file is the contract, and the frontend repo still gets `PUBLIC_API_URL`, the CSP `connect-src` and a generated client) and language per component (Python first). Until then the focus is the TypeScript monorepo
- [ ] Flaky test: prettier/eslint failed once in a test run and passed on rerun; capture output next time
