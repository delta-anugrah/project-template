# Project template plan 6: Release to GHCR (phase 1) Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Every generated repo can release without a server: `make deploy-staging` builds and scans the images once through `_image.yml` and moves `staging`; `make deploy-production` suggests the next semver, promotes the same digests by retag, writes the annotated tag and the GitHub Release with git-cliff notes and upgrade notes; both stop with the "server deploy is not active yet" message. The approvals check, `backmerge.yml`, `template-update.yml`, `make template-update` and the `release` skill ship with it; the template is released as `v0.6.0`.

**Architecture:** The make targets are thin local clients: they read git and the GitHub API through `gh`, show what will happen, dispatch `promote.yml` or `release.yml`, and watch the run. The checks (fast-forward, CI green on the exact SHA, approvals, version, release notes) run inside those workflows through make targets in a new template-owned `make/release.mk`, so CI runs make and nothing else, and every check has one implementation shared by the laptop and CI. The decision logic lives in dependency-free `scripts/*.mjs` modules with pure, injected functions (git, gh, docker, clock, prompt), unit-tested with vitest and driven end to end in render tests through a fake `gh`.

**Tech Stack:** Node 26.12.1 (`.mjs` with JSDoc types, no npm dependencies in the release scripts), `gh` CLI, git, Docker, git-cliff (pinned Docker image), `docker buildx imagetools`, GitHub Actions (`actions/create-github-app-token`, `actions/upload-artifact`, `actions/download-artifact` at the SHAs plan 5 already pins). Every version not written here is the latest stable that is at least 3 days old when the task runs, pinned by digest or SHA; record each in the commit body.

**Spec:** `docs/superpowers/specs/2026-10-26-project-template-design.md` sections 4 (template versioning, `make template-update`, `template-update.yml` read token), 9 (release commands, Release targets, Repo targets), 10 (branch flow, hotfix, the checks before a ref moves), 11 (`promote.yml`, `release.yml`, `backmerge.yml`, `template-update.yml` rows, the workflow rules), 13 (`release` skill, `release-gate`, `docs-sync`, guard asks), 14 (`CHANGELOG.md` and `make changelog`, the PR record), 15 (Free-mode guards; the App for Renovate and promotion), 18 (phase 1 scope). Roadmap row 6, "Notes carried forward from plan 2" (the `release` skill runs `docs-sync` first and passes the result to `release-gate`) and "Notes carried forward from plan 5" (the four plan 6 lines), plus the matching P6 lines in `docs/TODO.md`.

## Decisions made while planning

The spec leaves these open; each is the simplest option that fits it. The owner can overrule any of them at plan review. Task 9 writes the ones that change behaviour the spec describes into spec sections 9, 10 and 11, marked "(call, plan 6)".

1. **The web reads the api URL at runtime.** `NEXT_PUBLIC_API_URL` becomes `PUBLIC_API_URL`, read on the server per request (`proxy.ts` builds the CSP `connect-src` from it) through a new core loader; no build arg, so one web image serves staging and production and promotion by retag stays honest. The browser never reads it today (no client code calls the api), so nothing must be inlined. Same-origin was rejected: it needs a rewrite target fixed at build time or a proxy route the spec does not have. This also closes the plan 5 DRY minor (the default lives only in the schema and `.env.example`).
2. **`_image.yml` takes an input `name`** (default `image`) and names its artifacts `digest-<name>-<target>`; `promote.yml` passes `staging`, the hotfix path of `release.yml` passes `hotfix`, so one run can call it more than once.
3. **Images stay amd64 only.** `_image.yml` sets `platforms: linux/amd64` explicitly; the retag copies the index digest with `docker buildx imagetools create`, which keeps the attestation manifests and the digest. Multi-arch waits for phase 2.
4. **Staging digests are recorded as an artifact** `staging-digests-<40-char sha>` (the `digests` JSON, retention 90 days) by the successful `promote.yml` run. `release.yml` promotes only from that artifact, found through the artifacts API and checked to come from a successful `promote.yml` run, never from a tag. An expired artifact fails the release with "run make deploy-staging again". Phase 2 may move the record to the Deployments API.
5. **Ref moves, tags and releases use a GitHub App token** minted from `RENOVATE_APP_ID` and `RENOVATE_APP_PRIVATE_KEY`, the one App spec 15 sets up "for Renovate and promotion": `GITHUB_TOKEN` cannot move a branch onto commits that change `.github/workflows/`, is no ruleset bypass actor, and its pushes trigger no workflows. `promote.yml` and `release.yml` fail when the secrets are missing (spec 11: deploy fails, never skips); `backmerge.yml` skips with a notice.
6. **Dispatch refs:** `make deploy-staging` runs `gh workflow run promote.yml --ref dev -f sha=<sha>`; `make deploy-production` runs `gh workflow run release.yml --ref staging` (normal) or `--ref main` (hotfix) `-f version=<x.y.z>`, so the workflow file and `github.sha` are those of the released commit.
7. **Release mode** (one function, used locally and in `release.yml`): `normal` when `origin/main` is an ancestor of `origin/staging` (target = staging HEAD, main fast-forwards to it); `hotfix` when it is not and main HEAD carries no `v*` tag (target = main HEAD, `release.yml` runs `_verify.yml`, `e2e.yml` and `_image.yml` on it first, no branch moves); otherwise `blocked` with the spec 10 message. Post-deploy image smoke for a hotfix arrives with the server deploy (phase 2); template CI keeps smoking the images.
8. **In phase 1, `make deploy-production` dispatches `release.yml` on every plan, Free included.** Spec 15's local Free release exists to keep the prod SSH key off GitHub; phase 1 has no key, so the local `scripts/release` path ships with the server deploy (plan 8).
9. **Versions:** input `1.2.3` or `v1.2.3`, no pre-release or build part; it must be greater than the latest release and unused. Suggestion: a breaking change bumps major (minor while major is 0), a `feat` bumps minor, anything else patch; with no release yet the suggestion is `0.1.0`. One Conventional Commit parser, `scripts/conventional.mjs`, serves `check-pr.mjs`, the suggestion and the release-notes check.
10. **Prompts:** `Version [<suggestion>]: ` (Enter accepts), then `Release v<x.y.z> to production? [y/N] `. `V=` is the typed confirmation for non-interactive runs; without a TTY and without `V=` the command fails with `usage: make deploy-production V=<x.y.z> (no terminal to ask)`.
11. **git-cliff runs from a pinned Docker image** (`GIT_CLIFF = orhunp/git-cliff:<ver>@sha256:…` in `make/release.mk`, the same pattern as actionlint, so Renovate's existing make-file manager bumps it), locally and in CI. `cliff.toml` groups in this order: Breaking changes, Features, Fixes, Security, Performance, Other; Security is a subject with `[SECURITY]` (Renovate's suffix) or scope `security`; `(#n)` in a subject becomes a link to PR n; merge commits are skipped.
12. **The "every commit is a Conventional Commit" and "notes are not empty" checks live in `scripts/release-notes.mjs`,** not in git-cliff flags, so they use the shared parser and do not depend on git-cliff version semantics.
13. **Approvals:** a commit passes when at least one merged PR into `dev` or `main` is associated with it and that PR has at least `required_approvals` distinct reviewers whose latest review is `APPROVED`, not counting the PR author or any `[bot]` login. Bot-authored PRs need a human approval like any other. With `required_approvals: 0` no lookup runs and the output and notes carry the "unreviewed" line.
14. **First runs:** with no `staging` branch, `promote.yml` creates it and the approvals range is every commit reachable from the target except the root commit (the rendered initial commit has no PR); with no release yet, the release range starts the same way.
15. **CI green** means the latest check run named `verify / verify` (the `ci.yml` job `verify` calling `_verify.yml` job `verify`) on the exact SHA has conclusion `success`; queued, in progress or missing is not green.
16. **Re-runs are safe:** a version counts as unused when no GitHub Release has its tag and the tag is absent or already points at the target; a ref already at the target is not moved; the retag is repeatable.
17. **`backmerge.yml`** opens the PR `main → dev` titled `chore: back-merge main into dev` exactly when main HEAD is not an ancestor of `dev` and no open PR `main → dev` exists. This is "a push to main that is not a fast-forward" stated in git terms: after a normal release main equals a staging commit, which `dev` already holds.
18. **`template-update.yml`:** weekly, Monday 05:00 UTC, plus dispatch; reads `_src_path` and `_commit` from `.copier-answers.yml`; only GitHub sources (`gh:o/r`, `https://github.com/o/r(.git)`, `git@github.com:o/r.git`) are checked, any other source prints a notice; the optional secret `TEMPLATE_READ_TOKEN` reads the template's tags, and without it the job skips with a notice; one open issue labelled `template-update` is created or updated.
19. **`make template-update`** = `copier update --trust --defaults --conflict rej $(COPIER_ARGS)`, then `pnpm install --no-frozen-lockfile`; the `template-update` skill calls it instead of copier.
20. **`make changelog` ships** (spec 14 call): it rewrites `CHANGELOG.md` from the tags with the same `cliff.toml`.
21. **The image's `APP_VERSION` stays the build-time `package.json` version;** a retag cannot change it. The `vX.Y.Z` tag and the GitHub Release name the release; the phase 2 deploy config sets `APP_VERSION` at runtime.
22. **The `release` skill covers production only** (`make deploy-staging` needs no gate): `docs-sync` → `make release-notes` → `release-gate` with both results → the owner's yes → `make deploy-production V=<x.y.z>`.

