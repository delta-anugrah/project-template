# Changelog

## v0.6.0 (unreleased)

- The web app reads the api's address at runtime as `PUBLIC_API_URL` (with web and api), through `loadPublicApiUrl` in `packages/core`, so one web image serves staging and production and promotion by retag keeps the digest. The `Dockerfile` and `make build` no longer take an api URL build arg.
- Release scripts: `scripts/conventional.mjs` is the one Conventional Commit parser (`check-pr` now imports its title pattern; behaviour unchanged), `scripts/next-version.mjs` suggests the next `x.y.z` from the commits since the last release, and `node scripts/release-plan.mjs [--version <v>] [--latest <tag>]` prints the release mode (`normal`, `hotfix` or `blocked`), the target commit and the suggested version, and refuses a version that is malformed, not above the latest release or already tagged at another commit.
- Release checks: `make approvals-check RANGE=<a>..<b>` (every commit came through a merged PR into `dev` or `main` with `required_approvals` human approvals; 0 prints the unreviewed line and looks nothing up) and `make ci-status SHA=<sha>` (the newest `verify / verify` check run succeeded), in the new template-owned `make/release.mk`. `scripts/cli-tools.mjs` holds the shared git/gh runners; `release-plan.mjs`, `approvals-check.mjs` and `ci-status.mjs` use it. An approval counts only from an owner, member or collaborator, on the commit the PR merged with, and a CI run counts only from the `github-actions` app.
- Release notes: `make release-notes [V=] [FROM=] [TO=]` runs git-cliff from a pinned Docker image (`GIT_CLIFF` in `make/release.mk`, bumped by Renovate) with the new template-owned `cliff.toml` (groups Breaking changes, Features, Fixes, Security, Performance, Other; `(#n)` links to the PR; merge commits skipped), then `scripts/release-notes.mjs` fails on a commit that is not a Conventional Commit or on empty notes and appends upgrade notes (env vars added or removed in `.env.example`, migrations added under `db/migrations/`) into `.release/notes.md` (git-ignored). `make changelog` rewrites `CHANGELOG.md` from the tags with the same config.
- Staging: `make deploy-staging [SHA=]` lists the commits going to staging, dispatches the new template-owned `promote.yml` on `dev` for the commit (default the dev HEAD), watches the run and prints the staging commit plus "The server deploy is not active yet (phase 2): no server was changed.". `promote.yml` (concurrency `deploy-staging`, never cancelled) refuses a commit not on `dev` or behind staging, runs `make ci-status` and `make approvals-check` over `staging..<sha>` (every commit but the root when staging is missing), runs `e2e.yml` on the commit (with web), builds the images with `_image.yml`, records the digests as the artifact `staging-digests-<sha>` (90 days) and moves or creates `staging` with the GitHub App token, never forced; it fails when `RENOVATE_APP_ID` or `RENOVATE_APP_PRIVATE_KEY` is missing. `_image.yml` takes an input `name` (artifacts `digest-<name>-<target>`, so one run can call it twice) and builds `linux/amd64` only; `e2e.yml` takes an optional `sha` input.
- Production: `make deploy-production [V=]` shows the release mode and the commits since the latest GitHub Release, asks for the version (Enter takes the suggestion) and a `y` (`V=` answers both; without a terminal it is required), dispatches the new template-owned `release.yml` on `staging` (or `main` for a hotfix), watches it and prints the tag, the release URL and the not-active line; a blocked state prints the back-merge message and dispatches nothing. `release.yml` (concurrency `deploy-production`, never cancelled) refuses a run not on the release commit or a version that has a GitHub Release (`release-plan.mjs --release-exists`), runs `make ci-status` (normal), `make approvals-check` and `make release-notes`, passes the notes on as an artifact, takes the digests from the newest successful `promote.yml` run's unexpired `staging-digests-<sha>` (`scripts/staging-digests.mjs`) or, for a hotfix, runs `_verify.yml`, `e2e.yml` and `_image.yml` (name `hotfix`), then with the App token moves `main` (never forced), creates the annotated tag (`-F message=@.release/notes.md`), retags the digests with `make retag-images V= DIGESTS=` (`docker buildx imagetools create` from the digest, then checks the new tag's digest) and creates the GitHub Release with `--notes-file`. Re-runs are safe.
- Deploy scripts share one dispatcher, `scripts/workflow-run.mjs`: it fetches with `--prune`, so a branch deleted on origin is not used, and it finds a dispatched run without a URL only among runs that did not exist before the dispatch. `scripts/move-branch.mjs` moves `staging` and `main` for both workflows. `promote.yml` and `release.yml` check the App secrets in their first job, so a missing secret fails before any image is built. `make release-notes` removes an old `.release/notes.md` first, and skips the tag being released when it looks for the latest tag.

