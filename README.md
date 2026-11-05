# project-template

A Copier template for new projects (Node/TS monorepo preset).
It generates a repo with tooling, CI, Docker, docs and a Claude Code layer.
The template files live under `template/`; the pytest harness renders and checks them.
Run `make test` to check the template. Design: `docs/superpowers/specs/2026-10-26-project-template-design.md`.

## What it supports

- Node.js and TypeScript only, today.
- Components:
  - `web`: Next.js 16, React 19, Tailwind 4, and the shadcn/ui setup with one Button.
  - `api`: Fastify, with OpenAPI and a Postman collection.
  - `worker`: pg-boss background jobs.
  - The database: PostgreSQL with dbmate migrations.
- Any mix of these components. The api and the worker need PostgreSQL.
- Docker images for local full-stack runs, plus the supply-chain gates.

## Not supported yet

- Other languages. Python and Go are planned.
- Mobile apps.
- Databases other than PostgreSQL.
- A UI kit or design system beyond the shadcn/ui setup.
- Release and server deploy. They arrive in phase 2 as an opt-in question (see the [roadmap](docs/superpowers/plans/2026-10-26-roadmap.md)); until then the `release-deploy` skill is the guide.

## Usage

### Install once

Prerequisites:

- `gh auth login` (with access to `delta-anugrah/project-template`)
- `uv tool install copier==9.19.1`

Then install the `new-project` shortcut:

```bash
f=$(mktemp) && gh api repos/delta-anugrah/project-template/contents/scripts/install-cli.sh -H "Accept: application/vnd.github.raw" > "$f" && bash "$f"; rm -f "$f"
```

It downloads the installer first and runs it only if the download worked, so an error page is never run.

It writes `~/.local/bin/new-project` (set `NEW_PROJECT_BIN_DIR` to change the folder) and tells you if that folder is not on your `PATH`. Run it again any time; it just overwrites the shortcut.

### Create a project

```bash
new-project <name>
```

That is all you need. `PROJECT_TEMPLATE_REF` only pins a template version.

Without the shortcut, run `scripts/new-project.sh ~/Desktop/Projects/<name>` from a checkout of this repo.

The first question is the setup mode. Every question shows its default in brackets; Enter takes it.

- **Quick** (Enter): three questions. The GitHub owner (default: your gh login), the repo name (default: the folder name) and what you are building (web, api, worker; default web and api). It reads the visibility from GitHub (and asks when it cannot), then uses the defaults for everything else and prints what it chose.
- **Advanced** (`2`): asks the owner and repo, then Copier asks every other question.

The script checks that the owner exists on GitHub and that the repo name is valid, and asks again if not. In quick mode, when the repo name does not give a valid short project name (3 to 40 characters: lowercase letters, digits and -, starting with a letter), it asks for one and suggests a value.
The api and the worker both require postgres: Copier rejects database none with either of them.
The `auth` question (asked after `database`) picks Better Auth login or none; Better Auth needs the api and postgres.
The defaults: database postgres when you build an api or worker (else none), auth better-auth when you build an api (else none), maintainers = you and Indonesian as the web language. The deploy questions (GitHub plan, approvals, domains, deploy target, Discord notifications) are not asked at setup **(owner, slim-down)**: the `release-deploy` skill asks them when you deploy.
When you want to add a component (for example an api to a web-only project), run `make configure` inside the project: Copier asks every question again with your current answers as defaults, then `pnpm install` refreshes `pnpm-lock.yaml` for the new dependencies; review that diff and commit it with the update. The test suite checks that a web-only project grows to web, api and worker this way and still passes `make ci`.
The shortcut always runs the latest `main`; pin another version with `PROJECT_TEMPLATE_REF`.
Pulling a newer template version into a project is `make template-update` (`copier update --trust --defaults --conflict rej`, then `pnpm install --no-frozen-lockfile`); resolve the `.rej` files by hand. A project from v0.7.0 loses the six deploy answers and the release and Grype files on that update; the test suite checks it.
Set `TEMPLATE_SRC` to use another template source; the default is `gh:delta-anugrah/project-template`.

## What a generated repo contains

