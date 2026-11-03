# Project template plan 5: Docker and supply chain Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Every generated repo builds non-root production images for its apps plus a migrator, runs them locally with `make up`, smoke-tests them, builds and pushes them to GHCR with SBOM and provenance behind a Grype gate, and carries the supply-chain checks of spec 12 (Renovate, pnpm policy, osv-scanner with licenses, gitleaks in CI, expiring Grype ignores, EOL and GHCR cleanup workflows); rate limits get a `TRUST_PROXY` key; the template is released as `v0.5.0`.

**Architecture:** One template-owned multi-target `Dockerfile` at the repo root (targets `api`, `web`, `worker`, `migrator`, each rendered only when its component is chosen) shares one base-image ARG and one deps stage. Docker and supply-chain make targets live in two new template-owned `make/*.mk` files, so CI still runs `make ci` and nothing else. The GHCR build is a reusable `_image.yml`, so plan 6's `promote.yml` builds once by calling it; this plan adds no deploy.

**Tech Stack:** Node 26.12.1 on `node:26.12.1-trixie-slim`, pnpm 12.15.0, Docker BuildKit, `docker/build-push-action`, `docker/login-action`, `docker/setup-buildx-action`, Grype, osv-scanner v2, gitleaks 8.30.1, Renovate (`renovatebot/github-action`, `renovate-config-validator`), `actions/create-github-app-token`, endoflife.date API. Every version not written here is the latest stable that is at least 3 days old when the task runs, pinned by digest or SHA; record each in the commit body.

**Spec:** `docs/superpowers/specs/2026-10-26-project-template-design.md` sections 9 (Dockerfile, compose, `up`, `build`, `smoke`), 11 (`eol.yml`, `renovate.yml`, `ghcr-cleanup.yml` rows and the workflow rules), 12 (all of it) and 17 step 3 (images and container smoke in template CI). Roadmap row 5, plus the four P5 lines in `docs/TODO.md` (`TRUST_PROXY`, web image source maps, migrator runs `boss-migrate.mjs`, logger cwd fallback in the Dockerfile).

## Global Constraints

Everything in the Global Constraints of plans 1 to 4 applies unchanged, including `CLAUDE.md` section 4 of this repo (English only; bash 3.2 and make 3.81; exact pins, no corepack; workflow policy: top-level `permissions: {}`, `timeout-minutes` on every job, `persist-credentials: false`, no `pull_request_target`, cancel-in-progress on PR concurrency, SHA pins with a version comment; `{% raw %}` around `${{ }}` in `.jinja`; the `managed by project-template` header; one-line comments; a render test with every template change).

Added by this plan:

- **Dockerfile rules (spec 9), verbatim:** multi-stage deps → build → runtime; base `node:<exact>-<variant>@sha256:…` as an ARG Renovate manages; BuildKit cache mounts; `pnpm install --frozen-lockfile --prod --ignore-scripts`; pnpm installed explicitly, not through corepack; no npm, pnpm or yarn in the runtime stage; non-root user; `HEALTHCHECK`; OCI labels `org.opencontainers.image.source`, `.revision`, `.version`; a separate `migrator` target; no secrets in build args (`--mount=type=secret` only); `.dockerignore` is allowlist-style and excludes `.env*`, `.git`, `.claude` and `docs`.
- **Compose (spec 9):** a `full` profile runs the real app images; every port binds to `127.0.0.1`.
- **Renovate (spec 12), verbatim keys:** `extends: ["config:best-practices"]`, `timezone: "Asia/Jakarta"`, `schedule: ["before 9am on monday"]`, `minimumReleaseAge: "3 days"` for npm, docker and github-actions with security updates exempt, `vulnerabilityAlerts` with `labels: ["security"]` and no schedule, `osvVulnerabilityAlerts: true`, `dependencyDashboard: true`, `prConcurrentLimit: 5`, `semanticCommits: "enabled"`, minor and patch grouped per manager, majors need dashboard approval, `node` grouped across Dockerfile, `.nvmrc` and workflows and limited to LTS majors, automerge off, GitHub Actions digests never automerged, `baseBranchPatterns: ["dev"]`.
- **pnpm (spec 12):** `minimumReleaseAge: 4320`, `minimumReleaseAgeExclude: ["@<project_slug>/*"]`, explicit build allowances with every other install script denied, exact saves. Check every key name against pnpm 12.15.0.
- **Gates (spec 12):** osv-scanner and Grype fail on high or critical findings that have a fix; the license allowlist blocks GPL and AGPL; a `.grype.yaml` entry needs `reason: "expires=YYYY-MM-DD; owner=@handle; why=…"` and CI fails once it expires.
- **No keyless cosign** (spec 12): SBOM and provenance come from BuildKit attestations only.
- **Optional secrets:** a workflow whose secret is missing skips with a `::notice::` and passes (spec 11).
- **New config keys** go in `coreEnvSchema` groups in `schema.ts.jinja` and in `.env.example`.
- **Ownership:** `Dockerfile`, `.dockerignore`, `renovate.json`, `.grype.yaml`'s header comment and `osv-scanner.toml`'s header comment are template-owned and listed in `.template-owned`; the ignore entries inside `.grype.yaml` and `osv-scanner.toml` are project data, so both files go in `_skip_if_exists`.

