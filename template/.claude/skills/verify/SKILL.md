---
name: verify
description: Runs the project checks and reports what ran and what did not. Use before saying a change is finished, before a commit or PR, or when asked whether lint, types and tests still pass. Argument quick runs make check; full runs make ci and the qa-runner agent.
argument-hint: "[quick|full]"
---

<!-- managed by project-template: change it upstream -->

# Verify

Run from the repo root and read the output before claiming anything.

| Mode              | Steps                                                                           |
| ----------------- | ------------------------------------------------------------------------------- |
| `quick` (default) | `make check`                                                                    |
| `full`            | `make ci`, then dispatch the `qa-runner` agent and pass it the `make ci` result |

- `make ci` needs Docker. If Docker is not running, run `make check` instead and list `make check-renovate` and `make audit` as NOT RUN with that reason. Without Docker `make check` also skips actionlint and zizmor (it prints a notice and still passes), so list those as NOT RUN too.
- `make secrets-scan RANGE=<a>..<b>` (CI runs it before `make ci`) and `make scan` (Grype over the local images) run outside `make ci`; list them as NOT RUN unless you ran them.
- If a check fails, fix the cause and rerun from the failed step. Never disable a test, add a lint ignore or loosen a type to get green.
- A test that already failed before your change: prove it on a clean checkout (for example a scratch `git worktree`), then tell the user. Never use plain `git stash`: it is shared by every worktree and session.

## Report

Two lists. One line per check, with exact numbers from the output.

```markdown
RAN

- `make check`: pass, 42 tests

NOT RUN

- `make check-workflows` (actionlint and zizmor only): Docker is not running
- `make check-renovate`: Docker is not running
- `make audit`: Docker is not running
```

A check that was not run is never reported as passing.
