# TODO

Open work only. Finished items move to `docs/PROGRESS.md`. Roadmap: `docs/superpowers/plans/2026-10-26-roadmap.md`.

## Now

- [ ] Auth plan (`v0.7.0`): all 12 tasks done, PR #16 open; merge and the `v0.7.0` tag wait for the owner, plus the manual checks in the PR (real Google sign-in, real SMTP in staging)
- [ ] P7 GitHub setup, mirror, acceptance (end of phase 1, `v0.9.0`), including the real-GitHub checks plan 6 deferred (roadmap, "Notes carried forward from plan 6"): `gh workflow run` dispatch and run id lookup, App-token ref moves under the rulesets, the annotated tag and `gh release create`, the GHCR retag keeping the digest, the cross-run download of `staging-digests-<sha>` and its expiry, and the real check-run name `verify / verify`
  - [ ] P7 Guards: `bash_guard` allows `gh api -X POST/PUT/DELETE` and `gh api --method PATCH` without asking (pre-existing, found in plan 6); this bypasses the deploy ask, for example `gh api --method PATCH repos/<o>/<r>/git/refs/heads/main` moves `main` and a POST to a workflow's dispatches starts a release
  - [ ] P7 requirement (owner): GitHub setup is optional at `new-project` (it can be skipped) and runs later as one command (for example `make github-setup`); local development through `make build` and `make start` needs no GitHub; `make doctor` lists what is not set up yet
  - [ ] P7 input (owner): `new-project` audit from scratch (2026-11-04, plan 6 HEAD, quick mode, web+api, warm Docker cache): copier 11s, `make setup` 3s, first commit 15s, `make doctor` 3s, `make check` 58s, `make build` 50s, `make up` 14s, `make smoke` 18s; about 3 minutes in all. Friction points:
    - [ ] Plan detection prints nothing for a personal account (`gh api user --jq .plan.name` is empty without the `user` scope), so quick mode asks for the plan; fall back to `free` with a note, or detect it another way
    - [ ] Quick mode still asks the visibility when the repo does not exist yet; default it to `private` (Enter)
    - [ ] Quick mode asks five questions (mode, owner, repo, components, plan) plus visibility; with GitHub setup optional, owner, plan and visibility can move to `make github-setup`
    - [ ] Measure a cold run (no pnpm store, no Docker cache) on a clean machine; the warm run hides the download time
    - Fixed in plan 6 (found by this audit): the first commit failed (gitleaks flagged the fake keys in the masker tests; lint-staged counted eslint-ignored generated files as warnings), and `make build` before the first commit broke on `GIT_SHA=HEAD unknown`

## Next