## Decisions (the builder's, spec 19; the owner can overrule at plan review)

1. **One multi-target `Dockerfile`** (spec 9 allows it): one base ARG, one deps stage, one place Renovate edits. Image targets: `api`, `web`, `worker`, `migrator`.
2. **Runtime base `node:26.12.1-trixie-slim`** with `npm`, `npx` and their `node_modules/npm` deleted in the runtime stage; not distroless, because spec 9 names the `node:` image and `HEALTHCHECK` needs `node`.
3. **Prod dependencies per app through `pnpm --filter @<slug>/<app> deploy --prod --ignore-scripts /out`.** Task 2 checks whether pnpm 12.15.0 needs `--legacy` or `inject-workspace-packages`; if neither works with the workspace `exports` of `packages/core`, stop and ask the owner.
4. **The web image runs Next `output: "standalone"`** (with `outputFileTracingRoot` set to the repo root). The image copies `apps/web/.sourcemaps` next to `server.js` (the route reads `<cwd>/.sourcemaps`) and never under `public` or `.next/static`.
5. **Repo-relative stack frames in containers:** every image copies `pnpm-workspace.yaml` to `/app`, so `findRepoRoot` resolves and `err.at` stays `apps/…:<line>` (closes the logger cwd-fallback TODO for images).
6. **Health:** api uses `GET /health`; web gets `GET /health` (route handler under `src/app/health/`, logic in `src/platform/health.ts`) answering `{ status: "ok", release }`; the worker writes a heartbeat file every 10 s and its `HEALTHCHECK` fails when it is older than 30 s. The migrator has no `HEALTHCHECK` (it exits).
7. **`TRUST_PROXY` is a hop count, integer 0 to 5, default 0.** api: Fastify `trustProxy: TRUST_PROXY` (0 → `false`). web: with 0 the reporter ignores `X-Forwarded-For` and every client shares one bucket (it cannot be spoofed); with n the key is the n-th address from the right. Plan 6 sets the value per environment in the deploy config.
8. **GHCR build in reusable `_image.yml`** (`workflow_call` plus `workflow_dispatch` for a manual build). Names: `ghcr.io/<owner>/<repo>/<target>:sha-<40-char sha>`; `sbom: true`, `provenance: mode=max`; Grype scans each pushed digest before the job passes. Template CI builds and smokes images but never pushes.
9. **osv-scanner output is judged by `scripts/check-osv.mjs`** (JSON in, exit code out): fail on a vulnerability with CVSS ≥ 7.0 and a fixed version, and on a license outside the allowlist. Allowlist: `MIT`, `ISC`, `Apache-2.0`, `BSD-2-Clause`, `BSD-3-Clause`, `0BSD`, `BlueOak-1.0.0`, `CC0-1.0`, `CC-BY-4.0`, `Unlicense`, `Python-2.0`, `MPL-2.0`, `LGPL-3.0-or-later` (Next's optional `sharp` ships libvips under LGPL). Per-package exceptions live in `osv-scanner.toml` with a reason.
10. **gitleaks in CI** through a composite action `.github/actions/setup-gitleaks` (pinned 8.30.1, checksum-verified, the same steps template CI uses today, which then calls the action); `_verify.yml` scans `<base sha>..<head sha>` on PRs and `<before>..<after>` on pushes.
11. **`ghcr-cleanup.yml`** keeps every `v*` tag and the newest 20 `sha-*` images per target; a run only lists what it would delete unless the repo variable `GHCR_CLEANUP_APPLY` is `true`.
12. **`eol.yml`** checks `nodejs` (from `.nvmrc`), `postgresql` (from the compose image tag) and `debian` (from the Dockerfile base tag), and opens or updates one issue per product, labelled `eol`, when end of life is ≤ 90 days away or past.
13. **`compose.yml` renders in every set** (it was postgres-only), because `make up` needs it in `web-only` too; the `postgres` service stays postgres-only.
14. **Out of scope:** the `bash_guard` gaps and the plan 3 minors in `docs/TODO.md` stay open; deploy files under `deploy/`, the compose policy check and `promote.yml` are plan 6.

## Review Focus

1. **A client sends a forged `X-Forwarded-For: 1.2.3.4, 5.6.7.8` behind one proxy (`TRUST_PROXY=1`), or with no proxy (`TRUST_PROXY=0`).** Expected: with 1 the key is the proxy-appended last address; with 0 the header is ignored in web and api. Tests: `forged forwarded-for does not pick the bucket` (Task 1, web and api).
2. **The image holds `.env`, `.git`, `.claude`, `docs` or a `.map` that the server serves.** Expected: none of the four are in any image; `.sourcemaps` exists in the web image and `GET /_next/static/<any>.map` is 404. Tests: `images hold no env, git, claude or docs` and `web image keeps maps private` (Task 3).
3. **An image runs as root, or still has `npm`, `pnpm` or `yarn`.** Expected: smoke fails. Tests: `smoke refuses a root image`, `smoke refuses a package manager` (Task 3, against a deliberately bad test image).
4. **The worker or api starts before the migrator finished, or the migrator fails.** Expected: `make up` waits for the migrator (`service_completed_successfully`) and a failed migrator stops the stack with a non-zero exit. Test: `up fails when the migrator fails` (Task 3).
5. **A `.grype.yaml` entry expires today, expired yesterday, or has a free-text reason.** Expected: today still passes, yesterday fails, a reason without `expires=`, `owner=@` and `why=` fails; dates compare in UTC through an injected clock. Test: `grype ignores expire by utc date` (Task 6).

---

### Task 1: `TRUST_PROXY` for the api and web rate limits

**Files:**
- Modify: `template/packages/core/src/config/schema.ts.jinja`, `load.ts`, `config.test.ts.jinja`, `template/{{'.env.example'}}.jinja`, `apps/api/src/app.ts.jinja`, `apps/web/src/platform/report-server.ts`, `apps/web/src/app/client-errors/route.ts.jinja`, `template/docs/{% if 'api' in components %}api.md{% endif %}.jinja`
- Create: `template/packages/core/src/http/client-address.ts` and its test
- Test: `tests/test_core.py`

**Interfaces:**
- Produces: schema key `TRUST_PROXY: z.coerce.number().int().min(0).max(5).default(0)` in a `proxySchema` merged when `'api' in components or 'web' in components`; `loadProxyHops(env?: NodeJS.ProcessEnv): number` in `load.ts` (the web reads only this and the logger keys); `clientAddress(forwardedFor: string | null, hops: number): string | undefined` in core, exported from `index.ts.jinja`.
- `report-server.ts` `clientKey(request, hops)` returns `UNKNOWN_CLIENT` when `hops` is 0.

- [ ] **Step 1: Write failing tests:** vitest `clientAddress picks the nth address from the right`, `clientAddress ignores the header at zero hops`, `clientAddress returns undefined when the chain is shorter than hops`, `TRUST_PROXY rejects 6 and -1`, `forged forwarded-for does not pick the bucket` (web reporter and api, the api case as an `app.int.test.ts` case with `TRUST_PROXY=0` and `1`); pytest `test_trust_proxy_in_env_example_with_api_or_web` (absent in `worker-only`).
- [ ] **Step 2: Run** `uv run pytest tests/test_core.py -v -k trust_proxy` and `make test-integration ANSWERS=full`. Expected: FAIL.
- [ ] **Step 3: Implement.** Remove the `docs/TODO.md` pointer from the `clientKey` comment; add one line on `TRUST_PROXY` to `docs/api.md`.
- [ ] **Step 4: Run** `make test-integration ANSWERS=full` and `ANSWERS=web-only`. Expected: PASS.
- [ ] **Step 5: Commit** `feat: add TRUST_PROXY for client-keyed rate limits`.

### Task 2: Dockerfile, `.dockerignore` and `make build`

**Files:**
- Create: `template/Dockerfile.jinja`, `template/.dockerignore`, `template/make/docker.mk.jinja`, `tests/test_docker_layout.py`, `tests/test_images.py`
- Create under web: `src/app/health/route.ts`, `src/platform/health.ts` and its test
- Create under worker: `src/runtime/heartbeat.ts` and its test; `template/apps/{% if 'worker' in components %}worker{% endif %}/healthcheck.mjs`
- Modify: `apps/web/next.config.ts` (`output: "standalone"`, `outputFileTracingRoot`), `apps/worker/src/main.ts.jinja`, `template/.template-owned`, `template/.github/CODEOWNERS.jinja` (`/.dockerignore`)

**Interfaces:**
- Produces: `make build`, which runs `docker build --target <t> --tag <slug>-<t>:local` for every rendered target with build args `APP_VERSION`, `GIT_SHA` (default `git rev-parse HEAD`) and labels from them; variable `IMAGE_TARGETS` (rendered list, `migrator` only with postgres) for later make files; `startHeartbeat(path: string, intervalMs: number, clock): { stop(): void }`.
- Dockerfile contract: `ARG NODE_IMAGE=node:26.12.1-trixie-slim@sha256:<digest>`; `ARG PNPM_VERSION=12.15.0` installed with `npm install -g pnpm@${PNPM_VERSION}` in the deps stage only; user `node` (uid 1000); `WORKDIR /app`; `ENV NODE_ENV=production`; api and worker `CMD ["node", "--enable-source-maps", "dist/main.js"]`; the migrator holds `db/migrations`, the dbmate binary, and `scripts/boss-migrate.mjs` with its deps when worker is rendered, with `CMD` running dbmate up then `boss-migrate.mjs` (the same order as `MIGRATE_UP` in `db.mk`).

- [ ] **Step 1: Write failing render tests:** `test_dockerfile_targets_match_components` (each set renders exactly its targets), `test_base_image_is_a_pinned_arg` (regex `node:\d+\.\d+\.\d+-[a-z]+-slim@sha256:[0-9a-f]{64}`), `test_no_corepack_and_frozen_prod_install`, `test_runtime_stages_drop_package_managers`, `test_every_runtime_stage_has_user_healthcheck_and_labels` (migrator: user and labels only), `test_no_secret_build_args` (no `ARG` named like `*TOKEN*`, `*SECRET*`, `*PASSWORD*`, `*KEY*`), `test_dockerignore_is_an_allowlist` (first rule `*`, and `.env*`, `.git`, `.claude`, `docs` never re-included), `test_migrator_runs_boss_migrate_with_worker`.
- [ ] **Step 2: Run** `uv run pytest tests/test_docker_layout.py -v`. Expected: FAIL.
- [ ] **Step 3: Prove decision 3 by hand** in a rendered `full`: `pnpm --filter @demo-shop/api deploy --prod --ignore-scripts /tmp/out` then `node /tmp/out/dist/main.js` reaches config loading. If it fails, stop and ask the owner.
- [ ] **Step 4: Implement.** Read the current `node:26.12.1-trixie-slim` digest with `docker buildx imagetools inspect`. Unit tests: `web health answers the release`, `heartbeat writes on the interval and stops`.
- [ ] **Step 5: Write the integration test** `test_images_build` in `tests/test_images.py`, parametrized by answer set (`full`, `api-only`, `web-only`, `worker-only`): render, `make setup`, `make build`; assert each `<slug>-<t>:local` exists.
- [ ] **Step 6: Run** `uv run pytest tests/test_docker_layout.py -v` and `make test-integration ANSWERS=full`. Expected: PASS.
- [ ] **Step 7: Commit** `feat: add the multi-target dockerfile and make build`.

### Task 3: Compose `full` profile, `make up` and image smoke

**Files:**
- Rename: `template/{% if database == 'postgres' %}compose.yml{% endif %}.jinja` → `template/compose.yml.jinja` (decision 13)
- Create: `template/scripts/smoke-image.mjs`, `smoke-image.test.ts`, `tests/fakes/bad-image/Dockerfile` (root user, npm kept)
- Modify: `template/make/docker.mk.jinja`, `tests/test_images.py`, `tests/test_docker_layout.py`, `template/README.md.jinja` (`make up`), `template/docs/CODING-STANDARD.md.jinja` (PROD-4 smoke row)

**Interfaces:**
- Consumes: `make build`, `IMAGE_TARGETS`.
- Produces: `make up` = `docker compose --profile full up --detach --wait`, after `make build`; `make down`; `make smoke`, which runs `node scripts/smoke-image.mjs` on every built target. `smokeImage(image: string, opts: { expectRelease: string; healthUrl?: string }, deps: { docker: DockerCli }): Promise<string[]>` returns failures; `DockerCli` is an injected `(args: string[]) => Promise<{ code: number; stdout: string }>`.
- Compose `full` profile: services `migrator`, `api`, `web`, `worker` (as rendered) built from the Dockerfile targets, env from `.env.example` then `.env` (`required: false`) with the DB host overridden to `postgres`; api, worker depend on `migrator: condition: service_completed_successfully`; ports `127.0.0.1:${API_PORT}`, `127.0.0.1:${WEB_PORT}`.
- Smoke checks: image user is set and not `root` or `0`; `command -v npm pnpm yarn` finds nothing; the container turns healthy within 60 s; `GET /health` `release` equals `<APP_VERSION>+<short GIT_SHA>` (as `releaseOf` builds it); no `.env*`, `.git`, `.claude` or `docs` under `/app`.

- [ ] **Step 1: Write failing tests:** vitest `smoke refuses a root image`, `smoke refuses a package manager`, `smoke reports a wrong release`, `smoke gives up after the health timeout` (fake `DockerCli`, fake clock); render `test_compose_full_profile_binds_localhost`, `test_compose_renders_in_web_only_without_postgres`; integration in `tests/test_images.py`: `test_images_pass_smoke` (per set), `images hold no env, git, claude or docs`, `web image keeps maps private`, `up fails when the migrator fails` (a broken migration file), `container error lines keep repo-relative frames` (api with `APP_ENV=test`, hit a `/__test/*` throw route, assert the logged `err.at` starts with `apps/api/`), `smoke refuses the bad test image`.
- [ ] **Step 2: Run** `uv run pytest tests/test_docker_layout.py -v` and `make test-integration ANSWERS=full`. Expected: FAIL.
- [ ] **Step 3: Implement.** Keep `make dev` and `make db-up` unchanged; `db-up` starts only `postgres`.
- [ ] **Step 4: Run** `make test-integration ANSWERS=full`, `ANSWERS=web-only`, `ANSWERS=worker-only`, and `uv run pytest tests/test_upgrade.py -v` (the compose rename must not leave `.rej` files). Expected: PASS.
- [ ] **Step 5: Commit** `feat: add the compose full profile, make up and image smoke`.

### Task 4: pnpm policy and self-hosted Renovate

**Files:**
- Rename: `template/pnpm-workspace.yaml` → `template/pnpm-workspace.yaml.jinja`
- Create: `template/renovate.json`, `template/.github/workflows/renovate.yml`, `template/make/supply-chain.mk`, `tests/test_supply_chain.py`
- Modify: `template/Makefile` (`.PHONY`, nothing else; `check` grows through the include), `tests/test_workflows.py`, `template/.template-owned`

**Interfaces:**
- Produces: `make check-renovate` (pinned `ghcr.io/renovatebot/renovate` image running `renovate-config-validator --strict renovate.json`), added to `ci` next to `lint-workflows` (it needs Docker); `renovate.yml`: `schedule` weekly (Monday 01:00 UTC) and `workflow_dispatch`, job permission `contents: read` only (the App token does the writes), secrets `RENOVATE_APP_ID` and `RENOVATE_APP_PRIVATE_KEY`, skip with a notice when either is missing, env `RENOVATE_REPOSITORIES` = `<owner>/<repo>`.
- `renovate.json` also: a `customManagers` regex entry for `NAME = image:tag@sha256:…` lines in `Makefile` and `make/*.mk`, and one for `ARG PNPM_VERSION=`; `packageRules` that put `node` in group `node` and allow only even (LTS) majors.

- [ ] **Step 1: Write failing tests:** `test_renovate_has_spec_keys` (every key from Global Constraints, exact values), `test_renovate_never_automerges_action_digests`, `test_pnpm_policy_keys` (`minimumReleaseAge: 4320`, `minimumReleaseAgeExclude` holds `@demo-shop/*`, `saveExact: true`, `allowBuilds` present), `test_renovate_workflow_skips_without_app_secrets`, and add `renovate.yml` to the policy checks in `tests/test_workflows.py`.
- [ ] **Step 2: Run** `uv run pytest tests/test_supply_chain.py tests/test_workflows.py -v`. Expected: FAIL.
- [ ] **Step 3: Implement.** Confirm each pnpm key with `pnpm config list` or the pnpm 12.15.0 docs before writing it.
- [ ] **Step 4: Run** the same pytest command and `make test-integration ANSWERS=free` (it runs `make ci`, so the validator runs). Expected: PASS.
- [ ] **Step 5: Commit** `feat: add the pnpm release-age policy and self-hosted renovate`.

### Task 5: osv-scanner with licenses and gitleaks in CI

**Files:**
- Create: `template/scripts/check-osv.mjs`, `check-osv.test.ts`, `template/osv-scanner.toml`, `template/.github/actions/setup-gitleaks/action.yml`
- Modify: `template/make/supply-chain.mk`, `template/.github/workflows/_verify.yml`, `.github/workflows/template-ci.yml` (keeps its own gitleaks install, see step 3), `copier.yml` (`_skip_if_exists`), `tests/test_supply_chain.py`, `tests/test_workflows.py`

**Interfaces:**
- Produces: `make audit` = pinned `ghcr.io/google/osv-scanner` image, `scan source --lockfile pnpm-lock.yaml --format json --config osv-scanner.toml --licenses` piped to `node scripts/check-osv.mjs`; part of `make check`. `judgeOsv(report: unknown, allowlist: readonly string[]): string[]` returns one failure line per finding (`<package>@<version>: <id> (CVSS <n>, fixed in <v>)` or `<package>@<version>: license <name> is not allowed`). `LICENSE_ALLOWLIST` is the constant from decision 9.
- `make secrets-scan RANGE=<a>..<b>` = `gitleaks git --log-opts="$(RANGE)" --redact --no-banner`; refuses an empty `RANGE`.
- `_verify.yml` gains steps after checkout: `./.github/actions/setup-gitleaks`, then `make secrets-scan` with `RANGE` from `github.event.pull_request.base.sha`/`head.sha` or `github.event.before`/`github.sha`, both passed through `env:`.

- [ ] **Step 1: Write failing tests:** vitest `fails on a high finding with a fix`, `passes a critical finding without a fix`, `fails on GPL-3.0-only and AGPL-3.0-or-later`, `passes LGPL-3.0-or-later`, `fails on an unknown license`, `reads severity from CVSS v3 and v4 vectors`; pytest `test_verify_scans_the_commit_range_for_secrets`, `test_gitleaks_action_verifies_checksum`, `test_osv_config_is_project_data` (in `_skip_if_exists`).
- [ ] **Step 2: Run** `uv run pytest tests/test_supply_chain.py tests/test_workflows.py -v`. Expected: FAIL.
- [ ] **Step 3: Implement.** Template CI keeps its own install steps (this repo's workflows cannot use an action that lives under `template/`), so add a pytest `test_gitleaks_version_matches_template_ci` that keeps both pins equal.
- [ ] **Step 4: Run** the same pytest command and `make test-integration ANSWERS=full` (`make audit` must pass on the real lockfile; add a reasoned `osv-scanner.toml` override only for a finding with no fix path). Expected: PASS.
- [ ] **Step 5: Commit** `feat: add osv-scanner with a license allowlist and gitleaks in ci`.

### Task 6: Grype gate with expiring ignores

**Files:**
- Create: `template/.grype.yaml`, `template/scripts/check-grype-ignores.mjs`, `check-grype-ignores.test.ts`
- Modify: `template/make/supply-chain.mk`, `template/make/docker.mk.jinja`, `copier.yml` (`_skip_if_exists`), `tests/test_supply_chain.py`, `tests/test_images.py`

**Interfaces:**
- Produces: `checkGrypeIgnores(yamlText: string, today: string): string[]` (`today` is `YYYY-MM-DD` UTC from the injected clock), run by `make check-grype-ignores`, part of `make check`; `make scan-image IMAGE=<ref>` = pinned `anchore/grype` image with `--config .grype.yaml --only-fixed --fail-on high`, refusing an empty `IMAGE`; `make scan` runs `scan-image` on every `<slug>-<t>:local` from `IMAGE_TARGETS`.
- Reason format: `^expires=(\d{4}-\d{2}-\d{2}); owner=@[A-Za-z0-9-]+; why=.+$`; an entry is expired when its date is before `today`.

- [ ] **Step 1: Write failing tests:** vitest `grype ignores expire by utc date` (today passes, yesterday fails), `rejects a reason without owner or why`, `rejects an impossible date`, `accepts an empty ignore list`; integration `scan-image fails on a known vulnerable image` (a pinned old `alpine:3.12.0@sha256:…`, in the `other` entry) and `scan passes on the built images` (`full`).
- [ ] **Step 2: Run** `uv run pytest tests/test_supply_chain.py -v`. Expected: FAIL.
- [ ] **Step 3: Implement.** If `scan` fails on the fresh `full` images, fix the image (base digest, removed package) before reaching for an ignore; any ignore needs the owner's OK.
- [ ] **Step 4: Run** `make test-integration ANSWERS=full` and `ANSWERS=other`. Expected: PASS.
- [ ] **Step 5: Commit** `feat: add the grype gate with expiring ignores`.

### Task 7: GHCR image build with SBOM and provenance

**Files:**
- Create: `template/.github/workflows/_image.yml.jinja`
- Modify: `tests/test_workflows.py`, `tests/test_supply_chain.py`

**Interfaces:**
- Consumes: the Dockerfile targets, `make scan-image`.
- Produces: `_image.yml` with `workflow_call` inputs `sha` (string, required) and `workflow_dispatch` (default `github.sha`); outputs `digests` (JSON object target → `sha256:…`); a matrix over the rendered targets; job permissions `contents: read`, `packages: write`; steps: checkout at `inputs.sha`, `docker/setup-buildx-action`, `docker/login-action` to `ghcr.io` with `GITHUB_TOKEN`, `docker/build-push-action` with `target`, `push: true`, `tags: ghcr.io/<owner>/<repo>/<target>:sha-<sha>`, `sbom: true`, `provenance: mode=max`, BuildKit `cache-from/to: type=gha`, build args `APP_VERSION` (from `package.json`) and `GIT_SHA`; then `make scan-image IMAGE=<name>@<digest>`.
- Plan 6's `promote.yml` calls this workflow and reads `digests`.

- [ ] **Step 1: Write failing tests:** `test_image_workflow_targets_match_components`, `test_image_workflow_attests_sbom_and_provenance`, `test_image_workflow_scans_by_digest`, `test_image_workflow_never_uses_cosign_keyless` (no `sigstore`, no `cosign sign` without `--key`), and the policy checks of `tests/test_workflows.py` on `_image.yml`.
- [ ] **Step 2: Run** `uv run pytest tests/test_workflows.py tests/test_supply_chain.py -v`. Expected: FAIL.
- [ ] **Step 3: Implement.** Pin each action by SHA with its version comment; `{% raw %}` around every `${{ }}`.
- [ ] **Step 4: Run** the same pytest command and `make test-integration ANSWERS=full` (actionlint and zizmor cover the rendered file). Expected: PASS. A real push to GHCR needs a GitHub repo, so it waits for plan 7's sandbox; say so in the PR.
- [ ] **Step 5: Commit** `feat: add the ghcr image build with sbom and provenance`.

### Task 8: `eol.yml`, `ghcr-cleanup.yml` and `docs/security.md`

**Files:**
- Create: `template/.github/workflows/eol.yml`, `template/.github/workflows/ghcr-cleanup.yml.jinja`, `template/scripts/check-eol.mjs`, `check-eol.test.ts`, `template/scripts/ghcr-cleanup.mjs`, `ghcr-cleanup.test.ts`, `template/docs/security.md.jinja`
- Modify: `template/SECURITY.md.jinja` (link to `docs/security.md`), `template/docs/DOCS-MAP.md.jinja` (rows for `Dockerfile`, `renovate.json`, `.grype.yaml`, `osv-scanner.toml`), `tests/test_workflows.py`, `tests/test_supply_chain.py`, `tests/test_docs.py`

**Interfaces:**
- Produces: `eolFindings(products: { name: string; cycle: string }[], cycles: Record<string, { eol: string | boolean }[]>, today: string, days = 90): { name: string; cycle: string; eol: string; daysLeft: number }[]`; `readCycles(files: { nvmrc: string; compose: string; dockerfile: string }): { name; cycle }[]`; `cleanupPlan(versions: { id: number; tags: string[]; created: string }[], keep = 20): number[]` (ids to delete, never one with a `v*` tag).
- `eol.yml`: monthly (`0 3 1 * *`) and dispatch; job permissions `contents: read`, `issues: write`; one issue per product titled `EOL: <name> <cycle>`, created or updated with `gh issue`, label `eol`.
- `ghcr-cleanup.yml`: weekly and dispatch; job permission `packages: write`; lists with `gh api`; deletes only when `vars.GHCR_CLEANUP_APPLY == 'true'`, else prints the plan.
- `docs/security.md` covers exactly the spec 12 list: flow (bot PR → CI → review → dev → staging → release), intervals (CVEs immediately, deployed-image scan daily, updates weekly, majors monthly, EOL monthly), SLA (critical 48h, high 7d, medium 30d), handling a scan issue and adding an expiring ignore, rollback; plus the license allowlist and how to add an `osv-scanner.toml` exception.

- [ ] **Step 1: Write failing tests:** vitest `flags a cycle past eol`, `flags a cycle 90 days out`, `ignores eol false`, `reads node, postgres and debian cycles from the files`, `keeps v tags and the newest 20 sha images`, `deletes nothing when there are 20 or fewer`; pytest `test_eol_and_cleanup_workflows_follow_policy`, `test_cleanup_is_dry_run_without_the_variable`, `test_security_doc_has_spec_sections`.
- [ ] **Step 2: Run** `uv run pytest tests/test_workflows.py tests/test_supply_chain.py tests/test_docs.py -v`. Expected: FAIL.
- [ ] **Step 3: Implement.** Both scripts take `today`/`fetch` as parameters; the CLI wrappers are the only place that reads the clock or the network.
- [ ] **Step 4: Run** the same pytest command and `make test-integration ANSWERS=free`. Expected: PASS.
- [ ] **Step 5: Commit** `feat: add the eol and ghcr cleanup workflows and the security guide`.

### Task 9: Template CI, docs sweep, release `v0.5.0` (owner go-ahead for push and tag)

**Files:**
- Modify: `.github/workflows/template-ci.yml` (raise the integration `timeout-minutes` to fit the image builds; measure first), `template/README.md.jinja`, `template/CLAUDE.md.jinja` (commands list), `template/docs/CODING-STANDARD.md.jinja` (rows whose enforcer this plan ships), `CHANGELOG.md`, `docs/PROGRESS.md`, `docs/TODO.md`, `docs/superpowers/plans/2026-10-26-roadmap.md`, `docs/superpowers/specs/2026-10-26-project-template-design.md` (sections 9 and 12: the decisions above that the spec leaves open, plus decision 13)

- [ ] **Step 1: Run** the `docs-sweep` agent over the branch diff and fix each finding.
- [ ] **Step 2: Run** `make lint`, `make test`, and `make test-integration ANSWERS=<set>` for every set plus `other`. Expected: all pass; record the counts.
- [ ] **Step 3: Write** `v0.5.0` in `CHANGELOG.md`, the `docs/PROGRESS.md` entry, close the four P5 lines in `docs/TODO.md`, and move P6 to "Now".
- [ ] **Step 4: Ask the owner,** then push, open the PR (assignee `marcoabelz`, reviewer `supportusahaai`), and after approval squash-merge and tag `v0.5.0`.
