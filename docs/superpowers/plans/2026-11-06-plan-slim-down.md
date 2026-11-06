# Slim-down Implementation Plan (v0.8.0)

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Make the generated project small and local-first: every file is used, release/deploy and load testing become skills, checks use standard tools.

**Architecture:** Mostly deletions in `template/` with their wiring, docs and pytest assertions, plus two new template skills (`release-deploy`, `load-test`) that keep the rules and point to tag `v0.7.0` as reference code. Each task leaves every answer set rendering and its tests green.

**Tech Stack:** Copier, pytest (+ pytest-xdist), Node/TS monorepo (Fastify, Next.js, Better Auth 1.7.15), GNU make 3.81, bash 3.2.

**Spec:** `docs/superpowers/specs/2026-10-26-project-template-design.md` (updated by each task). Owner decisions: chat of 2026-11-06, recorded in this plan's Decisions. File-by-file survey: `.superpowers/sdd/2026-11-06-slim-down/inventory.md` (sections A, B, C). Line numbers there are hints; re-grep before editing.

**Branch:** `feat/slim-down` from `origin/main` after PRs #16 and #15 merge. Ledger: `.superpowers/sdd/2026-11-06-slim-down/progress.md`.

## Decisions (owner, 2026-11-06)

1. Better Auth default is email and password only: no Google, no mail sending, no email verification, no forgot/reset password, no Mailpit.
2. Release and deploy machinery leaves the generated project; a `release-deploy` skill keeps the rules and setup steps, pointing to `v0.7.0` as reference only (the code there will age). Proper long-term form: an opt-in copier question when phase 2 (server deploy) starts.
3. k6 load tests leave; a `load-test` skill keeps how to add them back.
4. Web error reporting becomes: friendly error pages plus one small route that logs the error.
5. `packages/core/src/http/` is unused by any app and leaves.
6. Checks use standard tools (commitlint, zizmor, osv-scanner flags); custom scripts stay only where no tool covers the rule.
7. Copier questions `deploy_target`, `notifications_discord`, `github_plan`, `required_approvals`, `domain_staging`, `domain_production` leave; `release-deploy` asks them at deploy time.
8. Scanners: gitleaks and osv-scanner stay; Grype leaves until deploy, documented in `release-deploy`.
9. Root tidy: scanner configs in `.config/`, small JS configs in `package.json`, `make test` parallel.

## Rulings (calls made while planning; owner can overrule)

- R1: Sign-up signs the user in at once (`autoSignIn: true`); a taken email gets 422 `USER_ALREADY_EXISTS_USE_ANOTHER_EMAIL`, so sign-up reveals that an account exists. Accepted for local-first; docs say so and say verification brings the safe answer back.
- R2: Organization invitations stay but send no mail (`sendInvitationEmail` dropped); docs say the invite id is shared by hand until mail is added.
- R3: Sign-up writes only `auth.sign_up` (no extra `auth.sign_in`).
- R4: `MIT-0` leaves the license allowlist only if `make audit` passes without it in a rendered `full`.
- R5: `make template-update` stays as a local make target (copier update + install); only its workflow and skill go.
- R6: `renovate.json` stays (moved to `.github/renovate.json`) for the hosted Renovate GitHub App; the self-hosted `renovate.yml` and `make check-renovate` (1 GB image) go.
- R7: Docker stays for local full-stack runs: Dockerfile, compose `full` profile, `make build/up/down/start/smoke`, `smoke-image.mjs`.
- R8: `postman/` stays at the repo root: Postman's Git integration reads `postman/` there.
- R9: The e2e error test, the `/test-only/throw` route, test switches and the second "outside test" web server leave with the reporter; `security.spec.ts` keeps its other checks.
- R10: `check-workflows.mjs` keeps only what zizmor does not cover: `timeout-minutes` on every job, PR concurrency with cancel-in-progress, top-level `permissions: {}` exactly.
- R11: osv-scanner judges vulnerabilities natively (any finding fails; ignores in `[[IgnoredVulns]]` with `ignoreUntil`) and licenses with `--licenses=<allowlist>`; `check-osv.mjs` leaves.
- R12: Version `v0.8.0`; CHANGELOG upgrade notes list every removed file group and env key.

## Global Constraints

