# project-template

A Copier template for new projects (Node/TS monorepo preset).
It generates a repo with tooling, CI, Docker, docs and a Claude Code layer.
The template files live under `template/`; the pytest harness renders and checks them.
Run `make test` to check the template. Design: `docs/superpowers/specs/2026-10-26-project-template-design.md`.

## Usage

### Install once

Prerequisites:

- `gh auth login` (with access to `delta-anugrah/project-template`)
- `uv tool install copier==9.19.1`

Then install the `new-project` shortcut:

```bash
gh api repos/delta-anugrah/project-template/contents/scripts/install-cli.sh -H "Accept: application/vnd.github.raw" | bash
```

It writes `~/.local/bin/new-project` (set `NEW_PROJECT_BIN_DIR` to change the folder) and tells you if that folder is not on your `PATH`. Run it again any time; it just overwrites the shortcut.

### Create a project

```bash
new-project <name>
```

Without the shortcut, run `scripts/new-project.sh ~/Desktop/Projects/<name>` from a checkout of this repo.

The script asks for the GitHub owner and repo name (Enter keeps the folder name), detects the GitHub plan (and asks you to confirm it), then runs Copier for the remaining questions.
The shortcut always runs the latest `main`; pin another version with `PROJECT_TEMPLATE_REF`.
Updating existing projects later with `make template-update` is planned (plan 6).
Set `TEMPLATE_SRC` to use another template source; the default is `gh:delta-anugrah/project-template`.