## Global Constraints

Everything in the Global Constraints of plans 1 to 5 applies unchanged, including `CLAUDE.md` section 4 of this repo (English only; bash 3.2 and make 3.81; exact pins, no corepack; workflow policy: top-level `permissions: {}`, `timeout-minutes` on every job, `persist-credentials: false`, no `pull_request_target`, cancel-in-progress on PR concurrency, SHA pins with a version comment; `{% raw %}` around `${{ }}` in `.jinja`; the `managed by project-template` header; one-line comments; a render test with every template change; docs updated in the same change).

Added by this plan:

- **Fixed copy** (tests compare it exactly; each string is defined once in `scripts/release-plan.mjs` and the workflows echo the same text):
  - `SERVER_DEPLOY_NOT_ACTIVE`: `The server deploy is not active yet (phase 2): no server was changed.`
  - `BLOCKED_BY_HOTFIX`: `main is not an ancestor of staging: merge the back-merge PR (main into dev), run make deploy-staging, then run make deploy-production again.`
  - `UNREVIEWED`: `Unreviewed release: required_approvals is 0, so no commit in it needed an approval.`
- **Workflow inputs and event values reach a shell only through `env:`;** no `${{ }}` inside any `run:` of the four new workflows.
- **Deploy concurrency** (spec 11): `promote.yml` group `deploy-staging`, `release.yml` group `deploy-production`, both `cancel-in-progress: false`; `backmerge.yml` group `backmerge`, `template-update.yml` group `template-update`.
- **Job permissions are the least each job needs;** the App token, not `GITHUB_TOKEN`, writes refs, tags, releases and the back-merge PR.
- **Secrets:** `RENOVATE_APP_ID`, `RENOVATE_APP_PRIVATE_KEY` (required by `promote.yml` and `release.yml`, optional for `backmerge.yml`), `TEMPLATE_READ_TOKEN` (optional). No token ever appears in a command line; `gh` reads `GH_TOKEN` from the environment.
- **Release scripts are dependency-free `.mjs`:** they run with plain `node` in a fresh checkout (no `pnpm install`), take git, gh, docker, clock and prompt as injected functions, and only their CLI wrappers touch the process, the network or the terminal.
- **`REQUIRED_APPROVALS`** is rendered once, in `make/release.mk.jinja` (`REQUIRED_APPROVALS = {{ required_approvals }}`); workflows and scripts get it through make.
- **Template-owned:** `make/release.mk` (already under `make/**`), the new workflows and scripts (already under `.github/workflows/**` and `scripts/**`), `cliff.toml` and `.claude/skills/release/**` (both added to `.template-owned`). `CHANGELOG.md` is not rendered by the template.
- **Local tests only.** Nothing in this plan calls the real GitHub API or GHCR. Render tests drive the scripts through `tests/fakes/gh-table/gh`; integration tests use Docker (git-cliff, the web image). The real-GitHub checks are listed under "Deferred to plan 7" and go into the PR description.

## Review Focus