- Generated content lives only under `template/`; every template change ships with a render test (absence asserts count).
- Every file is written in English.
- Bash 3.2 and GNU make 3.81 compatible; no bash 4 or make 4 features.
- Pin exact versions (npm, pnpm, Node, Docker digests, Action SHAs, Python deps + `uv.lock`). No corepack.
- Workflows: top-level `permissions: {}` (exactly that), `timeout-minutes` on every job, `persist-credentials: false`, no `pull_request_target`, cancel-in-progress on PR concurrency.
- Wrap GitHub `${{ }}` in `{% raw %}` inside `.jinja` files; only files that need variables end in `.jinja`; TSX/JSX are never `.jinja`.
- Template-owned files start with `managed by project-template: change it upstream`; `.template-owned` lists exactly the template-owned files.
- Conventional Commits in English; no AI attribution anywhere.
- Comments: only where the why is not obvious, one line max, no commented-out code.
- No doc may cite a deleted path: `make check-docs`, `make ai-lint` and `test_docs_of_every_answer_set_cite_only_rendered_paths` enforce it in every answer set.
- Skills with side effects carry `disable-model-invocation: true`; no secrets or hosts in skills.
- Shell in briefs and steps: one simple command per Bash call, no `$(...)`, loops or subshells; Read/Grep/Edit tools for files.

## Review Focus

1. A project made from `v0.7.0` runs `copier update` to this version: removed files go, its answers file still holds the removed questions, and the update does not fail. Test: `tests/test_upgrade.py::test_update_from_v0_7_drops_removed_answers_and_files` (Task 4).
2. Every answer set (`full`, `free`, `api-only`, `web-only`, `worker-only`) renders and its docs cite only rendered paths. Covered by existing `test_docs_of_every_answer_set_cite_only_rendered_paths`; each task runs it.
3. A user who just signed up calls a protected api route with the cookie and gets their own data, never another tenant's. Test: `orders.idor.int.test.ts` with `signedUpCookie` (Task 1).
4. gitleaks still reads its config after the move to `.config/`: a planted fake key fails both the pre-commit hook and `make secrets-scan`. Test: `tests/test_supply_chain.py::test_gitleaks_uses_the_config_folder` (Task 7).
5. A browser error reaches the server log without leaking into the page: the new route logs `{message, digest, url}` capped in size and the error UI still never reads `error.message`. Tests: `route.test.ts` (Task 5) and the kept `test_error_ui_never_reads_error_message`.

---

### Task 0: Parallel `make test`

**Files:**
- Modify: `pyproject.toml`, `uv.lock`, `Makefile`, `CLAUDE.md` (commands), `README.md` (if it states test time)
- Test: `tests/test_template_repo.py`

- [ ] **Step 1: Write the failing test** `test_make_test_runs_in_parallel`: root `Makefile` `test` recipe contains `-n auto`; the `test-integration` recipe does not contain `-n`; `pyproject.toml` dev group pins `pytest-xdist==<exact>`.
- [ ] **Step 2: Run** `uv run pytest tests/test_template_repo.py -k parallel -q`. Expected: FAIL.
- [ ] **Step 3:** `uv add --dev pytest-xdist==<latest stable, exact>`; add `-n auto` to the `test` target only (integration keeps serial: `tests/test_images.py` shares fixed image tags).
- [ ] **Step 4: Run** `make test`. Expected: PASS, wall time noted in the ledger (was 40 to 80 minutes).
- [ ] **Step 5: Commit** `build: run the render tests in parallel with pytest-xdist`.

### Task 1: Better Auth with email and password only

**Files:** inventory section A (delete list, api, core, web, e2e, env, compose, make, docs, pytest).

**Interfaces:**
- Produces: `signedUpCookie(app, email?): Promise<string>` in `auth-test-kit.ts` (signs up through `/auth/sign-up/email`, returns the session cookie); replaces `verifiedCookie`. `createAuth(deps)` no longer takes `mailer`; `AuthConfig` has no Google keys.

