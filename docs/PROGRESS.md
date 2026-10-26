# Progress

Newest first. Each entry starts with `## YYYY-MM-DD · area · title (PR #n / tag)`, then Result / Tests / Needed from dev / Next, plus Decisions when one was made.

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
