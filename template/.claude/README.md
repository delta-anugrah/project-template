<!-- managed by project-template: change it upstream -->

# The Claude layer

This folder sets up Claude Code for this repo. It is a guard rail, not a security boundary: it stops honest mistakes, and a determined person or a clever command can still get around it. Real protection is branch rules, CI and secrets kept out of the repo.

## Files

- `.claude/settings.json`: shared permissions and hooks. Bypass mode is off (`disableBypassPermissionsMode` under `permissions`), and Claude adds no attribution to commits or PRs. Personal overrides go in a local settings file that git ignores.
- `.claude/hooks/*.py`: small Python scripts Claude Code runs on events. They need Python 3.9 or newer, share `.claude/hooks/hooklib.py`, and `make doctor` checks that `python3` is there and `make test-hooks` runs their tests.
- `.mcp.json`: one MCP server, Context7 (`https://mcp.context7.com/mcp`), which serves up-to-date library docs; `.claude/settings.json` enables only it (`enabledMcpjsonServers`) and allows its two read-only tools. Because it is approved by name, `make ai-lint` (part of `make check` and CI) fails when `.mcp.json` exists and is anything but that one server (no extra fields), and editing it asks first. It works without a key; for higher rate limits add your own with `claude mcp add --scope local --header "Authorization: Bearer <key>" --transport http context7 https://mcp.context7.com/mcp` (local scope wins over this file and stays out of git), never in the repo. Queries go to context7.com, so never put code or secrets in them.
- `.claude/agents/*.md`: read-only reviewers. They report findings and never edit files.
- `.claude/skills/<name>/SKILL.md`: step-by-step procedures Claude follows when you ask for them.

## What each hook does