- [ ] **Step 1: Write the failing pytest asserts** in `tests/test_auth_layout.py`: `test_auth_has_no_mail_or_google` (rendered `full`: no `packages/core/src/mail/`, no `auth-mail.ts`, no `forgot-password/`, `reset-password/`, `google-button.tsx`, `e2e/mailpit.ts`; `.env.example` has no `SMTP_URL`, `MAIL_FROM`, `AUTH_GOOGLE_`; `compose.yml` has no `mailpit`; core `package.json` has no `nodemailer`; `codes.ts` has no `MAIL_FAILED`); `test_sign_up_signs_in_at_once` (better-auth.ts contains `autoSignIn: true` and `requireEmailVerification: false`, no `emailVerification:`, no `socialProviders`, no `sendInvitationEmail`). Update `copier.yml` help text assert to "email and password (users in your Postgres)".
- [ ] **Step 2: Run** `uv run pytest tests/test_auth_layout.py -q`. Expected: the new tests FAIL.
- [ ] **Step 3:** Apply inventory A: delete the files; edit api, core, config, errors, web (sign-up goes to `/account` on success; add `USER_ALREADY_EXISTS_USE_ANOTHER_EMAIL` to `auth-errors.ts` and both message files), e2e (`auth.spec.ts`: sign up lands on `/account`, sign out, sign in again), env, compose, `db.mk`. Remove the obsolete pytest asserts listed in A.
- [ ] **Step 4:** Rewrite the vitest suites: `email-password.int.test.ts` keeps password length, wrong password, taken email (expects 422 `USER_ALREADY_EXISTS_USE_ANOTHER_EMAIL`), adds `sign-up returns a session cookie` and `sign-in right after sign-up works`; `audit-events.*` drop verify/reset events; `auth.routes.int.test.ts` foreign-callback test uses `/auth/sign-in/email` with a foreign `callbackURL`; IDOR and session tests use `signedUpCookie`.
- [ ] **Step 5:** R4: in a rendered `full` run `make audit` without `MIT-0`; drop it from `check-osv.mjs`, its test and `docs/security.md` only if that passes (record the result in the ledger).
- [ ] **Step 6:** Docs: inventory A docs list (api.md login section states R1 and R2, security.md, DOCS-MAP, db README, README, CLAUDE.md, `.template-owned`), root `README.md`, spec auth sections (mark "(owner, slim-down)").
- [ ] **Step 7: Run** `make test` and `make test-integration ANSWERS=full`. Expected: PASS (integration runs the api vitest int suites and e2e auth spec).
- [ ] **Step 8: Commit** `feat(template)!: limit Better Auth to email and password`.

### Task 2: Remove release and deploy, add the `release-deploy` skill

**Files:** inventory section B "release" (delete, edit, pytest). Create: `template/.claude/skills/release-deploy/SKILL.md`. Delete: `tests/test_release.py`, `tests/fakes/gh-table/gh`.

**Interfaces:**
- Produces: `conventional.mjs` keeps only `CONVENTIONAL_TITLE` until Task 6 replaces `check-pr`; `make template-update` stays (R5).

- [ ] **Step 1: Write the failing tests** in `tests/test_claude_layer.py`: `test_release_deploy_skill_is_a_guide` (rendered skill exists, frontmatter `disable-model-invocation: true`, `description` names release and deploy, body names tag `v0.7.0` and the paths to copy from: `template/.github/workflows/{release,promote,backmerge,_image,ghcr-cleanup,eol}`, `template/scripts/`, `template/make/release.mk.jinja`, `template/cliff.toml.jinja`; body has sections `Rules`, `Questions to ask`, `Setup steps`, `Grype`); in `tests/test_workflows.py`: `test_only_lean_workflows_render` (set in `full` is exactly `ci.yml`, `_verify.yml`, `pr-lint.yml`, `e2e.yml`).
- [ ] **Step 2: Run** `uv run pytest tests/test_claude_layer.py tests/test_workflows.py -q`. Expected: new tests FAIL.
- [ ] **Step 3:** Apply inventory B "release": delete files, edit wiring, hooks (delete the deploy rule in `bash_guard.py`, never leave an empty tuple), settings asks, docs; remove obsolete pytest tests.
- [ ] **Step 4:** Write the skill: Rules (dev → staging → main, approvals, Conventional Commits drive semver, git-cliff notes, images to GHCR pinned by digest and promoted by retag, SBOM and provenance, Grype gate with expiring ignores, EOL issue, GHCR cleanup, Renovate App secrets); Questions to ask (deploy target, staging and production domains, GitHub plan and required approvals, Discord); Setup steps (copy from `v0.7.0` paths, adapt versions with Renovate/Context7, add to `.template-owned` only if the project wants template updates, add render or unit tests). Header line and `.template-owned` entry like the other skills.
- [ ] **Step 5: Run** `make test`. Expected: PASS.
- [ ] **Step 6: Commit** `feat(template)!: move release and deploy into the release-deploy skill`.

### Task 3: Remove Grype and k6, add the `load-test` skill

**Files:** inventory section B "Grype" and "k6". Create: `template/.claude/skills/{% if 'api' in components %}load-test{% endif %}/SKILL.md`.

