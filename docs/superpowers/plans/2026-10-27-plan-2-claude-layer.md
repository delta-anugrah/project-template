# Project template plan 2: Claude layer Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Every generated repo ships a Claude Code layer: `CLAUDE.md` (+ `AGENTS.md` symlink), `.claude/settings.json`, guard and gate hooks with table tests, agents, skills, path rules and `scripts/ai-lint.mjs` in `make check`; the template is released as `v0.2.0`.

**Architecture:** All generated content lives under `template/`. Hooks are stdlib-only Python 3.9 files in `template/.claude/hooks/`, sharing one small `hooklib.py`; each hook keeps its decision logic in pure functions (dependencies passed in) and a thin `main()`. Their tests are stdlib `unittest` files next to them, so a generated repo needs no Python packages. `scripts/ai-lint.mjs` (Node, like the other `scripts/check-*.mjs`) validates the layer and runs the hook tests; it joins `make check`, so `make ci` and the `verify` workflow pick it up with no workflow change.

**Tech Stack:** Python 3.9 stdlib (hooks + `unittest`), Node 26.12.1 + Vitest (ai-lint and its tests), the `yaml` npm package (frontmatter parsing, exact pin), Copier conditional file names (path rules per component), pytest (template repo tests).

**Spec:** `docs/superpowers/specs/2026-10-26-project-template-design.md` section 13 (plus section 14 for the report, TODO and PROGRESS formats the skills write). Roadmap: `docs/superpowers/plans/2026-10-26-roadmap.md` row 2. Format and constraints follow `docs/superpowers/plans/2026-10-26-plan-1-foundation.md`.

## Global Constraints

Everything in plan 1's Global Constraints applies unchanged (English only; bash 3.2 and make 3.81; exact pins and no corepack; workflow policy; `{% raw %}` around `${{ }}` in `.jinja`; `dev`/`main` branches; Conventional Commits with no AI attribution; MAINT-8/9/10; `managed by project-template: change it upstream` header; owner go-ahead for repos, pushes and tags). Plan 1's execution notes also stand: `flow-guard` lives in `pr-lint.yml`, `_verify.yml` runs `pnpm/action-setup` before `actions/setup-node`, and `check-workflows` requires `permissions: {}` and cancel-in-progress.

Added by this plan:

- **Python hooks run on 3.9.** Every `.py` under `template/.claude/hooks/` starts (after the header comment) with `from __future__ import annotations`, uses only the standard library, and avoids 3.10+ features: no `match`, no `X | Y` outside annotations, no `zip(strict=)`, no parenthesized context managers.
- **Hooks are called through their interpreter:** every `command` in `settings.json` is `python3 "$CLAUDE_PROJECT_DIR/.claude/hooks/<file>.py"`. No hook relies on an exec bit or a shebang.
- **Hooks never hang or crash the session:** each reads stdin JSON once, sets a subprocess timeout on every external command, and exits 0 when it has nothing to say. Exit code 2 is used only to send feedback to Claude (`post_edit`).
- **Hook output format:** PreToolUse decisions use `{"hookSpecificOutput": {"hookEventName": "PreToolUse", "permissionDecision": "deny"|"ask", "permissionDecisionReason": "<reason>"}}`. Stop blocks use `{"decision": "block", "reason": "<reason>"}`. SessionStart uses `{"hookSpecificOutput": {"hookEventName": "SessionStart", "additionalContext": "<text>"}}`. Verify these shapes and the permission-rule syntax (`Bash(git push *)` vs `Bash(git push:*)`) against the current Claude Code docs (context7 or code.claude.com) before Task 1 and record the answer in Execution notes.
- **Hook state** (retry counters, thresholds already fired) lives in `.claude/state/<hook>-<session_id>.json`, which is gitignored.
- **Skills:** every `SKILL.md` has YAML frontmatter with `name` (equal to its folder) and a `description` that says when to use it, 20 to 1024 characters. Skills with side effects (push, tag, release, `copier update`) set `disable-model-invocation: true`. No secrets, hosts or IPs in any skill or agent.
- **Agents:** frontmatter has `name`, `description` (20 to 1024 characters), `model`. All agents in this plan are read-only: `disallowedTools: Edit, Write, MultiEdit, NotebookEdit` plus the `readonly_bash.py` PreToolUse allowlist.
- **No MCP servers by default:** no `.mcp.json`, no `enableAllProjectMcpServers`.
- **Template ownership:** every file this plan adds under `template/.claude/` is template-owned, except `CLAUDE.md`, `.claude/hooks/guard_local.py` and skills a project writes itself. `.template-owned` lists each template skill folder explicitly (`.claude/skills/verify/**`, …), never `.claude/skills/**`, so project skills stay the project's.

## Decisions for the owner (confirm before execution)

1. **Three skills move to the plans that create their subject.** `new-migration` and `remove-example` ship in plan 3 (there is no `db/` or example module yet), `release` ships in plan 6 (there is no release flow yet). Reason: ai-lint fails on backticked paths that do not exist, and a skill for a missing feature would teach Claude wrong steps. Plan 2 still ships `release-gate`. The roadmap rows 3 and 6 get these skills added in Task 10.
2. **`qa-explorer` drives the browser with `pnpm exec playwright`, not an MCP server**, because the spec sets no MCP servers by default. It ships now and becomes usable once plan 4 adds the web app (as the roadmap already says).
3. **Global install of `session_guard` is a separate, optional last step** (Task 11, step 8) and needs its own yes. Your global `CLAUDE.md` already has a "Pindah sesi" rule; the hook adds the measured trigger.

## Review Focus

1. **A dangerous command hidden in a chain or wrapper** (`echo ok && git push -f`, `bash -c "git reset --hard"`, `$(…)`, `rtk git push --force`) gets through because only the first word is checked. Expected: deny. Test: the chained and wrapped rows in `test_bash_guard.py` (Task 2).
2. **The guard itself crashes on odd input** (invalid JSON, a missing `tool_input`, an unterminated quote) and the command runs unguarded, or every command gets blocked. Expected: blocked only when the raw input contains a risky word. Tests: `test_crash_fallback_blocks_risky` and `test_crash_fallback_allows_harmless` (Task 2).
3. **The Stop gate loops forever** because typecheck keeps failing. Expected: it honors `stop_hook_active` and stops blocking after 2 blocks per session. Tests: `test_respects_stop_hook_active` and `test_caps_blocks_per_session` (Task 4).
4. **A hook breaks on the stock macOS Python 3.9** because of 3.10+ syntax. Expected: every hook test passes under `/usr/bin/python3`. Test: `test_hooks_parse_as_python39` and `test_hook_tests_pass_on_system_python` (Task 9).
5. **`.env.example` becomes unreadable** because a broad `.env.*` deny rule wins over the allow (deny beats allow in Claude Code). Expected: `.env.example` stays readable and editable, every other `.env*` is blocked. Tests: `test_settings_deny_keeps_env_example_readable` (Task 1) and the `.env.example` rows in `test_bash_guard.py` and `test_file_guard.py` (Tasks 2, 3).

