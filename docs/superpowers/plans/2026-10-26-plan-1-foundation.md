# Project template plan 1: Foundation Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Create the Copier template repo and its tests, the `new-project` wrapper that detects and confirms the GitHub plan, and the baseline every generated repo shares: tooling, Makefile, git hooks, docs skeleton and quick CI.

**Architecture:** The repo root is the template's own workspace (tests, CI, docs). Generated content lives under `template/` (Copier `_subdirectory`). pytest renders answer sets through Copier's Python API. Integration tests then run `make setup && make ci` inside the rendered project. The generated baseline is a pnpm workspace with a shared `packages/tooling` and one real module (`packages/core` clock), so lint, typecheck and tests have real code to run on.

**Tech Stack:**

- Template tests: Copier 9.x and Python (uv, pytest, PyYAML, ruff).
- Generated repos: Node (newest Active LTS), pnpm, TypeScript, ESLint flat config with typescript-eslint, Prettier, Vitest, husky 9, lint-staged and commitlint.
- Security and CI: gitleaks, GitHub Actions, and actionlint + zizmor (Docker images).

**Spec:** `docs/superpowers/specs/2026-10-26-project-template-design.md` (sections 4, 5, 7, 9, 10, 14, 17). Roadmap: `docs/superpowers/plans/2026-10-26-roadmap.md`.

## Global Constraints

### Language

- Every file in the template and the template repo is written in English.

### macOS compatibility

- Scripts must run on `/bin/bash` 3.2. Forbidden constructs:
  - `declare -A`
  - `mapfile` and `readarray`
  - `${var,,}` and `${var^^}`
  - `|&`, `&>>` and `coproc`
- Makefiles must run on GNU make 3.81. Forbidden constructs:
  - `.ONESHELL`
  - `!=` assignment
  - `$(file ...)`
  - `.RECIPEPREFIX`
  - grouped targets `&:`
- Python helpers that ship inside generated repos must run on Python 3.9.

### Version pinning

