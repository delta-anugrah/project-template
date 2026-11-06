# Progress

Newest first. Each entry starts with `## YYYY-MM-DD · area · title (PR #n / tag)`, then Result / Tests / Needed from dev / Next, plus Decisions when one was made.

## 2026-11-06 · template · Tags v0.7.0 and v0.8.0 released (tags v0.7.0, v0.8.0)

**1. Result**
- Tags `v0.7.0` (0ff2d66, PR #16) and `v0.8.0` (a7af086, PR #17) with GitHub Releases, on `origin` and `personal`.
- The owner approved the expiring osv-scanner ignore for GHSA-g3hv-75wg-m249 (until 2026-12-04); its reason says so.
- The upgrade test now renders from tag `v0.7.0`; the `release-deploy` and `load-test` skills and the template README drop the "until the tag exists" wording; CHANGELOG headings carry the date.

**2. Tests**
- `uv run pytest tests/test_upgrade.py tests/test_docs.py tests/test_supply_chain.py tests/test_claude_layer.py -m "not integration"`: 142 passed. `make lint`: pass.

**3. Needed from dev**
- [ ] Renew or drop the GHSA-g3hv-75wg-m249 ignore by 2026-12-04.

**4. Next**
- P7 GitHub setup, mirror, acceptance (`v0.9.0`).

## 2026-11-06 · template · Slim-down done, v0.8.0 prepared (PR #17)

**1. Result**
- The generated project keeps only what a local-first project uses: release and deploy (workflows, scripts, `make/release.mk`, `cliff.toml`) moved into the `release-deploy` skill, Grype and the k6 load tests left (the `load-test` skill keeps how to add them back), six deploy questions left Copier, and `packages/core/src/http/` left.
- Better Auth is email and password only (no mail, Google, verify or reset, Mailpit); web error reporting is the error pages plus one `POST /client-errors` logging route.
- Checks use commitlint, zizmor and osv-scanner (any finding fails, expiring `[[IgnoredVulns]]` for GHSA-g3hv-75wg-m249 until 2026-12-04); tool configs moved to `.config/`, `.github/renovate.json` and `package.json`; `make test` runs in parallel (pytest-xdist).
- Files under `template/` (`git ls-files template`): 465 on origin/main, 354 on this branch (111 fewer).
- Docs: `CHANGELOG.md` (v0.8.0 with upgrade notes), spec (slim-down note and sections 4, 5, 6.6, 7, 8, 9, 11, 12, 13, 14, 15, 18), roadmap (new row and notes), `README.md`, `docs/TODO.md`, template `README.md`, `docs/DOCS-MAP.md` (rows for `package.json`, `commitlint.config.mjs`, gitleaks) and `.claude/rules/ci-cd.md`.

**2. Tests**
- `make lint`: pass. `make test`: 599 passed in 1:01:27 locally; template CI after the final fixes: see PR #17.
- `make test-integration ANSWERS=`: full 10 passed (15:40), free 1 passed (2:37), api-only 4 passed (3:38), web-only 5 passed (3:32), worker-only 4 passed (2:39), other 17 passed (14:30).
- Not run: template CI e2e (CI only), the real-GitHub checks (the release flow left the template).

**3. Needed from dev**
- [x] Approve the expiring osv-scanner ignore for GHSA-g3hv-75wg-m249 (approved 2026-11-06).
- [x] Create tags `v0.7.0` and `v0.8.0` (done 2026-11-06).

**4. Next**
- Final whole-branch review, then push and PR (assignee `marcoabelz`, reviewer `supportusahaai`).
- Phase 2: rebuild deploy as an opt-in Copier question.
- Follow-ups in `docs/TODO.md`: drop or repurpose the `free` set, find slow tests with `--durations=20`.

**Decisions**
- Owner (2026-11-06): the nine slim-down decisions in the plan. Calls: rulings R1 to R12 in the plan and P1 to P3, T1-inv, T3-osv, T4-free, T4-ci, T6-osv, T6-renovate and T6-merge in the ledger (CHANGELOG v0.7.0 stays as history, P2).

## 2026-11-05 · template · Auth plan done: login with Better Auth and soft delete, release prep for v0.7.0 (PR #16)

**1. Result**
- Auth plan tasks 1 to 11 are on `feat/plan-auth`: the `auth` setup question (`better-auth` or `none`, default `better-auth` with an api), Better Auth inside the api under `/auth/*` with its tables in the Postgres schema `auth`, email and password, Google (both keys or neither, no implicit linking), organizations as tenants, `betterAuthSessionResolver`, the project-owned `roles.ts`, the auth audit events, core's `Mailer` and Mailpit in compose, and the web pages (sign-in, sign-up, forgot and reset password, account) with an e2e spec.
- Soft delete for every postgres project: `notDeleted` and `softDeleteValues` in core, no `DELETE` for the app role on a table with `deleted_at` (rule DATA-9, an integration test over `information_schema`), and `DELETE /orders/:id` with `orders:delete`.
- Task 11 carries: `auth` in the quick-mode summary of `new-project`, `MIT-0` in the license allowlist instead of the nodemailer override, the duplicate Google key fix in `load.ts`, the shared `render` fixture in `tests/conftest.py`, and the ownership lines in `.template-owned`.
- Docs: `CHANGELOG.md` (v0.7.0 with upgrade notes), the spec (sections 2, 4, 5, 6.4 to 6.7, 7 and 12), the roadmap (Auth row done), `README.md`, `docs/TODO.md`, and in the template `docs/api.md` (Login with Better Auth, Soft delete), `docs/security.md`, `docs/CODING-STANDARD.md` (DATA-9, PROD-1 exception), `docs/REVIEW-CHECKLIST.md`, `docs/DOCS-MAP.md`, `README.md`, `CLAUDE.md`, `db/README.md`, the `db-reviewer` agent and the `remove-example` skill.

**2. Tests**
- `make test`: 684 passed, 7 failed on the first run (a table row typo, three backticked tokens the doc-link check read as paths, the security heading list); all fixed, the affected files rerun: 131 passed.
- After merging `main` (Context7, PR #14) into the branch: `uv run pytest tests/test_claude_layer.py tests/test_docs.py`: 73 passed.
- `make lint`, `make ai-lint` in full and api-only: pass. Not run: `make test-integration` (several sets, 12 minutes each), template CI e2e.

**3. Needed from dev**
- [ ] Review the 26 plan decisions and rulings 1 to 14 in the spec (marked "(call, auth plan)"); overrule any.
- [ ] Approve pushing the branch, the PR (assignee `marcoabelz`, reviewer `supportusahaai`), the squash merge and the `v0.7.0` tag.
- [ ] Decide the saved hook-guard patch (`~/Desktop/project-template-hooks-glob-filter.patch` on the owner's machine, taken out of this branch; ruling 15): it has two review findings to fix first.

**4. Next**
- Final review of the branch, then push and PR (Task 12).
- Plan 7: GitHub setup, mirror, acceptance (`v0.9.0`).
- Later items in `docs/TODO.md`: SSO plugin, mail through the outbox, web page gating, a retention job for soft-deleted rows.

**Decisions**
- Owner (2026-11-04): scope is Better Auth with email and password and Google; SSO, passkeys and 2FA come later as plugins. Soft delete joined the plan at the owner's request.
- Calls (decisions 2 to 26 of the plan and rulings 1 to 14), all written in the spec marked "(call, auth plan)": tenant is a Better Auth organization, tables in schema `auth`, no implicit Google linking, origin and CSRF checks forced on, `AUTH_BASE_URL` is an origin, the personal-organization heal is create-only, and `AuthProvider` lives in the `(auth)` route group.
- Call (ruling 6): `MIT-0` joins the license allowlist instead of an `osv-scanner.toml` override, which would not reach projects that add Better Auth later.
- Call (ruling 5): an existing project must answer `auth` before `make template-update --defaults`, because the default is `better-auth` with an api (CHANGELOG upgrade note).

## 2026-11-04 · template · Context7 MCP in generated repos (PR #14)

**1. Result**
- Generated repos ship `.mcp.json` with one server, Context7, enabled by name in `.claude/settings.json`; `CLAUDE.md` tells Claude to look library APIs up there for the pinned version instead of guessing.
- `make ai-lint` fails when `.mcp.json` is not exactly the Context7 server or `enabledMcpjsonServers` names anything else (`checkMcp`, `checkSettings`), and `.claude/settings.json` asks before an edit to `.mcp.json`.
- Docs: `README.md`, `CHANGELOG.md`, spec section 13 and the repo tree, template `.claude/README.md`, `CLAUDE.md`, `CONTRIBUTING.md`, `docs/DOCS-MAP.md`, `CODEOWNERS`.

**2. Tests**
- `uv run pytest tests/test_claude_layer.py tests/test_docs.py` (includes `test_context7_is_the_only_mcp_server` and the CODEOWNERS check), vitest `scripts/ai-lint.test.ts` in a rendered `full` (19 passed); full `make test` runs in template CI on the PR.

**3. Needed from dev**
- Nothing.

**4. Next**
- Plan 7.

**Decisions**
- Spec section 13 "no MCP servers by default" becomes "Context7 only" (owner, 2026-11-04).

## 2026-11-04 · template · Plan 6 done: release to GHCR, release prep for v0.6.0 (no PR yet)

**1. Result**
- Plan 6 tasks 1 to 9 are on `feat/plan-6-release-ghcr`: the web reads `PUBLIC_API_URL` at runtime, the release scripts (all scripts under `template/scripts` added in plan 6: `cli-tools.mjs`, `conventional.mjs`, `next-version.mjs`, `release-plan.mjs`, `approvals-check.mjs`, `ci-status.mjs`, `release-notes.mjs`, `github-release.mjs`, `workflow-run.mjs`, `deploy-staging.mjs`, `deploy-production.mjs`, `staging-digests.mjs`, `move-branch.mjs`, `retag-images.mjs`, `template-version.mjs`, `backmerge-needed.sh`), `make/release.mk` and `cliff.toml`. The final fix wave shares the git plumbing in `cli-tools.mjs`, makes `make release-notes` follow the release mode, and has `make deploy-production` refuse an empty release and name the `V=` that finishes an interrupted hotfix.
- `make deploy-staging` and `make deploy-production` through the new `promote.yml` and `release.yml` (App token for refs, tags and releases; digests retagged from the `staging-digests-<sha>` artifact; hotfix path builds fresh), `backmerge.yml`, `template-update.yml` and `make template-update`.
- The `release` skill, the `release-gate` checks and the `bash_guard`/`readonly_bash` rules for the deploy scripts.
- Docs: `CHANGELOG.md` (v0.6.0 with upgrade notes), the spec (sections 9, 10 and 11), the roadmap (row 6 done, notes for plan 7), `README.md`, `docs/TODO.md`, and the template's README (new Release section), CONTRIBUTING (branch flow and approvals), security, DOCS-MAP and `CLAUDE.md`.

**2. Tests**
- Per task: targeted pytest and vitest files plus one integration set each (full, free, web-only, other), all passing at their commits.
- Not run yet: the whole-branch `make test` and every integration set (they run once, after the docs sweep and the final review), template CI e2e, and every real-GitHub check (see Next).

**3. Needed from dev**
- [ ] Create the GitHub App secrets `RENOVATE_APP_ID` and `RENOVATE_APP_PRIVATE_KEY` on the sandbox repo (App with write on `contents`, `workflows` and `pull-requests`) for plan 7.
- [ ] Approve the squash merge and the `v0.6.0` tag.

**4. Next**
- Push, PR (assignee `marcoabelz`, reviewer `supportusahaai`), merge, tag `v0.6.0`.
- Plan 7: the real-GitHub checks listed in the roadmap's "Notes carried forward from plan 6".
- Plan 7: GitHub setup, mirror, acceptance.

**Decisions**
- Plan 6 decisions 1 to 22 (see the plan); those that change behaviour the spec describes are now in spec sections 9, 10 and 11 marked "(call, plan 6)".
- An approval counts only from an OWNER, MEMBER or COLLABORATOR review on the commit the PR merged with, and CI green only from the `github-actions` app (security findings S1 to S3 of task 3).
- `make deploy-production` dispatches `release.yml` on every plan in phase 1; the local Free-plan release (`scripts/release`) ships with the server deploy (plan 8).

## 2026-11-03 · template · Plan 5 done: Docker and supply chain, release prep for v0.5.0 (no PR yet)

**1. Result**
- Plan 5 tasks 1 to 9 are on `feat/plan-5-docker-supply-chain`: the multi-target `Dockerfile`, `make build/up/down/smoke/scan`, `make start` (the same as `make up`), `TRUST_PROXY` and `LISTEN_HOST`, web `/health` and the worker heartbeat, Renovate, the pnpm release-age policy, osv-scanner with the license allowlist, gitleaks in CI, the Grype gate with expiring ignores, `_image.yml`, `eol.yml`, `ghcr-cleanup.yml` and `docs/security.md`.
- Renames with one-version aliases: `format`, `check-format`, and `check-workflows` absorbing `lint-workflows`.
- Docs: `CHANGELOG.md` (v0.5.0 with upgrade notes), the spec (sections 5, 8, 9, 10, 11, 12, 13, 15, 16, 17 and a rewritten 18), the roadmap (plans 6 to 9, "Notes carried forward from plan 5", "Later"), `README.md`, `CLAUDE.md`, `docs/TODO.md`, and the template's README, CONTRIBUTING, security, DOCS-MAP, CODING-STANDARD, `db/README.md`, `.claude/settings.json`, the `ci-cd` rule and the `verify` skill; for task 9c also the template's `.claude/README.md`, `CLAUDE.md` and `docs/security.md` (section "Sharing output safely").
- Template CI integration timeout raised from 30 to 60 minutes for the image builds.
- Secret masking in the Claude layer (task 9c): `scripts/mask-secrets.mjs` and its pattern list `scripts/secret-patterns.json`, `make mask`, the `secret_notice` PostToolUse hook (after `Bash` and `Read`, same patterns), and three "Secrets" rules in the generated `CLAUDE.md`.
- Fewer prompts (task 9c): `package.json` edits no longer ask, and `git push [-u|--set-upstream] origin feat/<name>` or `fix/<name>` runs without a question; a push that starts like that but carries more (`feat/x main`, `feat/x:main`) or holds `$(...)`, backticks or `${...}` is denied, every other push still asks, and force pushes stay denied. Commands that change push routing (`git config` writes to `remote.*` or `url.*`, `git -c remote.*`, `git remote add`, `rename`, `set-url`) ask.

**2. Tests**
- `make lint`: pass.
- Task 9a: `make test-integration ANSWERS=full`: 10 passed (25 min 37 s on a loaded host).
- On 8265c62: `make test` 519 passed, 39 deselected; `make test-integration` api-only 4, free 1, full 10, web-only 5, worker-only 4, other 15 passed.
- After the final fix wave (1ad5124): `make test` 527 passed, 39 deselected.
- Not run: template CI e2e (Playwright) and the real-GitHub checks (GHCR push, a Renovate run); they need template CI or the plan 7 sandbox.

**3. Needed from dev**
- [ ] Approve pushing the branch, the PR (assignee `marcoabelz`, reviewer `supportusahaai`), the squash merge and the `v0.5.0` tag.

**4. Next**
- Push, PR, merge, tag `v0.5.0`.
- Plan 6: Release to GHCR (phase 1).

**Decisions**
- Owner (2026-11-03): phase 1 ends at an image in GHCR built through GitHub Actions; everything that touches a server is phase 2. Written into spec section 18 and the roadmap.
- Owner (2026-11-03): `make promote-staging` becomes `make deploy-staging` and `make release V=` becomes `make deploy-production` (suggests the next semver, `V=` optional). Both arrive in plan 6 and stop after the GHCR image, tag and GitHub Release in phase 1.
- Owner (2026-11-03): `make start` is the same as `make up` and runs in Docker (no host-run production mode); `fmt`/`fmt-check` renamed to `format`/`check-format`; `lint-workflows` merged into `check-workflows`; old names kept as aliases for one version.
- Owner (2026-11-03): every piece of sensitive information is masked: Claude shows a secret as its first 4 characters plus `****`, pipes output the user pastes back through `scripts/mask-secrets.mjs`, and warns before credentials.
- Owner (2026-11-03): no question before editing `package.json` or pushing a `feat/*` or `fix/*` branch; `Makefile` edits and every other push still ask.
- `make audit` and `make check-renovate` join `make ci`, not `make check`, so `make check` stays Docker-optional.
- The api's `trustProxy` is a hop function, because Fastify 5 treats a plain number as trust-none.

## 2026-11-02 · template · Plan 4 done: worker, web, e2e, release prep for v0.4.0 (no PR yet)

**1. Result**
- Plan 4 tasks 1 to 7 plus the whole-branch review fixes are on `feat/plan-4-worker-web-e2e`: pg-boss worker and outbox relay, the Next web app with the frontend error reporter and `onRequestError`, Playwright e2e, k6 scripts, and the web-only to full upgrade path.
- Review fixes: each template integration test runs in exactly one CI entry (`ANSWERS=other`), the MAINT-1 literal JSX text lint, a global report cap charged only for well-formed reports, native `err.type` only, a `.test.tsx` guard, the email scrub for combining marks, pg-boss warnings, a throttled unroutable-outbox scan, and the error digest moved into the template-owned web platform.
- Docs: `CHANGELOG.md` (v0.4.0 with upgrade notes), the spec (sections 4, 5, 6.3, 6.5, 11, 16, 17 and 19, following the plan 4 decisions), the roadmap, `README.md`, `CLAUDE.md`, `docs/TODO.md`, `template/README.md.jinja`, `template/CLAUDE.md.jinja`, `db/README.md.jinja`, `CODING-STANDARD.md.jinja`.

**2. Tests**
- `make lint`: pass, 25 files already formatted.
- `make test`: 335 passed, 18 deselected.
- `make test-integration`: 18 passed, 335 deselected.
- `make e2e` in rendered `web-only` and `full`: 20 and 26 passed (run on b883fa4, after the digest move).

**3. Needed from dev**
- [ ] Approve pushing the branch, the PR (assignee `marcoabelz`, reviewer `supportusahaai`), the squash merge and the `v0.4.0` tag.

**4. Next**
- Task 8 step 4: push, PR, merge, tag `v0.4.0`.
- Plan 5: Docker and supply chain.

**Decisions**
- Owner-approved plan 4 decisions 1 to 6 (2026-11-01) are now written into the spec: pg-boss, `dead_letter_jobs`, the migrator-installed pg-boss schema, `POST /client-errors` in `apps/web`, private source maps, and `worker-only` in template CI.
- The global report cap is checked after the per-client limit, so one noisy client cannot use up everyone's budget (security review of the fix wave).

## 2026-11-01 · template · Plan 4 tasks 1 to 3: worker, outbox relay, web skeleton (no PR yet)

**1. Result**
- `apps/worker` on pg-boss 12.38.0: role `app` runs it with `migrate: false`, the migrator installs the schema, exhausted jobs land in `dead_letter_jobs`.
- Outbox relay: `FOR UPDATE SKIP LOCKED`, job and `published_at` in one transaction; events wait until a job with that queue name exists.
- `apps/web` on Next 16.4.3: nonce CSP in `src/proxy.ts`, error pages that never read `error.message`.
- Docs: `README.md`, `template/README.md.jinja`, `template/CLAUDE.md.jinja`, `db/README.md.jinja`, `CODING-STANDARD.md.jinja`, `DOCS-MAP.md.jinja`, `docs/TODO.md`.

**2. Tests**
- `make test-integration ANSWERS=worker-only`: 1 passed; `ANSWERS=web-only`: 1 passed; `ANSWERS=full`: 2 passed (implementer reports).
- Not run: `make test`, integration `api-only` and `free`, `make dev` live. Task 8 runs them.

**3. Needed from dev**
- Nothing for these tasks.

**4. Next**
- Task 4: i18n and the typed API client, with the scope added by the rulings in the plan's SDD ledger (`.superpowers/sdd/2026-11-01-plan-4-worker-web-e2e/progress.md`).

**Decisions**
- `src/proxy.ts` instead of `src/middleware.ts`, because Next 16.4.3 deprecates middleware.
- Outbox events with no queue are skipped and warned about once, instead of failing every second.

## 2026-11-01 · template · Owner decisions: template-owned edit guard and project extension files

**1. Result**
- `file_guard` asks before an edit to a path in `.template-owned` or to that list (last matching line wins, `!` excludes).
- New project-owned `packages/core/src/config/project-schema.ts` and `errors/project-codes.ts`; core merges them with core last, and core tests fail on a name clash.
- Plan 4 written: `docs/superpowers/plans/2026-11-01-plan-4-worker-web-e2e.md`.
- Docs: spec section 4 and section 13, `template/.claude/README.md`, `template/README.md.jinja`, PROD-5, `docs/TODO.md`.

**Decisions**
- Owner approved (2026-10-31) implementing the guard and the two extension files; the spec now names them as the only exception to "never in `packages/core`".

## 2026-10-28 · release · v0.3.0 tagged (tag v0.3.0)

**1. Result**
- Plan 3 core, database and api released as `v0.3.0` on `main` (062cf29), after PR #8; `main` and the tag mirrored to the personal repo.
- Docs: `CHANGELOG.md` (v0.3.0), `docs/TODO.md` (P3 done, P4 now).

**2. Tests**
| Check | Result |
| --- | --- |
| Template CI on PR #8 (unit + 4 integration jobs) | pass |
| `make test` | pass: 218 |
| `make test-integration` | pass: 16 |
| Merged tree vs. CI-tested PR head | identical |

**3. Needed from dev**
- [ ] Decide the two open plan 3 owner items in `docs/TODO.md` (template-owned edit guard, env keys and error codes outside `packages/core`).

**4. Next**
- Plan 4: Worker, web, e2e (`v0.4.0`).

## 2026-10-28 · template · Plan 3 Tasks 1-12 and final-review fixes: core, database, api skeleton, route policies, orders example, api docs and coverage, db skills and guard hardening (PR #8)

**1. Result**
- `packages/core`: config + `.env.example` check, ids, money, errors and request context, logger with the Grafana error fields, HTTP client with SSRF guard (redirect re-check, pinned DNS), Kysely, transactions, integration test project; idempotency store (`begin`/`complete`/`release`, 24h), transactional outbox, append-only audit log.
- `apps/api` (Fastify 5.12.7) and `packages/contracts`: `buildApp` composition root, request ids, error envelope, helmet/CORS/rate limit/body limit, `/health` and `/health/ready`, graceful shutdown, `make dev`; session lookup runs after the rate limit and skips probes.
- Authorization (Task 9): every route declares `config.policy` (`public` with its own rate limit, or `auth` with a permission) or a `ROUTE_ALLOWLIST` reason, else startup fails; `permit`/`sessionOf`, `TenantScoped<T>`, dev session resolver only when `AUTH_DEV_SESSIONS`; ESLint layering for `apps/*/src/modules/*` (routes → controller → service → repository); `permit` runs before a route's own preHandlers, a non-object policy fails startup, and the coverage test reads routes from Fastify's router.
- Example module `orders` (Task 10): `POST /orders` (Idempotency-Key, one transaction with outbox `order.created`, audit `order.create` and idempotency `complete`; `release` on failure), `GET /orders` (base64url cursor, limit 20/max 100), `GET /orders/:id` (another tenant's order is 404); zod contracts in `packages/contracts`; migration with least-privilege grants; shared `buildTestApp()` for int tests.
- Database: compose Postgres 18.6 (digest-pinned), `migrator`/`app` roles, dbmate migrations, `make db-*` targets, DB safety script; `make ci` runs `db-check` and `test-integration` for postgres renders.
- API docs and coverage (Task 11): `make api-docs` writes `packages/contracts/openapi.json` (@fastify/swagger 9.9.2) and a Postman v3 YAML collection (own deterministic converter, dev-session headers from env vars) plus user-owned `postman/environments/`; `make check-api-docs` fails on drift; `make coverage` gates 80% lines / 75% branches over unit + integration (@vitest/coverage-v8 5.0.5), run by `make ci` when postgres; repo skill `regen-api-docs`.
- Skills and guards (Task 12): `new-migration` (postgres) and `remove-example` (api) skills; `bash_guard` denies secret files in any letter case and through wildcards, braces and backslashes, asks on other wildcard, `$` or backslash file args, covers `jq`/`sort`/`uniq`/`fgrep`, and denies a secret name anywhere after a searcher; `file_guard` also judges `Grep` and `Glob`, paths outside the project and symlinks; `readonly_bash` refuses expandable file args; a brace pattern past the expansion cap now fails closed.
- Final-review fixes: core config refuses `AUTH_DEV_SESSIONS` unless `APP_ENV` is `local` or `test` (staging was accepted before); the DB pool gets a 5 s connection timeout and a 15 s server-side `statement_timeout` (PROD-3) with unit and `pg_sleep` integration tests; the remaining deferred minors, the env-key and error-code ownership conflict (owner) and the bash_guard interpreter gaps are in `docs/TODO.md`; plan Execution notes and the DATA-7 wording fixed.
- Release prep (Task 13 steps 1-3): docs sweep fixes (CODING-STANDARD markers retagged, `remove-example` grep step, spec guard lines, roadmap note), CHANGELOG `Unreleased`, plan execution notes.
- Docs: spec PROD-2 (owner decision 1) and guard lines, generated CODING-STANDARD, README, CONTRIBUTING, DOCS-MAP, `db/README.md`, `docs/api.md`; CODING-STANDARD is now `.jinja` so web-only renders cite no postgres-only paths.

**Decisions**
- Controller rulings (Task 12-13): Glob/Grep reach of dotfiles via a bare `*` stays a known limit; spec line "`file_guard` asks before editing a template-owned file" is unmet and goes to the owner, not reworded.
- Controller rulings (Task 11): Postman follows spec sec 15 (v3 YAML, one file per request, environments), not the plan's v2.1 JSON; own converter instead of `openapi-to-postmanv2` (random ids, faker bodies, 71 packages); coverage measured in `make coverage` (unit + integration) because unit-only gives 0% on DB code; openapi and collection are project-owned (`_skip_if_exists`).
- Controller rulings (Task 10): orders table, `schema.sql` and `schema.gen.ts` include orders only with the api; idempotency scope `POST /orders <tenantId>` (tenant-wide); 409 in progress, 422 other body, replay with `idempotent-replayed: true`.
- Controller rulings (Task 9): `Permission` is `${string}:${string}` and modules declare their own; health routes are `public` at 600/min per IP; `auth/policy.ts`, `permit.ts`, `tenant.ts` and the route-coverage test are template-owned, `session.ts` and `route-allowlist.ts` project-owned.
- Controller rulings (Task 7-8): idempotency `complete` takes `{ status, body }` and only closes an open key; `release` frees a failed key; shutdown exits 1 when requests outlast the 10 s grace; rate limit behind a proxy (`trustProxy`) deferred.
- Owner (2026-10-27): the 5 plan 3 decisions as written (log fields `release`/`source`; api needs postgres; example `orders`; no Postman CLI in CI; `make ci` runs integration tests).

**2. Tests**
| Check | Result |
| --- | --- |
| `make lint` | pass (after the final-review fixes) |
| `make test` | pass: 218, 16 deselected (after the final-review fixes, at ce969aa plus the docs commit) |
| `make test-integration` (template repo, all 4 answer sets incl. `make ci`) | pass: 16 (after the final-review fixes; Task 13's first run failed 5 on a two-line comment in `bash_guard.py`, fixed) |
| `make check` in `.render/full` / web-only / worker+postgres | pass (full 205 unit tests); `make db-check` no drift (Task 11) |

**3. Needed from dev**
- [ ] Decide on the unmet spec item: `file_guard` asking before template-owned edits (see `docs/TODO.md`).
- [ ] Decide how projects add env keys and error codes outside template-owned `packages/core` (spec section 4 line 88; see `docs/TODO.md`).

**4. Next**
- Plan 4: Worker, web, e2e (`v0.4.0`).

## 2026-10-27 · docs · Alerts and the `infra` server split in spec and roadmap (PR #7)

**1. Result**
- Spec section 16 matches `infra` MON-1 to MON-5: UptimeRobot, healthchecks.io, Grafana Cloud through Alloy; Sentry optional, off by default; error log fields, frontend reporter and deploy notifications defined.
- Spec sections 4, 5, 9, 10, 11, 14, 15, 17, 18 and 20 apply `infra` spec section 10: no public inbound ports (tunnel, ZeroTier), host Caddy owned by `infra`, `ssh-entry`/`deploy.sh`/server setup move to `infra`, staging and prod may share a server as rooms, the project ships compose and deploy config in the image.
- Roadmap: plan 3 error log fields, plan 4 frontend error reporter, plan 6 project-side deploy and 🚀 DEPLOY notifications, needs `infra` plan 5; `server-setup` skill moves to `infra`.
- Docs: spec, roadmap, `docs/TODO.md`.

**Decisions**
- Owner (2026-10-27): apply `infra` section 10 in the same spec change; source maps are built but never served and mapped server-side.

**2. Tests**
| Check | Result |
| --- | --- |
| `make test` | not run: docs only, nothing under `template/` changed |

**3. Needed from dev**
- [ ] Review and merge PR #7.

**4. Next**
- Plan 3: Core, API, database (`v0.3.0`).

## 2026-10-27 · release · v0.2.0 tagged (tag v0.2.0)

**1. Result**
- Plan 2 Claude layer released as `v0.2.0` on `main` (f281fd5), after PR #5.
- Docs: `CHANGELOG.md` (v0.2.0), `docs/TODO.md` (P2 done, P3 now).

**2. Tests**
| Check | Result |
| --- | --- |
| Template CI on PR #5 (unit + 4 integration jobs) | pass |
| `make test` | pass: 131 |
| `make test-integration` | pass: 15 |

**3. Needed from dev**
- [ ] Go-ahead to mirror `main` and `v0.2.0` to the personal repo.

**4. Next**
- Plan 3: Core, API, database (`v0.3.0`).

## 2026-10-27 · claude-layer · Plan 2 Claude layer (PR #5)

**1. Result**
- Generated repos get a Claude Code layer: `CLAUDE.md`, `AGENTS.md`, `.claude/settings.json` and `.claude/README.md`.
- Eight hooks with table tests (`bash_guard`, `file_guard`, `post_edit`, `stop_gate`, `docs_guard`, `session_brief`, `session_guard`, `readonly_bash`), eight read-only agents, eight skills and path-scoped rules.
- `make ai-lint` checks the layer and runs in `make check`; `make test-hooks` runs the hook tests; `make doctor` checks Python 3.9 or newer.
- Final review wave: `file_guard` also guards `Read` (env files, `*.pem`, `*.key`), `stop_gate` sees new files in new directories, `hooklib.run` kills the process group on timeout, `__pycache__/` is ignored, and `readonly_bash` no longer allows `git tag --sort=x v9`.
- PR #5 security review: both Bash guards deny abbreviated dangerous options (`git diff --outp=x`, `sort --out=x`).
- Docs: `README.md`, `CHANGELOG.md`, `CLAUDE.md`, `docs/TODO.md`, roadmap (plans 3 and 6, notes carried forward), spec section 13, plan 2 Execution notes, generated `README.md`, `CLAUDE.md`, `.claude/README.md`, `docs/DOCS-MAP.md`, `docs/TODO.md` and `docs/CODING-STANDARD.md`.

**2. Tests**
| Check | Result |
| --- | --- |
| `make lint` | pass: ruff check and format clean |
| `make test` | pass: 131 |
| `make test-integration` | pass: 15 |
| `make test-integration ANSWERS=full` | pass: 2 (`-k full` selects the full answer set only) |
| PR #5 CI (unit, 4 integration jobs) | pass |
| `/usr/bin/python3 -m unittest discover -s .claude/hooks -p 'test_*.py'` in a full render | pass: 110 |

**3. Needed from dev**
- Nothing. Owner approved PR #5 and said no to the global `session_guard` install.

**4. Next**
- Plan 3: Core, API, database, with the `new-migration` and `remove-example` skills.

**Decisions**
- Owner approved on 2026-10-27: `new-migration` and `remove-example` move to plan 3 and `release` to plan 6; `qa-explorer` uses `pnpm exec playwright`; the global `session_guard` install is optional.
- `disableBypassPermissionsMode` sits under `permissions`, as the current Claude Code docs say.
- `release-gate` cannot start `docs-sync`, so the caller runs it and passes the result; no result means NO-GO.
- `template-update` uses `copier update --conflict rej` plus a conflict-marker grep.
- `ai-lint` reuses `citedPaths` from `check-doc-links.mjs`; its commit-attribution check runs in `_verify.yml` with full history.
- `Bash(rm -rf *)` deny was narrowed so `rm -rf node_modules` works; `stop_gate` runs `vitest related --run --passWithNoTests` and reports NOT RUN through `systemMessage`.
- Not-yet-existing paths are written as globs or placeholders so each commit keeps `make check` green.

## 2026-10-27 · release · v0.1.0 tagged (tag v0.1.0)

**1. Result**
- Plan 1 Foundation released as `v0.1.0` on `main` (399b90e), after PR #1, #2 and #3.
- Copy pushed to the private personal repo `marcoabelz/project-template` (main + tag).
- Local folder moved to `~/Desktop/project-template`.
- Docs: `docs/TODO.md` (P1 done), roadmap and plan 1 path.

**2. Tests**
| Check | Result |
| --- | --- |
| Template CI on PR #3 (unit + 4 integration jobs) | pass |
| Owner ran `new-project` in quick mode end to end | pass: project created, hooks passed on first commit |
| `make test` after the folder move | pass: 93 |

**3. Needed from dev**
- Nothing.

**4. Next**
- Plan 2: Claude layer (`v0.2.0`).

## 2026-10-27 · foundation · Quick setup, friendlier questions, `make configure` (branch feat/quick-setup)

**1. Result**
- `new-project` asks the setup mode first: quick (Enter) asks owner, repo and what you are building (plus a short project name when the repo name cannot be one), then uses defaults and prints them; advanced lets Copier ask everything.
- Owner defaults to the gh login and must exist on GitHub; repo defaults to the folder name; invalid input is asked again.
- Questions reworded ("What are you building?", approvals as a number); every help line says what Enter gives.
- Domains and deploy target can be decided later (`deploy_target: later`); generated `make configure` re-asks with current answers; `make doctor` reminds while deploy is not configured.
- README install line no longer runs an error body.
- Docs: `README.md`, `CHANGELOG.md`, spec questions section, roadmap plan 6 (`server-setup` skill), generated README and CONTRIBUTING.

**2. Tests**
| Check | Result |
| --- | --- |
| `make lint` | pass |
| `make test` | pass: 88 |
| `make test-integration` (Node 26.12.1) | pass: 13 |
| `new-project` quick mode end to end against the local template, then `make setup` and `make check` in the result | pass |

**3. Needed from you**
- [ ] Review the branch, then give the go-ahead to push and open the PR.

**4. Next**
- Open the PR, then tag `v0.1.0`.

## 2026-10-27 · foundation · Plan 1 merged, `new-project` shortcut and Node 26 (PR #1, branch feat/new-project-cli)

**1. Result**
- Plan 1 merged to `main` via PR #1.
- `new-project <name>` shortcut: `scripts/install-cli.sh` writes a shim to `~/.local/bin`; the repository name defaults to the folder name.
- Node bumped to 26.12.1 (`node_version`, `.nvmrc`, `@types/node` 26.6.5).
- Docs: `README.md` (install once, create a project), `CHANGELOG.md` v0.1.0, `docs/TODO.md`, roadmap note removed.

**2. Tests**
| Check | Result |
| --- | --- |
| `make lint` | pass |
| `make test` | pass: 64 |
| `make test-integration` (Node 26.12.1) | pass: 13 |
| PR #1 CI | unit + 4 integration jobs green |

**3. Needed from you**
- [ ] Approve the PR, then give the go-ahead to tag `v0.1.0`.

**4. Next**
- Tag `v0.1.0`, push the personal mirror.
- Plan 2: Claude layer.

## 2026-10-26 · foundation · Plan 1 tasks 2-9 and final-review fixes (branch feat/plan-1-foundation, not yet pushed)

**1. Result**
- Answer sets, update test, and the `new-project` wrapper with GitHub plan detection.
- Generated baseline, Makefile with `doctor`, git hooks (secrets, lint, commit format, attribution), docs skeleton with rule IDs, and the doc-links, comment and docs-impact checks.
- Generated CI: `_verify.yml`, `ci.yml`, `pr-lint.yml` (check-pr, docs-impact and flow-guard), workflow policy check; template CI with the integration matrix.
- Review fixes: flow-guard re-runs on retarget, check-pr rejects an unedited template and long titles, workflow check needs `permissions: {}` and cancel-in-progress, gitleaks allows only placeholders in `.env.example`, safer `make render` and doctor.
- Docs: `CHANGELOG.md`, `docs/TODO.md`, this file, `CLAUDE.md`, `template/CONTRIBUTING.md`, `template/docs/CODING-STANDARD.md`.

**2. Tests**
| Check | Result |
| --- | --- |
| `make lint` | pass |
| `make test` | pass: 52 |
| `make test-integration` | pass: 13 |

**3. Needed from you**
- [ ] Go-ahead to publish and tag `v0.1.0` (plan 1, task 10).

**4. Next**
- Task 10: publish and tag, after the go-ahead.
- Plan 2: Claude layer.

## 2026-10-26 · foundation · Template repo bootstrap and render harness (plan 1, task 1)

**1. Result**
- Copier template skeleton: `copier.yml`, `template/README.md.jinja`, answers file template.
- pytest `render` fixture, Makefile targets, uv tooling with pinned dev deps.
- Docs: `CLAUDE.md`, `AGENTS.md`, `README.md`, `CHANGELOG.md`, `docs/TODO.md`, this file.

**2. Tests**
| Check | Result |
| --- | --- |
| `make test` | pass: 1 |
| `make lint` | pass |

**3. Needed from you**
- Nothing.

**4. Next**
- Task 2: answer sets and the update test.