- [ ] **Step 1: Write the failing tests**: `tests/test_supply_chain.py::test_no_grype_in_any_set` (no `.grype.yaml`, no `check-grype-ignores`, no `scan`/`scan-image` make targets, `make help` lists neither); `tests/test_upgrade.py::test_load_test_is_a_skill` (no `tests/` dir in `api-only`; skill renders only with api, names `v0.7.0` and `template/{% raw %}{% if 'api' in components %}tests{% endif %}{% endraw %}/load/`, the pinned k6 image rule, `BASE_URL` required and never production).
- [ ] **Step 2: Run** `uv run pytest tests/test_supply_chain.py tests/test_upgrade.py -q`. Expected: new tests FAIL.
- [ ] **Step 3:** Apply inventory B Grype and k6 lists; Grype guidance lives in the `release-deploy` skill's `Grype` section from Task 2.
- [ ] **Step 4: Run** `make test`. Expected: PASS.
- [ ] **Step 5: Commit** `feat(template)!: drop Grype and k6 until deploy time`.

### Task 4: Remove the deploy questions

**Files:** `copier.yml`, `tests/answers/*.yml`, `scripts/new-project.sh`, `template/scripts/doctor.sh`, postman `staging.yaml.jinja` and `prod.yaml.jinja` (delete), `template/docs/{% raw %}{% if 'api' in components %}api.md{% endif %}{% endraw %}.jinja`, `README.md`, spec section on questions; pytest per inventory B "Questions".

- [ ] **Step 1: Write the failing tests**: `tests/test_questions.py::test_removed_questions_are_gone` (copier.yml has none of the six keys); `tests/test_upgrade.py::test_update_from_v0_7_drops_removed_answers_and_files` (render from tag `v0.7.0` with the `full` answers, commit, `copier update` to HEAD with `--defaults`: exit 0, `.copier-answers.yml` holds none of the six keys, `.github/workflows/release.yml` and `.grype.yaml` are gone).
- [ ] **Step 2: Run** the two tests. Expected: FAIL.
- [ ] **Step 3:** Remove the six questions; `doctor.sh` drops the deploy hint and makes `gh auth` an INFO line; `new-project.sh` drops plan detection and `--data github_plan`; keep postman `local.yaml` only.
- [ ] **Step 4: Run** `make test`. Expected: PASS.
- [ ] **Step 5: Commit** `feat(template)!: ask deploy questions at deploy time, not at setup`.

### Task 5: Small web error reporting, no core http client

**Files:** inventory section C "Web pipeline" and "Core http". Create: `WEB/src/app/client-errors/route.ts.jinja` (rewritten), `WEB/src/app/client-errors/route.test.ts.jinja` (rewritten), `WEB/src/platform/report-error.ts`.

**Interfaces:**
- Produces: `reportError(error: Error & { digest?: string }): void` in `report-error.ts` (posts `{ message, digest, url }` to `/client-errors` with `keepalive`, never throws); `POST /client-errors` validates with zod (`message` ≤ 500 chars, `digest` ≤ 64, `url` ≤ 2048), rejects bodies over 4096 bytes with 413, logs once through `frontendLogger` with `source=frontend`, answers 204.

- [ ] **Step 1: Write the failing tests**: vitest `route.test.ts`: 204 and one log line for a valid body; 400 for invalid; 413 for 4097 bytes; the log holds only the logger keys. Pytest `tests/test_web_layout.py::test_error_reporting_is_small` (platform dir has none of the deleted modules; `next.config.ts` has no `productionBrowserSourceMaps`; no `.sourcemaps` in Dockerfile, `.dockerignore`, `.gitignore`); `tests/test_core.py::test_core_has_no_http_client` (no `src/http/`, no `undici`, no `createHttpClient` export, eslint config has no bare-fetch ban).
- [ ] **Step 2: Run** `uv run pytest tests/test_web_layout.py tests/test_core.py -q`. Expected: FAIL.
- [ ] **Step 3:** Apply inventory C web and core lists (R9 removes the test-only route and errors e2e); `error.tsx` and `global-error.tsx` call `reportError` in an effect through `report-error.ts` so the error UI still never reads `error.message`.
- [ ] **Step 4:** Docs: README (one sentence on error reporting, "use a hosted error tracker when live"), CLAUDE.md, CODING-STANDARD PROD-1, PROD-2, PROD-3, SEC-7, SEC-8, REVIEW-CHECKLIST, security-reviewer agent.
- [ ] **Step 5: Run** `make test` and `make test-integration ANSWERS=web-only`. Expected: PASS.
- [ ] **Step 6: Commit** `feat(template)!: replace the error report pipeline with one logging route`.

### Task 6: Standard tools instead of custom checks

**Files:** inventory section C "Check scripts". Modify `commitlint.config.mjs`, `.husky/commit-msg`, `pr-lint.yml`, `_verify.yml`, `make/supply-chain.mk`, `Makefile`, `ai-lint.mjs`, `check-workflows.mjs`, `osv-scanner.toml`; delete `check-attribution`, `check-comments`, `check-docs-impact`, `check-pr`, `conventional`, `check-osv` (+ tests), `secrets-range.sh`.