- Pin everything exactly. Take the newest stable version at build time:
  - npm deps: exact versions, no `^` or `~`;
  - pnpm: `packageManager: "pnpm@<exact>"`;
  - Node: `.nvmrc` holds the exact newest Active LTS (check <https://endoflife.date/nodejs>);
  - Docker images: `name:tag@sha256:<digest>`;
  - GitHub Actions: `owner/repo@<40-hex-sha> # vX.Y.Z`;
  - Python deps: exact versions plus `uv.lock`.
- No corepack anywhere. In CI, pnpm comes from `pnpm/action-setup`. Locally, the docs say `npm i -g pnpm@<exact>`.
- `pnpm-workspace.yaml` must contain:
  - `minimumReleaseAge: 4320`;
  - explicit build allowances, so no other package can run install scripts;
  - exact saves.

  Verify the setting names against the pinned pnpm version.

### Workflows

- Every workflow sets top-level `permissions: {}` and grants permissions per job.
- Every job has `timeout-minutes`.
- Every `actions/checkout` sets `persist-credentials: false`.
- No `pull_request_target`.
- PR workflows use concurrency with `cancel-in-progress: true`.

### Jinja vs GitHub expressions

- Only files that need variables end in `.jinja`.
- Inside `.jinja` files, wrap every GitHub `${{ ... }}` expression in `{% raw %}...{% endraw %}`.
- TSX/JSX files are never `.jinja`, because JSX `{{` breaks Jinja.

### Branches

- Generated repos use `dev` as the default branch.
- The template repo uses `main` as its default branch, with feature branches and PRs. Releases are tags `v0.N.0`.

### Commits

- Conventional Commits, in English.
- No AI attribution anywhere: commits, PR bodies, squash messages, tags and release notes. That means no `Co-Authored-By: Claude` or `Co-Authored-By: Claude Code` trailers, no "Generated with Claude Code" lines, and no `noreply@anthropic.com`.
- Before any push, `git log --format=%B <base>..HEAD | grep -i co-authored` must print nothing.
- PR titles are Conventional Commits, and PR bodies follow the PR template from spec section 14. This applies to the template repo's own PRs too.

### Code style

- **Comments (MAINT-8):** only where the why isn't obvious, at most one line each. No commented-out code. A longer explanation goes in an ADR or doc, linked in one line.
- **SOLID (MAINT-9):** one responsibility per module and per function. Pass dependencies in instead of importing concrete implementations. Keep interfaces small.
- **DRY (MAINT-10):** one source of truth for logic, constants and types. Tests may repeat for clarity.
- These rules also apply to the template repo's own scripts and tests.

### Template ownership

- Template-owned files start with the header line `managed by project-template: change it upstream`, in every format that allows comments.
- The full ownership list is the generated `.template-owned` file.

### Owner go-ahead

- Creating a GitHub repo, pushing, or pushing tags requires the owner's explicit go-ahead at that step.

## Review Focus

1. **Rendered GitHub workflows lose or mangle `${{ ... }}` expressions.** A reasonable person expects every workflow to render byte-for-byte usable. Test: `test_rendered_workflows_keep_github_expressions` (Task 8).
2. **A script or the Makefile uses bash 4 or make 4 features and breaks on a stock Mac.** Test: `test_no_bash4_or_make4_features` (Task 5).
3. **`copier update` wipes a project's local edit.** Expected: the edit survives and the template change also lands. Test: `test_update_keeps_local_edit` (Task 2).
4. **A developer has the wrong Node or pnpm version, or a tool is missing.** Expected: `make doctor` names the exact fix instead of letting a later step fail cryptically. Test: `test_doctor_reports_wrong_node` (Task 5).
5. **A secret gets committed in a generated repo.** Expected: the pre-commit hook blocks it. Test: `test_precommit_blocks_fake_secret` (Task 6).

---

### Task 1: Template repo bootstrap and render harness

**Files:**

- Create:
  - repo basics: `.gitignore`, `README.md`, `CHANGELOG.md`, `CLAUDE.md`, `AGENTS.md` (symlink to `CLAUDE.md`), `docs/TODO.md`, `docs/PROGRESS.md`;
  - Python tooling: `pyproject.toml`, `uv.lock` (generated), `.python-version`;
  - build and template: `Makefile`, `copier.yml`, `template/README.md.jinja`, `template/{{ _copier_conf.answers_file }}.jinja`.
- Test: `tests/conftest.py`, `tests/test_render_baseline.py`

**Interfaces:**

- Produces: the pytest fixture `render` in `tests/conftest.py`. It returns a callable `render(answers: dict | None = None, answers_set: str | None = None) -> pathlib.Path`.
  - It merges `tests/answers/<answers_set>.yml` (added in Task 2) with `answers`.
  - It calls `copier.run_copy(src_path=str(TEMPLATE_ROOT), dst_path=str(tmp_path / "project"), data=merged, defaults=True, unsafe=True, vcs_ref="HEAD", quiet=True)` and returns the project path.
  - `TEMPLATE_ROOT` is the repo root.
  - Uncommitted template changes must be included. Verify that Copier's "dirty template" behavior does this with `vcs_ref="HEAD"`.
- Produces two more names in `tests/conftest.py`:
  - the constant `ROOT = TEMPLATE_ROOT`;
  - the helper `run(cmd: list[str], cwd: pathlib.Path | None = None, env: dict | None = None, stdin: str | None = None) -> subprocess.CompletedProcess[str]`, which runs with `capture_output=True, text=True, check=False`.
- Produces these targets in the template repo `Makefile`:
  - `test`: `uv run pytest -m "not integration"`;
  - `test-integration`: `uv run pytest -m integration`, with optional `ANSWERS=<set>` passed as `-k <set>`;
  - `render ANSWERS=<set>`: renders into `.render/<set>/`;
  - `lint`: `uv run ruff check tests` + `uv run ruff format --check tests`.

- [ ] **Step 1: Initialize the repo.** Run `git init -b main` in `~/Desktop/Tools/project-template` (moved to `~/Desktop/project-template` after v0.1.0), which already contains `docs/superpowers/`. Write `.gitignore` with these entries: `.venv/`, `.render/`, `__pycache__/`, `.pytest_cache/`, `.ruff_cache/`, `.DS_Store`, `.claude/settings.local.json`.

- [ ] **Step 2: Write `pyproject.toml`.**
  - Project name `project-template-tests`, `requires-python = ">=3.12"`.
  - A `dev` dependency group with exact `copier`, `pytest`, `pyyaml` and `ruff`.
  - `[tool.pytest.ini_options]` with `addopts = "-ra --strict-markers"` and `markers = ["integration: renders a project and runs make inside it"]`.

  Then run `uv sync`. Expected: `uv.lock` is created.

- [ ] **Step 3: Write the failing test** in `tests/test_render_baseline.py`:

```python
def test_readme_has_project_name(render):
    project = render({"project_name": "Demo Shop", "project_slug": "demo-shop", "description": "Sells demos"})
    readme = (project / "README.md").read_text()
    assert readme.startswith("# Demo Shop\n")
    assert "Sells demos" in readme
    assert (project / ".copier-answers.yml").exists()
```

- [ ] **Step 4: Run the test to verify it fails.** Run: `make test`. Expected: FAIL, because `copier.yml` does not exist.

- [ ] **Step 5: Implement `copier.yml` and the first templates.**
  - Settings: `_subdirectory: template`, `_answers_file: .copier-answers.yml`, `_min_copier_version` set to the pinned version.
  - Questions:
    - `project_name` (str);
    - `project_slug` (str), defaulting to `{{ project_name | lower | replace(' ', '-') }}`;
    - `description` (str).
  - `template/README.md.jinja` starts with `# {{ project_name }}`, then the description, then a "Quick start" heading (its content comes in Task 5).
  - The answers file template holds `{{ _copier_answers|to_nice_yaml -}}`.

- [ ] **Step 6: Run the test to verify it passes.** Run: `make test`. Expected: PASS.

- [ ] **Step 7: Write the template repo's own docs.**
  - `CLAUDE.md` is at most 100 lines, with these sections:
    1. What this is
    2. How to answer: in the user's language, direct and to the point; use an analogy when something is complex
    3. Commands: `make test`, `make test-integration`, `make render ANSWERS=full`
    4. Rules: generated content lives only under `template/`; every template change ships with a render test; plus the Global Constraints above, one line each (including one-line comments, SOLID, DRY and no AI attribution). Two more rules: (a) when a procedure is complex, has many steps, or comes up a second time, capture it right away as a skill in `.claude/skills/` and name it in the final report; (b) update every doc a change affects in the same change, so no doc goes stale
    5. Never do: push, tag or create repos without the owner's go-ahead; change a spec decision silently
    6. Final report: the four-part format from spec section 14 (Result / Tests / Needed from you / Next), copied verbatim with its rules
    7. Where things are: spec, roadmap, plans, `docs/TODO.md`, `docs/PROGRESS.md`
  - `AGENTS.md` is a symlink to `CLAUDE.md`: `ln -s CLAUDE.md AGENTS.md`.
  - `docs/TODO.md` lists plans 1 to 8 from the roadmap as checkboxes.
  - `docs/PROGRESS.md` holds the entry format from spec section 14 and a first entry for this task.
  - `README.md` gives a 5-line description; usage comes in Task 3.
  - `CHANGELOG.md` has an `## Unreleased` section.

- [ ] **Step 8: Commit.**

```bash
git add -A && git commit -m "chore: bootstrap template repo with render tests"
```

### Task 2: Copier questions, validators, answer sets, update behavior

**Files:**

- Modify: `copier.yml`
- Create:
  - answer sets: `tests/answers/full.yml`, `tests/answers/api-only.yml`, `tests/answers/web-only.yml`, `tests/answers/free.yml`;
  - generated file: `template/.template-owned`.
- Test: `tests/test_questions.py`, `tests/test_update.py`

**Interfaces:**

- Produces these question names and value sets. Later plans and templates use them verbatim:

  | Question | Values |
  | --- | --- |
  | `project_name`, `project_slug`, `description` | free text |
  | `components` | multiselect of `web`, `api`, `worker` |
  | `database` | `postgres` or `none` |
  | `github_owner`, `github_repo` | free text |
  | `visibility` | `private` or `public` |
  | `github_plan` | `free`, `pro`, `team` or `enterprise` |
  | `maintainers` | comma-separated GitHub handles, with or without `@` |
  | `required_approvals` | int, default `1`, minimum `0` |
  | `domain_staging`, `domain_production` | hostnames |
  | `deploy_target` | `do-droplet`, `aws-ec2` or `gcp-gce` |
  | `notifications_discord` | bool |
  | `default_locale` | `id` or `en`, asked only when `'web' in components` |

  Plus two hidden constants with `when: false`: `node_version` (exact, for example `24.x.y`) and `pnpm_version` (exact).
- Templates test components with `'api' in components`. The `contracts` package is rendered whenever `'api' in components` (plan 3 adds it).
- `_skip_if_exists`: `docs/TODO.md`, `docs/PROGRESS.md`, `project.mk`.
- `_preserve_symlinks: true` (plan 2 ships the `AGENTS.md` symlink).
- `template/.template-owned` lists one glob per line: `.github/workflows/**`, `.github/actions/**`, `scripts/**`, `packages/tooling/**`, `packages/core/**`, `Makefile`, `.husky/**`. Later plans append to it.

Answer sets:

| Set | Values |
| --- | --- |
| `full` | `components: [web, api, worker]`, `database: postgres`, `github_plan: team`, `visibility: private`, `maintainers: "alice,bob"`, `required_approvals: 1` |
| `api-only` | `components: [api]`, `database: postgres` |
| `web-only` | `components: [web]`, `database: none` |
| `free` | the same as `full`, but with `github_plan: free` |

Every set also fills name, slug, owner, repo, domains (`staging.example.test`, `app.example.test`) and `deploy_target: do-droplet`.

- [ ] **Step 1: Write the failing tests** in `tests/test_questions.py`:

```python
import pytest, yaml

def answers(project):
    return yaml.safe_load((project / ".copier-answers.yml").read_text())

def test_full_answers_recorded(render):
    a = answers(render(answers_set="full"))
    assert a["components"] == ["web", "api", "worker"]
    assert a["github_plan"] == "team"

def test_slug_must_be_kebab_case(render):
    with pytest.raises(Exception, match="kebab-case"):
        render({"project_slug": "Demo Shop"}, answers_set="full")

def test_worker_requires_postgres(render):
    with pytest.raises(Exception, match="worker needs postgres"):
        render({"components": ["worker"], "database": "none"}, answers_set="full")

def test_components_cannot_be_empty(render):
    with pytest.raises(Exception, match="at least one component"):
        render({"components": []}, answers_set="full")

def test_invalid_domain_rejected(render):
    with pytest.raises(Exception, match="hostname"):
        render({"domain_staging": "not a domain"}, answers_set="full")

def test_default_locale_only_with_web(render):
    assert "default_locale" not in answers(render(answers_set="api-only"))

def test_template_owned_list_rendered(render):
    owned = (render(answers_set="full") / ".template-owned").read_text().splitlines()
    assert "packages/core/**" in owned and ".github/workflows/**" in owned
```

- [ ] **Step 2: Run the tests to verify they fail.** Run: `make test`. Expected: FAIL. The questions and answer sets do not exist yet.

- [ ] **Step 3: Implement the questions and validators.** Use Copier `validator` expressions. The error messages must contain these exact phrases:
  - `kebab-case`: the slug regex is `^[a-z][a-z0-9-]{1,38}[a-z0-9]$`;
  - `worker needs postgres`;
  - `at least one component`;
  - `hostname`: each label `[a-z0-9-]`, with at least one dot.

  Also add the answer set files and `template/.template-owned`.

- [ ] **Step 4: Run the tests to verify they pass.** Run: `make test`. Expected: PASS.

- [ ] **Step 5: Write the update regression test** in `tests/test_update.py`. It must use only temporary directories. Steps:
  1. Copy the repo (without `.git`) into `tpl/`, run `git init`, commit, and tag `v0.0.1`.
  2. Render `full` from `tpl` at `v0.0.1` into `proj/`, then `git init` and commit.
  3. In `tpl`, append the line `Template line` to `template/README.md.jinja`, commit, and tag `v0.0.2`.
  4. In `proj`, insert the line `Local line` right after the title, then commit.
  5. Run `copier.run_update(dst_path=str(proj), defaults=True, unsafe=True, overwrite=True, vcs_ref="v0.0.2")`.

```python
def test_update_keeps_local_edit(tmp_path):
    ...  # setup as described above
    readme = (proj / "README.md").read_text()
    assert "Local line" in readme and "Template line" in readme
    assert "<<<<<<<" not in readme
```

- [ ] **Step 6: Run the test.** Run: `make test`. Expected: PASS, because it guards Copier's 3-way merge with this config. If it fails, fix `copier.yml` (answers file, `_skip_if_exists`) until it passes.

- [ ] **Step 7: Commit.**

```bash
git add -A && git commit -m "feat: add copier questions, validators and answer sets"
```

### Task 3: new-project wrapper with GitHub plan detection

**Files:**

- Create: `scripts/new-project.sh`, plus the fake binaries `tests/fakes/gh` and `tests/fakes/copier`
- Modify: `README.md` (usage section)
- Test: `tests/test_new_project.py`

**Interfaces:**

- Produces `scripts/new-project.sh <dest-dir>` (bash 3.2).
- Environment variables:
  - `TEMPLATE_SRC`, default `gh:delta-anugrah/project-template`. Copier records this value as `_src_path`, so never default it to a local path.
  - `NEW_PROJECT_SKIP_SETUP=1` skips the post-copy steps (used in tests).
- Flow:
  1. Prompt `GitHub owner:` and `Repository name:`, reading from stdin.
  2. Detect the plan:
     - Run `gh api "orgs/$owner" --jq .plan.name`.
     - If that fails or prints nothing, and `gh api user --jq .login` equals `owner`, run `gh api user --jq .plan.name`.
     - Accept only the values `free`, `pro`, `team` and `enterprise`. Anything else counts as unknown.
  3. If a plan was detected, ask `Detected GitHub plan for <owner>: <plan>. Correct? [y/N]`.
  4. If the plan is unknown or the owner answers no, ask `Choose plan [free/pro/team/enterprise]:`.
  5. Find the visibility with `gh repo view "$owner/$repo" --json visibility --jq .visibility`, lowercased. If the repo does not exist, ask `Visibility [private/public]:`.
  6. Run `copier copy --trust --data github_owner=<owner> --data github_repo=<repo> --data github_plan=<plan> --data visibility=<vis> "$TEMPLATE_SRC" "<dest>"`. Copier asks the remaining questions.
  7. Unless the skip flag is set, run these in `<dest>`: `git init -b dev`, `make setup`, `git add -A`, and `git commit -m "chore: start from project-template"`.
- Fakes:
  - `tests/fakes/gh` answers from the environment variables `FAKE_GH_ORG_PLAN` (empty means exit 1), `FAKE_GH_LOGIN`, `FAKE_GH_USER_PLAN` and `FAKE_GH_VISIBILITY` (empty means exit 1).
  - `tests/fakes/copier` appends its args as one line to `$FAKE_COPIER_LOG`.

- [ ] **Step 1: Write the failing tests:**

```python
def run_wrapper(tmp_path, stdin, **env):
    # PATH = tests/fakes + original PATH; NEW_PROJECT_SKIP_SETUP=1; FAKE_COPIER_LOG=tmp_path/"log"
    ...
    return (tmp_path / "log").read_text()

def test_uses_detected_team_plan_after_confirmation(tmp_path):
    log = run_wrapper(tmp_path, "acme\nshop\ny\n", FAKE_GH_ORG_PLAN="team", FAKE_GH_VISIBILITY="PRIVATE")
    assert "--data github_plan=team" in log and "--data github_owner=acme" in log
    assert "--data visibility=private" in log

def test_asks_when_plan_hidden(tmp_path):
    log = run_wrapper(tmp_path, "acme\nshop\nfree\nprivate\n", FAKE_GH_ORG_PLAN="", FAKE_GH_LOGIN="someone-else", FAKE_GH_VISIBILITY="")
    assert "--data github_plan=free" in log and "--data visibility=private" in log

def test_user_rejects_detected_plan(tmp_path):
    log = run_wrapper(tmp_path, "acme\nshop\nn\nfree\n", FAKE_GH_ORG_PLAN="team", FAKE_GH_VISIBILITY="PRIVATE")
    assert "--data github_plan=free" in log

def test_personal_account_plan(tmp_path):
    log = run_wrapper(tmp_path, "marco\nshop\ny\n", FAKE_GH_ORG_PLAN="", FAKE_GH_LOGIN="marco", FAKE_GH_USER_PLAN="pro", FAKE_GH_VISIBILITY="PRIVATE")
    assert "--data github_plan=pro" in log

def test_source_is_never_a_local_path(tmp_path):
    log = run_wrapper(tmp_path, "acme\nshop\ny\n", FAKE_GH_ORG_PLAN="team", FAKE_GH_VISIBILITY="PRIVATE")
    assert "gh:delta-anugrah/project-template" in log
```

- [ ] **Step 2: Run the tests to verify they fail.** Run: `make test`. Expected: FAIL, because the script does not exist yet.

- [ ] **Step 3: Implement `scripts/new-project.sh`** following the Interfaces flow. Check bash 3.2 syntax with `/bin/bash -n scripts/new-project.sh`.

- [ ] **Step 4: Run the tests to verify they pass.** Run: `make test`. Expected: PASS.

- [ ] **Step 5: Document the usage in `README.md`.** Cover: prerequisites (`uv tool install copier==<pinned>`, `gh auth login`), the `scripts/new-project.sh ~/Desktop/Projects/<name>` command, and how to update later with `make template-update` (plan 6 adds that target, so mark it "planned").

- [ ] **Step 6: Commit.**

```bash
git add -A && git commit -m "feat: add new-project wrapper with github plan detection"
```

### Task 4: Generated baseline: workspace, tooling package, first core module

**Files (all under `template/`):**

- Create, workspace root:
  - `package.json.jinja`, `pnpm-workspace.yaml`, `.nvmrc.jinja`;
  - `.editorconfig`, `.gitattributes`, `.gitignore`, `.prettierignore`;
  - `eslint.config.mjs`, `prettier.config.mjs`, `tsconfig.json`, `vitest.config.ts`.
- Create, `packages/tooling/`: `package.json.jinja`, `eslint.mjs`, `prettier.mjs`, `tsconfig.base.json`, `vitest.mjs`.
- Create, `packages/core/`: `package.json.jinja`, `tsconfig.json`, `src/index.ts`, `src/clock.ts`.
- Create, duplication check: `template/.jscpd.json`.
- Test, generated: `template/packages/core/src/clock.test.ts`, `template/packages/tooling/eslint.test.mjs`.
- Test, template repo: `tests/test_baseline_files.py`, `tests/test_integration_baseline.py`.

**Interfaces:**

- Produces root `package.json` scripts (exact names):
  - `lint`: `eslint --max-warnings=0 .`
  - `typecheck`: `tsc -b`
  - `format`: `prettier --write .`
  - `format:check`: `prettier --check .`
  - `test`: `vitest run`. The root `vitest.config.ts` lists unit projects only. Plan 3 adds `vitest.integration.config.ts` for integration tests.
  - `prepare`: `husky`
- `package.json` fields: `"private": true`, `"packageManager": "pnpm@{{ pnpm_version }}"`, `"engines": {"node": "{{ node_version }}"}`.
- Produces `@{{ project_slug }}/tooling` with these exports:
  - `./eslint`: `baseConfig({ tsconfigRootDir }: { tsconfigRootDir: string }): import("eslint").Linter.Config[]`
  - `./prettier`: the default config `{ printWidth: 100 }`
  - `./tsconfig.base.json`
  - `./vitest`: `unitProject(name: string, root: string, include: string[] = ["src/**/*.test.ts"])`, which returns a Vitest project with that `include`, `environment: "node"`, `allowOnly: false`, `passWithNoTests: false`. The root config registers `unitProject("core", "packages/core")` and `unitProject("tooling", "packages/tooling", ["*.test.mjs"])`.
- `baseConfig` contains:
  - `@eslint/js` recommended and typescript-eslint `recommendedTypeChecked`;
  - errors for `@typescript-eslint/no-explicit-any`, `@typescript-eslint/ban-ts-comment`, `@typescript-eslint/no-floating-promises`, `@typescript-eslint/switch-exhaustiveness-check` and `@typescript-eslint/consistent-type-imports`;
  - `no-console: error`;
  - `@typescript-eslint/no-magic-numbers` with `ignore: [0, 1, -1]`, `ignoreEnums: true`, `ignoreNumericLiteralTypes: true`, `ignoreReadonlyClassProperties: true`, turned off for `**/*.test.ts`;
  - `no-restricted-properties` for `process.env` with the message `read config through packages/core config (PROD-5)`. Plan 3 adds the exception for the config module;
  - `@eslint-community/eslint-comments/require-description: error`;
  - `linterOptions.reportUnusedDisableDirectives: "error"`;
  - the MAINT-9 size and complexity limits, all as errors:
    - `max-lines` 300;
    - `max-lines-per-function` 50, turned off for tests;
    - `complexity` 10;
    - `max-params` 4.

    Both line limits skip blank lines and comments. The numbers are tuned during the pilot and never loosened after v1.
- `.jscpd.json` (MAINT-10): `minTokens: 70`, `threshold: 0`, `ignore` covering `**/*.test.ts`, `**/*.test.mjs`, `**/generated/**`, `**/node_modules/**`, `**/dist/**` and `**/coverage/**`. `jscpd` is an exact-pinned devDependency.
- `tsconfig.base.json` turns on: `strict`, `noUncheckedIndexedAccess`, `noImplicitOverride`, `noFallthroughCasesInSwitch`, `verbatimModuleSyntax`, `isolatedModules`. It also sets `module`/`moduleResolution` to `NodeNext`, `composite: true` and `declaration: true`.
- Produces `@{{ project_slug }}/core`, exporting from `src/index.ts`:
  - `interface Clock { now(): Date }`
  - `const systemClock: Clock`
  - `function fixedClock(isoUtc: string): Clock`. It throws `Error("fixedClock needs a UTC timestamp ending in Z")` unless the input matches `/^\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}(\.\d{3})?Z$/`.
- `pnpm-workspace.yaml`: `packages: ["apps/*", "packages/*"]`, `minimumReleaseAge: 4320`, explicit (initially empty) build allowances, and exact saves.
- `.gitignore` must contain these lines:
  - build output: `node_modules/`, `dist/`, `.next/`, `coverage/`;
  - env files: `.env`, `.env.*`, `!.env.example`;
  - local Claude and tool state: `.claude/settings.local.json`, `CLAUDE.local.md`, `.claude/worktrees/`, `.remember/`, `.playwright-mcp/`;
  - `.DS_Store`.

- [ ] **Step 1: Write the failing render tests** in `tests/test_baseline_files.py`:

```python
import json, yaml, pathlib

def test_lf_line_endings(render):
    assert "* text=auto eol=lf" in (render(answers_set="full") / ".gitattributes").read_text()

def test_env_files_ignored_except_example(render):
    lines = (render(answers_set="full") / ".gitignore").read_text().splitlines()
    assert {".env", ".env.*", "!.env.example"} <= set(lines)

def test_pnpm_release_age(render):
    ws = yaml.safe_load((render(answers_set="full") / "pnpm-workspace.yaml").read_text())
    assert ws["minimumReleaseAge"] == 4320

def test_every_dependency_pinned_exactly(render):
    project = render(answers_set="full")
    for pkg in project.rglob("package.json"):
        data = json.loads(pkg.read_text())
        for section in ("dependencies", "devDependencies"):
            for name, spec in data.get(section, {}).items():
                assert spec.startswith("workspace:") or spec[0].isdigit(), f"{pkg}: {name}@{spec}"

def test_node_and_pnpm_pinned(render):
    project = render(answers_set="full")
    pkg = json.loads((project / "package.json").read_text())
    assert pkg["packageManager"].startswith("pnpm@") and pkg["engines"]["node"] == (project / ".nvmrc").read_text().strip()

def test_strict_typescript(render):
    base = json.loads((render(answers_set="full") / "packages/tooling/tsconfig.base.json").read_text())
    for flag in ("strict", "noUncheckedIndexedAccess", "noImplicitOverride", "verbatimModuleSyntax"):
        assert base["compilerOptions"][flag] is True

def test_duplication_check_config(render):
    cfg = json.loads((render(answers_set="full") / ".jscpd.json").read_text())
    assert cfg["minTokens"] == 70 and cfg["threshold"] == 0
    assert "**/*.test.ts" in cfg["ignore"]
```

- [ ] **Step 2: Run the tests to verify they fail.** Run: `make test`. Expected: FAIL, because the files are missing.

- [ ] **Step 3: Write the generated unit test** `template/packages/core/src/clock.test.ts`:

```ts
import { describe, expect, it } from "vitest";
import { fixedClock, systemClock } from "./clock.js";

describe("clock", () => {
  it("returns the fixed UTC instant", () => {
    expect(fixedClock("2026-01-01T00:00:00Z").now().toISOString()).toBe("2026-01-01T00:00:00.000Z");
  });
  it("rejects non-UTC timestamps", () => {
    expect(() => fixedClock("2026-01-01T07:00:00+07:00")).toThrow("UTC");
  });
  it("system clock returns a Date", () => {
    expect(systemClock.now()).toBeInstanceOf(Date);
  });
});
```

Also write `template/packages/tooling/eslint.test.mjs`:

- It calls `baseConfig({ tsconfigRootDir: process.cwd() })` and merges the `rules` of every entry that has no `files` filter.
- It asserts that `complexity` is `["error", 10]` and `max-params` is `["error", 4]`.
- It asserts that `max-lines[1].max` is 300 and `max-lines-per-function[1].max` is 50.

- [ ] **Step 4: Implement every file listed above** to the Interfaces. Use the newest stable exact versions, and set the `node_version`/`pnpm_version` constants in `copier.yml`.

- [ ] **Step 5: Run the render tests to verify they pass.** Run: `make test`. Expected: PASS.

- [ ] **Step 6: Write the integration test** `tests/test_integration_baseline.py::test_baseline_scripts_pass` (marked `integration`). It renders `full`, runs `git init -b dev`, then runs `pnpm install`, `pnpm run format:check`, `pnpm run lint`, `pnpm run typecheck` and `pnpm test` in the project, and asserts every exit code is 0. Task 5 switches it to `make setup && make check`.

- [ ] **Step 7: Run the integration test.** Run: `make test-integration`. Expected: PASS, with the 3 clock tests reported as passing in the Vitest output.

- [ ] **Step 8: Commit.**

```bash
git add -A && git commit -m "feat: add generated workspace baseline with tooling and core clock"
```

### Task 5: Makefile, project.mk, doctor, macOS compatibility guard

**Files:**

- Create: `template/Makefile`, `template/project.mk`, `template/scripts/doctor.sh`
- Modify: `template/README.md.jinja` (Quick start section), `tests/test_integration_baseline.py`
- Test: `tests/test_makefile.py`, `tests/test_doctor.py`, `tests/test_macos_compat.py`, plus `tests/fakes/node`, `tests/fakes/pnpm`, `tests/fakes/docker`, `tests/fakes/gitleaks` (the `gh` fake from Task 3 is reused)

**Interfaces:**

- Produces these generated `Makefile` targets (exact names). All are `.PHONY`; `help` is the default goal.
  - `help`
  - `doctor`: runs `bash scripts/doctor.sh`
  - `setup`: `pnpm install --frozen-lockfile` when `pnpm-lock.yaml` exists, otherwise `pnpm install`
  - `fmt`, `fmt-check`, `lint`, `typecheck`, `test`
  - `dup-check`: `pnpm exec jscpd .`, using `.jscpd.json` (MAINT-10)
  - `check`: `fmt-check lint typecheck test dup-check` (Tasks 7 and 8 extend it)
  - `ci`: `check` (Task 8 extends it)
  - The last line is `-include project.mk`.
- Every target has a `## description` comment, which `help` prints. The header line is `# managed by project-template: change it upstream`.
- Produces `scripts/doctor.sh`:
  - Exits 0 when every check passes.
  - Otherwise prints one line per problem in the form `FIX: <exact command or instruction>` and exits 1.
  - Checks:
    1. `node -v` (without the leading `v`) equals `.nvmrc`.
    2. `pnpm -v` equals the version in `packageManager`, read with `node -p "require('./package.json').packageManager"`.
    3. `docker info` succeeds.
    4. `gh auth status` succeeds.
    5. `gitleaks version` succeeds.
    6. `git config user.name` and `user.email` are set.
- The Quick start in `README.md.jinja` lists exactly, in this order: install Node from `.nvmrc`, `npm i -g pnpm@<version>`, install Docker, gh and gitleaks, then `make doctor`, `make setup`, `make check`.
- Test helper `run_doctor(project: Path, fake_node_version: str | None = None) -> subprocess.CompletedProcess[str]` lives in `tests/test_doctor.py`. It works like this:
  - It puts the fakes first on `PATH`.
  - By default, fake `node` prints `v<.nvmrc>`, fake `pnpm` prints the `packageManager` version, and fake `docker`, `gh` and `gitleaks` exit 0.
  - It sets `GIT_CONFIG_GLOBAL` to a temp file that holds a user name and email.
  - It runs `bash scripts/doctor.sh` with `run(...)`.

- [ ] **Step 1: Write the failing tests:**

```python
def test_help_lists_targets(render):
    out = run(["make", "help"], cwd=render(answers_set="full")).stdout
    for target in ("doctor", "setup", "check", "ci"):
        assert target in out

def test_all_targets_phony(render):
    makefile = (render(answers_set="full") / "Makefile").read_text()
    targets = re.findall(r"^([a-z][a-z0-9-]*):", makefile, re.M)
    phony = " ".join(re.findall(r"^\.PHONY:(.*)$", makefile, re.M)).split()
    assert set(targets) <= set(phony)

def test_doctor_reports_wrong_node(render, tmp_path):
    project = render(answers_set="full")
    result = run_doctor(project, fake_node_version="v20.0.0")  # other fakes healthy
    assert result.returncode == 1
    expected = (project / ".nvmrc").read_text().strip()
    assert f"FIX:" in result.stdout and expected in result.stdout

def test_doctor_passes_when_all_good(render):
    project = render(answers_set="full")
    assert run_doctor(project).returncode == 0

FORBIDDEN_BASH = [r"declare -A", r"\bmapfile\b", r"\breadarray\b", r"\$\{[^}]*,,\}", r"\$\{[^}]*\^\^\}", r"\|&", r"&>>", r"\bcoproc\b"]
FORBIDDEN_MAKE = [r"^\.ONESHELL", r"^[A-Za-z_]+\s*!=", r"\$\(file ", r"^\.RECIPEPREFIX", r"&:"]

def test_no_bash4_or_make4_features():
    for sh in list(ROOT.glob("scripts/*.sh")) + list((ROOT / "template").rglob("*.sh")):
        text = sh.read_text()
        assert not [p for p in FORBIDDEN_BASH if re.search(p, text, re.M)], sh
        assert subprocess.run(["/bin/bash", "-n", str(sh)]).returncode == 0, sh
    for mk in [ROOT / "template/Makefile", ROOT / "template/project.mk"]:
        text = mk.read_text()
        assert not [p for p in FORBIDDEN_MAKE if re.search(p, text, re.M)], mk
```

- [ ] **Step 2: Run the tests to verify they fail.** Run: `make test`. Expected: FAIL, because there is no Makefile yet.

- [ ] **Step 3: Implement the Makefile, `project.mk` and `scripts/doctor.sh`** to the Interfaces. `project.mk` holds only the header comment `# Project-specific make targets. Owned by the project.`

- [ ] **Step 4: Run the tests to verify they pass.** Run: `make test`. Expected: PASS.

- [ ] **Step 5: Switch the integration test to make.** Change `test_baseline_scripts_pass` to run `make setup && make check` after `git init -b dev`, then run `make test-integration`. Expected: PASS.

- [ ] **Step 6: Commit.**

```bash
git add -A && git commit -m "feat: add makefile, doctor and macos compatibility guard"
```

### Task 6: Git hooks: lint-staged, commitlint, attribution check, gitleaks

**Files:**

- Create: `template/.husky/pre-commit`, `template/.husky/commit-msg`, `template/lint-staged.config.mjs`, `template/commitlint.config.mjs`, `template/scripts/check-attribution.mjs`, `template/.gitleaks.toml`
- Modify: `template/vitest.config.ts` (add `unitProject("scripts", ".", ["scripts/**/*.test.ts"])`), `template/package.json.jinja` (devDependencies), `tests/conftest.py` (add the git fixtures below)
- Test, generated: `template/scripts/check-attribution.test.ts`
- Test, template repo: `tests/test_hooks.py` (integration)

**Interfaces:**

- Produces `scripts/check-attribution.mjs`:
  - Exports `findAttribution(text: string): string | null`, which returns the first matching line, case-insensitive.
  - Patterns: `^co-authored-by:.*(claude|anthropic)`, `generated with \[?claude code`, `noreply@anthropic\.com`, `🤖 generated with`.
  - CLI: `node scripts/check-attribution.mjs <message-file>`. When it finds a match, it exits 1 with `AI attribution is not allowed: <line>`.
- `.husky/pre-commit` runs, in order:
  1. `gitleaks git --pre-commit --staged --redact --no-banner` (verify the flags for the pinned gitleaks version);
  2. `pnpm exec lint-staged`.
- `.husky/commit-msg` runs `pnpm exec commitlint --edit "$1"`, then `node scripts/check-attribution.mjs "$1"`.
- No hook may contain `|| true` or `exit 0`.
- `lint-staged.config.mjs`:
  - `*.{ts,tsx,js,mjs,cjs}`: `eslint --max-warnings=0 --fix` then `prettier --write`;
  - `*.{json,md,yml,yaml,css}`: `prettier --write`.
- `commitlint.config.mjs` extends `@commitlint/config-conventional`.
- Produces these test helpers in `tests/conftest.py`. Tasks 8 and 9 reuse them.
  - Fixture `setup_project -> pathlib.Path`. It renders `full`, runs `git init -b dev`, sets a local git user name and email, and runs `make setup` (asserting exit 0).
  - `git(project: Path, *args: str) -> subprocess.CompletedProcess[str]`.
  - `git_commit(project: Path, message: str, allow_empty: bool = False) -> subprocess.CompletedProcess[str]`. It runs real hooks, never `--no-verify`.

- [ ] **Step 1: Write the failing generated test** `template/scripts/check-attribution.test.ts`:

```ts
import { expect, it } from "vitest";
import { findAttribution } from "./check-attribution.mjs";

it("flags co-authored-by claude", () => {
  expect(findAttribution("feat: x\n\nCo-Authored-By: Claude <noreply@anthropic.com>")).toBe("Co-Authored-By: Claude <noreply@anthropic.com>");
});
it("flags the generated-with footer", () => {
  expect(findAttribution("🤖 Generated with [Claude Code](https://claude.com/claude-code)")).not.toBeNull();
});
it("flags claude code in any letter case", () => {
  expect(findAttribution("fix: y\n\nco-authored-by: Claude Code <noreply@anthropic.com>")).not.toBeNull();
});
it("allows the word claude in normal text", () => {
  expect(findAttribution("docs: explain the .claude folder")).toBeNull();
});
```

- [ ] **Step 2: Write the failing integration tests** in `tests/test_hooks.py`, marked `integration` and skipped when `gitleaks` is not installed:

```python
def test_precommit_blocks_fake_secret(setup_project):
    # built by concatenation so this test file itself never contains a token-shaped string
    token = "ghp_" + "a1B2c3D4e5F6g7H8i9J0" + "k1L2m3N4o5P6q7R8"
    (setup_project / "leak.txt").write_text(f"GITHUB_TOKEN={token}\n")
    git(setup_project, "add", "leak.txt")
    result = git_commit(setup_project, "chore: add file")
    assert result.returncode != 0

def test_commit_msg_blocks_attribution(setup_project):
    result = git_commit(setup_project, "feat: x\n\nCo-Authored-By: Claude <noreply@anthropic.com>", allow_empty=True)
    assert result.returncode != 0 and "AI attribution is not allowed" in result.stderr + result.stdout

def test_conventional_commit_accepted(setup_project):
    assert git_commit(setup_project, "feat: add first module", allow_empty=True).returncode == 0
```

- [ ] **Step 3: Run the tests to verify they fail.** Run: `make test-integration`. Expected: FAIL, because the hooks don't exist.

- [ ] **Step 4: Implement the hooks, the configs and `check-attribution.mjs`** to the Interfaces. In `.gitleaks.toml`, extend the default config and allowlist only `.env.example` placeholder values.

- [ ] **Step 5: Run the tests to verify they pass.** Run: `make test-integration`. Expected: PASS. Also check that `make check` in the rendered project runs the 4 attribution tests.

- [ ] **Step 6: Commit.**

```bash
git add -A && git commit -m "feat: add git hooks for secrets, lint, commit format and attribution"
```

### Task 7: Docs skeleton, rule IDs, doc-links and comment checks

**Files:**

- Create, docs:
  - `template/docs/TODO.md`, `template/docs/PROGRESS.md.jinja`;
  - `template/docs/CODING-STANDARD.md`, `template/docs/REVIEW-CHECKLIST.md`;
  - `template/docs/adr/0000-template.md`, `template/docs/adr/README.md`;
  - `template/docs/DOCS-MAP.md`.
- Create, repo and GitHub files: `template/CONTRIBUTING.md`, `template/SECURITY.md.jinja`, `template/.github/pull_request_template.md`, `template/.github/CODEOWNERS.jinja`.
- Create, scripts: `template/scripts/check-doc-links.mjs`, `template/scripts/check-comments.mjs`, `template/scripts/check-docs-impact.mjs`.
- Modify: `template/Makefile` (add `check-docs` and `check-comments` targets, both part of `check`)
- Test, generated: `template/scripts/check-doc-links.test.ts`, `template/scripts/check-comments.test.ts`, `template/scripts/check-docs-impact.test.ts`
- Test, template repo: `tests/test_docs.py`

**Interfaces:**

- Produces `scripts/check-doc-links.mjs`:
  - Exports `checkDocs(root: string): { missingPaths: {file: string, path: string}[], unknownRuleIds: {file: string, id: string}[] }`.
  - The CLI prints every finding and exits 1 when either list is non-empty.
  - Scans `CLAUDE.md`, `README.md`, `CONTRIBUTING.md`, `docs/**/*.md` and `.claude/**/*.md` (whichever exist).
  - Path candidates are inline backtick spans outside fenced code blocks that contain `/` or end in a file extension. Skipped spans: those with spaces; those starting with `http`, `~`, `$` or `-`; those containing `<`, `*`, `{` or `@`.
  - Paths resolve against `root`.
  - Rule IDs match `\b(SEC|PROD|DATA|SCALE|EFF|MAINT|GIT)-\d+\b`. An ID is known only when `docs/CODING-STANDARD.md` has a table row starting with `| <ID> |`.
- Produces `scripts/check-comments.mjs [path ...]` (MAINT-8):
  - Exports `checkComments(text: string, file: string): string[]`.
  - With no arguments, the CLI checks the tracked files from `git ls-files` with the extensions `.ts`, `.tsx`, `.js`, `.mjs`, `.cjs`, `.py` and `.sh`, skipping `generated/`, `dist/` and `node_modules/`. With arguments, it checks those files or directories. It exits 1 on any violation.
  - Violation messages contain these exact phrases:
    - `comment longer than one line`: two consecutive comment-only lines (`//` or `#`), or a `/* */` or `/** */` block that spans lines;
    - `commented-out code`: a comment whose text starts with the word `import`, `const`, `let`, `return` or `await` followed by a space, or ends with `;`, `{` or `}`.
  - Exempt: a shebang line, and ESLint directive comments that carry a `-- reason`.
  - The shebang does not count toward a run of consecutive comment lines.
- Produces `docs/DOCS-MAP.md` (MAINT-7). It is a table `| Code area (glob) | Docs to update |`, with backticked globs and comma-separated backticked doc paths (a doc entry ending in `/` means any file under it). Plan 1 rows:
  - `Makefile` → `README.md`, `CONTRIBUTING.md`;
  - `.env.example` → `README.md`;
  - `.github/workflows/**` and `.husky/**` → `CONTRIBUTING.md`.

  Later plans append a row for every area they add.
- Produces `scripts/check-docs-impact.mjs` (no npm dependencies, so `pr-lint` needs no install):
  - Exports `globToRegExp(glob: string): RegExp`, supporting `**`, `*` and `?`.
  - Exports `parseDocsMap(markdown: string): { area: string; docs: string[] }[]`.
  - Exports `checkDocsImpact({ changedFiles, map, prBody, author }: { changedFiles: string[]; map: { area: string; docs: string[] }[]; prBody: string; author: string }): string[]`.
  - Violation message: `docs not updated for <area>: touch one of <docs>`. It fires when a changed file matches an area and no changed file matches any of that area's docs.
  - Skipped: when the PR body has a line `- Docs: not needed: <reason>` with a non-empty reason, and for authors ending in `[bot]`.
  - CLI: `node scripts/check-docs-impact.mjs --changed <file-with-one-path-per-line>`. It reads `PR_BODY` and `PR_AUTHOR` from the environment and `docs/DOCS-MAP.md` from the repo, and exits 1 on any violation.
- `docs/CODING-STANDARD.md` has a table with the columns `ID | Rule | Why | Enforced by | Exceptions`.
  - It contains exactly the IDs from spec section 7: SEC-1..9, PROD-1..5, DATA-1..8, SCALE-1..4, EFF-1..2, MAINT-1..10, GIT-1..2.
  - The rule text comes from the spec.
  - An enforcer that doesn't exist yet is marked `(planned: plan N)` with the plan number from the roadmap. Write it as a bare name such as `check-env-example`, never as a path like `scripts/check-env-example.mjs`, so `check-doc-links` doesn't fail on a file that doesn't exist yet. Switch to the path in the plan that creates the file.
- `CODEOWNERS.jinja`:
  - a first line `* <owners>`, where `<owners>` are the `maintainers` handles, each prefixed with `@` once;
  - then explicit lines for `/.github/`, `/.claude/`, `/CLAUDE.md`, `/deploy/`, `/Dockerfile*` and `/Makefile`, each with the same owners.
- The PR template follows spec section 14 exactly:
  - a comment line telling the author that the title must be `type(scope): summary`;
  - then the headings `## Summary`, `## Changes`, `## Verification` (with a `| Command | Result |` table), `## Risk & rollback` and `## Checklist`, in that order;
  - then a final `Closes #` line.
- `docs/PROGRESS.md.jinja` contains the entry format and a first entry `## <today> · repo · Generated from project-template`.
- `docs/TODO.md` has the sections Now / Next / Later. Now holds three items: run `make doctor`, run `make setup`, confirm the GitHub plan with the `kickoff` skill (plan 2).

- [ ] **Step 1: Write the failing generated test** `template/scripts/check-doc-links.test.ts`. Use a temp dir and these fixtures:
  - a doc citing `` `src/missing.ts` ``: expect `missingPaths` to contain `{ path: "src/missing.ts" }`;
  - a doc citing an existing `` `docs/TODO.md` ``: expect no finding;
  - a doc citing `SEC-99`: expect `unknownRuleIds` to contain `{ id: "SEC-99" }`;
  - a doc citing `SEC-1` with a CODING-STANDARD row `| SEC-1 |`: expect no finding;
  - a path inside a fenced code block: expect no finding;
  - `` `https://example.com/a/b` ``: expect no finding.

  Also write `template/scripts/check-comments.test.ts`. It covers these cases:

  | Input | Expected |
  | --- | --- |
  | two consecutive `//` lines | `comment longer than one line` |
  | one `//` line | `[]` |
  | a three-line `/** ... */` | `comment longer than one line` |
  | a one-line `/** Returns the UTC clock. */` | `[]` |
  | `// const total = price * qty;` | `commented-out code` |
  | a shell file starting with `#!/usr/bin/env bash` followed by one `#` line | `[]` |
  | `// eslint-disable-next-line no-console -- CLI output` | `[]` |

  Also write `template/scripts/check-docs-impact.test.ts`. It covers these cases:

  | Input | Expected |
  | --- | --- |
  | changed `Makefile` only, plain body | `docs not updated for Makefile` |
  | changed `Makefile` + `README.md` | `[]` |
  | changed `Makefile`, body line `- Docs: not needed: rename an internal target` | `[]` |
  | changed `Makefile`, body line `- Docs: not needed:` with no reason | `docs not updated for Makefile` |
  | changed `src/x.ts` only (no mapped area) | `[]` |
  | author `renovate[bot]`, changed `Makefile` only | `[]` |
  | `globToRegExp(".github/workflows/**").test(".github/workflows/ci.yml")` | `true` |

- [ ] **Step 2: Write the failing render tests** in `tests/test_docs.py`:

```python
RULE_IDS = [f"SEC-{i}" for i in range(1, 10)] + [f"PROD-{i}" for i in range(1, 6)] + [f"DATA-{i}" for i in range(1, 9)] \
    + [f"SCALE-{i}" for i in range(1, 5)] + ["EFF-1", "EFF-2"] + [f"MAINT-{i}" for i in range(1, 11)] + ["GIT-1", "GIT-2"]

def test_coding_standard_lists_all_rule_ids(render):
    text = (render(answers_set="full") / "docs/CODING-STANDARD.md").read_text()
    for rule_id in RULE_IDS:
        assert f"| {rule_id} |" in text

def test_codeowners_lists_maintainers(render):
    first = (render(answers_set="full") / ".github/CODEOWNERS").read_text().splitlines()[0]
    assert first == "* @alice @bob"

def test_pr_template_has_verification_table(render):
    assert "| Command | Result |" in (render(answers_set="full") / ".github/pull_request_template.md").read_text()

def test_pr_template_sections_in_order(render):
    text = (render(answers_set="full") / ".github/pull_request_template.md").read_text()
    headings = [line for line in text.splitlines() if line.startswith("## ")]
    assert headings == ["## Summary", "## Changes", "## Verification", "## Risk & rollback", "## Checklist"]

def test_update_skips_progress(tmp_path):
    ...  # same tpl/proj setup as test_update_keeps_local_edit; proj edits docs/PROGRESS.md,
    # tpl changes template/docs/PROGRESS.md.jinja; after run_update the project's PROGRESS is unchanged
```

- [ ] **Step 3: Run the tests to verify they fail.** Run `make test` (expected: FAIL), then `make test-integration` for the generated test (expected: FAIL).

- [ ] **Step 4: Implement the docs, `DOCS-MAP.md`, the CODEOWNERS template, `check-doc-links.mjs`, `check-comments.mjs`, `check-docs-impact.mjs`, and the Makefile targets for the first two** to the Interfaces. `check-docs-impact` runs in `pr-lint`, wired up in Task 8.

- [ ] **Step 5: Run the tests to verify they pass.** Run `make test` and `make test-integration`. Expected: PASS. `make check` in the rendered project must also pass, which means the generated docs cite no missing paths and no unknown IDs.

- [ ] **Step 6: Commit.**

```bash
git add -A && git commit -m "feat: add docs skeleton, coding standard ids, doc-links and comment checks"
```

### Task 8: Generated CI: verify workflow, flow guard, workflow and PR policy

**Files:**

- Create: `template/.github/workflows/_verify.yml`, `template/.github/workflows/ci.yml`, `template/.github/workflows/pr-lint.yml`, `template/scripts/flow-guard.sh`, `template/scripts/check-workflows.mjs`, `template/scripts/check-pr.mjs`
- Modify: `template/Makefile` (add `check-workflows` to `check`; add `lint-workflows`; set `ci` to `check lint-workflows`)
- Test, generated: `template/scripts/check-workflows.test.ts`, `template/scripts/check-pr.test.ts`
- Test, template repo: `tests/test_workflows.py`

**Interfaces:**

- `_verify.yml` (`on: workflow_call`) has one job named exactly `verify`. Plan 7's rulesets require it under the check name `verify / verify`.
  - Permissions: `contents: read`.
  - `timeout-minutes: 20`.
  - Steps: checkout (`persist-credentials: false`), `actions/setup-node` (`node-version-file: .nvmrc`, `cache: pnpm`), `pnpm/action-setup` (reads `packageManager`), `make setup`, `make ci`.
- `ci.yml`:
  - Triggers: `pull_request` on branches `dev` and `main`; `push` on `dev`.
  - Concurrency: group `ci-${{ github.ref }}`, with `cancel-in-progress: ${{ github.event_name == 'pull_request' }}`.
  - Job `flow-guard` (PRs only) runs `bash scripts/flow-guard.sh "$BASE" "$HEAD"`. `BASE` and `HEAD` come from `env:` set to `github.base_ref` and `github.head_ref`, never interpolated into `run:`.
  - Job `verify` uses `./.github/workflows/_verify.yml`.
- `scripts/flow-guard.sh BASE HEAD` rules:

  | Base | Allowed heads |
  | --- | --- |
  | `dev` | any head except `staging` (`main` is allowed, for the hotfix back-merge) |
  | `main` | only `hotfix/*` |
  | `staging` and anything else | none; promotion never goes through a PR |

  On a violation it exits 1 with `PRs into <BASE> from <HEAD> are not allowed`.
- `scripts/check-workflows.mjs [dir]` (default `.github/workflows`):
  - Exports `checkWorkflow(text: string, file: string): string[]`.
  - Violation messages contain these exact phrases:
    - `top-level permissions`: top-level `permissions` is missing;
    - `timeout-minutes`: a job without `timeout-minutes` (reusable-workflow call jobs are exempt);
    - `pin to a full commit SHA`: a `uses:` that is not local `./` and not `owner/repo[/path]@<40-hex>`;
    - `version comment`: a pinned `uses:` line without a `# v` comment;
    - `persist-credentials`: an `actions/checkout` without `persist-credentials: false`;
    - `pull_request_target`: that trigger is present.
  - The CLI exits 1 when it finds any violation.
- `pr-lint.yml`:
  - Triggers: `pull_request` with types `opened`, `edited`, `synchronize`, `reopened`.
  - One job `pr-lint`, with `timeout-minutes: 5` and permissions `contents: read` and `pull-requests: read`. Steps:
    1. checkout (`persist-credentials: false`) and `actions/setup-node` from `.nvmrc`. No dependency install is needed.
    2. `gh api "repos/$REPO/pulls/$PR_NUMBER/files" --paginate --jq '.[].filename' > "$RUNNER_TEMP/changed.txt"`, with `GH_TOKEN` set to `github.token`.
    3. `node scripts/check-pr.mjs`.
    4. `node scripts/check-docs-impact.mjs --changed "$RUNNER_TEMP/changed.txt"`.
  - `PR_TITLE`, `PR_BODY`, `PR_AUTHOR`, `PR_NUMBER` and `REPO` all come from `env:` (`github.event.pull_request.title`, `.body`, `.user.login`, `.number`, `github.repository`), never interpolated into `run:`.
- `scripts/check-pr.mjs`:
  - Exports `checkPr({ title, body, author }: { title: string; body: string; author: string }): string[]`.
  - It reuses `findAttribution` from `scripts/check-attribution.mjs` (DRY) and runs it on both the title and the body.
  - Violation messages contain these exact phrases:
    - `title must be a Conventional Commit`: the title doesn't match `^(build|chore|ci|docs|feat|fix|perf|refactor|revert|style|test)(\([a-z0-9-]+\))?!?: \S.{0,70}$`;
    - `missing section: <name>`: one of Summary, Changes, Verification, Risk & rollback or Checklist is absent;
    - `empty section: <name>`: Summary or Changes has no text, or Changes has no bullet line starting with a dash;
    - `Verification needs at least one row`: the table has no row below its header;
    - `missing Docs line in Changes`: the Changes section has no line starting with `- Docs:`;
    - `AI attribution is not allowed`.
  - Authors ending in `[bot]` get the title check and the attribution check only.
- Make targets:
  - `check-workflows`: `node scripts/check-workflows.mjs`.
  - `lint-workflows` runs two pinned images: `docker run --rm -v "$(CURDIR)":/repo -w /repo rhysd/actionlint:<tag>@sha256:<digest>`, then zizmor (`ghcr.io/zizmorcore/zizmor:<tag>@sha256:<digest>`) in offline mode on `.github/workflows`. Verify the CLI flags.

- [ ] **Step 1: Write the failing generated test** `template/scripts/check-workflows.test.ts`. It covers these cases:

| Case | Expected |
| --- | --- |
| a minimal compliant workflow | `[]` |
| no top-level `permissions` | a violation containing `top-level permissions` |
| a job without `timeout-minutes` | `timeout-minutes` |
| `uses: actions/checkout@v4` | `pin to a full commit SHA` |
| a SHA pin without a version comment | `version comment` |
| a checkout without `persist-credentials: false` | `persist-credentials` |
| `on: pull_request_target` | `pull_request_target` |

Also write `template/scripts/check-pr.test.ts`. It covers these cases:

| Case | Expected |
| --- | --- |
| title `feat(api): add order idempotency` + a complete body | `[]` |
| title `Add stuff` | `title must be a Conventional Commit` |
| a body without `## Changes` | `missing section: Changes` |
| `## Changes` with no bullet | `empty section: Changes` |
| a Verification table with only the header | `Verification needs at least one row` |
| a body containing `Co-Authored-By: Claude Code <noreply@anthropic.com>` | `AI attribution is not allowed` |
| author `renovate[bot]`, title `chore(deps): update vitest to 3.2.4`, Renovate's own body | `[]` |
| a complete body without a `- Docs:` line in Changes | `missing Docs line in Changes` |

- [ ] **Step 2: Write the failing render tests** in `tests/test_workflows.py`:

```python
def test_rendered_workflows_keep_github_expressions(render):
    ci = (render(answers_set="full") / ".github/workflows/ci.yml").read_text()
    assert "${{ github.base_ref }}" in ci and "${{ github.head_ref }}" in ci
    yaml.safe_load(ci)

@pytest.mark.parametrize("base,head,ok", [
    ("dev", "feat/x", True), ("dev", "main", True), ("dev", "staging", False),
    ("main", "hotfix/fix-login", True), ("main", "feat/x", False), ("staging", "dev", False),
])
def test_flow_guard_rules(render, base, head, ok):
    result = subprocess.run(["bash", "scripts/flow-guard.sh", base, head], cwd=render(answers_set="full"), capture_output=True, text=True)
    assert (result.returncode == 0) == ok

@pytest.mark.integration
def test_generated_workflows_pass_policy(setup_project):
    assert run(["make", "check-workflows"], cwd=setup_project).returncode == 0
```

- [ ] **Step 3: Run the tests to verify they fail.** Run `make test` and `make test-integration`. Expected: FAIL.

- [ ] **Step 4: Implement the workflows, `flow-guard.sh`, `check-workflows.mjs` and the Makefile targets** to the Interfaces. Put the real SHAs and digests in place (look them up at build time) and add their version comments.

- [ ] **Step 5: Run the tests to verify they pass.** Run `make test` and `make test-integration`. Expected: PASS. `make ci` in the rendered project must pass too, including `lint-workflows` (Docker required).

- [ ] **Step 6: Commit.**

```bash
git add -A && git commit -m "feat: add generated ci with flow guard and workflow policy check"
```

### Task 9: Template repo CI and integration matrix

**Files:**

- Create: `.github/workflows/template-ci.yml`, `.nvmrc` (template repo root; must equal `node_version` in `copier.yml`)
- Test: `tests/test_integration_ci.py`, plus `tests/test_template_repo.py` (a unit test)

**Interfaces:**

- `template-ci.yml` follows the same policy as generated workflows.
  - Triggers: `pull_request` and `push` on `main`.
  - Job `unit`: `astral-sh/setup-uv` (pinned), `uv sync`, `make lint`, `make test`.
  - Job `integration`, a matrix over `answers: [full, api-only, web-only, free]`. Steps:
    1. setup-uv;
    2. setup-node from the root `.nvmrc`;
    3. pnpm via `pnpm/action-setup` with `version` read from `copier.yml` `pnpm_version` (a small `uv run python -c` step);
    4. gitleaks, as a pinned release downloaded with checksum verification;
    5. `make test-integration ANSWERS=${{ matrix.answers }}`.
  - `timeout-minutes: 30` per job.
- `tests/test_integration_ci.py::test_generated_project_passes_make_ci[<set>]` (integration, parametrized over the 4 sets). It renders the set, runs `git init -b dev` and sets a git identity, runs `make setup`, then `make ci`, and asserts exit code 0.

- [ ] **Step 1: Write the failing tests:**

```python
def test_root_nvmrc_matches_template_node_version():
    copier_cfg = yaml.safe_load((ROOT / "copier.yml").read_text())
    assert (ROOT / ".nvmrc").read_text().strip() == str(copier_cfg["node_version"]["default"])

def test_template_ci_passes_workflow_policy(setup_project):  # integration
    # run the generated check-workflows script against the template repo's own .github/workflows
    assert run(["node", str(setup_project / "scripts/check-workflows.mjs"), str(ROOT / ".github/workflows")]).returncode == 0

def test_template_repo_follows_comment_rule(setup_project):  # integration
    assert run(["node", str(setup_project / "scripts/check-comments.mjs"), str(ROOT / "scripts"), str(ROOT / "tests")]).returncode == 0
```

  Also write `test_generated_project_passes_make_ci` as described in the Interfaces.

- [ ] **Step 2: Run the tests to verify they fail.** Run `make test` and `make test-integration`. Expected: FAIL, because there is no root `.nvmrc` and no workflow yet.

- [ ] **Step 3: Implement `template-ci.yml` and the root `.nvmrc`** to the Interfaces.

- [ ] **Step 4: Run the tests to verify they pass.** Run: `make test && make test-integration`. Expected: PASS for all 4 answer sets.

- [ ] **Step 5: Commit.**

```bash
git add -A && git commit -m "ci: add template ci with render and integration matrix"
```

### Task 10: Publish and tag v0.1.0 (owner go-ahead required)

**Files:**

- Modify: `CHANGELOG.md`, `docs/PROGRESS.md`, `docs/TODO.md`

- [ ] **Step 1: Run the attribution check.** Run: `git log --format=%B | grep -i co-authored`. Expected: no output.

- [ ] **Step 2: Ask the owner.** Ask: "Create the private repo `delta-anugrah/project-template` and push `main`?" Stop and wait for an explicit yes.

- [ ] **Step 3: Create the repo and push.** Run: `gh repo create delta-anugrah/project-template --private --source . --remote origin --push`. Expected: the repo exists with default branch `main`.

- [ ] **Step 4: Watch CI.** Run: `gh run watch --exit-status`. Expected: template CI is green, with the unit job and all 4 integration jobs passing.

- [ ] **Step 5: Update the records.**
  - `CHANGELOG.md`: add `## v0.1.0` with the plan 1 summary.
  - `docs/PROGRESS.md`: add an entry with Result / Tests (the CI run URL and test counts) / Needed from dev / Next.
  - `docs/TODO.md`: tick plan 1.

  Commit these on the branch `docs/v0.1.0` and open a PR into `main`. Merge it after CI is green, following the owner's review rules for this repo.

- [ ] **Step 6: Tag.** Ask the owner before tagging. Then run: `git tag -a v0.1.0 -m "v0.1.0: foundation" && git push origin v0.1.0`. Expected: the tag is visible with `gh release list` or `git ls-remote --tags origin`.

## Execution notes (where the build differs from the text above)

- Task 8: the `flow-guard` job lives in `pr-lint.yml`, not `ci.yml` (it triggers on `edited`, so retargeting a PR re-runs it). `_verify.yml` runs `pnpm/action-setup` before `actions/setup-node`.
- Task 8: `check-workflows` also requires top-level `permissions: {}` exactly and, for PR workflows, `concurrency` with `cancel-in-progress`. `check-pr` also rejects the unedited PR template and titles over 72 characters.
- Task 9: the `full` matrix entry runs every integration test; the other sets run `ANSWERS=<set>`.