Upgrade notes:

- Rename `NEXT_PUBLIC_API_URL` to `PUBLIC_API_URL` in `.env`, CI variables and deploy config, and set it where the web container runs, not at build time; `make build NEXT_PUBLIC_API_URL=…` no longer changes the image.

## v0.5.0 (unreleased)

- Docker: one multi-target `Dockerfile` (`api`, `web`, `worker`, `migrator`) on a digest-pinned `node:26.12.1-trixie-slim`, an allowlist `.dockerignore`, non-root images without npm, pnpm or yarn, a `HEALTHCHECK` per app (`GET /health` for web and api, a heartbeat file younger than 30 s for the worker; the migrator has none) and OCI labels. The web image runs Next's standalone server and keeps its source maps private; the migrator runs dbmate, then `scripts/boss-migrate.mjs` with a worker.
- `make build`, `make up` (the `full` compose profile, ports on 127.0.0.1), `make down`, `make smoke` (non-root, no package manager, no repo-only files, healthy in 60 s, right release) and `make scan` / `make scan-image IMAGE=` (Grype; fixable high or critical findings fail) in `make/docker.mk`. `compose.yml` now renders in every answer set.
- `make start`: the same as `make up`, so it builds the images and runs the whole stack in Docker.
- Supply chain in `make/supply-chain.mk`: `make audit` (osv-scanner over the lockfile, with a license allowlist that blocks GPL and AGPL, exceptions in `osv-scanner.toml`), `make secrets-scan RANGE=` (gitleaks), `make check-renovate` and `make check-grype-ignores` (every `.grype.yaml` ignore needs `expires=YYYY-MM-DD; owner=@handle; why=…` and fails once expired).
- `make ci` is now `check`, `check-renovate` and `audit` (plus `db-check` and `coverage` with a database), so it needs Docker and network. `_verify.yml` runs the gitleaks secrets scan over the commit range before `make ci`.
- Self-hosted Renovate: `renovate.json` (weekly, 3-day hold, security updates at once, majors behind the dashboard) and `.github/workflows/renovate.yml` with a GitHub App token. pnpm holds back fresh packages with `minimumReleaseAge: 4320` (3 days) and allows build scripts explicitly.
- Workflows: `_image.yml` builds the images into GHCR as `sha-<40>` with an SBOM and max provenance, scans every pushed digest with Grype and outputs the digests (manual dispatch or a caller only; a push to `dev` builds nothing); `eol.yml` opens an issue per product near end of life; `ghcr-cleanup.yml` keeps `v*` and the newest 20 `sha-*` images (dry run until `GHCR_CLEANUP_APPLY` is `true`).
- `docs/security.md`: the update flow, intervals, fix deadlines (critical 48h, high 7d, medium 30d), expiring ignores, osv-scanner exceptions and the license allowlist.
- New env keys: `TRUST_PROXY` (default 0, with api or web: the number of reverse proxies; 0 ignores `X-Forwarded-For`, so behind a proxy the web's rate limits put every client in one bucket and the api keys on the socket address, which is the proxy's; above 0 only when the app is reachable only through those proxies, or clients can spoof the header) and `LISTEN_HOST` (with api). The api binds 127.0.0.1 when `APP_ENV` is `local` or `test`, 0.0.0.0 otherwise. Web gets `GET /health` and `output: "standalone"`.
- Renamed make targets: `fmt` is `format`, `fmt-check` is `check-format`, and `lint-workflows` is merged into `check-workflows` (actionlint and zizmor run when Docker is reachable; without Docker a notice locally, a failure when `CI=true`).
- Template CI builds and smokes the images in the integration job, so its timeout is now 60 minutes.
- Secret masking in the Claude layer: `node scripts/mask-secrets.mjs` (also `| make mask`) masks tokens, passwords, URL credentials, `Authorization` headers, known token shapes and PEM keys in text piped to it, keeping the first 4 characters and `****`; the patterns live in `scripts/secret-patterns.json`, which the new `secret_notice` PostToolUse hook (after `Bash` and `Read`) also reads to remind Claude not to repeat a secret and to warn you. `CLAUDE.md` gets the rule, and `docs/security.md` a "Sharing output safely" section.
- Fewer permission prompts: Claude no longer asks before editing `package.json`, and `git push origin feat/<name>` or `fix/<name>` (also with `-u` or `--set-upstream`) runs without a question; a push that starts like that but carries more (`feat/x main`, `feat/x:main`, `feat/x --tags`) or holds `$(...)`, backticks or `${...}` is denied (the user runs it or pushes the branch alone). Every other push still asks (a bare `git push`, `HEAD`, `dev`, `staging`, `main`, `HEAD:main`, `--all`, `--mirror`, `--tags`, any other branch or remote), and force pushes stay denied. Commands that change where a push lands ask (`git config` writes to `remote.*` or `url.*` keys such as `remote.origin.push` or `pushInsteadOf`, `git -c remote.*=…`, `git remote add`, `rename` and `set-url`), so a remote's push refspec cannot send a work-branch push to `main` unasked. `settings.json` now allows those two prefixes and lists the asking forms instead of the old `Bash(git push *)` ask rule.

