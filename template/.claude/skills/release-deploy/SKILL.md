---
name: release-deploy
description: Guides adding release and deploy to this project (branch flow, approvals, images in a registry, version tags, release notes, the image scan). A guide, not a script. Use only when the owner asks to set up release or deploy.
disable-model-invocation: true
---

<!-- managed by project-template: change it upstream -->

# Release and deploy

This project ships without release or deploy machinery. The template had it up to the tag v0.7.0 and then removed it (slim-down, v0.8.0), because that code ages fast and most projects do not need it on day one. This skill keeps the rules and the setup steps so you can add it back later. The long-term form is an opt-in Copier question, planned for when the server deploy (phase 2) starts.

Nothing here runs by itself. Do the steps with the owner, one at a time, and ask before any push, tag or change to a repository setting.

## Reference code

The old code is in the project-template repo at the tag v0.7.0. The owner creates that tag; until it exists, the same code is on the template's main branch at commit 0ff2d66. Copy from these paths in that checkout:

```text
template/.github/workflows/release.yml.jinja
template/.github/workflows/promote.yml.jinja
template/.github/workflows/backmerge.yml
template/.github/workflows/_image.yml.jinja
template/.github/workflows/ghcr-cleanup.yml.jinja
template/.github/workflows/eol.yml
template/.github/workflows/template-update.yml
template/scripts/
template/make/release.mk.jinja
template/cliff.toml.jinja
template/.claude/agents/release-gate.md
template/.claude/skills/release/SKILL.md
```

The template-update workflow was removed too: it ran weekly and opened a pull request with the newest template, using the optional secret TEMPLATE_READ_TOKEN to read the template repo. The `make template-update` target stays and does the same by hand.

In the scripts folder of that checkout the release scripts are deploy-staging, deploy-production, retag-images, staging-digests, collect-image-digests, github-release, release-notes, release-plan, next-version, move-branch, workflow-run, ci-status, approvals-check, template-version, ghcr-cleanup, check-eol, cli-tools, backmerge-needed.sh, flow-guard.sh and check-grype-ignores. Their tests sit next to them.

## Rules

1. The flow is dev, then staging, then main. Feature branches go into dev by pull request. Only the release commands move staging and main (plus hotfix pull requests into main).
2. Before a ref moves: the move is a fast-forward, CI is green on that exact commit, and every commit in the range came through a pull request with the required approvals from people other than its author (bots never count). With zero required approvals the release is labelled unreviewed.
3. Conventional Commits decide the next version (semver). A commit that is not a Conventional Commit fails the release.
4. Release notes come from git-cliff over the commits since the previous tag, grouped as Breaking changes, Features, Fixes, Security, Performance and Other, each line linking its pull request. They go into the annotated tag and the GitHub Release, with upgrade notes (env vars added or removed, migrations added).
5. Images are built once into the registry (GHCR) and pinned by digest, never by tag. Staging builds them, production retags the same digest as the version tag without a rebuild.
6. Every image carries an SBOM and max-mode provenance from BuildKit. No keyless signing, because it publishes the private repo identity to a public log.
7. Every image is scanned by digest with Grype before it is promoted. Ignores expire (see Grype below).
8. A hotfix is cut from main as a hotfix branch with a pull request into main. A workflow then opens a back-merge pull request from main into dev, the only pull request allowed to merge with a merge commit. The next normal release refuses to run until main is part of staging.
9. A scheduled workflow checks end of life for Node.js, PostgreSQL and the base OS every month and opens one issue per product that is past end of life or within 90 days of it.
10. A scheduled workflow prunes old registry images: it keeps every version tag and the newest 20 commit-tagged images per target, and only prints its plan until the owner turns deletion on.
11. Branch moves, tags and releases use a GitHub App token, not the default workflow token (which cannot move a branch onto commits that change workflows and starts no workflows). Its repository secrets are RENOVATE_APP_ID and RENOVATE_APP_PRIVATE_KEY, and they are for the branch-move and tag workflows only: Renovate itself runs as the hosted GitHub App and needs no secret from this repo. Deploy workflows fail without the secrets; the optional ones skip with a notice.
12. Workflow policy still holds: top-level `permissions: {}`, a timeout on every job, `persist-credentials: false`, no `pull_request_target`, actions pinned to a commit SHA.