- A pnpm workspace with shared tooling, the docs skeleton, git hooks, CI and the doc, comment and workflow checks.
- A Claude Code layer (`.claude/`, `CLAUDE.md`, `AGENTS.md`): guard hooks with tests (`make test-hooks`), read-only review agents, skills (`kickoff`, `verify`, `pre-pr`, `handoff`, `write-adr`, `new-module`, `write-skill`, `release-deploy` (a guide for adding release and deploy; reference code is the tag `v0.7.0`), plus `load-test` with the api (a guide for adding k6 load tests back), plus `new-migration` with postgres and `remove-example` with the api), and path-scoped rules per component. `scripts/mask-secrets.mjs` masks secrets in text piped to it (the `secret_notice` hook and the `CLAUDE.md` rules back it), and Claude asks no question before editing `package.json` or pushing a `feat/*` or `fix/*` branch. `.mcp.json` turns on one MCP server, Context7, so Claude looks up a library's docs for the pinned version instead of guessing (`CLAUDE.md` says so). `.claude/README.md` in the generated repo explains each part.
- `make ai-lint` checks that layer (frontmatter, references, hooks, guard table) and runs inside `make check`.
- `packages/core` holds config (parsed once from a zod schema), ids (UUIDv7), money (integer minor units), the clock, the error taxonomy with its safe-message mapper, the per-request context, the shared `installShutdownSteps` helper for graceful shutdown, the pino logger with the Grafana error fields (`project`, `env`, `release`, `source`, `err.at`: the first app frame, or the error's own `at` when it carries one, as browser reports do), and, when the database is postgres, the database layer (Kysely, transactions), the idempotency store for `Idempotency-Key`, the transactional outbox and the audit log, and the outbound HTTP client (timeouts, retries with jitter for idempotent calls, a circuit breaker, an SSRF guard for user-supplied URLs that re-checks every redirect and pins the connection to the vetted IP; bare `fetch` is a lint error in `apps/api`). `make check-env-example` checks that `.env.example` lists exactly the config keys and runs inside `make check`.
- With `api`: `apps/api` (Fastify) with request IDs, the one error envelope, health and readiness probes, route policies checked at startup (every route is `public` with a rate limit or `auth` with a permission, deny by default), dev sessions from `x-dev-*` headers behind `AUTH_DEV_SESSIONS`, helmet, CORS, a rate limit, a body limit and graceful shutdown, plus `packages/contracts` (shared zod schemas) and `make api-dev` (Postgres plus the api in watch mode; `make dev` starts the api and the web app together). An ESLint rule enforces the module layering (routes, controller, service, repository) under `apps/*/src/modules`. The example module `orders` shows it end to end: create with `Idempotency-Key`, the outbox event and the audit entry in one transaction, a tenant-scoped get (another tenant's order is 404), a cursor-paginated list and a soft delete (`DELETE /orders/:id`; core's `notDeleted` helper, and the app role cannot hard-delete a table with `deleted_at`, rule DATA-9), with unit, integration, concurrency and cross-tenant tests. The generated `docs/api.md` explains it. There are no load tests in the project (slim-down, v0.8.0): the `load-test` skill keeps the rules and the setup steps for adding k6 scripts back, and points at the tag `v0.7.0` for the reference code.
- With `api`, `postgres` and the `auth` answer `better-auth` (the default with an api): login with Better Auth inside the api, with its tables in the Postgres schema `auth`. It has email and password only (sign-up signs the user in at once; no mail, so no email verification or password reset yet), rate limits, an audit log, organizations as tenants, permissions from the project-owned `apps/api/src/auth/roles.ts`, and, with `web`, sign-in, sign-up and account pages. SSO, passkeys and 2FA come later as Better Auth plugins. Existing projects: answer `auth` explicitly before `make template-update` (see `CHANGELOG.md`).
- With `worker` (needs postgres): `apps/worker` on pg-boss with a template-owned runtime (`defineJob`, retries with backoff, dead letters stored in `dead_letter_jobs`, graceful shutdown, the outbox relay that turns `enqueueOutbox` events into jobs) and `scripts/boss-migrate.mjs`, which installs the pg-boss schema as the migrator and gives the app role row access only; `make db-migrate` runs it.
- With `web`: `apps/web` (Next.js, Tailwind, shadcn/ui) with a nonce-based CSP and the standard security headers, and next-intl messages (`en` and `id`, rendered in one `default_locale`), plus the frontend error reporter (`POST /client-errors` logs browser errors as `source=frontend` with a body cap, a per-client and a global rate limit and scrubbing, and `onRequestError` logs server errors the same way with their digest; the web lint bans literal JSX text (MAINT-1); source maps stay private and the proxy answers 404 for any `.map`); with `api`, the typed `createApiClient` and `PUBLIC_API_URL`, read at runtime so one web image serves every environment. `make e2e` runs Playwright against a production build on desktop and mobile Chrome (with `api`, also the api on the local test DB), behind a page guard that blocks other origins and fails on console errors and failed requests, with axe on the key pages; the generated `.github/workflows/e2e.yml` runs it nightly on `dev` and on PRs that touch the web app.
- Docker and supply chain: one image per app from a multi-target `Dockerfile`, with `make build`, `make up`, `make down`, `make smoke` and `make start` (the same as `make up`); the Renovate, osv-scanner (`make audit`) and gitleaks (`make secrets-scan`) gates, and `docs/security.md` (no image vulnerability scan until deploy time: the `release-deploy` skill covers it); `TRUST_PROXY`, `LISTEN_HOST`, the web's `GET /health` and the worker's heartbeat health check.
- No release or deploy machinery (slim-down, v0.8.0 **(owner, slim-down)**): the `release-deploy` skill keeps the rules, the questions to ask and the setup steps, and points at the tag `v0.7.0` for the reference code (release to GHCR, `make deploy-staging`, `make deploy-production`, git-cliff notes, approvals checks, back-merge). The long-term form is an opt-in Copier question when the server deploy (phase 2) starts. The Renovate GitHub App reads `renovate.json`; `make template-update` stays as a local target.
- Python 3.9 or newer is a prerequisite because the Claude hooks are Python; `make doctor` checks it.
