---
name: release
description: Cuts a production release (staging to the version tag, GitHub Release and release images) with the docs-sync and release-gate checks first. Use only when the owner asks to release to production.
disable-model-invocation: true
---

<!-- managed by project-template: change it upstream -->

# Release to production

Production only. Staging needs no gate: the owner runs `make deploy-staging` (or asks for it) before this skill starts. Nothing here pushes, tags or moves a branch by hand: the deploy command in step 7 does all of it through the release workflow.

1. Start from a clean tree on `dev`: `git status --short` must print nothing and `git branch --show-current` must print `dev`. Then run `git fetch origin --tags`.
2. Run the `docs-sync` agent. Keep its whole output: the gate in step 4 cannot start it, and it answers NO-GO without it.
3. Run `make release-notes`. It previews what the production release would cover now, in its release mode (a hotfix covers the latest release tag to the `main` HEAD), with the suggested version (and writes the notes into the git-ignored .release folder). If it fails (a commit that is not a Conventional Commit, empty notes, no `staging` branch), stop and show the error: the owner fixes it or runs `make deploy-staging`. Ask the owner for the version if they have a different one, and run `make release-notes V=<x.y.z>` again.
4. Run the `release-gate` agent and pass it all three: the version, the whole `docs-sync` output and the release notes.
5. NO-GO: stop. Show the blockers and what is Unknown. Do not run any deploy command. Fix the blockers with the owner and start again from step 2 if a doc or the notes changed.
6. GO: show the owner the version, the notes and everything under Unknown, and ask: "Release v<x.y.z> to production?". Go on only after a clear yes.
7. Run `make deploy-production V=<x.y.z>`. With `V=` it asks nothing (the owner's yes in step 6 is the only confirmation): it refuses when there is nothing to release, dispatches the release workflow and watches the run. If the run fails, show the failing step and stop: never start it again before the cause is known (a re-run is safe, but a guess is not).
8. When it succeeds, check that the tag and the GitHub Release exist: `gh release view v<x.y.z>`.
9. End with the final report from `CLAUDE.md`. Add the `docs/PROGRESS.md` entry on a `chore/release-v<x.y.z>` branch off `dev` and open the PR with the `pre-pr` skill; ask the owner before pushing.
