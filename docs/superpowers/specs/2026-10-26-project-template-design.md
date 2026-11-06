# Project template: design

Status: draft, waiting for approval · Date: 2026-10-26 · Repo: `delta-anugrah/project-template`

Audience: the engineer who builds the template, and the owner who approves it.
Markers: **(user)** = decided by the owner. **(call)** = Claude's call, owner may change it.
**(user, 2026-11-03)** marks the owner's decisions of 2026-11-03: the phase split (section 18), the release commands `make deploy-staging` and `make deploy-production` (sections 9, 10, 11, 15), `make start` as the same as `make up` in Docker, and the target renames (section 9). "Plan 5 decision N" points to the decisions list in `docs/superpowers/plans/2026-11-02-plan-5-docker-supply-chain.md`.
Everything not marked is a consequence of those decisions or a verified fact.

**Slim-down (owner, 2026-11-06), v0.8.0:** the generated project keeps only what a local-first project uses. Marked **(owner, slim-down)** in the sections it touches. Release and deploy, GHCR, Grype and the k6 load tests left the template (the `release-deploy` and `load-test` skills keep the rules and point at tag `v0.7.0`); the six deploy questions left Copier; Better Auth is email and password only, with no mail; web error reporting is the error pages plus one logging route; checks use commitlint, zizmor and osv-scanner instead of custom scripts; tool configs moved to `.config/`, `.github/` and `package.json`; `make test` runs in parallel. Plan: `docs/superpowers/plans/2026-11-06-plan-slim-down.md`. Sections 9 to 12, 15 and 18 still describe the removed flow in places: read those rows as the design the opt-in release option of phase 2 will rebuild.

---

## 1. Why

Every repo so far was set up by hand, and they drifted apart. The audit of 32 repos (2026-10-26) found:

- CI is not required before merge in most delta-anugrah repos.
- Claude rules are gitignored in one repo, so they exist on one laptop only.
- Six formatter styles are in use, and some repos have lint that never runs.
- Secrets are committed in git in several repos.
- Claude attribution shows up in commits, despite the owner's rule against it.
- Production deploys rebuild the image instead of promoting the tested one.
- 209 of 258 GitHub Action references are not pinned to a SHA.

The template makes the best patterns already proven in those repos the default for every new project, enforces them with tools instead of prose, and lets generated projects pull later fixes.

## 2. Goals, non-goals, anti-goals

Goals:

1. `copier copy` produces a repo that passes `make check` and has CI on day one, and that can deploy to staging once the server exists.
2. Production grade: secure by default, scalable, maintainable, efficient. Every rule has an enforcer.
3. Works on paid GitHub (Pro, Team, Enterprise) and on free GitHub, for private repos **(user)**.
4. Deploys to DigitalOcean first. The same pattern also runs on AWS EC2 and GCP Compute Engine **(user)**.
5. Claude Code works safely and stays on track (guards, evidence, TODO and PROGRESS).
6. Generated projects receive template improvements through `copier update`.
7. Ready for official office projects with a team after the pilot (section 18) **(user)**.

Non-goals for v1:

- Migrating existing repos onto the template.
- Presets other than Node/TS. Python/FastAPI, Go and Frappe come later.
- Managed runtimes (App Platform, Cloud Run, ECS, Kubernetes).
- SSO, passkeys and 2FA (later, as Better Auth plugins). Email and password login ships with the `auth` answer `better-auth` (6.6) **(user, 2026-11-04)**; Google, mail, verification and reset are cut **(owner, slim-down)**.
- Multi-region or high availability beyond two app containers plus a managed database.

Anti-goals (a failure even if everything technically works):

- A template so heavy that people strip it down: CLAUDE.md over 150 lines, mandatory reading lists, agent files nothing invokes.
- Rules that live only in prose.
- Security features that leak client information. Examples: keyless cosign writes private repo names to a public log, and the Mend-hosted Renovate app reads client code.
- Gates that are red from day one and then get ignored.
- Silent drift between the template and the projects generated from it.

## 3. Constraints and verified facts (2026-10-26)

GitHub plans:

- delta-anugrah is on Team. Rulesets and required PR reviews work on private repos.
- Environment required reviewers and wait timers need Enterprise for private repos. So do artifact attestations.
- The Ujigo org is on Free. Its private repos get no rulesets, no branch protection and no environments.
- Public repos get rulesets and environments on every plan.

Other constraints:

- **Repos span several orgs and personal accounts.** Private reusable workflows cannot be called across orgs, so every generated repo carries its own copies of the workflows, versioned by the template.
- **Dev machines are macOS**, with `/bin/bash` 3.2, GNU make 3.81 and `/usr/bin/python3` 3.9. Every hook, script and Makefile must work there.
- **The global `rtk` hook rewrites commands.** It is a PreToolUse hook that answers `allow` and rewrites `git push …` into `rtk git push …`. Claude Code checks deny/ask rules against the rewritten text. Hard blocks must therefore come from a project PreToolUse hook that answers `deny` (deny beats allow across hooks, and each hook sees the original command). Deny rules must also cover the `rtk …` form.
- **Node 25 and later ship without corepack.** pnpm must be installed explicitly and pinned.
- **Next.js 16.3+ `next dev` may write AGENTS.md/CLAUDE.md** when it detects an agent. Turn that off in the Next config (option `agentRules: false`; verify the name at build time).
- **GitHub merge buttons always create new commits**, including squash and rebase. A fast-forward promotion must be a ref update (API or `git push`) by an allowed actor.
- **Ref updates made with `GITHUB_TOKEN` do not trigger other workflows.** Promotion workflows must build and deploy by themselves.
- **Squash merges copy commit trailers (Co-Authored-By) into the message** unless the squash message is set to "PR title and description".
- **Renovate reads its config from the default branch only**, and scheduled workflows run only on the default branch.
- **Grype ignore rules have no expiry field.** `reason` is free text.
- **Docker published ports bypass ufw.** Bind to 127.0.0.1 or an internal network only.
- **Private forks are deleted when access to the source repo is removed.**
- **Small team.** delta-anugrah has 4 members, and PRs are authored by one account and approved by another. A required review needs at least 2 people with write access.

## 4. Shape of the template

- **Repo:** `delta-anugrah/project-template`, private. The org is the **(user)** choice; the name is a **(call)**.
- **Mirror:** `marcoabelz/project-template`, a separate repo and not a fork. It syncs automatically from the org repo with a read-only token. The owner wants both copies **(user)**; the mechanism is a **(call)**.
- **Engine:** Copier 9 or later **(call)**. The repo root holds the template's own README, docs, CI and tests. Generated content lives under `template/` (`_subdirectory`).
- **Versioning:** the template gets semver tags plus a CHANGELOG. Each generated repo records its template version in `.copier-answers.yml`. `make template-update` runs `copier update` and the result goes through a normal PR.
- **Who owns which files (call):**
  - Template-owned: `.github/workflows/`, `.github/actions/`, `scripts/`, the generic hooks/agents/skills/rules in `.claude/`, `.mcp.json`, `packages/tooling`, `packages/core`, and the `Makefile`. Project targets go in `project.mk`, which the Makefile includes. Each template-owned file starts with the header line `managed by project-template: change it upstream`.
  - Project-owned: `apps/*`, `packages/contracts`, `db/migrations/`, `deploy/` (app compose file and deploy config; phase 2), `project.mk`, project rules, and the contents of the docs.
  - Template-owned exceptions inside `apps/*` and the e2e folder are listed in `.template-owned` and carry the header: plan 3's api platform files (`apps/api/src/plugins/**` and the others listed there) and plan 4's `apps/worker/src/runtime/**`, `apps/web/src/platform/**` and `e2e/fixtures.ts` (`apps/web/scripts/**` left with the source maps **(owner, slim-down)**).
  - With `auth: better-auth` (auth plan, decision 19, **(call, auth plan)**), template-owned too, each with the header and a line in `.template-owned`: `apps/api/src/auth/better-auth.ts`, `auth.routes.ts`, `better-auth-session.ts`, `audit-events.ts`, `audit-hooks.ts`, `auth-cli.ts`, `apps/api/src/testing/auth-test-kit.ts` (under `apps/api/src/testing/**`) and `apps/web/src/platform/auth/**` (under `apps/web/src/platform/**`); `auth-mail.ts` and `packages/core/src/mail/**` were deleted **(owner, slim-down)**. Project-owned: `apps/api/src/auth/roles.ts` (what each role may do), the web pages in `apps/web/src/app/(auth)/` and the migrations.
  - Shared: `CLAUDE.md`.
  - `copier update` applies the template's diff as a 3-way merge. Local edits survive, and conflicts show up in the update PR. `file_guard` asks before Claude edits a template-owned file or `.template-owned` itself. Project extensions live in project-owned code (for example `apps/api/src/shared/`), never in template-owned `packages/core` files. The owner approved (2026-10-31) two project-owned extension files inside `packages/core`, because core reads them: `src/config/project-schema.ts` (env keys) and `src/errors/project-codes.ts` (error codes and safe messages). Core wins any name clash, and a core test fails on one.
- **Access from other orgs (call):** the template stays private. A project records the URL it was copied from: the org repo, or the `marcoabelz` mirror for personal and other-org projects. `make template-update` uses the developer's own git credentials. `template-update.yml` (the weekly issue with an optional read token) was deleted **(owner, slim-down)**.
- **Adding components later (call):** `copier update` with new `components` answers must add a component cleanly. That covers contracts, compose services, workflows and the deploy `SERVICES` list. Template CI tests one upgrade path: web only → web + api + worker.

Copier questions. `new-project` first asks the setup mode **(user)**: **quick** (Enter) asks only the owner, the repo and what you are building (plus a short project name when the repo name cannot be one), and takes every other answer from its default; **advanced** lets Copier ask every question. Every question shows what Enter gives. `make configure` (`copier update --trust --vcs-ref=:current:`) asks every question again later, with the current answers as defaults, then runs `pnpm install --no-frozen-lockfile` because new answers can add dependencies. `COPIER_ARGS` passes extra copier flags, for example `--defaults --data-file <file>` from a script.

1. `project_name`, `project_slug`, `description`.
2. `components` ("What are you building?"): any of `web`, `api`, `worker` (at least one; default `web` and `api`). `contracts` is included whenever `api` is.
3. `database`: `postgres` or `none`; default `postgres` when `api` or `worker` is chosen, else `none`. `worker` requires `postgres`.
4. `auth` (asked right after `database`): `better-auth` (email and password, users in your Postgres **(owner, slim-down)**) or `none`; default `better-auth` when `api` is chosen, else `none`; `better-auth` needs `api` and `postgres`. Quick mode takes the default **(call, auth plan)**. With `none` the render is today's, with one accepted deviation: `firstOf` (the helper that tries dev sessions, then cookies) is rendered for `none` too, so `session.ts`, `auth.test.ts` and `docs/api.md` are not byte-for-byte what they were.
5. `github_owner`, `github_repo`, `visibility` (private or public). `new-project` defaults the owner to the gh login and the repo to the folder name, and checks both before Copier runs.
6. `maintainers`: GitHub handles, used for CODEOWNERS; default the owner (quick mode: the gh login).
7. `default_locale`: `id` or `en`, asked only when `web` is chosen.

Removed questions **(owner, slim-down)**: `github_plan` (with its auto-detection in `new-project`), `required_approvals`, `domain_staging`, `domain_production`, `deploy_target` and `notifications_discord` leave with release and deploy. The `release-deploy` skill asks them at deploy time, and they return as Copier questions with the opt-in release option in phase 2. `make doctor` no longer hints about deploy, and `gh auth` there is an INFO line. `postman/environments/` keeps only `local.yaml`. A project from v0.7.0 loses these answers on `copier update` (a test renders v0.7.0 and updates it).

The first Claude session in a generated repo runs the `kickoff` skill. It runs `make doctor` and fills `docs/TODO.md` with the setup steps that are left.

