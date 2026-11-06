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

- `make ci` needs Docker. If Docker is not running, run `make check` instead and list `make audit` as NOT RUN with that reason. Without Docker `make check` also skips actionlint and zizmor (it prints a notice and still passes), so list those as NOT RUN too.
- `make secrets-scan` (CI runs it before `make ci`; it scans the whole history up to HEAD unless `BASE_SHA` is set) runs outside `make ci`; list it as NOT RUN unless you ran it.
- `make check-renovate` is not part of `make ci` (its image is over 1 GB). Run it only when `renovate.json` changed, and list it as NOT RUN then if Docker is not running.
- If a check fails, fix the cause and rerun from the failed step. Never disable a test, add a lint ignore or loosen a type to get green.
- A test that already failed before your change: prove it on a clean checkout (for example a scratch `git worktree`), then tell the user. Never use plain `git stash`: it is shared by every worktree and session.

## Report

Two lists. One line per check, with exact numbers from the output.

```markdown
RAN

- `make check`: pass, 42 tests

NOT RUN

- `make check-workflows` (actionlint and zizmor only): Docker is not running
- `make audit`: Docker is not running
```

A check that was not run is never reported as passing.