1. **Claude, or a read-only agent, runs `node scripts/deploy-production.mjs` or `node scripts/deploy-staging.mjs` directly to skip the `make deploy-*` ask.** Expected: `bash_guard` asks exactly as for the make targets, settings list the same asks, and `readonly_bash` denies them (it allows `node scripts/*.mjs` today). Tests: `direct deploy scripts ask like the make targets`, `read-only agents cannot run the deploy scripts` (Task 8).
2. **`make deploy-staging SHA=<x>` where x is not on `dev`, `staging` moved meanwhile, or CI on x is still running or red.** Expected: refused before any image is built, naming the reason; the ref update itself is `force: false`, so a race also fails. Tests: `promote refuses a sha that is not on dev`, `pending ci is not green`, `staging that is not an ancestor is refused` (Tasks 2, 3).
3. **Version typed as `v1.2.0`, `1.2`, `1.2.0-rc.1`, ` 1.2.0 `, one not above the latest release, or one whose tag already points elsewhere.** Expected: `v1.2.0` and `1.2.0` both mean `1.2.0`; the others are refused with one line each; a tag already at the target is allowed (re-run). Test: `version input rules` (Task 2).
4. **A PR approved only by its author or a bot, approved then changed to CHANGES_REQUESTED by the same reviewer, a commit pushed straight to `dev`, or a bot (Renovate) PR with no human review.** Expected: none of them count; each failing commit is listed with its short SHA, subject and reason. Tests: `approvals ignore author, bots and superseded reviews`, `a direct push fails`, `bot prs need a human approval` (Task 3).
5. **A commit subject or PR title holding `$(touch pwned)`, backticks, `<script>` or a newline-looking escape.** Expected: it appears verbatim in the notes, the tag message and the release body, and nothing runs; notes move only through files (`--notes-file`, `-F message=@file`). Tests: `notes keep shell metacharacters verbatim` (Task 4), `release passes notes through files only` (Task 6).

## Deferred to plan 7 (real GitHub, sandbox repos)

- `gh workflow run` dispatch and finding the new run id on the real API, then `gh run watch`.
- App-token ref moves of `staging` and `main` under the rulesets, the annotated tag through the git API, `gh release create`.
- The GHCR retag keeping the digest (`imagetools create` against GHCR), and the Grype registry auth (carried from plan 5).
- The cross-run download of `staging-digests-<sha>` and its 90-day expiry.
- The real check-run name `verify / verify`.
- The approvals check on real PRs, including the Free-plan sandbox blocking an unapproved commit (spec 18 `v0.9.0` item 3).
- `backmerge.yml` after a real hotfix (and CI starting on the App-opened PR); `template-update.yml` with a real `TEMPLATE_READ_TOKEN`.

---

### Task 1: The web reads `PUBLIC_API_URL` at runtime (decision 1)

**Files:**
- Modify: `template/packages/core/src/config/schema.ts.jinja` (`webSchema` key), `template/packages/core/src/config/load.ts`, `template/packages/core/src/config/config.test.ts.jinja`, `template/packages/core/src/index.ts.jinja`, `template/apps/{% if 'web' in components %}web{% endif %}/src/lib/{% if 'api' in components %}public-env.ts{% endif %}`, `template/apps/{% if 'web' in components %}web{% endif %}/src/proxy.ts.jinja`, `template/Dockerfile.jinja` (drop the `NEXT_PUBLIC_API_URL` ARG and ENV), `template/make/docker.mk.jinja` (drop the build arg), `template/make/{% if 'web' in components %}web.mk{% endif %}.jinja` (export `PUBLIC_API_URL` for `web-dev` and the e2e `next start`, not the build), `template/compose.yml.jinja`, `template/{{'.env.example'}}.jinja`, `template/README.md.jinja`, `template/CLAUDE.md.jinja`
- Test: `tests/test_web_layout.py`, `tests/test_docker_layout.py`, `tests/test_images.py`

**Interfaces:**
- Produces: schema key `PUBLIC_API_URL: z.url({ protocol: /^https?$/ }).default(\`http://localhost:${DEFAULT_API_PORT}\`)` in `webSchema` (rendered when `'web' in components and 'api' in components`); `loadPublicApiUrl(env: Env = process.env): string` in `load.ts`, exported from core; `publicApiUrl()` in `public-env.ts` returns `loadPublicApiUrl()` and no longer reads `process.env`.

- [ ] **Step 1: Write failing tests:** vitest `loadPublicApiUrl reads the runtime value`, `loadPublicApiUrl rejects ftp`, and the existing schema tests moved to the new name; pytest `test_web_image_has_no_api_url_build_arg` (no `NEXT_PUBLIC_API_URL` anywhere in the rendered `full`, `Dockerfile` has no `ARG` for the api URL), `test_env_example_lists_public_api_url_with_web_and_api` (absent in `web-only` and `api-only`); integration `test_one_web_image_serves_two_api_urls` in `tests/test_images.py` (`full`: build the web image once, run it twice with `PUBLIC_API_URL=https://api.one.test` and `https://api.two.test`, assert each `GET /` CSP `connect-src` holds its own origin).
- [ ] **Step 2: Run** `uv run pytest tests/test_web_layout.py tests/test_docker_layout.py -v -k "api_url"`. Expected: FAIL.
- [ ] **Step 3: Implement.** Verify in the built image that Next leaves a non-`NEXT_PUBLIC_` `process.env` read in `proxy.ts` to runtime (the integration test proves it); if it inlines it, stop and ask the owner. Close the two P6/P5 `NEXT_PUBLIC_API_URL` lines in `docs/TODO.md` and add an upgrade line for the rename to the `v0.6.0` draft in `CHANGELOG.md`.
- [ ] **Step 4: Run** `make test`, `make test-integration ANSWERS=full`, `ANSWERS=web-only`. Expected: PASS.
- [ ] **Step 5: Commit** `feat(web)!: read the api url at runtime as PUBLIC_API_URL`.

### Task 2: Conventional parser, version suggestion and release mode

