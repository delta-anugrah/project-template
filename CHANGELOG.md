# Changelog

## Unreleased

## v0.1.0 (2026-10-27)

- Bootstrap template repo with Copier and a pytest render harness.
- Generated baseline: pnpm workspace, shared tooling package (eslint, prettier, tsconfig, vitest), core clock module.
- Generated docs skeleton, coding standard with rule IDs, PR template, CODEOWNERS, and the doc-links, comment and docs-impact checks.
- Answer sets, update test, and the `new-project` wrapper with GitHub plan detection.
- Makefile with `doctor`, `setup`, `check` and `ci`; macOS compatibility guard for bash 3.2 and make 3.81.
- Git hooks: gitleaks secret scan, lint-staged, commitlint and an AI-attribution check.
- Generated CI: reusable verify workflow, `ci`, `pr-lint` (PR format, docs impact, flow guard), workflow policy check, actionlint and zizmor.
- Template CI with an integration matrix over the answer sets.
- Fixes from the final review: flow guard re-runs when a PR is retargeted, stricter PR and workflow checks, gitleaks allowlist limited to placeholders, safer `make render`.
- `new-project` shortcut: `scripts/install-cli.sh` installs a shim that runs the wizard from anywhere; the repository name defaults to the folder name.
- Node bumped to 26.12.1 (`node_version`, `.nvmrc`, `@types/node` 26.6.5).