- [ ] Slim-down plan in progress (`docs/superpowers/plans/2026-11-06-plan-slim-down.md`, branch `feat/slim-down`, v0.8.0); it replaces this older tidy note: fewer files in the generated root, with self-explanatory folder names (scanner configs `.gitleaks.toml`, `.grype.yaml`, `osv-scanner.toml`, `.jscpd.json` into one folder; small JS configs such as prettier, lint-staged and commitlint into `package.json` where the tool supports it; `postman/` under `docs/`); grype runs only on PRs into `main` and on release, never on every push or locally; run the template's pytest suite in parallel so `make test` stops taking over an hour
- [ ] P3/P5: the web's `POST /client-errors` global cap (120 well-formed reports a minute across all clients) is per process, so N web processes allow N times that; `TRUST_PROXY` (plan 5) now picks the per-client key
- [ ] P3/P5: `bash_guard` cannot see files a command reaches without naming them: `grep -r x .` (also reads `.env`) and `find . | xargs cat`; decide whether recursive grep without `--exclude=.env*` should ask; the same holds for `rg -uu`, `rg --hidden --no-ignore` and a search of `~` (reaches `~/.ssh`, `~/.aws`, `~/.config/gh/hosts.yml`), and `rg --type-add 'e:.env' -te` values are never checked
- [ ] P3/P5: more `bash_guard` reader gaps (`readonly_bash` denies them): a redirect before the command (`< .env cat`), `diff`, `cmp`, `cut`, `wc`, `paste`, `tr a b < .env`, `dd if=.env`, `git grep x -- .env`, `find -exec cat`, `mv .env n && cat n`; and `cat ".e"*` only asks (quoting hides the prefix) where `cat .e*` denies
- [ ] P3: known limit: Claude Code's `Glob` and `Grep` may reach dotfiles through a bare `*` or a Grep over the project root (depends on the tool's hidden-file and ignore rules); `file_guard` only judges the names it is given
- [ ] P3 (owner decision): `remove-example` leaves the template-owned `docs/CODING-STANDARD.md` and `.claude/rules/api.md` citing orders files, and `copier update` brings them back together with the skill itself and its lines in `CLAUDE.md` and `.claude/README.md`; decide an upstream fix (for example a copier answer that drops the example and its citations)
- [ ] Unplanned enforcers marked `(planned)` in the generated `docs/CODING-STANDARD.md`: SEC-3 raw-SQL lint ban, SEC-6 webhook example and tests, DATA-3 route policy requiring `Idempotency-Key`, DATA-4 float-money lint, EFF-1 N+1 integration test; assign each to a plan (this line names no plan yet)
- [ ] P3/P5: more `bash_guard` gaps: interpreter reads (`python3 -c 'open(".env")'`, `node -e 'readFileSync(".env")'`) and `git show HEAD:.env` / `git show :.env` are allowed
- [ ] P8 (server deploy): the deploy config must set `APP_ENV` (the reporter reads only `APP_ENV`, `APP_VERSION`, `GIT_SHA` and `LOG_LEVEL`; a bad key takes its default with a warning, and a missing `APP_ENV` is labeled `local`) and `TRUST_PROXY` per environment; set `APP_VERSION` at runtime (the image keeps the `package.json` version it was built with); add the server steps of `promote.yml` and `release.yml` (deploy, smoke, record the deployed digests, notify); the images are `linux/amd64` only, so decide on multi-arch before an arm64 server; maybe record the deployed digest through the GitHub Deployments API

### Plan 3 deferred minors

Found in the plan 3 task reviews and the final review; none blocks a generated project today.

- [ ] Logger: redact paths (`*.password` and the rest) cover one level only, so `err.*.password` is effectively dead
- [ ] Logger: `{ err: undefined }` logs `errorCode` INTERNAL; a runtime `logger.level = "debug"` is not refused in prod
- [ ] Logger: the `FRAME` regex skips stack paths with spaces; no test runs from a sub-package cwd, and the cwd fallback without `pnpm-workspace.yaml` is undocumented (the images copy that file, so they resolve the repo root)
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
- [ ] Ownership: `.template-owned` lists paths that never render in some sets: web-only and worker-only list `apps/api/**` and `make/**` paths that never render there; web-only and api-only list `apps/worker/src/runtime/**` and `apps/worker/src/healthcheck.ts`; api-only and worker-only list `apps/web/src/platform/**`, `apps/web/src/app/health/**`, `apps/web/scripts/**` and `e2e/fixtures.ts`; so `file_guard` asks before creating a file on those paths

### Plan 5 deferred minors

Found in the plan 5 task reviews; none blocks a generated project today.

- [ ] P7: the Grype registry auth and the digest merge in `_image.yml` need a real GitHub run (sandbox repo)
- [ ] Owner decision: `ghcr-cleanup.yml` never deletes untagged versions (attestation and platform children), so they pile up
- [ ] Template CI does not exercise `eol.yml` or `ghcr-cleanup.yml` beyond the render tests
- [ ] Docker: the deps-stage manifest `find` is untested on a real project tree; `.npmrc` and `patches/` do not reach the deps stage; no test asserts the absence of `chown -R`
- [ ] Worker: the heartbeat stops first during shutdown, so it goes stale during a drain longer than 30 s (consider stopping it last); the `heartbeat.ts` mention is asserted only in the README
- [ ] Smoke: `imageConfig` says "run make build first" for any `docker inspect` failure
- [ ] Renovate: the Renovate action's image is pinned by tag, not digest; `actions/create-github-app-token` v3 deprecates `app-id` (rename the secret to the client id); GHCR images may lack release timestamps under `minimumReleaseAge` (watch the first real run)
- [ ] osv-scanner: the dbmate license overrides apply to every version (registry-dependent); SPDX `WITH` expressions fail closed and need an override; `make audit` needs network (deps.dev); `compareVersions` treats a non-semver version (`v` prefix) as 0 and fails open (npm only, low risk); the `judgeOsv` doc comment is incomplete
- [ ] gitleaks: the checksum comes from the same release as the binary, so it proves integrity, not authenticity (plan 5 decision 10)
- [ ] Guards: `readonly_bash` `TARGETS` lacks `check-grype-ignores` and `audit`
- [ ] Guards: push routing can still be changed without a prompt through `git config include.path` or `--edit`, `GIT_CONFIG_COUNT`/`GIT_CONFIG_KEY_n` env vars or a direct `.git/config` edit; settings also over-ask on every `git -c` and on reads of `remote.*` config
- [ ] TRUST_PROXY: no route test proves a valid value reaches `handleClientError`; `trustProxyHops` is untested for 2 or more hops; `app.int.test.ts` is near the 300-line lint cap, so the next api integration test must split it