**Files:**
- Create: `template/scripts/conventional.mjs`, `conventional.test.ts`, `template/scripts/next-version.mjs`, `next-version.test.ts`, `template/scripts/release-plan.mjs`, `release-plan.test.ts`, `tests/test_release.py`, `tests/fakes/gh-table/gh` (Python 3.9: answers from the JSON file in `FAKE_GH_TABLE`, longest matching argument prefix wins, appends each call as one JSON line to `FAKE_GH_LOG`, exits 1 on no match)
- Modify: `template/scripts/check-pr.mjs` (imports `CONVENTIONAL_TITLE` from `conventional.mjs`; behaviour unchanged)

**Interfaces:**
- Produces:
  - `CONVENTIONAL_TITLE` (the current `check-pr` regex, moved); `parseCommit(subject: string, body?: string): { type: string; scope: string | null; breaking: boolean; security: boolean } | null` (`breaking` from `!` or a `BREAKING CHANGE:` footer; `security` from `[SECURITY]` in the subject or scope `security`; `null` when not conventional).
  - `compareVersions(a: string, b: string): number`; `normalizeVersion(input: string): string | null` (decision 9); `nextVersion(previous: string | null, commits: { subject: string; body: string }[]): string`.
  - `releaseMode(state: { mainIsAncestorOfStaging: boolean; mainHeadTag: string | null }): "normal" | "hotfix" | "blocked"`; `versionProblems(version: string, state: { latest: string | null; releaseExists: boolean; tagTarget: string | null; target: string }): string[]`; the three fixed strings of Global Constraints as exports.
  - CLI `node scripts/release-plan.mjs [--version <v>] [--latest <tag>]` (after `git fetch`): prints one JSON line `{ "mode", "branch" ("staging" | "main"), "target" (40-char sha), "from" (latest tag or null), "suggested", "version" (when given) }`; exit 1 with the reasons on `blocked` or a version problem. Commits for `nextVersion` come from `git log --format=%s%x1f%b%x1e <from>..<target>` with merges skipped.

- [ ] **Step 1: Write failing tests:** vitest `parses type, scope, bang and footer`, `marks renovate security titles`, `rejects a non-conventional subject`, `version input rules` (Review Focus 3: `v1.2.0` and `1.2.0` both give `1.2.0`; `1.2`, `1.2.0-rc.1`, `01.2.0` give null; surrounding spaces are trimmed), `suggests major, minor or patch`, `a breaking change below 1.0 bumps minor`, `first release is 0.1.0`, `release mode normal, hotfix and blocked`, `a version not above the latest is refused`, `a tag at another commit is refused, at the target it is allowed`; pytest `test_release_plan_modes` in `tests/test_release.py` (build a local bare remote with `dev`, `staging`, `main` and tags in `tmp_path`; one case per mode; `blocked` prints `BLOCKED_BY_HOTFIX` exactly), `test_check_pr_uses_the_shared_parser` (the rendered `check-pr.mjs` imports `CONVENTIONAL_TITLE` and defines no title regex of its own; the existing `scripts/check-pr.test.ts` stays green unchanged).
- [ ] **Step 2: Run** `uv run pytest tests/test_release.py -v`. Expected: FAIL.
- [ ] **Step 3: Implement.** Pure functions first; the CLI wrapper is the only part that runs git.
- [ ] **Step 4: Run** the same commands and `make test-integration ANSWERS=full` (vitest runs the new unit tests). Expected: PASS.
- [ ] **Step 5: Commit** `feat(release): add the version suggestion and the release mode`.

### Task 3: Approvals check, CI status and `make/release.mk`

**Files:**
- Create: `template/scripts/approvals-check.mjs`, `approvals-check.test.ts`, `template/scripts/ci-status.mjs`, `ci-status.test.ts`, `template/make/release.mk.jinja`
- Modify: `template/Makefile` (nothing but the include picks it up; add the new targets to `help` through `##`), `tests/test_release.py`, `tests/test_makefile.py`

**Interfaces:**
- Produces:
  - `judgeApprovals(commits: { sha: string; subject: string }[], prs: Record<string, { number: number; author: string; mergedAt: string | null; base: string; reviews: { user: string; state: string; submittedAt: string }[] }[]>, required: number): { failures: string[]; unreviewed: boolean }` (decision 13; failure line `<short sha> <subject>: <reason>`, reasons `no merged PR into dev or main`, `PR #<n> has <k> of <required> approvals`).
  - CLI `node scripts/approvals-check.mjs --range <a>..<b> | --range <b> --required <n>`: commits from `git rev-list`, root commits dropped when the range has no base (decision 14); PRs from `gh api repos/{owner}/{repo}/commits/<sha>/pulls` and `gh api --paginate repos/{owner}/{repo}/pulls/<n>/reviews`; prints `approvals: <n> commits checked` or `UNREVIEWED`; exit 1 on any failure.
  - `CI_CHECK = "verify / verify"`; `ciGreen(runs: { name: string; status: string; conclusion: string | null; completed_at: string | null }[]): { green: boolean; reason: string }` (latest run of `CI_CHECK` by `completed_at`, decision 15). CLI `node scripts/ci-status.mjs --sha <40>` reads `gh api repos/{owner}/{repo}/commits/<sha>/check-runs`.
  - `make/release.mk.jinja`: `REQUIRED_APPROVALS = {{ required_approvals }}`; `.PHONY` targets `approvals-check RANGE=` and `ci-status SHA=` (each refuses an empty variable with a `usage:` line); later tasks add to this file.

- [ ] **Step 1: Write failing tests:** vitest `approvals ignore author, bots and superseded reviews`, `a direct push fails`, `bot prs need a human approval`, `two approvals from one reviewer count once`, `zero required approvals is unreviewed and looks nothing up`, `pending ci is not green`, `the newest verify run decides`, `a missing verify run is not green`; pytest `test_ci_check_name_matches_the_workflows` (computes `<ci.yml job id> / <_verify.yml job name>` from the rendered YAML and compares it to `CI_CHECK`), `test_approvals_check_through_make` (fake `gh` table plus a local repo: one approved squash commit passes, one direct commit fails with its short SHA), `test_required_approvals_zero_prints_unreviewed` (render with `required_approvals: 0`), `test_release_targets_refuse_empty_variables`.
- [ ] **Step 2: Run** `uv run pytest tests/test_release.py tests/test_makefile.py -v`. Expected: FAIL.
- [ ] **Step 3: Implement.** One `gh` call per commit and per PR (cache PR reviews by number); `{owner}/{repo}` comes from `gh repo view --json nameWithOwner` locally and `GH_REPO` in CI.
- [ ] **Step 4: Run** the same pytest command and `make test-integration ANSWERS=free`. Expected: PASS.
- [ ] **Step 5: Commit** `feat(release): add the approvals check and the ci status check`.