Upgrade notes:

- `package.json` edits and pushes to `feat/*` or `fix/*` no longer ask; `.claude/settings.json` and `bash_guard.py` are template-owned, so a `copier update` brings this in.
- Use `make format`, `make check-format` and `make check-workflows`. `make fmt`, `make fmt-check` and `make lint-workflows` still work for this version and print "use the new name"; they go away in the next one.
- `make ci` now runs `make check-renovate` and `make audit`, which need Docker and network. A dependency with a license off the allowlist fails `make audit`: add a reasoned `[[PackageOverrides]]` entry to `osv-scanner.toml` after checking the real license.
- Set the repository secrets `RENOVATE_APP_ID` and `RENOVATE_APP_PRIVATE_KEY` for a Renovate GitHub App; without them `renovate.yml` skips with a notice and no Renovate pull request appears.
- New env keys `TRUST_PROXY` and `LISTEN_HOST` in `.env.example`. Behind a reverse proxy, set `TRUST_PROXY` to the number of proxies, or every client shares the proxy's rate-limit bucket; with no proxy, leave it 0.
- `pnpm install` refuses packages younger than 3 days (`minimumReleaseAge: 4320`); a project's own scope is exempt.
- `compose.yml` now renders in every answer set. A web-only project that has its own `compose.yml` gets a conflict on `copier update`: merge your services into the template's file.
- `.grype.yaml` and `osv-scanner.toml` are created once and never overwritten afterwards; they hold your ignores.

## v0.4.0 (2026-11-02)