## Later

- [ ] Auth: SSO as a Better Auth plugin (owner, 2026-11-04); passkeys and 2FA after it
- [ ] Auth: send auth mail through the outbox and the worker, so a failed send retries (today it is sent in the background and a failure is only logged as `MAIL_FAILED`)
- [ ] Auth: web server-side page gating (it needs `AUTH_COOKIE_DOMAIN` so the web server sees the session cookie); today the account page checks in the browser
- [ ] Auth: an explicit "link Google" action for a signed-in user (implicit linking is off on purpose)
- [ ] Auth: audit a member leaving an organization and an organization being deleted (outside decision 16 of the auth plan)
- [ ] Auth: split the config so the worker does not need `AUTH_SECRET` (every process that loads the config needs it today)
- [ ] Auth: CSRF hardening for unsafe methods on cookie sessions, refusing a foreign `Origin` on the app's own routes (not exploitable today: JSON bodies and the `Idempotency-Key` header force a preflight)
- [ ] Auth: move `AuthProvider` and the session refresh into the root layout without making a TSX file `.jinja` (a conditional file pair), so the cookie is renewed on every page (Ruling 14)
- [ ] Auth: quote the organization and inviter names in the invitation mail, since both are user-chosen text placed next to a link
- [ ] Auth: prune `auth."rateLimit"` rows with a periodic job (database rate-limit storage keeps one row per IP and path)
- [ ] Auth: audit rate-limited sign-ins (429) and stop counting malformed bodies as `sign_in_failed` (DATA-8 brute-force visibility)
- [ ] Auth tests: drop the sleeps in `settle()`, share the `post` wrapper and `AuthRows` type, and read the Mailpit ports from env in e2e
- [ ] Grype: bump the Node base digest once an image with `apt` 3.0.4 ships and drop the CVE-2026-109518 ignore from `template/.grype.yaml` before it expires on 2026-11-12 (integration tests fail after that date)
- [ ] Flaky test: web `client-errors/route.test.ts` times out at 5 s under coverage on a slow host, and the late log line spills into the next test (seen once in `test_web_only_upgrades_to_full`, passed on rerun)
- [ ] Soft delete: a retention job under the migrator role that purges rows deleted long ago (the app role cannot hard-delete)
- [ ] P8 Server deploy (phase 2, `v0.10.0` proposed): `deploy/`, compose policy, `infra` pinned tag, throwaway-server test, rollback, scan-deployed, restore-drill, 🚀 DEPLOY Discord notify, `make logs`, runbooks
- [ ] P9 DigitalOcean final check (phase 2, `v1.0.0`)
- [ ] Future plans in the roadmap's "Later" section: edge mode and multi-language
- [ ] After phase 1 and 2 (owner): split repos (`repo_layout: monorepo | split`; a Next.js frontend repo and a TypeScript or Python/FastAPI backend repo; the backend's committed OpenAPI file is the contract, and the frontend repo still gets `PUBLIC_API_URL`, the CSP `connect-src` and a generated client) and language per component (Python first). Until then the focus is the TypeScript monorepo
- [ ] Flaky test: `flow-guard` exited with git status 128 once in a test run; capture output next time
- [ ] Flaky test: prettier/eslint failed once in a test run and passed on rerun; capture output next time