### Task 4: Release notes with git-cliff, upgrade notes and `make changelog`

**Files:**
- Create: `template/cliff.toml.jinja`, `template/scripts/release-notes.mjs`, `release-notes.test.ts`
- Modify: `template/make/release.mk.jinja`, `template/.gitignore` (`.release/`), `template/.template-owned` (`cliff.toml`), `tests/test_release.py`, `tests/test_supply_chain.py` (the new image pin is read by Renovate)

**Interfaces:**
- Consumes: `parseCommit`, `nextVersion`, `UNREVIEWED` (Task 2); `REQUIRED_APPROVALS` (Task 3).
- Produces:
  - `cliff.toml`: header line `# managed by project-template: change it upstream`; `conventional_commits = true`; `commit_preprocessors` turning `\(#(\d+)\)` into `([#$1](https://github.com/{{ github_owner }}/{{ github_repo }}/pull/$1))`; `commit_parsers` skipping `^Merge ` and grouping per decision 11 (breaking through the parser's breaking field, ordered with a sortable hidden prefix stripped in the template).
  - `unconventional(commits: { sha: string; subject: string }[]): string[]`; `upgradeNotes(envBefore: string, envAfter: string, added: string[]): { envAdded: string[]; envRemoved: string[]; migrations: string[] }` (keys are `.env.example` assignment names; migrations are added files under `db/migrations/`); `composeNotes({ cliff: string; version: string; upgrade: ReturnType<typeof upgradeNotes>; unreviewed: boolean }): string` (the `UNREVIEWED` line first when set, the git-cliff body, then `## Upgrade notes` with `- Env var added: X`, `- Env var removed: X`, `- Migration added: <path>`, or `- None.`); throws `release notes are empty` when no commit line is in the body.
  - `make release-notes [V=] [FROM=] [TO=]`: `FROM` defaults to the latest `v*` tag (none: the full history), `TO` to `origin/staging`, `V` to the suggestion; runs `$(GIT_CLIFF)` (pinned image, repo mounted read-only, `--config cliff.toml --tag v$(V) --strip all <FROM>..<TO>`) into `.release/cliff.md`, then `node scripts/release-notes.mjs --version $(V) --from … --to … --cliff .release/cliff.md --required $(REQUIRED_APPROVALS)`, which writes `.release/notes.md` and prints it; exit 1 on an unconventional commit (listed) or empty notes.
  - `make changelog`: `$(GIT_CLIFF) --config cliff.toml --output CHANGELOG.md`.

- [ ] **Step 1: Write failing tests:** vitest `lists every unconventional commit and skips merges`, `upgrade notes find added and removed env vars and new migrations`, `upgrade notes say None`, `unreviewed line comes first`, `empty notes are refused`, `notes keep shell metacharacters verbatim` (Review Focus 5); pytest `test_cliff_config_groups_in_spec_order`, `test_cliff_links_pr_numbers_to_this_repo`, `test_git_cliff_pin_is_read_by_renovate`; integration `test_release_notes_from_a_real_history` (`other` entry, Docker: a local repo with `feat: add a (#3)`, `fix(api): b (#4)`, `fix(deps): update x [SECURITY] (#5)`, `perf: c (#6)`, `chore!: d (#7)`, a merge commit and an `.env.example` key added; assert the six groups in order, each line linked, the merge absent, the upgrade note present) and `test_release_notes_fail_on_an_unconventional_commit`.
- [ ] **Step 2: Run** `uv run pytest tests/test_release.py tests/test_supply_chain.py -v -k "cliff or notes"`. Expected: FAIL.
- [ ] **Step 3: Implement.** Read the git-cliff digest with `docker buildx imagetools inspect`. Check that git-cliff reads a repo mounted from the host user (run the container with `--user "$(id -u):$(id -g)"` and set `safe.directory` if git2 refuses the mount); record what was needed in a one-line comment.
- [ ] **Step 4: Run** the same pytest command and `make test-integration ANSWERS=other`. Expected: PASS.
- [ ] **Step 5: Commit** `feat(release): add release notes with git-cliff and upgrade notes`.

### Task 5: `promote.yml` and `make deploy-staging`

**Files:**
- Create: `template/.github/workflows/promote.yml.jinja`, `template/scripts/deploy-staging.mjs`, `deploy-staging.test.ts`
- Modify: `template/.github/workflows/_image.yml.jinja` (input `name`, artifact names, `platforms: linux/amd64`; decisions 2 and 3), `template/.github/workflows/{% if 'web' in components %}e2e.yml{% endif %}` (optional `workflow_call` input `sha`, checkout `ref: ${{ inputs.sha || github.sha }}`; drop the "added in a later release" comment), `template/make/release.mk.jinja`, `tests/test_workflows.py`, `tests/test_release.py`

**Interfaces:**
- Consumes: `make approvals-check`, `make ci-status` (Task 3); `SERVER_DEPLOY_NOT_ACTIVE` (Task 2); `_image.yml` `digests` output.
- Produces:
  - `promote.yml`: `workflow_dispatch` input `sha` (optional, default the dev HEAD the run started on); concurrency `deploy-staging`, no cancel. Jobs: `checks` (checkout `fetch-depth: 0`, permissions `contents: read`, `checks: read`, `pull-requests: read`; refuses a SHA that is not 40 hex chars or not an ancestor of `origin/dev`; refuses when `origin/staging` exists and is not an ancestor of the SHA; `make ci-status SHA=`; `make approvals-check RANGE=origin/staging..<sha>` or `RANGE=<sha>` when staging is missing; output `sha`); `e2e` (only with web: `uses: ./.github/workflows/e2e.yml` with `sha`); `image` (`uses: ./.github/workflows/_image.yml` with `sha` and `name: staging`, permissions `contents: read`, `packages: write`); `move` (needs `image`; writes the `digests` output to `staging-digests-<sha>` with `retention-days: 90`; App token with `contents: write` and `workflows: write`, failing with `::error::` when either secret is missing; `gh api` PATCH `git/refs/heads/staging` with `force=false`, or POST `git/refs` when staging is missing, skipped when staging already is the SHA; then `::notice::` with `SERVER_DEPLOY_NOT_ACTIVE` and the job summary listing each target and digest).
  - `deployStaging(opts: { sha?: string }, deps: { git: Run; gh: Run; print: (line: string) => void; now: () => Date }): Promise<number>` where `Run = (args: string[]) => Promise<{ code: number; stdout: string; stderr: string }>`: fetches, resolves the SHA (`SHA=` or `origin/dev`), prints the commits `origin/staging..<sha>`, dispatches `workflow run promote.yml --ref dev -f sha=<sha>`, finds the run it started (the newest `workflow_dispatch` run of `promote.yml` created after `now()` at dispatch for that SHA), `run watch <id> --exit-status`, then prints the staging SHA and `SERVER_DEPLOY_NOT_ACTIVE`; exit non-zero when the run fails.
  - `make deploy-staging [SHA=]` = `node scripts/deploy-staging.mjs`.

- [ ] **Step 1: Write failing tests:** vitest `deploy-staging dispatches on dev with the sha`, `deploy-staging reports a failed run`, `deploy-staging prints the not-active message`; pytest `test_promote_workflow_order_and_permissions` (job graph `checks → e2e? → image → move`, every permission set exactly, `cancel-in-progress: false`), `test_promote_runs_e2e_only_with_web` (`full` yes, `api-only` no), `test_promote_fails_without_the_app_secrets`, `test_promote_moves_staging_without_force`, `test_promote_refuses_a_sha_that_is_not_on_dev` (run the `checks` shell step against a local repo), `test_image_workflow_artifacts_carry_the_caller_name`, `test_image_workflow_is_amd64_only`, `test_e2e_checks_out_the_called_sha`, `test_deploy_staging_through_make` (fake `gh` table: the logged calls include `workflow run promote.yml --ref dev -f sha=<sha>` and the output ends with `SERVER_DEPLOY_NOT_ACTIVE`); add `promote.yml` to `test_workflows_are_template_owned` and the policy checks.
- [ ] **Step 2: Run** `uv run pytest tests/test_workflows.py tests/test_release.py -v -k "promote or image or e2e or staging"`. Expected: FAIL.
- [ ] **Step 3: Implement.** Reuse the action SHAs `_image.yml` and `renovate.yml` already pin; `{% raw %}` around every `${{ }}`. Check with `gh workflow run --help` on the installed gh whether it prints the new run's URL; if it does, read the id from it and keep the time-based lookup only as the fallback. Close the P6 `_image.yml` artifact-name line in `docs/TODO.md`.
- [ ] **Step 4: Run** the same pytest command and `make test-integration ANSWERS=full` (actionlint and zizmor cover the rendered workflows). Expected: PASS.
- [ ] **Step 5: Commit** `feat(release): add promote.yml and make deploy-staging`.

### Task 6: `release.yml` and `make deploy-production`

**Files:**
- Create: `template/.github/workflows/release.yml.jinja`, `template/scripts/deploy-production.mjs`, `deploy-production.test.ts`, `template/scripts/staging-digests.mjs`, `staging-digests.test.ts`, `template/scripts/retag-images.mjs`, `retag-images.test.ts`
- Modify: `template/make/release.mk.jinja`, `tests/test_workflows.py`, `tests/test_release.py`

**Interfaces:**
- Consumes: `release-plan.mjs` (Task 2), `make approvals-check`, `make ci-status` (Task 3), `make release-notes` (Task 4), `_image.yml` with `name` (Task 5), `staging-digests-<sha>` (Task 5).
- Produces:
  - `pickDigestRun(artifacts: { name: string; expired: boolean; workflow_run: { id: number; head_sha: string } }[], runs: Record<number, { path: string; conclusion: string | null }>, sha: string): number | null` (only an unexpired `staging-digests-<sha>` from a `.github/workflows/promote.yml` run with conclusion `success`). CLI `node scripts/staging-digests.mjs --sha <40>` prints the run id or exits 1 with `no scanned staging images for <sha>: run make deploy-staging again`.
  - `retagCommands(digests: Record<string, string>, image: string, version: string): string[][]` (per target: `docker buildx imagetools create --tag <image>/<target>:v<version> <image>/<target>@<digest>`); `retagImages(digests, opts: { image: string; version: string }, deps: { docker: Run }): Promise<string[]>` runs them, then `imagetools inspect <image>/<target>:v<version> --format '{{json .Manifest}}'` and returns a failure per target whose digest differs.
  - `release.yml`: `workflow_dispatch` input `version` (required); concurrency `deploy-production`, no cancel. Jobs: `plan` (permissions `contents: read`, `checks: read`, `pull-requests: read`; checkout `fetch-depth: 0` with tags; `node scripts/release-plan.mjs --version "$VERSION" --latest "$LATEST"` where `LATEST` comes from `gh release view --json tagName` (empty when none); refuses when `github.sha` is not the plan's target; `make ci-status SHA=` in normal mode; `make approvals-check RANGE=<from>..<target>`; `make release-notes V= FROM= TO=` and uploads `.release/notes.md`; outputs `mode`, `target`, `version`); hotfix only: `verify` (`uses: ./.github/workflows/_verify.yml`), `e2e` (with web), `image` (`_image.yml`, `name: hotfix`); normal only: `digests` (permissions `actions: read`, `contents: read`; `staging-digests.mjs`, then `actions/download-artifact` with `run-id` and `github-token`); `publish` (App token with `contents: write` and `workflows: write`, `packages: write` for GHCR through `GITHUB_TOKEN`; in this order, spec 11: normal mode moves `main` to the target with `force=false` unless already there; creates the annotated tag object through `gh api repos/{repo}/git/tags -F message=@.release/notes.md` and its ref unless the tag already points at the target; `make retag-images V= DIGESTS=<file>`; `gh release create v<version> --verify-tag --title v<version> --notes-file .release/notes.md`; then `::notice::` with `SERVER_DEPLOY_NOT_ACTIVE`).
  - `deployProduction(opts: { version?: string; interactive: boolean }, deps: { git: Run; gh: Run; ask: (question: string) => Promise<string>; print: (line: string) => void; now: () => Date }): Promise<number>`: fetches with tags, reads the latest GitHub Release, runs the release plan (prints `BLOCKED_BY_HOTFIX` and exits 1 when blocked), prints the mode and the commits since the latest release, asks per decision 10, dispatches `workflow run release.yml --ref <branch> -f version=<v>`, watches it like Task 5, then prints the tag, the release URL and `SERVER_DEPLOY_NOT_ACTIVE`.
  - `make deploy-production [V=]` = `node scripts/deploy-production.mjs`; `make retag-images V= DIGESTS=` (refuses empty variables).

- [ ] **Step 1: Write failing tests:** vitest `promotes only from a successful promote run`, `an expired digest artifact is refused`, `retag uses the digest and never a tag`, `retag fails when the new tag has another digest`, `deploy-production accepts the suggestion on enter`, `deploy-production stops on anything but y`, `deploy-production needs V without a terminal`, `deploy-production dispatches hotfixes on main`, `deploy-production stops when blocked`; pytest `test_release_workflow_order_and_permissions` (normal path `plan → digests → publish`, hotfix path `plan → verify → e2e? → image → publish`, `publish` steps in the order above), `test_release_passes_notes_through_files_only` (Review Focus 5: no `${{` in any `run:`, the tag message is `-F message=@…`, the release uses `--notes-file`), `test_release_fails_without_the_app_secrets`, `test_release_refuses_a_dispatch_on_the_wrong_ref`, `test_deploy_production_through_make` (fake `gh` table and a local remote: `make deploy-production V=0.1.0 </dev/null` logs `workflow run release.yml --ref staging -f version=0.1.0`; a hotfix state logs `--ref main`; a blocked state prints `BLOCKED_BY_HOTFIX` and dispatches nothing); add `release.yml` to the ownership and policy checks.
- [ ] **Step 2: Run** `uv run pytest tests/test_workflows.py tests/test_release.py -v -k "release or production or retag or digests"`. Expected: FAIL.
- [ ] **Step 3: Implement.** Pass `.release/notes.md` between jobs as an artifact, never as a job output. Close the P6 "push before scan" and "amd64 only" lines in `docs/TODO.md` (decisions 3 and 4).
- [ ] **Step 4: Run** the same pytest command and `make test-integration ANSWERS=full`. Expected: PASS.
- [ ] **Step 5: Commit** `feat(release): add release.yml and make deploy-production`.

### Task 7: `backmerge.yml`, `template-update.yml` and `make template-update`

**Files:**
- Create: `template/.github/workflows/backmerge.yml`, `template/scripts/backmerge-needed.sh`, `template/.github/workflows/template-update.yml`, `template/scripts/template-version.mjs`, `template-version.test.ts`
- Modify: `template/Makefile` (`template-update` next to `configure`, in `.PHONY`), `template/.claude/skills/template-update/SKILL.md` (step 2 calls `make template-update`; step 4 drops the separate `pnpm install`), `tests/test_workflows.py`, `tests/test_release.py`, `tests/test_makefile.py`, `tests/test_upgrade.py` (`test_template_update_refreshes_the_lockfile` reads the make target)

**Interfaces:**
- Produces:
  - `backmerge-needed.sh <main-sha> <dev-ref>`: exit 0 and prints `needed` when the first is not an ancestor of the second, else prints `not needed` (bash 3.2).
  - `backmerge.yml`: `push` to `main`; concurrency `backmerge`; one job, permissions `contents: read`; checkout `fetch-depth: 0`; skips with a notice when the App secrets are missing; when `needed` and `gh pr list --base dev --head main --state open` is empty, App token with `pull-requests: write`, `contents: read`, then `gh pr create --base dev --head main --title "chore: back-merge main into dev" --body-file` a fixed body that says it is the only PR allowed to merge with a merge commit.
  - `templateRepo(srcPath: string): string | null` (`owner/repo`, decision 18); `newerTag(current: string, tags: string[]): string | null` (the highest `vX.Y.Z` above `current`, pre-releases ignored, uses `compareVersions` from Task 2). CLI `node scripts/template-version.mjs` reads `.copier-answers.yml` (`_src_path`, `_commit`) and `gh api --paginate repos/<o>/<r>/tags --jq '.[].name'`, prints the newer tag or nothing.
  - `template-update.yml`: `schedule: "0 5 * * 1"` and `workflow_dispatch`; concurrency `template-update`; permissions `contents: read`, `issues: write`; skips with a notice without `TEMPLATE_READ_TOKEN`; the tag lookup uses `GH_TOKEN: TEMPLATE_READ_TOKEN`, the issue steps `GITHUB_TOKEN`; issue title `Template update: <tag> is available`, label `template-update`, body names the current version and `make template-update`, edited when one is open.
  - `make template-update` per decision 19.

- [ ] **Step 1: Write failing tests:** vitest `reads gh, https and ssh template sources`, `ignores a local path`, `finds the newest higher tag and skips pre-releases`, `no newer tag prints nothing`; pytest `test_backmerge_needed_only_when_main_has_commits_dev_lacks` (local repos: after a fast-forward release `not needed`, after a hotfix commit on main `needed`), `test_backmerge_workflow_skips_without_the_app_secrets`, `test_backmerge_opens_one_pr_with_a_conventional_title`, `test_template_update_workflow_skips_without_the_token`, `test_template_update_workflow_triggers_and_permissions`, `test_make_template_update_runs_copier_then_install` (fake copier and fake pnpm on `PATH`: copier logs `update --trust --defaults --conflict rej`, then pnpm logs `install --no-frozen-lockfile`); add both workflows to the ownership and policy checks.
- [ ] **Step 2: Run** `uv run pytest tests/test_workflows.py tests/test_release.py tests/test_makefile.py tests/test_upgrade.py -v -k "backmerge or template_update"`. Expected: FAIL.
- [ ] **Step 3: Implement.** Follow the `eol.yml` create-or-update issue steps; the label is created with `gh label create template-update --force`.
- [ ] **Step 4: Run** the same pytest command and `make test-integration ANSWERS=web-only`. Expected: PASS.
- [ ] **Step 5: Commit** `feat: add backmerge, template-update workflows and make template-update`.

### Task 8: `release` skill, `release-gate` and guards

**Files:**
- Create: `template/.claude/skills/release/SKILL.md`
- Modify: `template/.claude/agents/release-gate.md`, `template/.claude/hooks/bash_guard.py`, `test_bash_guard.py`, `template/.claude/hooks/readonly_bash.py`, `test_readonly_bash.py`, `template/.claude/settings.json`, `template/.template-owned` (`.claude/skills/release/**`), `template/CLAUDE.md.jinja` (skill list, commands), `template/.claude/README.md`, `tests/test_claude_layer.py` (`SKILLS` and `SIDE_EFFECTS` gain `release`), `tests/test_claude_hooks.py`

**Interfaces:**
- Consumes: `make release-notes` (Task 4), `make deploy-production` (Task 6), the `docs-sync` and `release-gate` agents.
- Produces:
  - `release` skill: frontmatter `name: release`, a description that says it is for cutting a production release when the owner asks, `disable-model-invocation: true`; steps: clean tree on `dev` and `git fetch origin --tags`; run the `docs-sync` agent and keep its whole output; `make release-notes` (prints the suggested version); run `release-gate` with the version, the `docs-sync` output and the notes; NO-GO stops with the blockers; GO shows the owner the version and the notes and asks; on yes `make deploy-production V=<x.y.z>`; end with the final report and a `docs/PROGRESS.md` entry.
  - `release-gate` step 2 becomes: `git merge-base --is-ancestor origin/main origin/staging` (or the hotfix case of decision 7) and the release-plan JSON; a new step compares the PR numbers linked in the notes with `gh pr list --state merged --base dev --search "merged:>=<date of the latest tag>"` and `--base main`, and lists any missing PR as a blocker.
  - `bash_guard`: `node scripts/deploy-(staging|production).mjs` and `node scripts/retag-images.mjs` ask with the same reason as the make targets; `make template-update` stays allowed. Settings `ask` gains `Bash(node scripts/deploy-staging.mjs*)`, `Bash(node scripts/deploy-production.mjs*)`, `Bash(node scripts/retag-images.mjs*)`.
  - `readonly_bash`: `TARGETS` gains `release-notes` (optionally followed by `V=<semver>`), plus `gh pr list`, `gh release view` and `gh release list`; `node scripts/(deploy-staging|deploy-production|retag-images).mjs` is denied before the generic `node scripts/*.mjs` allow.

- [ ] **Step 1: Write failing tests:** hook table rows `direct deploy scripts ask like the make targets` (`node scripts/deploy-production.mjs`, `node  scripts/deploy-staging.mjs --x`, `rtk node scripts/deploy-production.mjs`), `read-only agents cannot run the deploy scripts`, `release-gate may preview notes` (`make release-notes`, `make release-notes V=1.2.0` allowed; `make release-notes V=1.2.0; make deploy-production` denied); pytest `test_release_skill_runs_docs_sync_before_release_gate` (in the skill text `docs-sync` comes before `release-gate`, and `release-gate` before `make deploy-production`), `test_release_gate_is_no_go_without_docs_sync` (the agent text keeps the "not run" rule), the `SKILLS` and `SIDE_EFFECTS` sets, `test_settings_ask_for_direct_deploy_scripts`.
- [ ] **Step 2: Run** `uv run pytest tests/test_claude_layer.py tests/test_claude_hooks.py -v` and, in a rendered `full`, `make test-hooks`. Expected: FAIL.
- [ ] **Step 3: Implement.** Keep `CLAUDE.md` under 150 lines; `make ai-lint` must pass (every agent and skill referenced).
- [ ] **Step 4: Run** the same commands and `make test-integration ANSWERS=full` (it runs `make ai-lint` and the hook tests). Expected: PASS.
- [ ] **Step 5: Commit** `feat(claude): add the release skill and guard the deploy scripts`.

### Task 9: Docs, template CI, release `v0.6.0` (owner go-ahead for push and tag)

**Files:**
- Modify: `template/README.md.jinja` (a "Release" section: `make deploy-staging`, `make deploy-production`, `make release-notes`, `make changelog`, the App secrets, the not-active message, the hotfix and back-merge flow), `template/CONTRIBUTING.md.jinja` (branch flow and the approvals rule), `template/docs/security.md.jinja` (flow steps 5 and 6 now run; drop "arrives with the next template release"), `template/docs/DOCS-MAP.md.jinja` (rows `make/release.mk` → `README.md`, `CONTRIBUTING.md`; `cliff.toml` → `README.md`), `template/CLAUDE.md.jinja`, `.github/workflows/template-ci.yml` (only if the measured integration time grows past the job timeout), `README.md`, `CHANGELOG.md`, `docs/PROGRESS.md`, `docs/TODO.md`, `docs/superpowers/plans/2026-10-26-roadmap.md` (row 6 done; plan 6 notes for plan 7: the "Deferred to plan 7" list), `docs/superpowers/specs/2026-10-26-project-template-design.md` (sections 9, 10, 11: decisions 1, 4, 5, 7, 8, 13, 14, 17, 18 marked "(call, plan 6)"), `tests/test_docs.py`

- [ ] **Step 1: Write failing tests:** `test_readme_documents_the_release_commands` (every release target and both App secrets named), `test_security_flow_no_longer_says_next_release`, `test_docs_map_has_release_rows`.
- [ ] **Step 2: Run** `uv run pytest tests/test_docs.py -v`. Expected: FAIL; then write the docs and rerun until PASS.
- [ ] **Step 3: Run** the `docs-sweep` agent over the branch diff and fix each finding.
- [ ] **Step 4: Run** `make lint`, `make test`, and `make test-integration ANSWERS=<set>` for every set plus `other`. Expected: all pass; record the counts.
- [ ] **Step 5: Write** `v0.6.0` in `CHANGELOG.md` (upgrade notes: `NEXT_PUBLIC_API_URL` is now `PUBLIC_API_URL` and read at runtime; set `RENOVATE_APP_ID`/`RENOVATE_APP_PRIVATE_KEY` before the first `make deploy-staging`; the App needs `contents`, `workflows` and `pull-requests` write), the `docs/PROGRESS.md` entry, close the P6 lines in `docs/TODO.md` and move P7 to "Now".
- [ ] **Step 6: Ask the owner,** then push, open the PR (assignee `marcoabelz`, reviewer `supportusahaai`) with the "Deferred to plan 7" list in its body, and after approval squash-merge and tag `v0.6.0`.