- `apps/worker` (with `worker`, needs postgres): pg-boss 12.38.0 jobs with `defineJob`, retries with backoff, dead letters stored in the dbmate table `dead_letter_jobs`, graceful shutdown, and the outbox relay that turns `enqueueOutbox` events into jobs (`FOR UPDATE SKIP LOCKED`, one job per event ID, the request ID restored while a job runs). The migrator installs the pg-boss schema with `scripts/boss-migrate.mjs`, and the app runs pg-boss with `migrate: false` and row access only.
- `apps/web` (with `web`): Next 16.4.3, React 19.3.1, Tailwind 4 and shadcn/ui, a nonce-based CSP and the security headers in `src/proxy.ts`, error pages that show only a translated message and the digest, next-intl messages (`en`, `id`) in one `default_locale`, and with `api` the typed `createApiClient` and `NEXT_PUBLIC_API_URL`.
- Frontend errors: browser errors go to `POST /client-errors` (16 KiB body, 30 a minute per IP, 120 well-formed reports a minute in total, emails and long digit runs scrubbed, native error types only) and server errors go through `onRequestError`; both log `source=frontend`. Source maps move to the private `apps/web/.sourcemaps/` and are never served.
- `make e2e`: Playwright on a production build, desktop and mobile, a page guard that blocks other origins and fails on console errors, axe on the key pages; the generated `e2e.yml` runs it nightly and on web PRs.
- `tests/load/` k6 scripts and `make load` (with `api`), `make dev` starting every app (`api-dev`, `web-dev`), `make web-build`, and the web-only to full upgrade path tested in template CI.
- Lint: literal JSX text in `apps/web` is an error (MAINT-1), as are `dangerouslySetInnerHTML`, skipped or focused e2e tests and fixed sleeps; web tests must be `.test.ts`.
- Ownership: `.template-owned` lists the template-owned paths, and `file_guard` asks before Claude edits one of them. Projects add their own env keys in `packages/core/src/config/project-schema.ts` and error codes in `packages/core/src/errors/project-codes.ts`.
- Template CI: the `worker-only` answer set and an `e2e` job join, and each integration test runs in exactly one matrix entry (`make test-integration ANSWERS=other` runs the tests no answer set selects).

Upgrade notes:

- Postgres projects run `make db-migrate && make db-types` after updating: the update adds the `dead_letter_jobs` migration, `make db-migrate` now also installs the pg-boss schema when the project has a worker, and `packages/core/src/db/schema.gen.ts` is skip-if-exists, so it must be regenerated.
- `make configure` now runs `pnpm install --no-frozen-lockfile` after `copier update`, because new answers can add dependencies; commit the refreshed `pnpm-lock.yaml`.
- `copier update` creates `project-schema.ts` and `project-codes.ts` when missing and never overwrites them afterwards; move any project env keys or error codes you added to template-owned core files into them.
- New env key `NEXT_PUBLIC_API_URL` (web with api) in `.env.example`; set it for deployed web builds.

## v0.3.0 (2026-10-28)

- `packages/core`: config parsed once from a zod schema with the `.env.example` check, UUIDv7 ids, integer money, the error taxonomy and safe-message mapper, per-request context, and the pino logger with the Grafana error fields (`project`, `env`, `release`, `source`, `err.at`).
- Core config refuses `AUTH_DEV_SESSIONS` unless `APP_ENV` is `local` or `test`, and refuses `change-me` values in prod; the DB pool waits at most 5 s for a connection and Postgres cancels statements after 15 s.
- Outbound HTTP client: timeouts, retries with jitter for idempotent calls, a circuit breaker, and an SSRF guard for user-supplied URLs that re-checks every redirect and pins the vetted IP; bare `fetch` is a lint error in the api.
- Postgres (with `database: postgres`): compose Postgres 18.6, dbmate migrations with `migrator` and `app` roles, `make db-*` targets with a local-only safety check, Kysely, transactions, the idempotency store, the transactional outbox and the audit log; `make ci` runs `db-check`, the integration tests and coverage.
- `apps/api` (Fastify) and `packages/contracts` (with `api`, which needs postgres): request ids, one error envelope, health and readiness probes, route policies checked at startup (deny by default), dev sessions, helmet, CORS, rate and body limits, graceful shutdown, `make dev`, and a layering lint for modules.
- Example module `orders`: idempotent create with outbox event and audit entry in one transaction, tenant-scoped get, cursor-paginated list, with unit, integration, concurrency and cross-tenant tests.
- `make api-docs` writes the OpenAPI file and a Postman v3 collection, `make check-api-docs` fails on drift; `make coverage` gates 80% lines and 75% branches.
- Skills `new-migration` and `remove-example`; the Claude guards deny secret files in any letter case and through wildcards, braces and backslashes, `file_guard` covers `Grep`, `Glob`, outside paths and symlinks, and the read-only agents must name their files.