**Interfaces:**
- Produces: commitlint rule `no-ai-attribution` (inline plugin in `commitlint.config.mjs`, same patterns as the deleted `findAttribution`); `pr-lint.yml` runs `echo "$PR_TITLE" | pnpm exec commitlint` with the title passed through `env`.

- [ ] **Step 1: Write the failing tests**: `tests/test_hooks.py::test_commitlint_rejects_ai_attribution` (rendered `full`, `pnpm exec commitlint` on a message with `Co-Authored-By: Claude` fails, a clean one passes; integration marker if it needs install); `tests/test_workflows.py::test_pr_lint_checks_the_title_with_commitlint`; `tests/test_supply_chain.py::test_osv_uses_native_license_flag` (`make audit` recipe has `--licenses=` and no `check-osv`).
- [ ] **Step 2: Run** them. Expected: FAIL.
- [ ] **Step 3:** Apply the list; trim `check-workflows.mjs` to R10; inline the gitleaks log range into `make secrets-scan`; drop `check-renovate` from `make ci` (R6); update `readonly_bash.py` TARGETS, CODING-STANDARD MAINT-7, MAINT-8, PROD-5, GIT-1, CLAUDE.md, CONTRIBUTING, README.
- [ ] **Step 4: Run** `make test` and `make test-integration ANSWERS=free`. Expected: PASS.
- [ ] **Step 5: Commit** `refactor(template)!: use commitlint, zizmor and osv-scanner instead of custom checks`.

### Task 7: Tidy the generated root

**Files:** inventory section C "Root tidy". Move `.gitleaks.toml` → `.config/gitleaks.toml`, `osv-scanner.toml` → `.config/osv-scanner.toml`, `renovate.json` → `.github/renovate.json`; fold `prettier.config.mjs`, `lint-staged.config.mjs`, `.jscpd.json` into `package.json.jinja`; `commitlint.config.mjs` → `.config/commitlint.config.mjs` only if commitlint's config lookup finds it there (check with Context7), else keep at root.

- [ ] **Step 1: Write the failing tests**: `tests/test_baseline_files.py::test_root_is_lean` (rendered `full` root holds exactly the agreed list: `.claude/ .config/ .github/ .husky/ apps/ db/ docs/ e2e/ make/ packages/ postman/ scripts/ .copier-answers.yml .dockerignore .editorconfig .env.example .gitattributes .gitignore .mcp.json .nvmrc .prettierignore .template-owned AGENTS.md CLAUDE.md CONTRIBUTING.md Dockerfile Makefile README.md SECURITY.md compose.yml eslint.config.mjs package.json playwright.config.ts pnpm-workspace.yaml project.mk tsconfig.json vitest.config.ts`, plus `commitlint.config.mjs` only if it could not move); `tests/test_supply_chain.py::test_gitleaks_uses_the_config_folder` (integration: planted fake key fails `.husky/pre-commit` and `make secrets-scan`).
- [ ] **Step 2: Run** them. Expected: FAIL.
- [ ] **Step 3:** Move and fold; pass `--config .config/...` where tools do not find it; update `copier.yml` `_skip_if_exists`, `.template-owned` (package.json stays project-owned; drop the folded files), DOCS-MAP, CLAUDE.md, CONTRIBUTING, security.md, `.claude/rules/ci-cd.md`.
- [ ] **Step 4: Run** `make test` and `make test-integration ANSWERS=full`. Expected: PASS.
- [ ] **Step 5: Commit** `refactor(template): gather tool configs in .config and package.json`.

### Task 8: Docs, version and full verification

**Files:** `CHANGELOG.md` (v0.8.0 with upgrade notes per R12), spec (sections touched, plus a "Slim-down (owner, 2026-11-06)" note), roadmap (new row), `README.md`, `docs/TODO.md` (tidy line done; add "rebuild deploy as an opt-in question in phase 2"), `docs/PROGRESS.md`, `CLAUDE.md` section 7 (plan link).

- [ ] **Step 1:** Run the `docs-sweep` agent with the full changed-file list; fix every finding.
- [ ] **Step 2: Run** `make lint`, `make test`, `make test-integration` (all sets). Expected: PASS; record counts and file totals before/after (`git ls-files template | wc -l`) in PROGRESS.
- [ ] **Step 3:** Final whole-branch review (most capable model); fix findings.
- [ ] **Step 4: Commit** `docs: record the slim-down and prepare v0.8.0`; push; open PR (assignee `marcoabelz`, reviewer `supportusahaai`), body lists Decisions and Rulings. Merge and tag wait for the owner.
