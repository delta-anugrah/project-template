# TODO

Open work only. Finished items move to `docs/PROGRESS.md`. Roadmap: `docs/superpowers/plans/2026-10-26-roadmap.md`.

## Now

- [ ] P3 Core, API, database (`v0.3.0`), including the `new-migration` and `remove-example` skills and the error log fields the `infra` Grafana alert reads
  - In progress on `feat/plan-3-core-api-db`: Tasks 1-11 done and reviewed (up to 511d61e); next Task 12. Ledger: `.superpowers/sdd/2026-10-27-plan-3-core-api-db/progress.md` (git-ignored, local only).

## Next

- [ ] P3/P5: rate limit counts per client IP with Fastify `trustProxy` off; behind a reverse proxy all clients share one bucket (needs a `TRUST_PROXY` config key)
- [ ] P3/P5: `bash_guard` cannot see files a command reaches without naming them: `grep -r x .` (also reads `.env`) and `find . | xargs cat`; decide whether recursive grep without `--exclude=.env*` should ask
- [ ] P3/P5: more `bash_guard` reader gaps (`readonly_bash` denies them): a redirect before the command (`< .env cat`), `diff`, `cut`, `wc`, `paste`, `tr a b < .env`, `dd if=.env`, `git grep x -- .env`, `find -exec cat`, `mv .env n && cat n`; and `cat ".e"*` only asks (quoting hides the prefix) where `cat .e*` denies
- [ ] P3: known limit: Claude Code's `Glob` and `Grep` may reach dotfiles through a bare `*` or a Grep over the project root (depends on the tool's hidden-file and ignore rules); `file_guard` only judges the names it is given
- [ ] P3 (owner decision): `remove-example` leaves the template-owned `docs/CODING-STANDARD.md` and `.claude/rules/api.md` citing orders files, and `copier update` brings them back; decide an upstream fix (for example a copier answer that drops the example citations)
- [ ] P4 Worker, web, e2e (`v0.4.0`), including the frontend error reporter with server-side source maps

## Later

- [ ] P5 Docker and supply chain (`v0.5.0`)
- [ ] P6 Release and deploy (`v0.6.0`), including the `release` skill and 🚀 DEPLOY notifications to `#<project>-deploy`
- [ ] Flaky test: `flow-guard` exited with git status 128 once in a test run; capture output next time
- [ ] Flaky test: prettier/eslint failed once in a test run and passed on rerun; capture output next time
- [ ] P7 GitHub setup, mirror, acceptance (`v0.9.0`)
- [ ] P8 Phase 2: DigitalOcean final check (`v1.0.0`)
