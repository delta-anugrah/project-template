# project-template

## 1. What this is

A Copier template for new projects (Node/TS monorepo preset). Spec: `docs/superpowers/specs/2026-10-26-project-template-design.md`. This repo holds the template under `template/` plus the pytest harness that renders and checks it.

## 2. How to answer

- Answer in the user's language, direct and to the point.
- Use an analogy when something is complex.

## 3. Commands

- `make test`: render tests, run in parallel with pytest-xdist (`-n auto`; no Docker).
- `make test-integration`: render a project and run its install and checks inside it (needs the Node and pnpm versions pinned in `copier.yml`, plus Docker for the image builds, which take several minutes per set). Optional `ANSWERS=<set>`; `ANSWERS=other` runs the integration tests no answer set selects (template CI runs each set plus `other`).
- `make render ANSWERS=full`: render one answer set into `.render/full/`.
- Template e2e (Playwright in rendered `web-only` and `full`) runs only in template CI (`.github/workflows/template-ci.yml`, job `e2e`); there is no root target.
- `make lint`: ruff check and format check on `tests`.

## 4. Rules

- Generated content lives only under `template/`.
- Every template change ships with a render test.
- Every file is written in English.
- Bash 3.2 and GNU make 3.81 compatible; no bash 4 or make 4 features.
- Pin exact versions (npm, pnpm, Node, Docker digests, Action SHAs, Python deps + `uv.lock`). No corepack.
- Workflows: top-level `permissions: {}` (exactly that), `timeout-minutes` on every job, `persist-credentials: false`, no `pull_request_target`, cancel-in-progress on PR concurrency.
- Wrap GitHub `${{ }}` in `{% raw %}` inside `.jinja` files; only files that need variables end in `.jinja`; TSX/JSX are never `.jinja`.
- Template-owned files start with `managed by project-template: change it upstream`.
- Generated repos use `dev` as default branch; this repo uses `main` with feature branches and PRs; releases are tags `v0.N.0`.
- Conventional Commits in English; no AI attribution anywhere (commits, PRs, tags, releases).
- Comments: only where the why is not obvious, one line max, no commented-out code.
- SOLID: one responsibility per module and function; pass dependencies in.
- DRY: one source of truth for logic, constants and types (tests may repeat for clarity).
- When a procedure is complex, has many steps, or comes up a second time, capture it right away as a skill in `.claude/skills/` and name it in the final report.
- Update every doc a change affects in the same change, so no doc goes stale.

## 5. Never do

- Push, tag or create repos without the owner's go-ahead.
- Change a spec decision silently.

## 6. Final report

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

## 7. Where things are

- Spec: `docs/superpowers/specs/2026-10-26-project-template-design.md`
- Roadmap: `docs/superpowers/plans/2026-10-26-roadmap.md`
- Plans: `docs/superpowers/plans/` (plan 3, core, API, database: `docs/superpowers/plans/2026-10-27-plan-3-core-api-db.md`; plan 5, Docker and supply chain: `docs/superpowers/plans/2026-11-02-plan-5-docker-supply-chain.md`; plan 6, release to GHCR: `docs/superpowers/plans/2026-11-04-plan-6-release-ghcr.md`; auth plan, Better Auth and soft delete: `docs/superpowers/plans/2026-11-04-plan-auth.md`; slim-down plan, v0.8.0: `docs/superpowers/plans/2026-11-06-plan-slim-down.md`)
- Skills: `.claude/skills/` (`regen-api-docs` rebuilds the template's committed OpenAPI file, Postman collection and generated API types)
- Open work: `docs/TODO.md`
- History: `docs/PROGRESS.md` (newest first; entry format in spec section 14)