---

### Task 1: CLAUDE.md, AGENTS.md, .claude/README.md and settings.json

**Files:**

- Create: `template/CLAUDE.md.jinja`, `template/AGENTS.md` (symlink to `CLAUDE.md`), `template/.claude/README.md`, `template/.claude/settings.json`
- Modify: `template/.gitignore` (add `.claude/state/`), `template/.template-owned` (add `.claude/settings.json`, `.claude/README.md`), `template/docs/DOCS-MAP.md` (row `` `.claude/**` `` → `` `.claude/README.md`, `CLAUDE.md` ``)
- Test: `tests/test_claude_layer.py`

**Interfaces:**

- Produces `CLAUDE.md` sections, in this order, as `## N. Title`: `1. What this is`, `2. How to answer`, `3. Commands`, `4. Rules`, `5. Never do`, `6. Traps`, `7. When to read what`, `8. Final report`, `9. Where things are`. At most 150 lines rendered for every answer set.
  - Section 2 copy: "Answer in the user's language, direct and to the point. Use an analogy when something is complex."
  - Section 3 lists `make doctor`, `make setup`, `make check` (named as the gate), `make ci`, `make ai-lint`, `make test-hooks`.
  - Section 4 holds at most 15 rules by ID, always including MAINT-7, MAINT-8, MAINT-9, MAINT-10, GIT-1, and the skill rule: "When a procedure is complex, has many steps, or comes up a second time, capture it right away as a skill in `.claude/skills/` with the `write-skill` skill, and name it in the final report. Generic skills go in `docs/TODO.md` as 'move to template'."
  - Section 5 mirrors the guard's deny and ask lists in plain words.
  - Section 6 starts with one dated trap: `- 2026-10-27: a deny rule beats an allow rule in settings.json, so never add a broad `.env.*` deny.`
  - Section 7 names every agent and skill this plan ships, one line each with when to use it (ai-lint's reference check relies on this, Task 9).
  - Section 8 is the four-part report from spec section 14, verbatim, with its rules.
  - Section 9 points to `docs/TODO.md`, `docs/PROGRESS.md`, `docs/DOCS-MAP.md`, `docs/CODING-STANDARD.md`, `.claude/README.md`.
- Produces `.claude/settings.json` (no comments, so no header line), consumed by every later task that registers a hook:
  - `"$schema": "https://json.schemastore.org/claude-code-settings.json"`, `"attribution": {"commit": "", "pr": ""}`, `"disableBypassPermissionsMode": "disable"`, `"hooks": {}` (filled by Tasks 2 to 5).
  - `permissions.allow`: read-only git (`git status`, `git log`, `git diff`, `git show`, `git branch`, `git fetch`, `git rev-parse`, `git merge-base`, `git ls-files`) and `make check`, `make test`, `make lint`, `make typecheck`, `make fmt`, `make ai-lint`, `make test-hooks`, `make doctor`, `Read(./.env.example)`.
  - `permissions.ask`: `git push`, `git tag`, `gh pr merge`, `gh release`, `gh workflow run`, `make promote`, `make release`, `make rollback`, `ssh`, `scp`, and `Edit`/`Write` on `.github/**`, `deploy/**`, `Makefile`, `package.json`, `db/migrations/**`, `.claude/**`.
  - `permissions.deny`: `Read`/`Edit` on `./.env`, `./.env.local`, `./.env.*.local`, `./.env.development`, `./.env.test`, `./.env.staging`, `./.env.production`, `**/*.pem`, `**/*.key`, `~/.ssh/**`, `~/.aws/**`; Bash `git push --force`, `git push -f`, `git push --force-with-lease`, `rtk git push --force`, `rtk git push -f`, `git reset --hard`, `git diff --output`, `git diff --no-index`, `docker compose down -v`, `docker compose down --volumes`, `rm -rf /`, `rm -rf ~`, `rm -rf .` (no `rm -rf *`: it is a prefix wildcard that would block `rm -rf node_modules`; `bash_guard` denies the literal form). No `./.env.*` wildcard (Review Focus 5); `file_guard` and `bash_guard` cover the remaining `.env.*` names.
- `.claude/README.md` explains, for humans: the layer is a guard rail, not a security boundary; what each hook, agent and skill does (one line each); how to add a local guard rule (`guard_local.py`, Task 2); how to turn off bypass mode (delete `disableBypassPermissionsMode`).

- [ ] **Step 1: Write the failing tests** in `tests/test_claude_layer.py`:

```python
SECTIONS = ["1. What this is", "2. How to answer", "3. Commands", "4. Rules", "5. Never do",
            "6. Traps", "7. When to read what", "8. Final report", "9. Where things are"]

@pytest.mark.parametrize("answers_set", ["full", "api-only", "web-only", "free"])
def test_claude_md_sections_and_length(render, answers_set):
    text = (render(answers_set=answers_set) / "CLAUDE.md").read_text()
    heads = [l[3:] for l in text.splitlines() if l.startswith("## ") and l[3:4].isdigit()]
    assert heads == SECTIONS
    assert len(text.splitlines()) <= 150

def test_claude_md_has_required_rules(render):
    text = (render(answers_set="full") / "CLAUDE.md").read_text()
    for rule in ["MAINT-7", "MAINT-8", "MAINT-9", "MAINT-10", "GIT-1", "write-skill"]:
        assert rule in text

def test_agents_md_is_symlink(render):
    path = render(answers_set="full") / "AGENTS.md"
    assert path.is_symlink() and os.readlink(path) == "CLAUDE.md"

def test_settings_basics(render):
    s = json.loads((render(answers_set="full") / ".claude/settings.json").read_text())
    assert s["attribution"] == {"commit": "", "pr": ""}
    assert s["disableBypassPermissionsMode"] == "disable"
    assert "enableAllProjectMcpServers" not in s
    assert any("git push" in r for r in s["permissions"]["ask"])
    assert any("reset --hard" in r for r in s["permissions"]["deny"])

def test_settings_deny_keeps_env_example_readable(render):
    s = json.loads((render(answers_set="full") / ".claude/settings.json").read_text())
    assert not any(r.endswith(".env.*)") for r in s["permissions"]["deny"])
    assert "Read(./.env.example)" in s["permissions"]["allow"]

def test_gitignore_has_claude_entries(render):
    text = (render(answers_set="full") / ".gitignore").read_text()
    for entry in [".claude/settings.local.json", "CLAUDE.local.md", ".claude/worktrees/",
                  ".claude/state/", ".remember/", ".playwright-mcp/"]:
        assert entry in text.splitlines()
```

- [ ] **Step 2: Run the tests to verify they fail.** Run: `uv run pytest tests/test_claude_layer.py -v`. Expected: FAIL (no `CLAUDE.md`).
- [ ] **Step 3: Write the four files and the modifications** to the Interfaces. `AGENTS.md`: `ln -s CLAUDE.md template/AGENTS.md` (Copier keeps it through `_preserve_symlinks: true`). Reuse the voice of `~/Desktop/Projects/sawit/docs/AI-REPO-STANDARD.md` and `~/Desktop/Projects/pertamina/bpt/.claude/README.md`; the permission block starts from `~/Desktop/Tools/PF/PF2/.claude/settings.json`.
- [ ] **Step 4: Run the tests to verify they pass.** Run: `uv run pytest tests/test_claude_layer.py -v && make test`. Expected: PASS, no earlier test broken.
- [ ] **Step 5: Commit.** `git add -A && git commit -m "feat: add claude.md, agents.md and claude settings to the template"`

### Task 2: Hook library, bash_guard and its table test

**Files:**

- Create: `template/.claude/hooks/hooklib.py`, `template/.claude/hooks/bash_guard.py`, `template/.claude/hooks/guard_local.py`, `template/.claude/hooks/test_bash_guard.py`
- Modify: `template/.claude/settings.json` (PreToolUse `Bash` → `bash_guard.py`), `template/Makefile` (target `test-hooks: ## Run the Claude hook tests` → `python3 -m unittest discover -s .claude/hooks -p 'test_*.py'`; not part of `check`, ai-lint runs the same suite), `template/scripts/doctor.sh` (FIX line when `python3` is missing or older than 3.9), `copier.yml` (`_skip_if_exists` += `.claude/hooks/guard_local.py`), `template/.template-owned` (list each template hook file by name, so `guard_local.py` stays project-owned; later tasks add their hooks the same way)
- Test: `template/.claude/hooks/test_bash_guard.py`, `tests/test_claude_hooks.py` (new; runs the rendered hook suite)

**Interfaces:**

- Produces `hooklib.py` (used by every later hook):
  - `read_event(stream=sys.stdin) -> dict` (`{}` on empty input; raises `ValueError` on invalid JSON);
  - `project_dir(event: dict) -> pathlib.Path` (`$CLAUDE_PROJECT_DIR`, else `event["cwd"]`, else cwd);
  - `pre_tool(decision: str, reason: str) -> str`, `stop_block(reason: str) -> str`, `session_context(text: str) -> str` (return the JSON strings in Global Constraints);
  - `run(cmd: list[str], cwd: pathlib.Path, timeout: int = 120) -> subprocess.CompletedProcess` (text, captured, `check=False`; a timeout returns a CompletedProcess with returncode 124);
  - `State(root: pathlib.Path, hook: str, session_id: str)` with `load() -> dict` and `save(data: dict) -> None` on `.claude/state/<hook>-<session_id>.json`.
- Produces `bash_guard.py`:
  - `expose(text: str) -> str`: ported from `~/Desktop/Projects/sawit/scripts/hooks/guard.py` (`expose` and its helpers: quotes, heredocs, `$(…)`, backticks, `sh -c`, `ssh host '…'`), so wrapped commands become visible segments. Drop the sawit-specific `BENCH`/`LAUNCHER`/`DOTENV` rules.
  - `RULES: list[tuple[str, str, str]]` = (decision, regex, reason), decision `deny` or `ask`, matched with the `START` anchor against `expose(command)`.
  - `classify(command: str, rules=RULES + guard_local.RULES) -> tuple[str, str]` → (`deny`|`ask`|`allow`, reason). `deny` wins over `ask`.
  - `fallback(raw: str) -> tuple[str, str]`: when parsing or classifying raises, `deny` if `RISKY = r"push|reset|rm\s|force|--volumes|down\s+-v|\.env|ssh|scp|tag|release|deploy"` matches the raw stdin, else `allow`.
  - `main() -> int`: prints `pre_tool(...)` for deny/ask, nothing for allow; always exits 0.
- `guard_local.py` (project-owned): `RULES: list[tuple[str, str, str]] = []` with a one-line comment saying where to add repo rules.

- [ ] **Step 1: Write the failing table test** `template/.claude/hooks/test_bash_guard.py` (stdlib `unittest`, runs with `python3 .claude/hooks/test_bash_guard.py` too). Table:

```python
DENY = ["git push --force origin dev", "git push -f", "git push origin +dev", "git push --force-with-lease",
        "rtk git push --force", "git reset --hard HEAD~1", "git diff --output=/tmp/x", "git diff --no-index a b",
        "docker compose down -v", "docker compose -f compose.yml down --volumes",
        "rm -rf /", "rm -rf ~", "rm -rf .", "rm -rf *", "rm -fr $HOME",
        "cat .env", "source .env.local", "less .env.production", "cat ~/.ssh/id_ed25519",
        "cat ~/.aws/credentials", "cat deploy/server.pem",
        "echo ok && git push -f", "bash -c \"git reset --hard\"", "x=$(git push --force)", "ssh host 'rm -rf /'"]
ASK = ["git push origin feat/x", "git push", "git tag v1.0.0", "gh pr merge 12", "gh release create v1",
       "gh workflow run deploy.yml", "make promote", "make release", "make rollback",
       "ssh host uptime", "scp a.txt host:b.txt", "make check && git push"]
ALLOW = ["git status", "git log --oneline", "git diff dev...HEAD", "cat .env.example", "rm -rf node_modules",
         "rm -rf dist coverage", "make check", "pnpm test", "grep -rn push docs", "docker compose down",
         "git tag -l", "git tag --list", "git fetch origin dev"]
```

plus `test_crash_fallback_blocks_risky` (`fallback('{"tool_input": {"command": "git push -f')` → `deny`) and `test_crash_fallback_allows_harmless` (`fallback("{not json ls")` → `allow`), and `test_main_prints_nothing_for_allow` (feed `{"tool_name":"Bash","tool_input":{"command":"git status"}}` through `subprocess` with `sys.executable`; stdout empty, exit 0).

- [ ] **Step 2: Write `tests/test_claude_hooks.py`** with `test_rendered_hook_suite_passes(render)`: render `full`, run `[sys.executable, "-m", "unittest", "discover", "-s", ".claude/hooks", "-p", "test_*.py"]` in it, assert exit 0. Run: `uv run pytest tests/test_claude_hooks.py -v`. Expected: FAIL (no hooks).
- [ ] **Step 3: Implement `hooklib.py`, `bash_guard.py`, `guard_local.py`** to the Interfaces, register the hook, add the Makefile target and doctor line.
- [ ] **Step 4: Run the tests to verify they pass.** Run: `uv run pytest tests/test_claude_hooks.py -v && make test`. Expected: PASS. Also run `/usr/bin/python3 .render/full/.claude/hooks/test_bash_guard.py` after `make render ANSWERS=full`. Expected: OK on 3.9.
- [ ] **Step 5: Commit.** `git add -A && git commit -m "feat: add bash guard hook with a block and allow table test"`

### Task 3: file_guard and post_edit

**Files:**

- Create: `template/.claude/hooks/file_guard.py`, `template/.claude/hooks/test_file_guard.py`, `template/.claude/hooks/post_edit.py`, `template/.claude/hooks/test_post_edit.py`
- Modify: `template/.claude/settings.json` (PreToolUse `Edit|Write|MultiEdit|NotebookEdit` → `file_guard.py`; PostToolUse `Edit|Write|MultiEdit` → `post_edit.py`)

**Interfaces:**

- Consumes: `hooklib.read_event`, `project_dir`, `pre_tool`, `run`.
- Produces `file_guard.py`:
  - `GENERATED = ("postman/collections/**", "**/openapi.json", "**/*.gen.ts")`, `LOCKFILES = ("pnpm-lock.yaml", "package-lock.json", "uv.lock")`.
  - `check_path(rel: str, is_tracked: Callable[[str], bool]) -> tuple[str, str] | None` → `("deny", reason)` or `None`. Rules: any `.env` or `.env.*` basename except `.env.example`; a lockfile basename ("run pnpm install instead"); a `GENERATED` match ("regenerate it instead"); a file under `db/migrations/` that is tracked in `HEAD` ("applied migrations never change: write a new migration"). Paths outside the project → `None`.
  - `main()` reads `tool_input.file_path` (or `notebook_path`), makes it project-relative, `is_tracked` = `git ls-files --error-unmatch`.
- Produces `post_edit.py`:
  - `commands_for(rel: str) -> list[list[str]]`: `*.ts|tsx|mts|cts|js|mjs|cjs` → `[["pnpm","exec","prettier","--write",rel], ["pnpm","exec","eslint","--max-warnings=0",rel]]`; `*.json|md|yml|yaml|css` → prettier only; else `[]`. Files under `node_modules/`, `dist/`, `.next/`, `.claude/state/` → `[]`.
  - `check(rel: str, root: Path, run=hooklib.run) -> tuple[int, str]`: runs the commands in order, stops at the first failure, returns `(2, "<command> failed:\n<last 40 lines>")` or `(0, "")`. Without `node_modules/` it returns `(0, "")` and prints `NOT RUN: post_edit (run make setup)` to stderr.

- [ ] **Step 1: Write the failing tests.** `test_file_guard.py` cases: deny `.env`, `apps/api/.env.local`, `.env.production`, `pnpm-lock.yaml`, `postman/collections/x.yaml`, `packages/contracts/openapi.json`, `src/schema.gen.ts`, tracked `db/migrations/0001_init.sql`; allow `.env.example`, untracked `db/migrations/0002_new.sql`, `packages/core/src/clock.ts`, `docs/env.md`. `test_post_edit.py` with a fake `run` that records commands: `commands_for("a.ts")` has eslint after prettier; `commands_for("a.md")` is prettier only; `commands_for("node_modules/x.js") == []`; `check` returns 2 and the failing command name when the fake eslint returns 1; returns 0 without calling `run` when `node_modules/` is missing.
- [ ] **Step 2: Run them to verify they fail.** Run: `uv run pytest tests/test_claude_hooks.py -v`. Expected: FAIL (import errors).
- [ ] **Step 3: Implement both hooks** to the Interfaces (ideas from `~/Desktop/Tools/ujigo/.claude/hooks/guard-files.mjs` and `post-edit-check.mjs`), register them.
- [ ] **Step 4: Run the tests to verify they pass.** Run: `uv run pytest tests/test_claude_hooks.py -v`. Expected: PASS.
- [ ] **Step 5: Commit.** `git add -A && git commit -m "feat: add file guard and post-edit format and lint hooks"`

### Task 4: stop_gate and docs_guard

**Files:**

- Create: `template/.claude/hooks/stop_gate.py`, `template/.claude/hooks/test_stop_gate.py`, `template/.claude/hooks/docs_guard.py`, `template/.claude/hooks/test_docs_guard.py`
- Modify: `template/.claude/settings.json` (Stop → `stop_gate.py`, then `docs_guard.py`)

**Interfaces:**

- Consumes: `hooklib.read_event`, `project_dir`, `stop_block`, `run`, `State`.
- Produces `stop_gate.py`:
  - `CODE_EXT = (".ts", ".tsx", ".mts", ".cts", ".js", ".mjs", ".cjs")`, `MAX_BLOCKS = 2`, `DB_DOWN = r"ECONNREFUSED[^\n]*:5432"`.
  - `changed_code(root: Path, run) -> list[str]`: from `git status --porcelain` (staged, unstaged, untracked), filtered by `CODE_EXT`, deleted files dropped.
  - `gate(event: dict, root: Path, run, state: State) -> str | None` → JSON to print, or `None`. Order: `stop_hook_active` true → `None`; no changed code → `None`; blocks already `>= MAX_BLOCKS` → `None`; run `pnpm run typecheck` then `pnpm exec vitest related --run <files>`; on failure whose output matches `DB_DOWN` → `None` and print `NOT RUN: tests need the database, start it and rerun` to stderr; on other failure → increment blocks, return `stop_block("<command> failed (block n/2):\n<last 40 lines>")`.
- Produces `docs_guard.py`, a Python 3.9 port of `~/.claude/hooks/docs_guard.py` (same small/big rules, same 1x/2x block caps, same `docs-sync`/`docs-sweep` agent detection in the transcript), plus:
  - `GLOBAL = Path.home() / ".claude/hooks/docs_guard.py"`; `steps_aside(global_path: Path = GLOBAL) -> bool` → `True` when that file exists; `main()` exits 0 at once in that case.
  - Keep the global's pure functions with their names: `is_doc`, `is_code`, `big_reason`, `transcript_events`, `git_changes`. The global uses 3.10+ annotations; `from __future__ import annotations` keeps them, and any 3.10+ runtime syntax is rewritten.

- [ ] **Step 1: Write the failing tests.** `test_stop_gate.py` with a fake `run` and a temp `State` dir: `test_respects_stop_hook_active`, `test_no_code_change_no_run` (fake `run` sees only `git status`), `test_blocks_on_typecheck_failure`, `test_caps_blocks_per_session` (third failing call returns `None`), `test_db_down_is_not_run` (vitest output `connect ECONNREFUSED 127.0.0.1:5432` → `None`), `test_passes_when_checks_pass`. `test_docs_guard.py`: `test_steps_aside_when_global_exists` (tmp file), `is_doc("README.md")`, `is_code("packages/core/src/clock.ts")`, `big_reason` is set for 6 code files and for a touched `package.json`, `None` for 2 code files.
- [ ] **Step 2: Run them to verify they fail.** Run: `uv run pytest tests/test_claude_hooks.py -v`. Expected: FAIL.
- [ ] **Step 3: Implement both hooks** to the Interfaces (typecheck idea from `~/Desktop/Tools/rolixa-web/.claude/hooks/typecheck-guard.mjs`), register them.
- [ ] **Step 4: Run the tests to verify they pass.** Run: `uv run pytest tests/test_claude_hooks.py -v`. Expected: PASS.
- [ ] **Step 5: Commit.** `git add -A && git commit -m "feat: add stop gate and repo docs guard hooks"`

### Task 5: session_brief, session_guard and the handoff skill

**Files:**

- Create: `template/.claude/hooks/session_brief.py`, `template/.claude/hooks/test_session_brief.py`, `template/.claude/hooks/session_guard.py`, `template/.claude/hooks/test_session_guard.py`, `template/.claude/skills/handoff/SKILL.md`
- Modify: `template/.claude/settings.json` (SessionStart → `session_brief.py`; Stop → `session_guard.py`, last), `template/.template-owned` (+ `.claude/skills/handoff/**`)

**Interfaces:**

- Consumes: `hooklib.read_event`, `project_dir`, `stop_block`, `session_context`, `run`, `State`.
- Produces `session_brief.py`: `brief(root: Path, run) -> str` with four labeled blocks: `Branch: <name>`; `Dirty: <n> files` plus up to 10 paths; `TODO (Now):` the first 3 checkbox lines under `## Now` in `docs/TODO.md`; `Last PROGRESS entry:` the first `## ` section after the file header in `docs/PROGRESS.md`, cut at 40 lines. A missing file prints `<file> not found` for its block. `main()` prints `session_context(brief(...))`.
- Produces `session_guard.py`:
  - `WINDOW = int(os.environ.get("CLAUDE_CONTEXT_WINDOW", "200000"))`, `SOFT = 0.60`, `HARD = 0.75`.
  - `usage_tokens(transcript: Path) -> int | None`: the last JSONL line with `message.role == "assistant"` and a `message.usage`; returns `input_tokens + cache_read_input_tokens + cache_creation_input_tokens` (missing keys count 0); `None` if none found or the file is missing.
  - `decide(tokens: int | None, window: int, fired: list[str], stop_hook_active: bool) -> tuple[str | None, str | None]` → (level to record, reason to block with). `stop_hook_active` or `tokens is None` → `(None, None)`. At `>= HARD` and `"hard"` not fired → `("hard", HARD_MSG)`. At `>= SOFT` and `"soft"` not fired → `("soft", SOFT_MSG)`. Else `(None, None)`.
  - Exact copy: `SOFT_MSG = "Context is about {pct}% full. Finish the current task, then recommend a new session at the next task boundary."`; `HARD_MSG = "Context is about {pct}% full. Hand off now: run the handoff skill (update docs/PROGRESS.md and docs/TODO.md), then end your reply with the New session block."`
- Produces `handoff` skill (model-invocable, writes only docs): (1) write the newest-first PROGRESS entry in the spec section 14 format; (2) move finished items out of `docs/TODO.md`; (3) move PROGRESS entries older than a month to `docs/progress/YYYY-MM.md`; (4) end the reply with exactly:

```markdown
**New session:** this session is long; continue in a new one. Paste this:

> Continue <plan/task/step> in <repo>. Branch: <branch>. Done: <short summary>. Next: <exact next step>.
> Read first: <files>. Open questions: <list, or none>.
```

- [ ] **Step 1: Write the failing tests.** `test_session_brief.py`: temp repo via `git init` with a TODO having 5 Now items (3 shown), a PROGRESS with two entries (only the first shown), a missing-PROGRESS case. `test_session_guard.py`: `usage_tokens` sums the three fields of the last assistant line and skips a later user line; returns `None` for a missing file; `decide(120000, 200000, [], False) == ("soft", …)` with `60` in the reason; `decide(150000, 200000, ["soft"], False)[0] == "hard"`; `decide(150000, 200000, ["soft", "hard"], False) == (None, None)`; `decide(190000, 200000, [], True) == (None, None)`; `CLAUDE_CONTEXT_WINDOW=100000` makes 61000 tokens fire `soft`.
- [ ] **Step 2: Run them to verify they fail.** Run: `uv run pytest tests/test_claude_hooks.py -v`. Expected: FAIL.
- [ ] **Step 3: Implement both hooks and the skill** (skill based on `~/Desktop/Projects/nexio-pro-vision/.claude/skills/handoff/SKILL.md`), register the hooks.
- [ ] **Step 4: Run the tests to verify they pass.** Run: `uv run pytest tests/test_claude_hooks.py -v`. Expected: PASS.
- [ ] **Step 5: Commit.** `git add -A && git commit -m "feat: add session brief, session guard and handoff skill"`

### Task 6: Agents and the read-only Bash allowlist

**Files:**

- Create: `template/.claude/agents/{rule-reviewer,security-reviewer,qa-runner,release-gate,docs-sync,db-reviewer,qa-explorer,deps-reviewer}.md`, `template/.claude/hooks/readonly_bash.py`, `template/.claude/hooks/test_readonly_bash.py`
- Modify: `template/.template-owned` (+ `.claude/agents/**`)
- Test: `tests/test_claude_layer.py` (add agent tests)

**Interfaces:**

- Consumes: `hooklib.read_event`, `pre_tool`; `bash_guard.expose` (split segments the same way).
- Produces `readonly_bash.py`: `ALLOW: list[str]` regexes for read-only commands: `git (status|log|diff|show|fetch|merge-base|rev-parse|ls-files|blame|branch)`, `grep|rg|cat|head|tail|ls|find|wc|sort|uniq|jq`, `make (check|test|lint|typecheck|ai-lint|test-hooks|check-docs|check-comments|check-workflows|doctor)`, `pnpm (test|run (typecheck|lint|test)|exec (vitest|playwright|tsc)|outdated|why|view|audit)`, `npm view`, `node scripts/[\w-]+\.mjs`, `python3 -m unittest`, `gh (pr (view|diff|checks)|api -X GET|run (view|list))`. `allowed(command: str) -> bool` is true only when every exposed segment matches. `main()` denies with reason `read-only agent: <segment> is not on the allowlist`.
- Each agent's frontmatter: `name`, `description` (says when to use it), `model` (`opus` for `rule-reviewer` and `security-reviewer`, `sonnet` for the rest), `disallowedTools: Edit, Write, MultiEdit, NotebookEdit`, and `hooks: PreToolUse: [{matcher: "Bash", hooks: [{type: command, command: 'python3 "$CLAUDE_PROJECT_DIR/.claude/hooks/readonly_bash.py"'}]}]`. Verify that agent frontmatter supports `hooks` in the pinned Claude Code docs; if not, drop the key and record it in Execution notes (the tool restriction and `bash_guard` still apply).
- Agent bodies, one responsibility each:
  - `rule-reviewer`: diff against the fetched base (`git fetch origin dev` then `git diff origin/dev...HEAD`), check each change against `docs/CODING-STANDARD.md` by rule ID, end with `EVIDENCE CHECK` listing the command or file line behind every finding. Source: `~/Desktop/Projects/sawit/.claude/agents/rule-reviewer.md`.
  - `security-reviewer`: `diff` mode (default) and `full-audit` mode, SEC rules, plus the bypass classes from `~/Desktop/Projects/pertamina/bpt/.claude/agents/leak-hunter.md`. Source: `~/Desktop/Tools/rolixa-web/.claude/agents/security-reviewer.md`.
  - `qa-runner`: runs the asked checks and reports `RAN`, `NOT RUN` (with reason) and `VERDICT`. Source: `~/Desktop/Projects/sawit/autograde/.claude/agents/qa-runner.md`.
  - `release-gate`: answers `GO` or `NO-GO` with reasons, runs `docs-sync` first, never tags or pushes. Source: `~/Desktop/Projects/sawit/.claude/agents/release-gate.md`.
  - `docs-sync`: checks every doc against the code with `docs/DOCS-MAP.md`; lists stale lines as `file:line → what is wrong`.
  - `db-reviewer`: migrations, queries, transactions, races and idempotency against the DATA rules; triggered by changes under `db/` or in repositories.
  - `qa-explorer`: black-box QA with `pnpm exec playwright` on local or staging, never prod; findings P0 to P3; `NOT EXECUTED` for anything it could not run; never passes something from reading code. States that it needs the web app (plan 4).
  - `deps-reviewer`: for Renovate PRs, reads the changelogs, flags breaking changes, finds usages, runs `make check`, recommends `approve` or `hold`.

- [ ] **Step 1: Write the failing tests.** `test_readonly_bash.py`: allow `git diff origin/dev...HEAD`, `make check`, `pnpm exec vitest run`, `gh pr view 3`; deny `git push`, `git commit -m x`, `rm a`, `pnpm add left-pad`, `git diff && rm a`, `make release`. In `tests/test_claude_layer.py`: `test_agents_are_read_only` parses each agent's frontmatter with `yaml.safe_load` and asserts the eight names, `disallowedTools` containing `Edit` and `Write`, and a `description` of 20 to 1024 characters.
- [ ] **Step 2: Run them to verify they fail.** Run: `uv run pytest tests/test_claude_hooks.py tests/test_claude_layer.py -v`. Expected: FAIL.
- [ ] **Step 3: Implement the allowlist hook and the eight agents** to the Interfaces.
- [ ] **Step 4: Run the tests to verify they pass.** Same command. Expected: PASS.
- [ ] **Step 5: Commit.** `git add -A && git commit -m "feat: add read-only review, qa and release agents"`

### Task 7: Skills

**Files:**

- Create: `template/.claude/skills/{kickoff,verify,pre-pr,write-adr,new-module,template-update,write-skill}/SKILL.md`, `template/.claude/skills/new-module/templates/{package.json.tpl,tsconfig.json.tpl,index.ts.tpl,module.ts.tpl,module.test.ts.tpl}`
- Modify: `template/.template-owned` (+ each skill folder), `template/.jscpd.json` (ignore `**/*.tpl` if they trip `dup-check`)
- Test: `tests/test_claude_layer.py` (add skill tests)

**Interfaces:**

- Consumes: agent names from Task 6; `handoff` from Task 5; `make` targets from Tasks 1 to 2.
- Each `SKILL.md` frontmatter per Global Constraints. `disable-model-invocation: true` on `kickoff` and `template-update`. Bodies:
  - `kickoff` (user-invoked): first session. Run `make doctor`, `make setup`, `make check`; ask the owner what the project is for; fill `CLAUDE.md` section 1 and the README description; write the first PROGRESS entry. Source: `~/Desktop/Tools/_showcase-shots/jual-motor/docs/kickoff.md`.
  - `verify`: `quick` runs `make check`; `full` runs `make ci` and dispatches `qa-runner`. Reports in the RAN / NOT RUN form. Source: `~/Desktop/Tools/ujigo/.claude/skills/verify/SKILL.md`.
  - `pre-pr`: fetch the base, read the full diff, run `verify quick`, dispatch `rule-reviewer` and `security-reviewer` (and `db-reviewer` when `db/` or a repository changed), draft the PR title and body from `.github/pull_request_template.md`, then check them with `PR_TITLE=… PR_BODY=… node scripts/check-pr.mjs`. Source: `~/Desktop/Tools/rolixa-web/.claude/skills/pre-pr/SKILL.md`.
  - `write-adr`: copy `docs/adr/0000-template.md` to the next number, fill every heading including **Enforced by**, add the line to `docs/adr/README.md`.
  - `new-module <name>`: create `packages/<name>/` from the five `.tpl` files (placeholders `{{name}}` and `{{Name}}`, matching the `packages/core` layout), add `unitProject("<name>", "packages/<name>")` to `vitest.config.ts`, add the DOCS-MAP row, run `make check`.
  - `template-update` (user-invoked): `copier update --trust --defaults`, resolve every `*.rej`, run `make check`, open a PR with the template version in the title.
  - `write-skill`: create `.claude/skills/<name>/SKILL.md` with valid frontmatter, a description that says when to use it, `disable-model-invocation: true` for side effects, no secrets or hosts; mention it in `CLAUDE.md` section 7; run `make ai-lint`.

- [ ] **Step 1: Write the failing test** in `tests/test_claude_layer.py`:

```python
SKILLS = {"kickoff", "verify", "pre-pr", "handoff", "write-adr", "new-module", "template-update", "write-skill"}
SIDE_EFFECTS = {"kickoff", "template-update"}

def test_skills_frontmatter(render):
    root = render(answers_set="full") / ".claude/skills"
    assert {p.name for p in root.iterdir()} == SKILLS
    for name in SKILLS:
        meta = yaml.safe_load((root / name / "SKILL.md").read_text().split("---")[1])
        assert meta["name"] == name and 20 <= len(meta["description"]) <= 1024
        assert bool(meta.get("disable-model-invocation")) == (name in SIDE_EFFECTS)
```

- [ ] **Step 2: Run it to verify it fails.** Run: `uv run pytest tests/test_claude_layer.py::test_skills_frontmatter -v`. Expected: FAIL.
- [ ] **Step 3: Write the seven skills and the `.tpl` files.**
- [ ] **Step 4: Run it to verify it passes.** Same command, then `make test`. Expected: PASS.
- [ ] **Step 5: Commit.** `git add -A && git commit -m "feat: add kickoff, verify, pre-pr and authoring skills"`

### Task 8: Path rules

**Files:**

- Create, under `template/.claude/rules/`: `{% if 'api' in components %}api.md{% endif %}`, `{% if 'web' in components %}web.md{% endif %}`, `{% if 'worker' in components %}worker.md{% endif %}`, `{% if database == 'postgres' %}db.md{% endif %}`, `testing.md`, `ci-cd.md`, `security.md` (plain files; only the names are templated, so they need no `.jinja`)
- Modify: `template/.template-owned` (+ `.claude/rules/**`)
- Test: `tests/test_claude_layer.py`

**Interfaces:**

- Each rule file: frontmatter `paths:` as a list of quoted globs, then at most 20 lines of rules by ID that point to `docs/CODING-STANDARD.md` instead of repeating it (DRY). Globs: api `"apps/api/**"`; web `"apps/web/**"`; worker `"apps/worker/**"`; db `"db/**"`, `"**/*repository*.ts"`; testing `"**/*.test.ts"`, `"**/*.spec.ts"`, `"e2e/**"`; ci-cd `".github/**"`, `"deploy/**"`, `"Makefile"`, `"Dockerfile*"`; security `"**/auth/**"`, `".env.example"`, `".claude/**"`.

- [ ] **Step 1: Write the failing tests:**

```python
@pytest.mark.parametrize("answers_set,expected", [
    ("full", {"api", "web", "worker", "db", "testing", "ci-cd", "security"}),
    ("web-only", {"web", "testing", "ci-cd", "security"}),
])
def test_rules_follow_components(render, answers_set, expected):
    root = render(answers_set=answers_set) / ".claude/rules"
    assert {p.stem for p in root.glob("*.md")} == expected

def test_rule_paths_are_quoted(render):
    for path in (render(answers_set="full") / ".claude/rules").glob("*.md"):
        head = path.read_text().split("---")[1]
        globs = [l.strip()[2:] for l in head.splitlines() if l.strip().startswith("- ")]
        assert globs and all(g.startswith('"') and g.endswith('"') for g in globs)
```

  Check the `web-only` and `full` answer sets' `components`/`database` values first and adjust `expected` to what they hold.
- [ ] **Step 2: Run them to verify they fail.** Run: `uv run pytest tests/test_claude_layer.py -k rules -v`. Expected: FAIL.
- [ ] **Step 3: Write the seven rule files.**
- [ ] **Step 4: Run them to verify they pass.** Same command, then `make test`. Expected: PASS.
- [ ] **Step 5: Commit.** `git add -A && git commit -m "feat: add path-scoped claude rules per component"`

### Task 9: ai-lint in make check, Python 3.9 guard, integration

**Files:**

- Create: `template/scripts/ai-lint.mjs`, `template/scripts/ai-lint.test.ts`
- Modify: `template/package.json.jinja` (devDependency `yaml` at its newest exact version), `template/Makefile` (target `ai-lint: ## Check the Claude layer (frontmatter, links, hooks, guard table)` → `node scripts/ai-lint.mjs`; add `ai-lint` to `check`), `template/CONTRIBUTING.md` (one paragraph on the Claude layer and `make ai-lint`), `tests/test_claude_hooks.py`, `tests/test_integration_baseline.py`
- Test: `template/scripts/ai-lint.test.ts`, `tests/test_claude_hooks.py`, `tests/test_integration_baseline.py`

**Interfaces:**

- Consumes: `findAttribution(text)` from `scripts/check-attribution.mjs` (one source of truth for GIT-1).
- Produces `scripts/ai-lint.mjs`, each check a pure function returning `string[]` errors:
  - `checkFrontmatter(file: string, text: string): string[]`: frontmatter present and valid YAML (`yaml.parse`); no unquoted value matching `/^\s*[\w-]+: [^"'\[{|>].*: /m`; for skills and agents, `description` 20 to 1024 characters; for skills, `name` equals the folder.
  - `checkClaudeMd(text: string): string[]`: at most 150 lines.
  - `checkBacktickPaths(file: string, text: string, exists: (p: string) => boolean): string[]`: every backticked token that contains `/` or ends in a file extension, and has no space, `*`, `<`, `{`, `$` or `://`, must exist relative to the repo root. Runs on `CLAUDE.md`, `.claude/README.md`, agents, skills, rules.
  - `checkSettings(settings: object, exists): string[]`: no `enableAllProjectMcpServers`; every hook `command` matches `^(python3|node) "\$CLAUDE_PROJECT_DIR/[^"]+"$` and the file exists.
  - `checkRepo(git: (args: string[]) => {status: number, stdout: string}): string[]`: `AGENTS.md` is a symlink to `CLAUDE.md`; `.claude/settings.local.json` is not tracked.
  - `checkReferences(names: string[], corpus: string): string[]`: each agent and skill name appears in `corpus` = `CLAUDE.md` + all `SKILL.md` + all hook files.
  - `checkAttribution(messages: string, prBody: string): string[]`: uses `findAttribution`. `messages` = `git log --format=%B <base>..HEAD` with base `$AI_LINT_BASE` (default `origin/dev`); when the base ref is missing, print `NOT RUN: commit attribution (no <base>)` and return `[]`. `prBody` = `$PR_BODY` or `""`.
  - `runHookTests(spawn): string[]`: `python3 -m unittest discover -s .claude/hooks -p "test_*.py"`; this is the guard table check.
  - CLI: runs all checks, prints each error as `ai-lint: <file>: <message>`, exits 1 if any, else prints `ai-lint: ok`.

- [ ] **Step 1: Write the failing Vitest file** `template/scripts/ai-lint.test.ts`, one `it` per check, each with one bad and one good input: unquoted colon (`description: use when: x`) fails; a 10-character description fails; a 151-line CLAUDE.md fails; `` `docs/missing.md` `` fails while `` `docs/*.md` `` and `` `<name>` `` are skipped; a hook command `.claude/hooks/x.py` (no interpreter) fails; `enableAllProjectMcpServers: true` fails; an agent name missing from the corpus fails; `Co-Authored-By: Claude <noreply@anthropic.com>` in messages fails.
- [ ] **Step 2: Write the failing template-repo tests** in `tests/test_claude_hooks.py`:
  - `test_hooks_parse_as_python39`: for every `template/.claude/hooks/*.py`, `ast.parse(src, feature_version=(3, 9))` succeeds and the source contains `from __future__ import annotations`.
  - `test_hook_tests_pass_on_system_python`: skip unless `/usr/bin/python3 --version` reports 3.9; render `full` and run the unittest discover command with `/usr/bin/python3`; exit 0.
  - `test_ai_lint_fails_on_broken_frontmatter` (marked `integration`, uses the `setup_project` fixture because ai-lint needs `yaml` installed): break one skill's frontmatter, assert `make ai-lint` exits non-zero with `ai-lint:` in the output.
  - In `tests/test_integration_baseline.py`, assert `make check` output contains `ai-lint: ok`.
- [ ] **Step 3: Run them to verify they fail.** Run: `make test && make test-integration ANSWERS=full`. Expected: FAIL on the new tests only.
- [ ] **Step 4: Implement `scripts/ai-lint.mjs`**, add `yaml`, update the Makefile and CONTRIBUTING, refresh the rendered lockfile path used by integration tests if the harness needs it.
- [ ] **Step 5: Run everything to verify it passes.** Run: `make lint && make test && make test-integration`. Expected: PASS for all four answer sets. Then `make render ANSWERS=full && cd .render/full && git init -b dev && make setup && make check`. Expected: ends with `ai-lint: ok`.
- [ ] **Step 6: Commit.** `git add -A && git commit -m "feat: add ai-lint for the claude layer and run it in make check"`

### Task 10: Docs sweep for the template repo

**Files:**

- Modify: `README.md` (what a generated repo now contains), `CHANGELOG.md` (`## v0.2.0` with the plan 2 summary), `CLAUDE.md` (template repo: section 7 points to plan 2), `docs/TODO.md` (P2 → done after release; add "move to template" items found), `docs/superpowers/plans/2026-10-26-roadmap.md` (row 3 adds `new-migration` and `remove-example` skills; row 6 adds the `release` skill; a "Notes carried forward from plan 2" bullet list with anything for later plans), `template/README.md.jinja` (one line on `kickoff` for the first Claude session), this plan's Execution notes.

- [ ] **Step 1: Run the `docs-sweep` agent** with the list from `git diff --name-only main...HEAD`. Expected: a list of stale lines.
- [ ] **Step 2: Fix every stale line** and make the edits listed above.
- [ ] **Step 3: Verify.** Run: `make lint && make test`. Expected: PASS. Run: `git log --format=%B main..HEAD | grep -i co-authored`. Expected: no output.
- [ ] **Step 4: Commit.** `git add -A && git commit -m "docs: record plan 2 claude layer in readme, changelog and roadmap"`

### Task 11: PR, release v0.2.0 and mirror (owner go-ahead required at each push)

**Files:**

- Modify: `docs/PROGRESS.md`, `docs/TODO.md`

- [ ] **Step 1: Ask the owner** to push `feat/plan-2-claude-layer` to `origin` and open the PR. Stop and wait for an explicit yes.
- [ ] **Step 2: Push and open the PR.** `git push -u origin feat/plan-2-claude-layer` over SSH (the `gh` token lacks the `workflow` scope, so never push through `gh`). Then `gh pr create --base main --title "feat: add the claude code layer to generated repos" --body-file <body> --reviewer supportusahaai --assignee marcoabelz`. The body follows the PR template; no attribution.
- [ ] **Step 3: Watch CI.** `gh pr checks --watch`. Expected: unit and the 4 integration jobs green. On a failure, fix on the branch and push again (same go-ahead covers fix pushes to this branch).
- [ ] **Step 4: Merge** after `supportusahaai` approves, with the owner's go-ahead. Squash with the PR title and body.
- [ ] **Step 5: Records.** On branch `docs/v0.2.0`: `docs/PROGRESS.md` entry `## 2026-MM-DD · release · v0.2.0 tagged (tag v0.2.0)` in the four-part format with the CI run and test counts; `docs/TODO.md` ticks P2. Ask, push, PR, merge the same way.
- [ ] **Step 6: Tag.** Ask the owner. Then `git checkout main && git pull && git tag -a v0.2.0 -m "v0.2.0: claude layer" && git push origin v0.2.0`. Expected: `git ls-remote --tags origin` shows `v0.2.0`.
- [ ] **Step 7: Mirror.** Ask the owner. Then `git push personal main && git push personal v0.2.0`. Expected: `git ls-remote personal main refs/tags/v0.2.0` matches `origin`.
- [ ] **Step 8 (optional): Global `session_guard`.** Ask the owner. If yes, copy `template/.claude/hooks/session_guard.py` and `hooklib.py` to `~/.claude/hooks/` and add a Stop entry to `~/.claude/settings.json` with `python3 "$HOME/.claude/hooks/session_guard.py"`. Expected: a long session in any repo gets the 60% notice.

## Execution notes (where the build differs from the text above)

- Task 1: `disableBypassPermissionsMode` lives under `permissions` (current Claude Code docs), not at the top level as this plan says.
- Task 2: `Bash(rm -rf *)` in the settings deny list is a prefix wildcard that also blocks `rm -rf node_modules`, so it was narrowed; `bash_guard` also got fixes for grouped commands, absolute paths, wrappers, a bad local regex, `.key`/`.pem` false positives and `git tag` read flags.
- Task 4: `vitest related --run` in `stop_gate` gets `--passWithNoTests`, and NOT RUN is shown to the user through `systemMessage`, not stderr.
- Task 6: `release-gate` cannot start `docs-sync` (subagents cannot start subagents), so the caller runs `docs-sync` first and passes the result; without it `release-gate` answers NO-GO.
- Task 7: `template-update` uses `copier update --conflict rej` plus a grep for conflict markers, because Copier's default inline mode never writes `.rej` files.
- Task 9: `ai-lint` reuses the `citedPaths` logic exported by `check-doc-links.mjs` instead of copying the backticked-path check (MAINT-10).
- Task 9: the `ai-lint` reference check skips the item's own file and matches word boundaries; the plan's corpus made the skill check impossible to fail.
- Task 9: the commit-attribution check runs in `_verify.yml` (`fetch-depth: 0`, `AI_LINT_BASE=origin/<base_ref or dev>`), not in `pr-lint`, which has no install step and `ai-lint` needs `yaml`.
- All tasks: every commit keeps `make check` green in a render, so docs cite only paths that exist at that commit; not-yet-existing areas are globs (`db/**`, `apps/web/**`) or placeholders (`.claude/skills/<name>/SKILL.md`, `docs/progress/<YYYY-MM>.md`).
- All tasks: hook `.py` files have no multi-line docstrings or comments (`check-comments` scans `.py`); `.claude` markdown and JSON must pass prettier; `**/test_*.py` goes in `.jscpd.json` ignore only if the duplicate check trips.
- All tasks: each task ran `make lint && make test` and `make test-integration ANSWERS=full` (Node 26.12.1, pnpm 12.15.0, gitleaks 8.30.1, `/usr/bin/python3` 3.9.6).
- Decisions confirmed by the owner on 2026-10-27: `new-migration` and `remove-example` ship in plan 3, `release` ships in plan 6, `qa-explorer` uses `pnpm exec playwright`, and the global `session_guard` install stays optional (Task 11, step 8).
- Task 10: the spec records the three skill moves as owner decisions with the date.
- Final review: `bash_guard` carries the `rtk` and wrapped-command DENY rows itself instead of more `settings.json` deny lines, so one table covers every form.
- Final review: `file_guard` `git_tracked` fails open on a git error. The settings `Edit(./db/migrations/**)` ask rule still prompts, so an applied migration is never edited silently. Revisit in plan 3, when migrations exist.
- Final review: `readonly_bash` security items are deferred because the hook only denies and never approves; a bypass falls back to the normal permission prompt. Fixed in the final wave: `git tag --sort=x v9` created a tag (a positional now needs `-l` or `--list`, and `--sort` is a standalone flag). Still waiting: further allowlist tightening, to be picked up with plan 3.
- Final review: env reads are guarded by `file_guard` on a `Read` matcher plus `Read(**/.env)` in the settings deny list, not by a broad `Read(**/.env.*)` deny, because deny beats allow and would also block `.env.example`. The Read check covers env files, `*.pem` and `*.key` only; lockfile, generated and migration rules stay Edit/Write only.
- Final review: `stop_gate` lists changed files with `git status --untracked-files=all`, so a new file in a new directory is not hidden behind a collapsed `?? dir/` entry. `hooklib.run` kills the whole process group on timeout, and hooks read text files as UTF-8 with `errors="replace"`.
- PR #5 security review: git and `sort` accept any unambiguous prefix of a long option (`git diff --outp=x`), so `bash_guard` and `readonly_bash` deny every prefix of a dangerous option through `long_option` in `bash_guard.py`. Glob and `$` expansion to secret files is deferred to plan 3 (`docs/TODO.md`).
- Task 11: the owner said no to the global `session_guard` install (2026-10-27).