## 5. Generated project layout

```text
<project>/
├─ CLAUDE.md                 # max 150 lines, fixed section order
├─ AGENTS.md -> CLAUDE.md    # symlink
├─ README.md                 # quick start in 15 minutes
├─ Makefile                  # the single entry point for local work and CI
├─ make/                     # one make file per component, plus docker.mk and supply-chain.mk
├─ Dockerfile                # one multi-target file: api, web, worker, migrator (plan 5 decision 1)
├─ compose.yml               # local: postgres, full-stack profile
├─ .env.example              # every env var; CI checks it against the schema
├─ .nvmrc .editorconfig .gitattributes .gitignore .dockerignore
├─ package.json pnpm-workspace.yaml pnpm-lock.yaml
├─ apps/
│  ├─ web/                   # Next.js (if chosen)
│  ├─ api/                   # Fastify (if chosen)
│  └─ worker/                # jobs + outbox relay (if chosen)
├─ packages/
│  ├─ contracts/             # zod schemas -> OpenAPI -> typed client
│  ├─ core/                  # config, logger, errors, ids, money, clock, db, idempotency, outbox, audit (owner, slim-down: no http client)
│  └─ tooling/               # shared eslint, tsconfig, prettier, vitest presets
├─ db/migrations/            # SQL, forward-only
├─ e2e/                      # Playwright specs, page guard (if web)
├─ playwright.config.ts      # (if web)
├─ tests/load/               # k6 scripts (owner, slim-down: removed; the load-test skill replaces it)
├─ postman/collections/  postman/environments/
├─ docs/                     # TODO, PROGRESS, CODING-STANDARD, REVIEW-CHECKLIST, architecture,
│                            # security, github-setup, adr/, runbooks/, progress/ (archive)
├─ deploy/                   # phase 2 only (owner, slim-down: not in the template today): compose.yml (app services), deploy config (data only), README.md
├─ scripts/                  # doctor, check-env-example, check-doc-links, check-workflows, ai-lint, smoke-image,
│                            # mask-secrets (+ secret-patterns.json, shared with the secret_notice hook),
│                            # gen-openapi, gen-postman, write-formatted (with api), db-env, db-safety,
│                            # db-dump-schema (with postgres), boss-migrate (with worker)
│                            # (owner, slim-down: no check-osv, check-eol, check-grype-ignores, ghcr-cleanup,
│                            # approvals-check, deploy-staging, deploy-production or github-setup)
├─ .claude/                  # settings.json, hooks/, agents/, skills/, rules/, README.md
├─ .mcp.json                 # Context7 MCP server only (template-owned)
├─ .github/                  # workflows/, actions/notify, CODEOWNERS, pull_request_template.md, renovate.json (owner, slim-down: moved from the root)
├─ .config/                  # gitleaks.toml, osv-scanner.toml (owner, slim-down: tool configs gathered here; .grype.yaml removed)
└─ SECURITY.md CONTRIBUTING.md
```

Root tidy **(owner, slim-down)**: the prettier, lint-staged and jscpd settings live in the root `package.json` (`prettier` points at `@<slug>/tooling/prettier`); `commitlint.config.mjs` stays at the root because commitlint's config search does not look inside `.config/`; gitleaks and osv-scanner get `--config .config/<file>` because they only look in the scanned folder.

Compose has no mail server: the app sends no mail **(owner, slim-down)**.

## 6. Stack preset: Node/TS monorepo

- **Shape: one repo with web, api and contracts (user).** Components are picked at creation.
- **Tooling:** pnpm workspaces with a single lockfile **(call)**. `packageManager` pins the exact pnpm version. `.nvmrc` pins the exact version of the newest Node Active LTS, and `engines` matches it.

### 6.1 web (Next.js)

Next.js App Router with strict TypeScript, Tailwind and shadcn/ui **(call)**.

