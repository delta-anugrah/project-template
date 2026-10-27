# Progress

Newest first. Each entry starts with `## YYYY-MM-DD · area · title (PR #n / tag)`, then Result / Tests / Needed from dev / Next, plus Decisions when one was made.

## 2026-10-27 · release · v0.1.0 tagged (tag v0.1.0)

**1. Result**
- Plan 1 Foundation released as `v0.1.0` on `main` (399b90e), after PR #1, #2 and #3.
- Copy pushed to the private personal repo `marcoabelz/project-template` (main + tag).
- Local folder moved to `~/Desktop/project-template`.
- Docs: `docs/TODO.md` (P1 done), roadmap and plan 1 path.

**2. Tests**
| Check | Result |
| --- | --- |
| Template CI on PR #3 (unit + 4 integration jobs) | pass |
| Owner ran `new-project` in quick mode end to end | pass: project created, hooks passed on first commit |
| `make test` after the folder move | pass: 93 |

**3. Needed from dev**
- Nothing.

**4. Next**
- Plan 2: Claude layer (`v0.2.0`).

## 2026-10-27 · foundation · Quick setup, friendlier questions, `make configure` (branch feat/quick-setup)

**1. Result**
- `new-project` asks the setup mode first: quick (Enter) asks owner, repo and what you are building (plus a short project name when the repo name cannot be one), then uses defaults and prints them; advanced lets Copier ask everything.
- Owner defaults to the gh login and must exist on GitHub; repo defaults to the folder name; invalid input is asked again.
- Questions reworded ("What are you building?", approvals as a number); every help line says what Enter gives.
- Domains and deploy target can be decided later (`deploy_target: later`); generated `make configure` re-asks with current answers; `make doctor` reminds while deploy is not configured.
- README install line no longer runs an error body.
- Docs: `README.md`, `CHANGELOG.md`, spec questions section, roadmap plan 6 (`server-setup` skill), generated README and CONTRIBUTING.

**2. Tests**
| Check | Result |
| --- | --- |
| `make lint` | pass |
| `make test` | pass: 88 |
| `make test-integration` (Node 26.12.1) | pass: 13 |
| `new-project` quick mode end to end against the local template, then `make setup` and `make check` in the result | pass |

**3. Needed from you**
- [ ] Review the branch, then give the go-ahead to push and open the PR.

**4. Next**
- Open the PR, then tag `v0.1.0`.

## 2026-10-27 · foundation · Plan 1 merged, `new-project` shortcut and Node 26 (PR #1, branch feat/new-project-cli)

**1. Result**
- Plan 1 merged to `main` via PR #1.
- `new-project <name>` shortcut: `scripts/install-cli.sh` writes a shim to `~/.local/bin`; the repository name defaults to the folder name.
- Node bumped to 26.12.1 (`node_version`, `.nvmrc`, `@types/node` 26.6.5).
- Docs: `README.md` (install once, create a project), `CHANGELOG.md` v0.1.0, `docs/TODO.md`, roadmap note removed.

**2. Tests**
| Check | Result |
| --- | --- |
| `make lint` | pass |
| `make test` | pass: 64 |
| `make test-integration` (Node 26.12.1) | pass: 13 |
| PR #1 CI | unit + 4 integration jobs green |

**3. Needed from you**
- [ ] Approve the PR, then give the go-ahead to tag `v0.1.0`.

**4. Next**
- Tag `v0.1.0`, push the personal mirror.
- Plan 2: Claude layer.

## 2026-10-26 · foundation · Plan 1 tasks 2-9 and final-review fixes (branch feat/plan-1-foundation, not yet pushed)

**1. Result**
- Answer sets, update test, and the `new-project` wrapper with GitHub plan detection.
- Generated baseline, Makefile with `doctor`, git hooks (secrets, lint, commit format, attribution), docs skeleton with rule IDs, and the doc-links, comment and docs-impact checks.
- Generated CI: `_verify.yml`, `ci.yml`, `pr-lint.yml` (check-pr, docs-impact and flow-guard), workflow policy check; template CI with the integration matrix.
- Review fixes: flow-guard re-runs on retarget, check-pr rejects an unedited template and long titles, workflow check needs `permissions: {}` and cancel-in-progress, gitleaks allows only placeholders in `.env.example`, safer `make render` and doctor.
- Docs: `CHANGELOG.md`, `docs/TODO.md`, this file, `CLAUDE.md`, `template/CONTRIBUTING.md`, `template/docs/CODING-STANDARD.md`.

**2. Tests**
| Check | Result |
| --- | --- |
| `make lint` | pass |
| `make test` | pass: 52 |
| `make test-integration` | pass: 13 |

**3. Needed from you**
- [ ] Go-ahead to publish and tag `v0.1.0` (plan 1, task 10).

**4. Next**
- Task 10: publish and tag, after the go-ahead.
- Plan 2: Claude layer.

## 2026-10-26 · foundation · Template repo bootstrap and render harness (plan 1, task 1)

**1. Result**
- Copier template skeleton: `copier.yml`, `template/README.md.jinja`, answers file template.
- pytest `render` fixture, Makefile targets, uv tooling with pinned dev deps.
- Docs: `CLAUDE.md`, `AGENTS.md`, `README.md`, `CHANGELOG.md`, `docs/TODO.md`, this file.

**2. Tests**
| Check | Result |
| --- | --- |
| `make test` | pass: 1 |
| `make lint` | pass |

**3. Needed from you**
- Nothing.

**4. Next**
- Task 2: answer sets and the update test.