## v0.2.0 (2026-10-27)

- Claude layer in generated repos: `CLAUDE.md`, `AGENTS.md` symlink, `.claude/settings.json` (bypass mode off, no attribution) and `.claude/README.md`.
- Claude hooks with table tests: `bash_guard`, `file_guard`, `post_edit`, `stop_gate`, `docs_guard`, `session_brief`, `session_guard`, plus `guard_local.py` for project rules. The Bash guards also catch abbreviated long options (`git diff --outp=x`).
- Read-only agents (`rule-reviewer`, `security-reviewer`, `qa-runner`, `release-gate`, `docs-sync`, `db-reviewer`, `qa-explorer`, `deps-reviewer`) behind a read-only Bash allowlist.
- Skills: `kickoff`, `verify`, `pre-pr`, `handoff`, `write-adr`, `new-module`, `template-update`, `write-skill`; path-scoped rules per component under `.claude/rules/`.
- `make ai-lint` checks the Claude layer and runs in `make check`; `make test-hooks` runs the hook tests.
- `make doctor` checks that `python3` is 3.9 or newer.
- `_verify.yml` checks out full history and runs the commit-attribution check with `AI_LINT_BASE`.

## v0.1.0 (2026-10-27)

- Bootstrap template repo with Copier and a pytest render harness.
- Generated baseline: pnpm workspace, shared tooling package (eslint, prettier, tsconfig, vitest), core clock module.
- Generated docs skeleton, coding standard with rule IDs, PR template, CODEOWNERS, and the doc-links, comment and docs-impact checks.
- Answer sets, update test, and the `new-project` wrapper with GitHub plan detection.
- Makefile with `doctor`, `setup`, `check` and `ci`; macOS compatibility guard for bash 3.2 and make 3.81.
- Git hooks: gitleaks secret scan, lint-staged, commitlint and an AI-attribution check.
- Generated CI: reusable verify workflow, `ci`, `pr-lint` (PR format, docs impact, flow guard), workflow policy check, actionlint and zizmor.
- Template CI with an integration matrix over the answer sets.
- Fixes from the final review: flow guard re-runs when a PR is retargeted, stricter PR and workflow checks, gitleaks allowlist limited to placeholders, safer `make render`.
- `new-project` shortcut: `scripts/install-cli.sh` installs a shim that runs the wizard from anywhere; the repository name defaults to the folder name.
- Node bumped to 26.12.1 (`node_version`, `.nvmrc`, `@types/node` 26.6.5).
- `new-project` setup mode: quick (default; asks owner, repo and what you are building (plus a short project name when the repo name cannot be one), takes defaults for the rest and prints them) or advanced (Copier asks everything). Every prompt shows its default; owner and repo names are checked and asked again when invalid.
- Friendlier questions: "What are you building?" with one-line choice labels, clearer approvals wording, and every help line says what Enter gives.
- Smarter defaults: database follows the components, maintainers default to the owner, approvals 0 on Free, domains and deploy target can be "decide later" (`deploy_target: later`).
- Generated `make configure` re-asks every question with the current answers; `make doctor` prints an INFO line while deploy is not configured and when copier is missing.
- README install line downloads the installer first and runs it only when the download worked.