- **Security headers:** `poweredByHeader: false`, a CSP and the standard security headers.
- **Server code:** `import "server-only"` in server modules. `ignoreBuildErrors` is never allowed.
- **Errors:** `error.tsx` and `global-error.tsx` show a generic message plus the request ID (or Next's error digest). A server error message is never rendered. The typed API client turns error codes into localized messages.
- **Text:** i18n message files plus a parity test across locales.
- **Data access:** through the typed client generated from `contracts`.
- **web-only projects with a database** use the same `core` package and layering inside `apps/web` (the jual-motor pattern).

### 6.2 api (Fastify)

Fastify with the zod type provider **(call)**.

- **OpenAPI:** generated from `contracts` and committed. CI regenerates it and fails on any diff.
- **Layering:** route → controller → service → repository, enforced by lint.
- **Health:** `/health` (liveness), `/health/ready` (checks the DB, returns 503 when it is down) and the app version.
- **Request handling:**
  - a request ID on every request;
  - rate limiting;
  - strict CORS;
  - body size limits;
  - graceful shutdown;
  - one global error handler and one not-found handler, both built on the core mapper (PROD-1). Fastify's default error serializer is never used for errors;
  - an `x-request-id` header: accepted when it is a valid UUID, generated otherwise, and returned on every response.

### 6.3 worker

A job queue backed by Postgres: pg-boss (plan 4 decision 1). There is no Redis in v1 **(call)**. The pg-boss schema is installed by `scripts/boss-migrate.mjs` as the migrator, after dbmate, and the worker starts pg-boss with `migrate: false` (plan 4 decision 3).

The worker runs the outbox relay. Every job:

- is idempotent;
- retries with backoff;
- lands in a dead-letter table when it is exhausted: a dead-letter handler moves it into the dbmate-managed `dead_letter_jobs` table (plan 4 decision 2);
- shuts down gracefully.

### 6.4 core package

- **config:** a zod env schema, parsed once at startup. `process.env` is banned everywhere else.
- **logger:** pino, with PII and secret redaction.
- **errors:** an AppError taxonomy and one mapper from codes to HTTP status. Unknown errors become a generic 500.
  - Errors are detected by a brand symbol instead of `instanceof` (jual-motor ADR 0007).
- **ids:** UUIDv7 for every public ID.
- **money:** integer minor units.
- **clock:** UTC and injectable, so tests can control time.
- **db:** Kysely, plus a transaction helper and row-lock helpers.
  - **Soft delete (DATA-9)** **(call, auth plan)**: a table opts in with `deleted_at timestamptz NULL` and `deleted_by text NULL`. `notDeleted(query)` keeps only live rows and `softDeleteValues(clock, actorId)` builds the two values from the injected clock and the actor, never from the request. A unique constraint on such a table is a partial index `WHERE deleted_at IS NULL`, so a deleted row never blocks a new one.
- **idempotency:** a middleware plus a table holding the key, the request hash, the stored response and an expiry (24h).
  - Same key with a different body → 422.
  - Same key while the first request is still running → 409.
- **outbox:** events are written in the same transaction as the data, and the relay publishes them after commit.
- **http client** **(owner, slim-down: removed; no app used it. A project that calls outbound services adds its own timeouts, retries for idempotent calls only, and an SSRF check for user-supplied URLs)**: timeouts, retry with jitter (idempotent calls only) and a circuit breaker.

### 6.5 database

- **Engine:** Postgres, with Kysely **(call)** and plain SQL migrations through dbmate **(call)**. This is the jual-motor pattern.
- **Roles:** two separate DB roles. `migrator` runs DDL, and `app` gets DML only (jual-motor ADR 0003). With the worker, the migrator also installs the pg-boss schema, and `app` gets row access to it only (plan 4 decision 3).
- **Soft delete grants (DATA-9)** **(call, auth plan)**: the `app` role holds no `DELETE` on a table with `deleted_at`, and `UPDATE` only on the columns it needs (for orders, `GRANT UPDATE (deleted_at, deleted_by)`). Purging old deleted rows is a later retention job under the migrator role.
- **Schema `auth`** (with `auth: better-auth`) **(call, auth plan)**: Better Auth's tables live in the Postgres schema `auth` under its default table and column names, so `auth generate` output and upgrades stay mechanical and never mix with the snake_case app tables. The base migration's default privileges cover `public` only, so the auth migration grants `app` DML on schema `auth`. `schema.gen.ts` stays `public` only. Ids are UUIDv7 strings in `text` columns (Better Auth's column type).
- **Migration rules:** migrations follow expand/contract, and an applied migration is never edited. A file guard and a CI check enforce this.
- **When they run:** the migrator image runs before the new app version starts.

### 6.6 auth

The authorization framework ships with every api **(call)**:

- **Route policies:** every route declares a policy: `public` (must also have a rate limit) or `auth` (with a permission).
- **Permissions and tenancy:** a `permit()` helper and a tenant-scope type (tanam-backend pattern). Asking for another tenant's row returns 404.
- **Session:** a pluggable session resolver, with a dev/test implementation.
- **Coverage test:** it fails on any route without a declared policy.

#### Login (Better Auth)

With the `auth` answer `better-auth` (default when `api` is chosen) the template also ships login, self-hosted in the project's Postgres **(user, 2026-11-04: scope; the choices below are call, auth plan, decisions 3 to 18 of `docs/superpowers/plans/2026-11-04-plan-auth.md`)**. SSO, passkeys and 2FA come later as Better Auth plugins **(user)**.

- **Tenant:** a Better Auth organization. Signing up creates a personal organization named `Personal` with the user as `owner`; a new session starts in the user's oldest membership. The heal that creates a missing personal organization at sign-in is create-only: it never joins an existing organization, so a removed member is not re-added and a squatted slug gives nothing.
- **Permissions:** the project-owned `apps/api/src/auth/roles.ts` maps `owner`, `admin` and `member` to permissions. A member row may hold several roles (`"admin,member"`): the union counts, and an unknown role adds nothing. Better Auth's own organization endpoints keep its default access control.
- **Resolver:** `betterAuthSessionResolver` reads the session (no cookie cache, so a revoked session ends at once), then the member row of the active organization. No session, no active organization or no member row is anonymous (401), never a guessed tenant. With `AUTH_DEV_SESSIONS=true` (local and test only) `firstOf(devSessionResolver(), betterAuthSessionResolver(...))` lets the dev headers win. `firstOf` renders for `auth: none` too (accepted deviation from "the none render is today's").
- **Mount:** `/auth/*` (GET and POST), policy `public` with 60 requests a minute per client, no session lookup, hidden from OpenAPI. The client address is Fastify's `request.ip`: the bridge overwrites `x-forwarded-for`, and Better Auth reads only that header. `AUTH_BASE_URL` must be an origin (no path, query or hash), because the bridge and Better Auth's base path both assume `/auth` at the root.
- **Better Auth's database option** is `{ db, type: "postgres", schemaName: "auth", transaction: true }`, not the Kysely adapter form, which `auth generate` cannot read.
- **Rate limits:** on in every `APP_ENV`, stored in the database (SCALE-1), 100 a minute overall and 5 for sign-in and for sign-up **(owner, slim-down)**.
- **Email and password only** **(owner, slim-down)**: passwords are 12 to 128 characters; no mail, so no email verification and no password reset. Sign-up signs the user in at once (`autoSignIn: true`, `requireEmailVerification: false`) and writes only `auth.sign_up`. A taken email gets 422 `USER_ALREADY_EXISTS_USE_ANOTHER_EMAIL`, so sign-up reveals that an account exists: accepted for local-first; verification brings the answer that looks like success back. Organization invitations stay but send no mail (`sendInvitationEmail` is not set): the inviter shares the invitation id by hand until mail is added, and accepting needs no verified email (`requireEmailVerificationOnInvitation: false`; Better Auth would otherwise demand one because ids come from our `generateId`).
- **Origin and CSRF checks** are forced on (`advanced.disableOriginCheck: false`, `disableCSRFCheck: false`): Better Auth 1.7.15 turns them off under `NODE_ENV=test`, which the tests proved.
- **Cookies:** Better Auth's defaults (`httpOnly`, `SameSite=Lax`), `Secure` in staging and prod, host-only unless `AUTH_COOKIE_DOMAIN`. Sessions last 7 days and renew after 1 day. `trustedOrigins` is `API_CORS_ORIGINS` and CORS sends credentials.
- **Errors (PROD-1 exception):** Better Auth's 4xx bodies (`{ code, message }`, read by `better-auth/react`) pass through; any 5xx or thrown error becomes the generic 500 envelope.
- **Audit (DATA-8):** `audit_log.tenant_id` is nullable (auth events happen before any tenant). Events: `auth.sign_up`, `sign_in`, `sign_in_failed`, `sign_out`, `member_role_changed`, `member_removed`, `member_added` (the verify and reset events left with mail **(owner, slim-down)**). `data` never holds an email, password, token or IP.
- **Web** (with `web`, `api` and `better-auth`): pages `/sign-in`, `/sign-up` (which goes to `/account` on success) and `/account` **(owner, slim-down)**. The client gets its base URL from the server at runtime, so one image serves every environment. `AuthProvider` and the session refresh live in the `(auth)` route group, not the root layout: TSX is never `.jinja`, so the root layout cannot be conditional **(call, auth plan)**. The refresh therefore runs only on auth pages. Server-side page gating is later work.
- **Release:** `v0.7.0`; plan 7 keeps `v0.9.0`.

### 6.7 example module

One small end-to-end module; the builder picks the domain. It must show all of these:

- validation and authz;
- a transaction with an idempotency key;
- an outbox event;
- cursor pagination;
- an audit log entry;
- a soft delete (`DELETE /orders/:id`, permission `orders:delete`): one transaction marks the row, writes the audit entry and the outbox event, and the `app` role cannot hard-delete **(call, auth plan)**;
- unit, integration and e2e tests;
- Postman requests.

A skill removes the module cleanly once the project no longer needs it.

## 7. Coding standard

`docs/CODING-STANDARD.md` lists every rule with these fields: ID, rule, why, enforced by, exceptions.

- CLAUDE.md quotes at most 15 core rules, by ID.
- Path-scoped `.claude/rules/*.md` carry the details for each area.
- A test fails when any doc cites an unknown rule ID or a path that doesn't exist (autograde pattern).

Rules marked ★ were required by the owner **(user)**. All the others are agreed **(user)** unless marked **(call)**.

| ID | Rule | Enforced by |
| --- | --- | --- |
| SEC-1 | Validate every external input with a schema at the edge; reject unknown keys | schema in every route, route test |
| SEC-2 | Authz on the server, deny by default. User, tenant, role and price come from the session or the DB, never from the request body. Another tenant's row returns 404 | route-coverage test, cross-tenant test |
| SEC-3 | SQL only through Kysely with parameters. Identifiers come only from constants | lint ban on raw interpolated SQL (allowlist) |
| SEC-4 | No secrets in code or git. `.env*` is ignored except `.env.example`. Production refuses to start with default credentials | gitleaks (hook + CI), startup check |
| SEC-5 | Security headers and CSP, strict CORS, cookies with httpOnly + secure + sameSite | e2e header test |
| SEC-6 | Webhooks: HMAC over the raw body, a timestamp, a timing-safe compare, and dedupe by event ID | example + unit tests |
| SEC-7 | URLs supplied by users are fetched only after a check that refuses private and internal addresses **(call; owner, slim-down: the SSRF-safe client left core)** | review checklist |
| SEC-8 | Rate limits on public routes; limits on body and upload size | route-coverage test |
| SEC-9 | Staging and local environments never hold production data. Seeds and fixtures are synthetic **(call)** | review, runbook |
| PROD-1 | ★ No raw error ever reaches a user. One error taxonomy and one mapper. Every error response is `{ error: { code, message, requestId } }`, where `code` is stable and `message` is safe, localizable text. A response never carries a stack, SQL, driver text, file path or internal ID. Unknown errors become a generic 500. Validation errors list only field names and codes. DB errors are mapped (unique violation → 409). One global error handler and not-found handler in the API; generic error pages in the web. Exception: Better Auth's own 4xx bodies (`{ code, message }`) pass through the `/auth` routes **(call, auth plan)** | mapper unit tests, error-leak integration test, a template test that the web error pages never read the error message **(owner, slim-down: `e2e/errors.spec.ts` is gone)** |
| PROD-2 | ★ Logs make any error easy to find. They are structured JSON (pino) with fixed fields on every line: `time` (UTC), `level` (the label, such as `error`), `msg`, `project`, `env`, `release` (`<version>+<short sha>`), `source` (`api`, `worker` or `frontend`); inside a request also `requestId`, `method`, `route`, `status`, `durationMs`, `userId`/`tenantId` (internal IDs only). Error lines add `errorCode` and `err` (`type`, `message`, `stack`, `at` as the first frame outside `node_modules` and `node:` written `<path from repo root>:<line>`, and the `cause` chain). The names match the Grafana alert rule, which groups by `project`, `env` and `err.type` **(owner decision 2026-10-27: one name per field, no `service` or `version`)**. The request ID appears on every log line and response, and it travels with outbound calls, jobs and outbox events. PII and secrets are redacted. Levels: `error` for 5xx and unhandled errors, `warn` for degraded dependencies, `info` for one line per request; `debug` is off in prod. No `console` | `no-console` lint, logger unit tests (fields, redaction), request-ID propagation test |
| PROD-3 | Every outbound call has a timeout. Only idempotent calls retry (with backoff and jitter). Flaky dependencies get a circuit breaker | review checklist **(owner, slim-down: the core client and its lint ban are gone)** |
| PROD-4 | Liveness, readiness and version endpoints; graceful shutdown | smoke test |
| PROD-5 | Config is parsed once from the schema. Every variable is listed in `.env.example` ★ | lint + `check-env-example` |
| DATA-1 | ★ Writes with several steps run in one transaction. No external calls inside a transaction; use the outbox | integration tests, review checklist |
| DATA-2 | ★ No race conditions. A check followed by a write must be atomic: a unique constraint, an atomic update, `SELECT … FOR UPDATE`, or a version column | concurrency integration tests |
| DATA-3 | ★ POST routes with side effects (payments, orders, sends) require an `Idempotency-Key`. Incoming webhooks are deduped by event ID | route policy + route-coverage test |
| DATA-4 | Money is stored as integer minor units, never as a float | branded type, lint |
| DATA-5 | Time is stored in UTC (`timestamptz`) and converted only for display. The clock is injected | lint ban on `new Date()` outside core and tests |
| DATA-6 | Public IDs are UUIDv7. Sequential IDs are never exposed | type + review |
| DATA-7 | Migrations are forward-only and follow expand/contract. An applied migration is never edited | file guard + CI |
| DATA-8 | An audit log records sensitive actions: auth events, role changes, deletes, admin actions | example + auth audit integration test (with Better Auth) + review |
| DATA-9 | Business rows are soft-deleted; the app role holds no DELETE on a table with `deleted_at` **(call, auth plan)** | integration test over `information_schema`: fails for any `public` table with `deleted_at` where `app` has `DELETE` or a table-wide `UPDATE` |
| SCALE-1 | App processes are stateless: no in-memory state shared across requests | review |
| SCALE-2 | Heavy or slow work goes to the worker | review |
| SCALE-3 | Every list endpoint uses cursor pagination with a maximum page size | route test |
| SCALE-4 | Jobs are idempotent, retry with backoff, and dead-letter when exhausted | worker tests |
| EFF-1 | No N+1 queries. Frequent queries have an index. New heavy queries come with an EXPLAIN in the PR | integration tests, PR template |
| EFF-2 | A cache always has an explicit TTL or invalidation rule | review |
| MAINT-1 | ★ No hardcoded strings or magic numbers. UI text goes in i18n files. Fixed values (statuses, roles, error codes, limits, event/queue/cache keys) go in constants or enums. Values that differ per environment go in config. Exceptions **(call)**: import paths, test names, log message text | `no-magic-numbers`, i18n `no-literal-string` in JSX, union types |
| MAINT-2 | Code is organized in feature folders with the layering route → controller → service → repository. Modules talk to each other only through services | eslint boundaries / `no-restricted-imports` |
| MAINT-3 | TypeScript strict, plus `noUncheckedIndexedAccess`, `noImplicitOverride` and `verbatimModuleSyntax`. No `any`, no `@ts-ignore` | tsc + lint |
| MAINT-4 | Zero lint warnings. Every disabled rule states a reason | `--max-warnings 0`, `require-description`, `reportUnusedDisableDirectives` |
| MAINT-5 | One formatter (Prettier). Limits on file and function size | lint |
| MAINT-6 | Decisions with lasting impact get an ADR that names its enforcer | PR template |
| MAINT-7 | ★ Docs change with the code, so no doc goes stale. `docs/DOCS-MAP.md` maps each code area to the docs it affects. Every path cited in docs exists. TODO and PROGRESS stay current | `scripts/check-doc-links.mjs` (every cited path exists), the `docs_guard` Stop hook, the `docs-sync` agent and review; the PR's `Docs:` line records what changed **(owner, slim-down: `check-docs-impact` and its `pr-lint` job are gone)** |
| MAINT-8 | ★ Comments only where the why isn't obvious, at most one line each. No commented-out code. A longer explanation goes in an ADR or doc, linked in one line | review checklist and the `rule-reviewer` agent; ESLint's eslint-comments plugin requires a reason on every lint-disable comment **(owner, slim-down: `check-comments` is gone)** |
| MAINT-9 | ★ SOLID: one responsibility per module and per function. Services depend on interfaces and are wired in one composition root. Extend through adapters or strategies instead of editing callers. Interfaces stay small | lint limits **(call)**: `max-lines` 300, `max-lines-per-function` 50, `complexity` 10, `max-params` 4; layering rules; review checklist |
| MAINT-10 | ★ DRY: one source of truth for logic, constants and types. Shared code moves to `packages/core` or to the feature module that owns it. Tests may repeat for clarity | jscpd in `make check` **(call)**: clones of 70+ tokens fail; tests and generated files are excluded |
| GIT-1 | ★ Conventional Commits in English. No AI attribution anywhere (commits, PR bodies, squash messages, tags, release notes): no `Co-Authored-By: Claude` / `Claude Code` trailers, no "Generated with Claude Code" lines | commitlint with its `no-ai-attribution` rule, in the `commit-msg` hook and on the PR title in `pr-lint`; PR bodies, tags and release notes are review only **(owner, slim-down)**; `attribution` settings left empty |
| GIT-2 | Branch names follow `<type>/<kebab>`. A warning fires above 400 changed lines in a PR | CI check |

Tool configs:

- **ESLint:** flat config with `recommendedTypeChecked` and boundaries (jual-motor / eo-web).
- **Prettier:** the defaults plus `printWidth: 100`.
- **Git hooks:** husky 9 with lint-staged, commitlint and gitleaks staged scanning. No hook may use `|| true`.
- **Duplication:** jscpd, configured in the `jscpd` key of `package.json` **(owner, slim-down: was `.jscpd.json`)** (MAINT-10).
- **Comments:** review and the eslint-comments reason rule (MAINT-8); `scripts/check-comments.mjs` is gone **(owner, slim-down)**.

## 8. Testing

All layers below were agreed **(user)**.

| Layer | What | Notes |
| --- | --- | --- |
| Unit | Vitest, files next to the code | Mock only process boundaries: vendor HTTP, payments, LLM, mail, clock |
| Integration | Vitest project `*.int.test.ts` on real Postgres | Migrations run in globalSetup. Each test rolls back its transaction or uses its own tenant. Never assert on SQL strings |
| Concurrency | Parallel requests | Covers idempotency, stock/limits and unique constraints |
| Security | Route-coverage test; cross-tenant (IDOR) suite; e2e checks of headers and CSP | The route allowlist needs a reason per entry |
| Error leak **(user)** | A test-only route throws an error whose message contains a canary string, and a DB error is forced | The response may hold only `code`, the generic message and `requestId`: never the canary, a stack, SQL or a path. The same `requestId` must appear in the captured log line with the full error. e2e checks the error pages the same way **(owner, slim-down: the web has no test-only throw route or error e2e; the template test that bans reading `error.message` in the error pages guards the web)** |
| Contract | OpenAPI regenerated and diffed in CI; responses validated against the schema in integration tests | Run the Postman collection in CI if the Postman CLI works without an account; otherwise schema validation is the gate |
| Migration | All migrations applied to an empty DB, then a schema drift check | Expand/contract is checked in review |
| E2E | Playwright against the production build and a test DB, desktop + mobile | A page guard fails the test on console errors and failed requests. Outbound requests are blocked. No fixed sleeps. Trace kept on failure. axe accessibility checks on key pages |
| Smoke | Image smoke before deploy; post-deploy smoke through the public URL | Before deploy: starts, healthy, right version, non-root. After deploy: version, readiness, headers, one read-only business flow |
| Load | k6 per critical endpoint **(owner, slim-down: no scripts in the project; the `load-test` skill keeps the rules and points at tag `v0.7.0`)** | Run on demand against staging before big releases; not part of PR CI |
| Restore drill | Quarterly issue with a checklist | Restore the latest backup into a scratch DB, then run smoke |

DB safety: tests refuse any non-local DB host and require a `cluster_name` marker on the DB (eo-web pattern). DB URLs are never printed.

Gates:

- **No skips:** a skipped or `.only` test fails CI. `--passWithNoTests` is banned.
- **Coverage:** v8 thresholds per logic directory (`packages/core`, services). Start at 80% lines and 75% branches **(call)**. They are tuned during the pilot and never lowered after v1.
- **Definition of Done** (in CLAUDE.md):
  - `make check` is green.
  - Add `make test-integration` when queries or migrations changed, and `make e2e` when a user flow changed.
  - Paste the counts. Anything not run is reported as NOT RUN with the reason. Skipped is never passed.
- **CI order:**
  1. quick: format, lint, typecheck, unit, contracts, env-example check, ai-lint.
  2. integration: Postgres service, migrations from empty, drift check.
  3. e2e: runs nightly on `dev` and on PRs that touch `apps/web`, `e2e`, `playwright.config.ts`, `packages/core` or the lockfile **(call)**; it has no `workflow_call` trigger any more **(owner, slim-down)**.

## 9. Docker, Makefile, local development

Docker and a Makefile are mandatory in every project **(user)**.

Dockerfile (one per app, or one multi-target file):

- Multi-stage: deps → build → runtime.
- The base image `node:<exact>-<variant>@sha256:…` comes in as an ARG that Renovate manages.
- BuildKit cache mounts.
- Install with `pnpm install --frozen-lockfile --ignore-scripts` in the deps stage, with explicit build allowances, then `pnpm --filter <app> deploy --prod --ignore-scripts` per app for its runtime dependencies (plan 5 decision 3; this replaces a single `pnpm install --prod`).
- pnpm is installed explicitly, not through corepack.
- The runtime stage has no npm, pnpm or yarn.
- Runs as a non-root user, with OCI labels (source, revision, version) and a separate `migrator` target.
- `HEALTHCHECK` (plan 5 decision 6): web and api ask `GET /health`; the worker passes while its heartbeat file is younger than 30 s; the `migrator` has none, because it runs once and exits.
- No secrets in build args. Use `--mount=type=secret` instead.
- The `.dockerignore` is allowlist-style and excludes `.env*`, `.git`, `.claude` and `docs`.
- The web image reads the api's address at runtime **(call, plan 6)**. `NEXT_PUBLIC_API_URL` became `PUBLIC_API_URL`, read on the server per request through `loadPublicApiUrl` in `packages/core` (`proxy.ts` builds the CSP `connect-src` from it), with no build arg. One web image therefore serves every environment (promotion by retag, which kept the digest, left with the release flow **(owner, slim-down)**). Same-origin was rejected: it needs a rewrite target fixed at build time or a proxy route this spec does not have.

`compose.yml` for local work:

- Postgres pinned by digest, with a healthcheck and the `cluster_name` marker.
- A `full` profile that runs the real app images.
- Ports bound to 127.0.0.1.

Local modes **(call)**:

- `make dev`: services run in Docker and the apps run on the host, for fast reload. It starts every app target at once (`api-dev`, `web-dev`, through `DEV_TARGETS`); `make api-dev` is Postgres plus the api, and the worker runs with `pnpm --filter @<slug>/worker dev`.
- `make up`: the full stack runs in Docker with production-like images. `make down` stops it.
- `make start` **(user, 2026-11-03)**: the same as `make up`; it builds the images and runs the whole stack in Docker. There is no host-run production mode.

Makefile:

- Compatible with GNU make 3.81, every target `.PHONY`, plus a `help` target.
- CI runs `make ci`, after one secrets scan: `_verify.yml` installs gitleaks and runs `make secrets-scan` first, with the range in the `BASE_SHA` and `HEAD_SHA` environment variables (plan 5 decision 10). `make ci` is `check` and `audit` (plus `db-check` and `coverage` with a database); `audit` needs Docker and network, so it stays out of `make check` **(call, plan 5; owner, slim-down: `check-renovate` was removed, the hosted Renovate App needs no config check)**.
- Renames **(user, 2026-11-03)**: `fmt` became `format` and `fmt-check` became `check-format`; `lint-workflows` merged into `check-workflows`. The old names stay as aliases for one version and print "use the new name". `e2e` is unchanged. `check-workflows` always runs the policy check; it runs actionlint and zizmor when Docker is reachable, prints a skip notice locally without Docker, and fails when `CI=true` **(call, plan 5)**.

Targets:

| Group | Targets |
| --- | --- |
| Setup | `doctor`, `setup` |
| Run locally | `dev`, `api-dev`, `web-dev`, `start`, `up`, `down` |
| Checks | `check`, `format`, `check-format`, `lint`, `typecheck`, `check-workflows`, `ci`, `mask` (masks secrets in piped text, `cmd | make mask`) **(user, 2026-11-03)** |
| Supply chain | `audit`, `secrets-scan` (range from `BASE_SHA` and `HEAD_SHA`) **(owner, slim-down: `check-renovate`, `check-grype-ignores`, `scan` and `scan-image` removed; the `release-deploy` skill covers the image scan)** |
| Tests | `test`, `test-integration`, `e2e`, `load` **(owner, slim-down: removed)**, `smoke`, `deploy-test` (phase 2) |
| Build | `build`, `web-build`, `api-docs` |
| Database | `db-up`, `db-migrate`, `db-new-migration NAME=`, `db-reset` (local only, guarded) |
| Release **(owner, slim-down: removed from the template; the `release-deploy` skill points at tag `v0.7.0`)** | `deploy-staging`, `deploy-production` (optional `V=`) **(user, 2026-11-03)**; phase 2: `rollback ENV= V=`, `status ENV=`, `logs ENV= RID=` |
| Repo | `github-setup`, `template-update` (stays as a local target; its workflow and skill are gone **(owner, slim-down)**) |

Release commands **(user, 2026-11-03; owner, slim-down: removed from the generated project in v0.8.0. The `release-deploy` skill keeps the rules and the setup steps and points at the tag `v0.7.0` as reference code, or at main commit `0ff2d66` until that tag exists. They return as an opt-in Copier question when the server deploy, phase 2, starts)**:

- `make deploy-staging` (was `make promote-staging`) builds the images through `_image.yml` and moves the `staging` ref.
- `make deploy-production` (was `make release V=`) needs no `V=`. It reads the latest GitHub Release, shows the commits since then, and suggests the next semver from the Conventional Commits. Enter accepts the suggestion, then a y/N prompt confirms. `V=` stays optional for non-interactive runs. Production retags the same image digest, with no rebuild.
- A push to `dev` builds no image.
- In phase 1 both commands stop after the GHCR image, the tag and the GitHub Release. They print a clear message that the server deploy is not active yet (phase 2): `The server deploy is not active yet (phase 2): no server was changed.`
- In phase 1 `make deploy-production` dispatches `release.yml` on every plan, Free included **(call, plan 6)**. The local Free-plan release in section 15 exists to keep the prod SSH key off GitHub; phase 1 has no key, so `scripts/release` ships with the server deploy (plan 8).
- Release mode **(call, plan 6)**, one function used locally and in `release.yml`: `normal` when `origin/main` is an ancestor of `origin/staging` (the target is the staging HEAD and `main` fast-forwards to it); `hotfix` when it is not and the `main` HEAD carries no `v*` tag (the target is the `main` HEAD, which `release.yml` verifies, runs e2e on and builds first, with no branch move); otherwise `blocked`, with the message in section 10. The post-deploy image smoke of a hotfix arrives with the server deploy (phase 2); template CI keeps smoking the images.
## 10. Branch flow

**(owner, slim-down: the staging and main moves, the approvals checks, the hotfix back-merge and the `flow-guard` job left the generated project in v0.8.0; they live in the `release-deploy` skill. `dev` stays the default branch and every PR goes into it.)**

The flow is dev → staging → main **(user)**.

Branches:

- **`dev`:** the integration branch, with no server **(user)**. It is the GitHub default branch, so feature PRs, Renovate config and scheduled workflows all live there **(call, required by the Renovate constraint)**.
- **Feature branches:** `<type>/<kebab>`, cut from `dev`, with a PR back into `dev`, squash merge, CI `verify` green, and review according to the plan (section 15) **(user)**.
- **`staging`:** has a room on a server. It moves only through `make deploy-staging` **(user, 2026-11-03)**, a fast-forward to a `dev` commit with green CI **(user)**.
- **`main`:** has a room on a server. It moves only through `make deploy-production` **(user, 2026-11-03)** (a fast-forward to the staging commit that passed QA) and through hotfix PRs **(user)**.
- **Tags:** `vX.Y.Z` on `main` is the production release **(user)**.

Hotfix: cut `hotfix/*` from `main` and open a PR into `main` (merged by a maintainer). Then:

1. The image is built once.
2. CI, integration, e2e and image smoke run.
3. `make deploy-production` deploys it to prod, with post-deploy smoke and auto-revert (the server part arrives in phase 2).

A workflow then opens a back-merge PR `main → dev`, which is the only PR type allowed to merge with a merge commit. Hotfixes skip the staging server, protected by the gates above **(call)**. The next normal release refuses to run until `main` is an ancestor of `staging`, which means the back-merge has been promoted. The error message says exactly that: `main is not an ancestor of staging: merge the back-merge PR (main into dev), run make deploy-staging, then run make deploy-production again.` **(call, plan 6: the release mode that decides this is in section 9; the state is "blocked" only when the `main` HEAD already carries a `v*` tag, otherwise it is a hotfix release.)**

The scripts check before moving any ref:

- the move is a fast-forward;
- CI is green on the exact SHA;
- every commit in the range comes from a PR with at least `required_approvals` approvals from people other than the PR author **(user: approval must work on free plans too)**. **(owner, slim-down: `required_approvals` is no longer a Copier question; the `release-deploy` skill asks it at deploy time, and the rules below describe the v0.7.0 reference code.)** This check runs on every plan; on Free it is the main enforcement. Two **(call)** details:
  - PRs opened by bots (Renovate) still need a human approval, and no account is exempt.
  - `required_approvals: 0` is allowed for solo repos. `deploy-staging` and `deploy-production` then label the release "unreviewed" in their output and in the GitHub Release notes: `Unreviewed release: required_approvals is 0, so no commit in it needed an approval.`
  - How approvals are counted **(call, plan 6)**: a commit passes when at least one merged PR into `dev` or `main` is associated with it and that PR has at least `required_approvals` distinct reviewers whose latest review is `APPROVED` (a later `COMMENTED` review does not replace it), not counting the PR author or any `[bot]` login. A review counts only when its author is an `OWNER`, `MEMBER` or `COLLABORATOR` and it was made on the PR's merged head sha. With `required_approvals: 0` no lookup runs.
  - CI green **(call, plan 6)** means the latest check run named `verify / verify` on the exact SHA has conclusion `success` and comes from the `github-actions` app; queued, in progress, missing or from another app is not green.
  - First runs **(call, plan 6)**: with no `staging` branch, `promote.yml` creates it and the approvals range is every commit reachable from the target except the root commit (the rendered initial commit has no PR); with no release yet, the release range starts the same way.
- prod needs a typed confirmation of the version.

## 11. CI/CD and deploy

**(owner, slim-down: only `ci.yml`, `_verify.yml`, `pr-lint.yml` and `e2e.yml` remain in the generated project. `_image.yml`, `promote.yml`, `release.yml`, `backmerge.yml`, `eol.yml`, `renovate.yml`, `ghcr-cleanup.yml` and `template-update.yml`, their scripts, `make/release.mk` and `cliff.toml` are removed and kept as reference in tag `v0.7.0`. The Renovate GitHub App reads `.github/renovate.json`. `e2e.yml` loses its `workflow_call` and runs on PRs and nightly only. The rows below that name a removed workflow are history until the opt-in release option returns.)**

Every workflow:

- pins actions to a SHA with a version comment;
- sets `permissions: {}` at the top and grants per job;
- has `timeout-minutes`;
- shares one concurrency group per environment for deploys, with no cancel;
- uses `persist-credentials: false`;
- never uses `pull_request_target`;
- skips with a notice when an optional secret is missing (except deploy, which fails).

| Workflow | Trigger | Does |
| --- | --- | --- |
| `_verify.yml` | reusable | gitleaks over the commit range (`make secrets-scan`), then `make ci` with a Postgres service; uploads reports |
| `ci.yml` | PR into dev/main, push to dev | `_verify` |
| `_image.yml` | `workflow_call` (inputs `sha` and `name`; plan 6 calls it) + dispatch; never on push | `check-grype-ignores`, then one matrix leg per image target, `linux/amd64` only: pushes `ghcr.io/<owner>/<repo>/<target>:sha-<40>` with SBOM + max provenance, Grype scans the pushed digest, and the `digests` output is one JSON object of target to digest (each leg uploads its digest as the artifact `digest-<name>-<target>`, so two callers in one run do not collide) |
| `e2e.yml` (if web) | **(owner, slim-down: no `workflow_call`)** `workflow_call` with an optional input `sha` (callers: `promote.yml` always, with the promoted SHA, and `release.yml` for a hotfix only; plan 6); nightly 02:00 UTC on dev; PRs into dev/main that touch `apps/web/**`, `e2e/**`, `playwright.config.ts`, `packages/core/**` or `pnpm-lock.yaml` | `make e2e`; uploads the traces on failure |
| `promote.yml` | dispatch (`make deploy-staging`) **(user, 2026-11-03)** | Resolves the SHA (dev HEAD by default) → runs the checks → builds images once through `_image.yml` (`sha-<40>` with SBOM + provenance attestations) → Grype scans by digest → moves the `staging` ref. Phase 2 adds: deploys staging → smoke → records the deployed digests → notify |
| `release.yml` | dispatch (`make deploy-production`; `V=` is optional only for the make target, the workflow input `version` is required) **(user, 2026-11-03)** | Checks the release mode (section 9) and the version (above the latest release, no GitHub Release yet, not tagged at another commit; a hotfix does not need `main` to be an ancestor of `staging`) → runs the checks → moves the `main` ref (normal releases) → tags `vX.Y.Z` → retags the digest (`imagetools create`, no rebuild) → creates a GitHub Release. Phase 2 adds: staging is healthy on that SHA → deploys prod → smoke through the public URL → notify. A hotfix SHA builds and scans its image first. On Free plans the same steps run locally through `scripts/release` (section 15). Release notes **(user: every new feature and fix is listed)**: git-cliff over the commits since the previous tag, skipping merge commits. They are grouped as Breaking changes, Features, Fixes, Security, Performance and Other, and each line links its PR. Upgrade notes follow: env vars added or removed in `.env.example`, and migrations added under `db/migrations/`. The notes go into the annotated tag and the GitHub Release. The release fails if a commit in the range isn't a Conventional Commit, or if the notes are empty. `make release-notes V=` previews them, and `release-gate` checks them against the PRs merged since the last tag |
| `pr-lint.yml` | PR opened, edited, synchronized or reopened | commitlint on the PR title only, passed through `env:` **(owner, slim-down)**: the Conventional Commit format and the `no-ai-attribution` rule; no body checks (the Docs line and the body are review), no `check-pr`, no `check-docs-impact`, and the `flow-guard` job (PR base `dev`, or `main` for `hotfix/*`) is gone |
| `rollback.yml` | dispatch | Env, version and typed confirmation → checks the image exists → rolls back with no migrations → smoke |
| `backmerge.yml` | push to main that is not a fast-forward | Opens a PR `main → dev` **(call, plan 6)** titled `chore: back-merge main into dev`, exactly when the `main` HEAD is not an ancestor of `dev` and no open PR `main → dev` exists. In git terms this is "a push that is not a fast-forward": after a normal release `main` equals a staging commit that `dev` already holds. It uses the App token and skips with a notice without the App secrets |
| `scan-deployed.yml` | daily 01:17 UTC + dispatch | Grype on the recorded deployed digests; one issue per environment is opened or updated, labelled `security` |
| `eol.yml` | monthly | endoflife.date for nodejs, postgresql and the base OS; opens an issue when end of life is ≤ 90 days away or past |
| `renovate.yml` | weekly + dispatch | Self-hosted Renovate with a GitHub App token |
| `ghcr-cleanup.yml` | weekly | Keeps `v*` and the last N `sha-*` images; dry run first |
| `restore-drill.yml` | quarterly | Opens the restore checklist issue |
| `template-update.yml` | weekly | Opens an issue when a newer template tag exists **(call, plan 6)**: Mondays 05:00 UTC plus dispatch; it reads `_src_path` and `_commit` from `.copier-answers.yml`, checks only GitHub sources (`gh:o/r`, `https://github.com/o/r(.git)`, `git@github.com:o/r.git`; any other source prints a notice), reads the template's tags with the optional secret `TEMPLATE_READ_TOKEN` (without it the job skips with a notice), and creates or updates one open issue labelled `template-update`. `make template-update` runs `copier update --trust --defaults --conflict rej` and then `pnpm install --no-frozen-lockfile` |

Staging digests and the App token **(call, plan 6)**:

- `promote.yml` records the digests it built as the artifact `staging-digests-<40-char sha>` (the `digests` JSON, retention 90 days). `release.yml` promotes only from that artifact, found through the artifacts API and checked to come from a successful `promote.yml` run, never from a tag. An expired artifact fails the release with "run make deploy-staging again". Phase 2 may move this record to the Deployments API.
- Ref moves, tags and releases use a GitHub App token minted from `RENOVATE_APP_ID` and `RENOVATE_APP_PRIVATE_KEY`, the one App section 15 sets up "for Renovate and promotion" (write on `contents`, `workflows` and `pull-requests`). `GITHUB_TOKEN` cannot move a branch onto commits that change `.github/workflows/`, is no ruleset bypass actor, and its pushes trigger no workflows. `promote.yml` and `release.yml` fail when the secrets are missing (deploy fails, never skips); `backmerge.yml` skips with a notice.

Record the deployed digests somewhere the daily scan can read without prod SSH, for example the GitHub Deployments API. The state file on the server stays the source of truth for rollback.

Deploy adapter (VPS: DigitalOcean Droplet, EC2 or GCE) **(user: DO first; call: details)**:

Servers are built and run by `infra`, which follows the `infra` spec (`infra/docs/superpowers/specs/2026-10-27-server-standard-design.md`). This template ships only the project side of a deploy and must match these `infra` controls:

- **Servers and rooms:** `infra` creates each project-environment as a room with its own OS user, directory and compose project (`infra` 4.1). Staging and production may share one server for now as separate rooms; separate servers stay the target (`infra` ROOM-2). Ubuntu LTS with unattended security upgrades.
  - **Network:** no public inbound ports. Web traffic comes through a Cloudflare Tunnel (`infra` NET-1), admins reach SSH only over ZeroTier (`infra` ACC-1), and CI reaches SSH through the tunnel with a Cloudflare Access service token (`infra` DEP-2). Cloud firewall and ufw as in `infra` NET-2.
  - **Docker:** installed and configured by `infra` (`infra` CTR-1, CTR-2).
- **Proxy:** the edge Caddy is a host service that `infra` installs and owns, behind `cloudflared`, speaking plain HTTP on 127.0.0.1. Each room publishes its web port on 127.0.0.1 only; there is no shared Docker network.
- **Database:**
  - Prod uses a managed PostgreSQL with point-in-time backups (DigitalOcean Managed PostgreSQL; RDS on AWS, Cloud SQL on GCP), or a database that `infra` runs for the room as a separate data project (`infra` ROOM-6). One cluster per project is recommended; the fallback is a shared cluster with its own database and roles per project.
  - Staging uses an `infra`-run data project. The project's server compose holds app services only, never the database.
  - Separate `migrator` and `app` roles.
- **Deploy scripts:** `ssh-entry` (forced command: `deploy|rollback|status <env> <version>` and read-only `logs <env> <request-id>`, which backs `make logs ENV= RID=`), `deploy.sh` and server setup are generic, root-owned and owned by `infra` (`infra` DEP-1, DEP-5). They started from the ujigo scripts.
  - CI uses a pinned host key (`StrictHostKeyChecking=yes`) and never appleboy ssh-action. The GHCR read token arrives on stdin and is short-lived.
- **What the project ships (`infra` DEP-5):** every release image carries the app compose file and a data-only deploy config: `SERVICES`, `HEALTH_PATH`, `MIGRATE_CMD`, `MIGRATE_STATUS_CMD`, `BACKUP_CMD` (commands that run inside containers) and `REQUIRED_ENV`. `deploy.sh` reads them from the exact image digest and rejects anything outside its policy (privileged, host network or PID, extra capabilities, host paths outside the room, the Docker socket, ports not on 127.0.0.1, missing limits or healthchecks). No git checkout on the server and no file copy from CI.
  - Template CI checks the generated compose against the same policy, so a project learns about a rejection before it deploys.
- **Secrets:**
  - App secrets live in `/etc/<project>/<env>.env` (root, 0600). `deploy.sh` checks them against the `REQUIRED_ENV` list generated from the env schema.
  - GitHub holds only the per-environment SSH key, known_hosts, the SSH hostname, the Cloudflare Access service token and the Discord webhook. On Free plans the prod key stays off GitHub and prod releases run from a maintainer's laptop over ZeroTier (section 15, `infra` DEP-3).
  - Rotation is described in a runbook.

## 12. Dependencies and supply chain

All items agreed **(user)**. Dependency updates are held for 3 days **(user)**.

Renovate runs as the hosted Renovate GitHub App **(owner, slim-down: the self-hosted `renovatebot/github-action` workflow `renovate.yml` and its App token are gone; install the app on the repository)**. Its PRs trigger CI. Config in `.github/renovate.json`:

- **Base:** `extends: ["config:best-practices"]`, timezone `Asia/Jakarta`, schedule `before 9am on monday`.
- **Release age:** `minimumReleaseAge: "3 days"` for npm, docker and github-actions. Security updates are exempt.
- **Security updates:** `vulnerabilityAlerts` with labels `["security"]` and no schedule, plus `osvVulnerabilityAlerts: true`.
- **PR limits:** `dependencyDashboard: true`, `prConcurrentLimit: 5`.
- **PR titles:** `semanticCommits: "enabled"`, so Renovate PR titles pass commitlint in `pr-lint`.
- **Grouping:** minor and patch grouped per manager. Majors need dashboard approval.
- **Node:** `node` is grouped across the Dockerfile, `.nvmrc` and workflows, and limited to LTS majors.
- **Automerge:** off in v1 **(call)**. GitHub Actions digest updates are never automerged, because a moved tag is the usual hijack pattern.
- **Branches:** `baseBranchPatterns: ["dev"]`. The old key `baseBranches` was renamed.

pnpm (`pnpm-workspace.yaml`):

- `minimumReleaseAge: 4320`.
- `minimumReleaseAgeExclude` for the project's own scope.
- Explicit build allowances, with every other install script denied.
- Exact version saves.
- Verify the setting names against the pinned pnpm version.

CI checks:

- **osv-scanner** on the lockfile: fails on any finding **(owner, slim-down: it was high/critical with a fix)**; the one way past it is an owner-approved expiring `[[IgnoredVulns]]` entry (`ignoreUntil` and a reason) in `.config/osv-scanner.toml`. It also enforces a license allowlist that blocks GPL/AGPL **(call)**. `MIT-0` left the allowlist with nodemailer, its only user; `make audit` passes without it **(owner, slim-down)**.
- **gitleaks:** a pinned binary checked by checksum, scanning the PR's commit range.
- **actionlint and zizmor** (`renovate-config-validator` was removed with `make check-renovate` **(owner, slim-down)**).
- **`check-env-example`.**
- **`check-grype-ignores`** **(owner, slim-down: removed with Grype until deploy time; the `release-deploy` skill keeps the rule)**: each `.grype.yaml` entry must carry `reason: "expires=YYYY-MM-DD; owner=@handle; why=…"`, and CI fails once an entry expires.

Images:

- **(owner, slim-down: no Grype until deploy time; the guidance lives in the `release-deploy` skill)** A Grype gate runs in `_image.yml` on every pushed digest: it fails on high/critical findings that have a fix. The image is pushed before its scan, so promote only from the `digests` output, never by tag (plan 5 decision 8).
- BuildKit pushes SBOM and provenance attestations with the image.
- No keyless cosign, because it publishes the private repo identity to the public Rekor log. Key-based signing can come later.

Repo settings (applied by `github-setup`):

- Dependabot alerts on (free, and they feed Renovate). Dependabot security updates off, because Renovate does that job.
- Actions must use SHA pinning.
- The default token is read-only, and Actions cannot approve PRs.

`docs/security.md` covers:

- **Flow:** bot PR → CI → review → dev. **(owner, slim-down: staging and release are not set up; the generated `docs/security.md` says so and points at the `release-deploy` skill. The deployed-image scan, the monthly EOL check and rollback left with the release flow.)**
- **Intervals:** CVEs immediately, updates weekly, majors monthly.
- **SLA:** critical 48h, high 7d, medium 30d.
- **Handling:** how to treat a scan finding and how to add an expiring `[[IgnoredVulns]]` ignore.

`SECURITY.md` explains how to report a vulnerability.

## 13. Claude Code layer

This section was agreed **(user)**. It follows `sawit/docs/AI-REPO-STANDARD.md`: one rules file, machines guard while documents inform, evidence instead of claims.

- **`CLAUDE.md`:** in English, at most 150 lines, in this order:
  1. What this is
  2. How to answer **(user)**: in the user's language, direct and to the point; use an analogy when something is complex
  3. Commands (with `make check` as the gate)
  4. Rules (at most 15, by ID). Always included: MAINT-7 (docs never stale), MAINT-8 (one-line comments), MAINT-9 (SOLID), MAINT-10 (DRY), GIT-1 (no AI attribution). Also the skill rule **(user)**: when a procedure is complex, has many steps, or comes up a second time, capture it right away as a skill in `.claude/skills/` (using `write-skill`) and name it in the final report. Generic skills useful to every project go in `docs/TODO.md` as "move to template". Also three "Secrets" lines **(user, 2026-11-03)**: never show a raw secret (first 4 characters plus `****`), pipe any output the user is asked to paste back through `scripts/mask-secrets.mjs`, and warn before a step that holds credentials. Also a "Library APIs" line **(owner, 2026-11-04)**: look a library up with Context7 for the pinned version, then in the package types, never guess. Like the Skills line, these are non-ID lines and do not count toward the 15-rule cap.
  5. Never do (mirrors the guard; no MCP server beyond Context7)
  6. Traps (dated)
  7. When to read what
  8. Final report **(user)**: the four-part format in section 14
  9. Where TODO and PROGRESS live
- **`AGENTS.md`:** a symlink to `CLAUDE.md`. **`.claude/README.md`** explains the layer to humans: it is a guard rail, not a security boundary.
- **`.claude/settings.json`:** includes `$schema` and `attribution: {"commit": "", "pr": ""}`, plus `permissions.disableBypassPermissionsMode: "disable"` (under `permissions`, per the current Claude Code settings docs) **(call; remove it if the team needs bypass mode)**. Permissions:
  - allow: read-only git, the exact check commands (`make check`, `make test`, …) and the two read-only Context7 tools (`mcp__context7__resolve-library-id`, `mcp__context7__query-docs`), with `enabledMcpjsonServers: ["context7"]`;
  - ask: `git push` except `git push origin feat/<name>` and `fix/<name>` **(user, 2026-11-03)**, `git tag`, `gh pr merge`, `gh release`, `gh workflow run`, `ssh`/`scp`, and edits to `.github/**`, `Makefile`, `db/migrations/**`, `.claude/**` and `.mcp.json` (not `package.json` **(user, 2026-11-03)**);
  - deny: reading or editing `**/.env`, `**/.env.*` (except `.env.example`), `*.pem`, `*.key`, `~/.ssh/**`, `~/.aws/**` (reads of env files, `*.pem`, `*.key`, `~/.ssh` and `~/.aws` are enforced by `file_guard` on the `Read`, `Grep` and `Glob` tools, plus `Read(**/.env)` in settings, because a broad `.env.*` deny would beat the `.env.example` allow); every force-push form, including the `rtk` forms; `git reset --hard`; `git diff --output`/`--no-index`; `docker compose down -v`; destructive `rm`.
- **Hooks:** each one is called through its interpreter with `"$CLAUDE_PROJECT_DIR"`, so a lost exec bit cannot disable it. Python hooks must run on 3.9.
  - `bash_guard.py`: built on the sawit `guard.py` core, plus per-repo rules and a BLOCK/ALLOW table test that runs in CI. It returns deny for hard blocks and ask for `git tag`, `gh release` and `gh workflow run` **(owner, slim-down: the deploy-script and `make deploy-*` rules are gone with the release flow)**. A push of exactly `origin feat/<name>` or `origin fix/<name>` (optionally with `-u`) passes without a question **(user, 2026-11-03)**; a push that starts like that but carries more (`feat/x main`, `feat/x:main`, `feat/x --tags`) or whose arguments hold `$(...)`, backticks or `${...}` is denied, so every command a settings allow rule can match is either allowed by the hook or denied; every other push asks. Commands that change where a push lands ask, in settings and in the hook: `git config` writes to `remote.*` or `url.*` keys (push refspec, `pushurl`, `insteadOf`, `pushInsteadOf`; any letter case in the hook), `git -c remote.*`/`url.*`, and `git remote add`, `rename` and `set-url`; reads such as `git config --get` and `git remote -v` do not **(call, plan 5 review)**. Claude Code evaluates settings `ask` rules even when a PreToolUse hook returns `allow`, so `settings.json` has no broad `git push *` ask rule: it allows those two prefixes and lists the asking forms, and the hook is the backstop. It denies reading or searching secret files in any letter case or through a wildcard, brace or backslash aimed at them, and asks when a reader's or searcher's file argument holds any other wildcard, brace, `$` or backslash. If the guard itself crashes, it blocks only when the raw command contains a risky word.
  - `file_guard` (Read, Edit, Write, Grep, Glob): protects `.env*` (edits and reads), `*.pem`, `*.key`, `~/.ssh` and `~/.aws` reads, searches and globs, also outside the project and behind symlinks, and hand edits to lockfiles, generated files and applied migrations (inside the project only); asks before an edit to a path `.template-owned` lists (last matching line wins, `!` excludes) or to that list.
  - `secret_notice` **(user, 2026-11-03)** (PostToolUse after Bash and Read): when the output holds a secret-shaped value from `scripts/secret-patterns.json` (the list `scripts/mask-secrets.mjs` also reads), it adds context telling Claude not to repeat it, to show the first 4 characters plus `****` and to warn the user; it never blocks and exits 0 on any error.
  - `post_edit`: formats and lints the edited file. Errors come back to Claude through exit code 2.
  - `stop_gate`: when code changed, runs typecheck plus the affected tests. It honors `stop_hook_active` (a retry with it set is not re-verified), caps retries, and says NOT RUN when the DB is down.
  - `session_brief`: at SessionStart, shows the branch, dirty files, the top TODO items and the last PROGRESS entry.
  - `docs_guard`: a repo copy that steps aside when the global guard exists.
  - `session_guard` **(user: suggest a new session when this one gets too long, with the prompt ready)**: a Stop hook.
    - It estimates how full the context is from the token usage of the last assistant message in `transcript_path` (input + cache read + cache creation). It compares that against `CLAUDE_CONTEXT_WINDOW`, default 200000 **(call)**.
    - At 60% it blocks once and tells Claude to recommend a new session at the next task boundary.
    - At 75% it blocks once more and requires a handoff: update `docs/PROGRESS.md` and `docs/TODO.md`, then end the reply with a "New session" block holding a ready-to-paste prompt.
    - The thresholds are a **(call)**. After plan 2 it can also be installed globally on a dev machine, with the owner's go-ahead.
- **Agents:**
  - `rule-reviewer`: opus, diffs against the fetched base, ends with an EVIDENCE CHECK.
  - `security-reviewer`: has a diff mode and a full-audit mode, plus the bypass classes from leak-hunter.
  - `qa-runner`: reports RAN / NOT RUN / VERDICT.
  - `release-gate` **(owner, slim-down: removed with the release flow; reference in tag `v0.7.0`)**: answers GO / NO-GO and never tags.
  - `docs-sync`: checks every doc against the code using `docs/DOCS-MAP.md`. It runs from `pre-pr` and `verify`, and on request **(owner, slim-down: `release-gate` is gone, so no release step calls it)**.
  - `db-reviewer` **(user)**: reviews migrations, queries, transactions, race conditions and idempotency against the DATA rules. It is triggered by changes under `db/` or in repositories.
  - `qa-explorer` **(user)**: black-box QA through the browser (Playwright) on local or staging, never on prod. It reports findings as P0 to P3 and writes NOT EXECUTED for anything it couldn't run. It never passes something only from reading code.
  - `deps-reviewer` **(user)**: handles Renovate PRs. It reads the changelogs of the updated packages, flags breaking changes, finds where the package is used, runs the checks, and recommends approve or hold.
  - The read-only agents get `disallowedTools` plus a PreToolUse allowlist, which also refuses file arguments holding a wildcard, brace, `$` or backslash.
  - Every agent must be referenced by a skill, a hook or CLAUDE.md (checked by ai-lint), so none of them is decoration.
- **Skills:**
  - `kickoff`: user-invoked, for the first session.
  - `verify`: quick or full.
  - `pre-pr`.
  - `release` **(owner, slim-down: replaced by `release-deploy`, a user-invoked guide with the rules, the questions to ask, the setup steps and the Grype notes; `template-update` is gone too)**: user-invoked only. Ships in plan 6, with the release flow **(owner decision 2026-10-27)**.
  - `handoff`: writes the PROGRESS entry, then prints the new-session prompt. The prompt names the plan/task/step, the branch, what is done, the exact next step, open questions, and the files to read first. In the new session, `session_brief` injects the same entry, so the prompt stays short.
  - `write-adr`.
  - `new-module`: scaffolds from `.tpl` templates.
  - `new-migration`: ships in plan 3, with `db/` **(owner decision 2026-10-27)**.
  - `remove-example`: ships in plan 3, with the example module **(owner decision 2026-10-27)**.
  - `template-update` **(owner, slim-down: deleted; `make template-update` stays)**.
  - `load-test` **(owner, slim-down)**: user-invoked guide for adding k6 load tests back.
  - `write-skill` **(user)**: the way to create a new skill. It sets valid frontmatter, a description that says when to use the skill, and `disable-model-invocation: true` for side effects. No secrets or host names go in a skill. ai-lint validates the result.
- **Rules:** `.claude/rules/{api,web,worker,db,testing,ci-cd,security}.md`, each with a quoted `paths:` frontmatter.
- **`scripts/ai-lint` (in CI)** checks:
  - frontmatter is valid YAML, with no unquoted colon followed by a space;
  - description lengths;
  - the CLAUDE.md line limit;
  - every backticked path exists;
  - AGENTS.md is a symlink;
  - hooks exist and are called through their interpreter;
  - `settings.local.json` is not tracked;
  - `enableAllProjectMcpServers` is not set, `enabledMcpjsonServers` is only `["context7"]`, and `.mcp.json` holds exactly the Context7 server;
  - the guard table passes;
  - (AI attribution in commits is commitlint's job; `ai-lint` no longer checks commits or the PR body **(owner, slim-down)**);
  - every agent and skill is referenced somewhere (a skill, a hook or CLAUDE.md).
- **`.gitignore`:** `.claude/settings.local.json`, `CLAUDE.local.md`, `.claude/worktrees/`, `.remember/`, `.playwright-mcp/`.
- **CODEOWNERS:** covers `.claude/`, `CLAUDE.md`, `.mcp.json`, `.github/`, `Dockerfile*`, `/.dockerignore` and `Makefile`.
- **MCP:** one MCP server, Context7 (remote, no key, in `.mcp.json`), enabled by name through `enabledMcpjsonServers`, so Claude looks up library docs instead of guessing; no other server and never `enableAllProjectMcpServers` (owner, 2026-11-04; was "no MCP servers by default").

## 14. Docs and tracking

### Final report format **(user)**

Claude ends every finished task with this report, written in the user's language:

```markdown
## <Task>: done | partial | failed

**1. Result**
- <what changed or now works, one line each>
- Docs: <docs changed, or one sentence why none>

**2. Tests**
| Check | Result |
| --- | --- |
| `<exact command>` | pass: <counts> |
| `<exact command>` | fail: <key error> |
| <what was not run> | not run: <reason> |

**3. Needed from you**
- [ ] <concrete action for the dev: manual test, third-party setup, secret, approval>
- If there is none, write "Nothing."

**4. Next**
- <up to 3 next steps, most important first>
```

Rules for the report:

- Direct and to the point: one point per line, about 15 lines at most.
- Results come only from commands that actually ran. Anything that didn't run is "not run" with the reason, never "pass".
- Questions and decisions waiting on the dev go in part 3.
- Any project-specific report requirement fits inside these four parts; there is never a second format.
- Answers that don't close a task (questions, discussion) don't use it.

| File | Content |
| --- | --- |
| `docs/TODO.md` **(user)** | Open work only, in sections Now / Next / Later. Each line is a checkbox with an ID, a short title and a link. Finished items move to PROGRESS |
| `docs/DOCS-MAP.md` **(user: no stale docs)** | A table `\| Code area (glob) \| Docs to update \|`, read by `docs_guard` and `docs-sync` **(owner, slim-down: `check-docs-impact` is gone)**. Every plan that adds an area adds its row |
| `docs/PROGRESS.md` **(user)** | Newest first. Each entry starts with `## YYYY-MM-DD · area · title (PR #n / tag)`, then the same four parts as the final report (Result / Tests / Needed from dev / Next), plus Decisions when one was made. Entries older than a month move to `docs/progress/YYYY-MM.md` through the `handoff` skill **(call)** |
| `.env.example` **(user)** | Every variable in the schema, each with a comment and a safe placeholder. CI fails on a mismatch in either direction |
| `README.md` | Quick start in 15 minutes: prerequisites, `make doctor`, `make setup`, `make dev` |
| `docs/architecture.md`, `docs/CODING-STANDARD.md`, `docs/REVIEW-CHECKLIST.md` | The REVIEW-CHECKLIST is ordered by rule ID and includes a security section |
| `docs/adr/0000-template.md` + index | Status, Date, Deciders, Context, Decision, Alternatives, Consequences, **Enforced by** |
| `docs/runbooks/` | deploy, release, rollback, hotfix, incident, restore, secrets-rotation, and find-an-error. The last one goes from a user's request ID or a Grafana alert to the log lines (`make logs` or Grafana Cloud). Server runbooks live in `infra` |
| `docs/security.md`, `SECURITY.md`, `docs/github-setup.md`, `CONTRIBUTING.md` | See sections 12 and 15 |
| `postman/` **(user)** | `collections/` in the v3 format (one YAML file per request, with examples) and `environments/` with placeholders only **(owner, slim-down: only `local.yaml`; staging and prod left with deploy)**. `make api-docs` generates OpenAPI from `contracts`, then the collection from OpenAPI. CI regenerates both and fails on any diff |
| `.github/pull_request_template.md` **(user: one format everywhere, English, short, every change recorded)** | **Title:** a Conventional Commit, `type(scope): summary` in the imperative, at most 72 characters. **Body sections:** `## Summary` (what and why, 1 to 3 lines); `## Changes` (one line per change in behavior, API, config, schema or dependencies, ending with `- Docs: <files updated, or not needed: reason>`); `## Verification` (table `\| Command \| Result \|`); `## Risk & rollback` (risk level and why, how to roll back, migrations and new env vars); `## Checklist` (`make check` green, tests added with a failing test first for bugs, docs/ADR/`.env.example` updated, no secrets, no AI attribution); then `Closes #n` when there is an issue. **Enforcement** **(owner, slim-down)**: `pr-lint.yml` runs commitlint on the PR title only (a non-conventional title or AI attribution fails). The body sections, the `Docs:` line and the Verification table are review only: `check-pr` and `check-docs-impact` are gone. The `pre-pr` skill drafts the title and body from the full diff against the base, so no change goes unlisted. Squash merges use the PR title and body, so the record also lands in git history |
| `CHANGELOG.md` | Optional, written by hand **(owner, slim-down: `make changelog`, git-cliff and `cliff.toml` are gone)**. The GitHub Release stays the source of truth |

## 15. GitHub setup per plan (`make github-setup`)

The plan is detected first and then confirmed by the owner **(user; owner, slim-down: `new-project` no longer detects or asks for the plan, and this section describes plan 7 and the opt-in release option of phase 2)**.

| Setting | Free, private | Pro / Team | Enterprise | Public, any plan |
| --- | --- | --- | --- | --- |
| `dev` ruleset: PR required, approvals = N, required check `verify`, squash only, no force push or delete | not available | yes | yes | yes |
| `staging` / `main`: updates restricted to bypass actors (maintainers + the promote App), no force push or delete | not available | yes | yes | yes |
| Tag ruleset `v*`: create/update/delete restricted to maintainers | not available | yes | yes | yes |
| Environments `staging` / `production` with branch/tag deployment policies | not available (repo secrets instead) | yes | yes | yes |
| Required reviewer before a production deploy | no → typed confirmation | no → typed confirmation | yes | yes |
| Actions: read-only token, SHA pinning required, Actions cannot approve PRs | yes | yes | yes | yes |
| Dependabot alerts on; squash message = PR title + body; delete branch on merge; auto-merge off; default branch = `dev` | yes | yes | yes | yes |

On Free, the guards move elsewhere **(user: free mode is required)**:

- **The usual checks:** `deploy-staging` and `deploy-production` run the approvals check, CI runs the flow guard, deploys refuse SHAs without green CI, and local hooks catch the rest.
- **The prod SSH key is never stored in GitHub on Free (call, from the high-security bar).** GitHub cannot limit who reads secrets or runs workflows on a Free private repo. So on Free (from phase 2; in phase 1 see section 9), `make deploy-production` runs the checks and the prod deploy from a maintainer's machine with that maintainer's own key. The server's forced command still applies. Staging deploys from CI.
- **On paid plans** the prod key lives in the `production` environment. Only `v*` tags can use that environment, and only maintainers can create `v*` tags. `make deploy-production` dispatches `release.yml`. The command is the same on both plans.
- **Staging stays open to any writer on Free.** That's why staging never holds production data (SEC-9).

The script prints the manual steps it cannot do:

- install the Renovate GitHub App on the repository **(owner, slim-down: the self-hosted App secrets `RENOVATE_APP_ID` and `RENOVATE_APP_PRIVATE_KEY` and `GHCR_CLEANUP_APPLY` left with `renovate.yml` and `ghcr-cleanup.yml`; they return with the release option)**;
- add the bypass actors;
- add the environment secrets;
- ask `infra` for the room (server, tunnel hostname, Access service token), and create the DO Managed PostgreSQL when prod uses it.

## 16. Monitoring

Monitoring is a **(call)**, required for production. Servers, uptime checks, heartbeats, log shipping and alert routing are run by `infra` (MON-1 to MON-5 and roadmap plan 7 in the `infra` spec (`infra/docs/superpowers/specs/2026-10-27-server-standard-design.md`)). This template makes the app produce what those checks read, and sends its own deploy messages.

- **Health:** the api exposes `/health`, `/health/ready` and its version; web exposes `/health` with its release; the worker has no HTTP port and writes a heartbeat file that its `HEALTHCHECK` reads (plan 5 decision 6). The HTTP endpoints answer `HEAD` with 200, because the free UptimeRobot plan sends `HEAD`.
- **Uptime:** UptimeRobot checks the prod and staging health URLs (`infra` MON-1).
- **Heartbeats:** scheduled jobs ping healthchecks.io (`infra` MON-2).
- **Logs:** JSON to stdout, rotated by the Docker daemon (`infra` CTR-2) and shipped to Grafana Cloud through Grafana Alloy (`infra` MON-4). Every error line carries `project`, `env`, `release` (version and git SHA), `requestId`, `route`, `source` (`api`, `worker` or `frontend`) and `err` with its type, message, stack and the first app frame as `file:line`.
- **Error alerts:** a Grafana Cloud rule owned by `infra` reads `level=error` lines grouped by project, env and error. A new error goes to `#<project>-alert`; a prod spike (over 50 in 5 minutes) goes to `#alert-darurat`. Expected delay is 1 to 2 minutes.
- **Frontend errors** **(owner, slim-down)**: the error pages (`error.tsx`, `global-error.tsx`) call `reportError` in an effect; it posts `{ message, digest, url }` (no query string) with `fetch` and `keepalive` to `POST /client-errors`, a Next route handler in `apps/web`, so it works in web-only projects. The route checks the body with zod (`message` at most 500 characters, `digest` 64, `url` 2048), answers 413 for a body over 4096 bytes and 400 for a bad one, logs one `level=error`, `source=frontend` line with `err.type` `FrontendError` and answers 204. The error pages still never read `error.message`; only `report-error.ts` does. There is no rate limit, no stack, no scrubbing and no source map on this path, and window errors outside React are not reported: the README tells the project to use a hosted error tracker when live. The api sets Fastify's `trustProxy` from `TRUST_PROXY`; the web app does not read it any more.
- **Error tracking SDK:** optional and off by default. A Sentry-compatible SDK switches on only when `SENTRY_DSN` is set (Sentry or self-hosted GlitchTip). Events are tagged with `requestId`, the release and the environment, and PII is scrubbed before sending.
- **Server metrics and host checks:** Grafana Alloy metrics and `resource-check.sh`, both run by `infra` (MON-3, MON-4).
- **Discord:** the layout and Indonesian message template agreed on 2026-10-27 (shared `#alert-darurat` and `#alert-server`; per project `#<project>-diskusi`, `#<project>-alert`, `#<project>-deploy`). `.github/actions/discord-notify` sends the 🚀 DEPLOY message to `#<project>-deploy`; its webhook URL is a per-environment secret, never hardcoded.

## 17. Template self-test, versioning, mirror

- **Template CI:** a matrix of Copier answer sets (`full`, `api-only`, `web-only`, `worker-only` and `free` in `.github/workflows/template-ci.yml`; `worker-only` joined in plan 4, decision 6), plus an `other` entry for the integration tests no answer set selects, so each integration test runs in exactly one entry. An `e2e` job runs Playwright on the rendered `web-only` and `full` sets and uploads the traces on failure. For each set, CI:
  1. generates the project into a temp dir;
  2. runs `make ci` with Postgres;
  3. builds the images and runs a container smoke test (plan 5);
  4. runs ai-lint, actionlint and zizmor on the generated workflows;
  5. phase 2: runs the compose policy check on the generated `deploy/compose.yml` and, for the full-stack set, the throwaway-server deploy test with `infra`'s scripts at a pinned tag (section 18).
- **Releases:** semver tags plus a CHANGELOG. Generated repos run `make template-update`, and the change comes in as a PR.
- **Mirror:** a scheduled workflow in `marcoabelz/project-template` pulls from the org repo with a read-only fine-grained token. No write credential to the org is stored outside the org **(call)**. It syncs branches and tags, so personal and other-org projects can use the mirror as their template source.

## 18. Phases and acceptance

The work is split into two phases **(user)**. The owner redrew the line on 2026-11-03 **(user, 2026-11-03)**: phase 1 now ends at an image in GHCR, and everything that touches a server moved to phase 2. Before that, phase 1 also built the deploy and tested it against a throwaway server, and phase 2 only checked it on real DigitalOcean.

**Phase 1: from zero to an image in GHCR, with no server (now).** Images are built through GitHub Actions. Scope:

- the Copier template and its questions;
- the Node/TS skeleton (web, api, worker, contracts, core) with the example module;
- the coding standard and lint;
- every test layer, the Docker images, the Makefile and local development (`make dev`, `make start`, `make up`);
- the workflows in section 11 that need no server: `_verify.yml`, `ci.yml`, `pr-lint.yml` and `e2e.yml` **(owner, slim-down: `_image.yml`, `renovate.yml`, `eol.yml`, `ghcr-cleanup.yml`, `backmerge.yml`, `template-update.yml` and the GHCR part of `promote.yml` and `release.yml` moved to the `release-deploy` skill and return as an opt-in question in phase 2)**;
- `make deploy-staging` and `make deploy-production` up to the GHCR image, the tag and the GitHub Release with its release notes **(owner, slim-down: moved to the `release-deploy` skill)**; both print that the server deploy is not active yet (section 9);
- the monitoring hooks inside the app: health endpoints that answer `HEAD`, the error log fields, the web error pages with the one logging route `POST /client-errors` (the frontend error reporter was cut down to this **(owner, slim-down)**) and the optional error-tracking SDK;
- the supply-chain checks, the whole Claude layer, docs, TODO/PROGRESS, Postman, `make github-setup`, the mirror and the template self-test.

**Phase 2: everything that touches a server (later).** Scope:

- the project side of deploy: `deploy/` (app compose file and data-only deploy config in the image) and the compose policy check;
- `infra`'s scripts at a pinned tag, and the throwaway-server deploy test below;
- the server steps of `promote.yml` and `release.yml` (deploy, smoke, auto-revert, recorded digests), `rollback.yml`, `scan-deployed.yml` and `restore-drill.yml`;
- the Free-plan local prod release (`scripts/release`);
- the 🚀 DEPLOY Discord notifications, `make logs`, `make status`, `make rollback` and the runbooks;
- the final check on DigitalOcean.

The deploy is first tested against a throwaway server **(call)**:

- **In template CI:** the GitHub Actions Ubuntu runner plays the server.
  1. One room is set up on it with `infra`'s `ssh-entry`, `deploy.sh` and host Caddy, from a pinned `infra` tag **(call)**.
  2. Postgres runs as a data project in place of the managed DB.
  3. Caddy serves plain HTTP on 127.0.0.1, as behind the tunnel.
  4. The pipeline deploys over SSH to the forced-command user on localhost (no tunnel on the runner).
  5. It deploys a deliberately broken image and checks that auto-revert happens.
  6. It runs a manual rollback, then a Free-plan local release through `scripts/release`.
- **On a laptop:** the same test can run against a local Ubuntu VM (OrbStack or Multipass), as `make deploy-test`.
- **When it runs:** the job triggers on changes under `deploy/`, `scripts/` or the deploy workflows, a new pinned `infra` tag, plus once a week.

The final check on DigitalOcean covers only what a real cloud server can prove:

- a real DNS name served through the Cloudflare Tunnel;
- the DO Cloud Firewall;
- DO Managed PostgreSQL (trusted sources, roles);
- UptimeRobot, healthchecks.io and a Grafana error alert reaching Discord from a real deploy;
- a rollback drill on real servers;
- the daily scan of an image that is really deployed;
- a Free-plan prod release from a maintainer's machine to a real server.

**`v0.9.0` (end of phase 1)** ships when all of these hold **(user, 2026-11-03)**:

1. Template CI is green for every answer set, including the component upgrade path, the image builds and the container smoke.
2. On a sandbox repo, `make deploy-staging` and `make deploy-production` run end to end through the real workflows: images in GHCR scanned by digest, the `staging` ref moved, production retagged by digest with no rebuild, the tag and the GitHub Release with notes, and the "server deploy not active yet" message **(owner, slim-down: these commands left the template in v0.8.0; this item and item 3 apply to the rebuilt release option, not to the template today)**.
3. On a Free-plan sandbox repo, the free-mode approvals check blocks an unapproved commit.
4. Renovate opens PRs on a sandbox repo, and the Grype gate fails on a known-vulnerable test image **(owner, slim-down: the Grype gate left the template; check it when the release flow comes back)**.
5. A teammate who didn't build the template went from the README to `make dev` in 15 minutes or less.
6. With `rtk` active, force push, `.env` reads and release attempts are blocked or prompted exactly as designed.

**`v1.0.0` (end of phase 2, ready for the team)** ships when all of these hold **(user, 2026-11-03)**:

1. The throwaway-server deploy test is green: install, deploy, auto-revert of a broken release, manual rollback, and the Free-plan local release.
2. On a sandbox repo, `make deploy-staging` and `make deploy-production` deploy end to end through the real workflows to the throwaway server.
3. The DigitalOcean list above passes on real DigitalOcean staging and prod.

Phase 1 needs:

- sandbox repos on GitHub: one in delta-anugrah and one on a Free plan;
- a second GitHub account for approvals (moved here from phase 2, because acceptance item 3 needs it);
- the `delta-anugrah/project-template` repo itself.

Creating any repo needs the owner's go-ahead at that step.

Phase 2 needs:

- a pinned `infra` tag that ships `ssh-entry` and `deploy.sh` (`infra` plan 5);
- DigitalOcean billing;
- two subdomains with DNS access.

Whether the phase 2 pilot is a real project or a throwaway sample is decided when phase 2 starts **(user: later)**.

## 19. Left to the builder

- **Versions:** exact versions of everything, taking the latest stable at build time and pinning it.
- **Libraries:** the UI kit details; the OpenAPI generator; whether to add Turborepo. The job queue is decided: pg-boss (plan 4 decision 1).
- **Example module:** its domain.
- **Copier internals:** the Jinja structure and `_tasks`.
- **Tuning:** the Prettier details and the coverage numbers (adjusted during the pilot, never lowered after v1).
- **Record keeping:** how deployed digests are recorded.
- **TypeScript:** whether `exactOptionalPropertyTypes` is enabled.

## 20. Source files to reuse

Claude layer:

| Repo | Files |
| --- | --- |
| sawit | `docs/AI-REPO-STANDARD.md`, `scripts/hooks/guard.py` + `test_guard.py`, `.claude/agents/rule-reviewer.md` + `release-gate.md` |
| ujigo | `.claude/hooks/guard-files.mjs` + `post-edit-check.mjs`, `.claude/skills/verify` |
| rolixa-web | `.claude/hooks/typecheck-guard.mjs`, `.claude/agents/security-reviewer.md`, `.claude/skills/pre-pr` |
| PF2 | `.claude/hooks/check.sh`, `.claude/settings.json` |
| global | `~/.claude/hooks/docs_guard.py` |
| autograde | `.claude/agents/qa-runner.md`, `tests/unit/test_doc_links.py` |
| bpt | `.claude/agents/leak-hunter.md`, `.claude/README.md` |
| nexio-pro-vision | `.claude/skills/handoff`, `.claude/agents/test-runner.md` |
| jual-motor | `docs/kickoff.md` |

CI/CD:

| Repo | Files |
| --- | --- |
| ujigo | `.github/workflows/{_verify,ci,deploy-staging,release-production,rollback-production,ghcr-cleanup}.yml`, `deploy/bin/{ssh-entry,deploy.sh,install-server}` and `deploy/tests/` (now reused by `infra`), `scripts/rilis.sh`, `src/app/api/health/route.ts`, `.github/actions/discord-notify` |
| autograde | `.github/workflows/deploy.yml` (candidate → smoke → promote) |
| nexio-pro-vision | `.github/workflows/release.yml`, `Dockerfile`, `.dockerignore` |
| eo-web | `Dockerfile` (BuildKit secret) |

Code rules:

| Repo | Files |
| --- | --- |
| jual-motor | `eslint.config.mjs`, `src/shared/config/env.ts`, `src/shared/errors/to-response.ts`, `src/shared/lib/logger.ts`, `docs/adr/0003`, `0007` |
| eo-web | `eslint.config.mjs`, `src/shared/i18n/messages.test.ts`, `scripts/db-runner.mts` |
| tanam-backend | `CLAUDE.md:731-802`, `src/types/access.ts` |
| rolixa-web | `.claude/rules/server-actions.md` |
| autograde | `docs/coding-standard.md`, `tests/unit/test_coding_standard.py` |
| nexio-pro-vision | `docs/adr/0000-template.md`, `.editorconfig`, `.gitattributes` |
| nexio-vision-ai | `scripts/check_no_ai_attribution.py`, `apps/web/eslint.config.mjs` |

Testing:

| Repo | Files |
| --- | --- |
| jual-motor | `vitest.config.ts`, `tests/integration/db.ts`, `playwright.config.ts` |
| eo-web | `e2e/fixtures.ts`, `playwright.config.ts` |
| nexio-vision-ai | `.github/workflows/ci.yml`, `.github/workflows/release-gate.yml`, `scripts/security_regression.py` |
| ujigo | `src/__tests__/lib/public-rate-limit-coverage.test.ts` |
| nexio-pro-vision | `backend/tests/api/test_access.py` |
| palmgrade-frontend | `vitest.config.ts`, `docs/testing.md` |
| be-satellyte | `src/__tests__/setup.ts` |

Supply chain:

| Repo | Files |
| --- | --- |
| bpt | `.github/workflows/image.yml` |
| autoerp | `deploy/build.sh` (image checks) |
| nexio-pro-vision | `.github/workflows/ci.yml` (actionlint by sha256) |
| eo-web | `.github/dependabot.yml`, pnpm build allowances |
| tanam | gitleaks hook |
| be-satellyte | BuildKit attestations |

Base paths: Projects = `~/Desktop/Projects/{sawit,pertamina/bpt,nexio-pro-vision,satellyte/*,sawit/*}`. Tools = `~/Desktop/Tools/{ujigo,rolixa-web,PF/PF2,_showcase-shots/jual-motor,nine-figures/eo-web,snail/*}`.