- `bash_guard`: blocks or asks before risky shell commands (force-push, `reset --hard`, deploys: the `make deploy-staging`, `deploy-production` and `retag-images` targets, and the five scripts that deploy, retag, move `staging` or `main` or delete GHCR versions (`scripts/deploy-staging.mjs`, `scripts/deploy-production.mjs`, `scripts/retag-images.mjs`, `scripts/move-branch.mjs` and `scripts/ghcr-cleanup.mjs`, run with `node`, with options, a path prefix or `pnpm exec` in front) all ask). A push runs without a question only when it is exactly `git push [-u|--set-upstream] origin feat/<name>` or `fix/<name>`. A push that starts that way but carries more (a second branch, a refspec that moves the branch elsewhere, `--tags`, or an empty branch name) is denied: push the work branch alone, or run it yourself. A bare `git push`, `origin HEAD`, `dev`, `staging`, `main`, a refspec that starts with another name (`origin HEAD:main`), `--all`, `--mirror`, `--tags` and any other branch or remote still ask. It denies reading or searching secret files, in any letter case and also through a wildcard, brace or backslash aimed at them (`cat .e*`), and asks when a reader's file argument holds any other wildcard, brace, variable or backslash (`cat src/*.ts`, `cat $F`). A grep or rg name filter (`--include`, `--exclude`, `--exclude-dir`, `--glob`, `--iglob`, `-g`, glued with `=` or quoted after a space; also an abbreviated long option such as `--incl` and `-g` glued or at the end of a flag cluster such as `-ug'*.md'`) runs without a question only when it is `*.<ext>` with a common code or text extension (`*.ts`, `*.d.ts`, `*.md`; `FILTER_EXTENSIONS` in `.claude/hooks/hooklib.py`) or a plain name that is not a secret (`node_modules`, `Makefile`); any other filter asks, quoted or not (`--include='*'`, `*.env`, `[!x]*`, `{a,b}`, `?`, `$X`), and so does an unquoted one after a space (`--include *.ts`), which the shell expands. To search for a secret file's name, escape the dot (`grep -rn '\.env' docs`). Commands that change where a push lands ask: a `git config` write to a `remote.*` or `url.*` key (a remote's push refspec, `pushurl`, `insteadOf` or `pushInsteadOf`, in any letter case), `git -c remote.*=…`, and `git remote add`, `rename` or `set-url`; reads (`git config --get`, `git config --list`, `git remote -v`) do not.
- `file_guard`: asks before an edit to a file listed in `.template-owned` (or to that list), stops edits to environment files, lockfiles, generated files and applied migrations, and stops reads, searches (`Grep`) and file listings (`Glob`) of environment files (except `.env.example`), `*.pem` and `*.key` files and `~/.ssh` and `~/.aws`, inside the project or outside it.
- `secret_notice`: after a `Bash` or `Read` call, reminds Claude not to repeat a secret-shaped value in its output (a token, a password in a URL, a private key, an `Authorization` header), to show only its first 4 characters plus `****`, and to warn you not to paste it raw. It reads the same `scripts/secret-patterns.json` as `scripts/mask-secrets.mjs`, never blocks a call, and exits quietly on any error. A reminder only: the output has already reached Claude.
- `readonly_bash`: limits the read-only agents to an allowlist of read-only shell commands, and refuses file arguments with a wildcard, variable or backslash (name the files) and the name filters `bash_guard` asks for. It lets `release-gate` run `make release-notes [V=<x.y.z>]`, `gh pr list` and `gh release view|list`, and refuses the scripts that deploy, retag, move a branch, delete GHCR versions or start containers (the five `bash_guard` asks for, plus `scripts/smoke-image.mjs`; `DEPLOY_SCRIPTS` in `.claude/hooks/bash_guard.py` is the one list, and a render test fails when a new script with a command line is in no list), which the generic `node scripts/*.mjs` allow would otherwise reach.
- `post_edit`: formats and lints a file right after Claude edits it.
- `stop_gate`: runs typecheck and the affected tests before Claude says it is done. A retry with `stop_hook_active` set is not checked again, so it cannot loop.
- `session_brief`: shows the branch, dirty files, top TODO items and the last PROGRESS entry at session start.
- `docs_guard`: asks Claude to update docs when code changed.
- `session_guard`: suggests a new session when the context gets too full: a notice at 60% and a handoff request at 75% of `CLAUDE_CONTEXT_WINDOW` (default 200000).

## What each agent does

- `rule-reviewer`: reviews a diff against the coding standard.
- `security-reviewer`: reviews a diff or audits the repo for security problems.
- `qa-runner`: runs the checks and reports RAN, NOT RUN and a verdict.
- `release-gate`: answers GO or NO-GO before a production release and never tags. It needs the version, the release notes and the `docs-sync` result from its caller; without the `docs-sync` result the answer is NO-GO. It checks that staging is the release (`release-plan`), CI on that commit, the version, and that every merged PR is in the notes.
- `docs-sync`: checks every doc against the code.
- `db-reviewer`: reviews migrations and queries.
- `qa-explorer`: tests the running app through the browser, never on prod.
- `deps-reviewer`: reviews Renovate PRs.

## What each skill does

- `kickoff`: guides the first session.
- `verify`: runs the checks (quick or full).
- `pre-pr`: gets a branch ready for a PR.
- `handoff`: writes the PROGRESS entry and the next-session prompt.
- `write-adr`: writes an architecture decision record.
- `new-module`: scaffolds a new module.
- `template-update`: pulls a new template version into the repo with `make template-update`.
- `write-skill`: turns a repeated procedure into a skill.
- `release`: cuts a production release on request: `docs-sync`, `make release-notes`, `release-gate`, the owner's yes, then `make deploy-production V=<x.y.z>`.
- `new-migration`: adds a database migration the safe way (only with Postgres).
- `remove-example`: removes the orders example module (only with the api; run it on request).

## How the permission rules and the hooks combine

Claude Code checks `deny` rules first, then `ask`, then `allow` rules, and the first match wins. A hook's `allow` does not skip a matching `ask` rule: the prompt still appears (the Claude Code docs say so). A hook's `deny` stops the call even when an `allow` rule matches (also documented). Whether a hook's `ask` forces a prompt when an `allow` rule matches is not documented clearly and has not been verified in a live session, so nothing here relies on it. That is why `.claude/settings.json` has no broad `Bash(git push *)` ask rule: it would prompt for work branches too. Instead it allows `git push [-u] origin feat/*` and `fix/*` (also with `rtk`), asks for the named forms (`git push`, `--all`, `--mirror`, `--tags`, `origin HEAD`, `dev`, `staging`, `main`), and leaves the rest to the normal prompt. `bash_guard` is the backstop. Every command an `allow` rule can match is either a clean work-branch push, which the hook lets through, or denied: a push that starts like the allow rules (`origin feat/<name>` or `fix/<name>`, with or without `-u`, `--set-upstream` or `rtk`) but carries anything else (`git push origin feat/x main`) is denied, as are force pushes. Every other push matches no allow rule, so it asks. A push that holds `$(...)`, backticks or `${...}` (`git push origin feat/x$(echo :main)`) is denied for every branch, work branches included, because the shell would expand it before the push runs and the hook cannot see the result: run it yourself. Deny is used in both cases because a hook `deny` is documented to win over an `allow` rule, while a hook `ask` over an `allow` rule is not verified. The work-branch prefixes are `WORK_PREFIXES` in `.claude/hooks/bash_guard.py`; the allow rules in `.claude/settings.json` list the same two. Because a remote's push refspec or URL can send an allowed `git push origin feat/x` to `main`, `.claude/settings.json` also asks for `git config remote.*` and `url.*` writes, `git -c *`, and `git remote add`, `rename` and `set-url` (also with `rtk`), and `bash_guard` asks for the same in any letter case. `package.json` edits do not ask; `Makefile` edits still do, so put project targets in `project.mk`.

## Add a local guard rule

Add project-specific rules to `RULES` in `.claude/hooks/guard_local.py`. The template never overwrites that file. Each rule is a tuple `("deny" or "ask", regex, reason)`. The regex matches at the start of a command, after any separator (`;`, `&&`, `|`) or wrapper (`sudo`, `bash -c`, `ssh host`), so `r"make\s+nuke\b"` catches `cd x && make nuke` but not `grep make nuke docs`. A deny wins over an ask. Run `make test-hooks` after a change.

## Turn off bypass mode protection

Delete `disableBypassPermissionsMode` from the `permissions` block of `.claude/settings.json`. Do this only if the team really needs `--dangerously-skip-permissions`.