## Questions to ask

Ask the owner, in plain words, and write the answers into docs/TODO.md if any is unknown:

1. Where will it run: DigitalOcean droplet, AWS EC2, Google Compute Engine, or not decided yet?
2. What are the staging and production domains (empty means decide later)?
3. Which GitHub plan is the repository on (free, pro, team, enterprise), and how many approvals must a pull request have (0 on the free plan, 1 on paid plans by default)?
4. Should deploys notify a Discord webhook?
5. Who are the maintainers who may bypass the rulesets and own the release files?

## Setup steps

1. Create a branch off dev and read the reference code at v0.7.0 for the part you need. Copy only what the answers above call for.
2. Copy the workflows, the release scripts with their tests, the make file for release, the git-cliff config and, if wanted, the release skill and the release-gate agent. Put the make file in the make folder so it is included automatically.
3. Restore the edits the slim-down made to files that stayed (a new file is not enough). Diff each one against v0.7.0: the `workflow_call` trigger and the optional `sha` input in the e2e.yml workflow; the `flow-guard` job in the pr-lint.yml workflow; the deploy rule in `.claude/hooks/bash_guard.py` (and its tests); the deploy asks in `.claude/settings.json`; the customManager in `.github/renovate.json` for the self-hosted workflow; and the make/release.mk include in the `Makefile`.
4. Bring the Grype pieces back too (see Grype below), because the image workflow calls the ignore check and the scan.
5. Adapt versions. The pinned versions (actions, container images, tools) are old by now: let Renovate bump them, and check anything unsure with Context7 instead of guessing. Keep every pin exact, with the digest.
6. Add each copied file to .template-owned only if the project wants `copier update` to keep updating it. A file the project edits itself stays out of that list.
7. Add render or unit tests for what you copied, next to the existing ones (every template-style change ships with a test).
8. Create the GitHub App, install it on the repository and set its secrets. Set the required-approvals value and the branch rules from the answers above.
9. Update the docs the change touches in the same pull request: README, CONTRIBUTING, docs/security.md, docs/DOCS-MAP.md, CLAUDE.md, .claude/README.md and the settings and guard rules for the new commands.
10. Run `make check` and `make ci`, open the pull request with the `pre-pr` skill, and ask the owner before pushing. Try staging first; the first production release is the owner's call.

## Grype

Grype is the image vulnerability scanner. The template removed it together with the registry workflows, because without a registry nothing is promoted. Bring it back with the release flow.

The slim-down deleted these files, so read them at v0.7.0 (same checkout as the reference code above):

```text
template/.grype.yaml
template/scripts/check-grype-ignores.mjs
template/scripts/check-grype-ignores.test.ts
template/make/supply-chain.mk   (the GRYPE pin and the scan-image target)
template/make/docker.mk.jinja   (the scan target, which runs scan-image over every built image)
```

The project owned .grype.yaml (copier.yml listed it under skip-if-exists), so do the same when you bring it back. The scan-image and scan targets, the ignore check in `make check` and the docs/security.md section on expiring ignores went with them. Meanwhile dependency findings keep an expiring path: an owner-approved `[[IgnoredVulns]]` entry with `ignoreUntil` in `.config/osv-scanner.toml`.

1. Pin the Grype image in a make file, with its digest. Add a scan target for one image and one that scans every image the build target tagged.
2. The gate fails on a high or critical finding that has a fix (only-fixed, fail-on high). A finding without a fix does not fail it.
3. In the image workflow, scan the pushed digest, not a tag, and push the image before its scan. Registry login for a private image goes in through the GRYPE_REGISTRY_AUTH_* environment variables, never on a command line.
4. Ignores live in the Grype config file, owned by the project. Each needs `reason: "expires=YYYY-MM-DD; owner=@handle; why=<text>"`, and a check fails once the date has passed (UTC; the day itself still passes).
5. Fix the image first, for example with a newer base digest. An ignore needs the owner's approval, an expiry no later than the fix deadline (critical 48h, high 7d, medium 30d), and gets deleted in the same pull request as the fix.
6. Add the ignore check to `make check`, and document the flow in docs/security.md.
