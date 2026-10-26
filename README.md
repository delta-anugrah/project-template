# project-template

A Copier template for new projects (Node/TS monorepo preset).
It generates a repo with tooling, CI, Docker, docs and a Claude Code layer.
The template files live under `template/`; the pytest harness renders and checks them.
Run `make test` to check the template. Design: `docs/superpowers/specs/2026-10-26-project-template-design.md`.

## Usage

Prerequisites:

- `uv tool install copier==9.19.1`
- `gh auth login`

Create a project:

```bash
scripts/new-project.sh ~/Desktop/Projects/<name>
```

The script asks for the GitHub owner and repo name, detects the GitHub plan (and asks you to confirm it), then runs Copier for the remaining questions.
Set `TEMPLATE_SRC` to use another template source; the default is `gh:delta-anugrah/project-template`.

Update an existing project later with `make template-update` (planned, added in plan 6).
