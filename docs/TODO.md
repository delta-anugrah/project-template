# TODO

Open work only. Finished items move to `docs/PROGRESS.md`. Roadmap: `docs/superpowers/plans/2026-10-26-roadmap.md`.

## Now

- [ ] P3 Core, API, database (`v0.3.0`), including the `new-migration` and `remove-example` skills and the error log fields the `infra` Grafana alert reads
  - In progress on `feat/plan-3-core-api-db`: Tasks 1-12 and Task 13 steps 1-3 done; next Task 13 step 4: PR and tag v0.3.0 (owner go-ahead). Ledger: `.superpowers/sdd/2026-10-27-plan-3-core-api-db/progress.md` (git-ignored, local only).

## Next

- [ ] P4 Worker, web, e2e (`v0.4.0`), including the frontend error reporter with server-side source maps
- [ ] P3/P5: rate limit counts per client IP with Fastify `trustProxy` off; behind a reverse proxy all clients share one bucket (needs a `TRUST_PROXY` config key)
- [ ] P3/P5: `bash_guard` cannot see files a command reaches without naming them: `grep -r x .` (also reads `.env`) and `find . | xargs cat`; decide whether recursive grep without `--exclude=.env*` should ask
- [ ] P3/P5: more `bash_guard` reader gaps (`readonly_bash` denies them): a redirect before the command (`< .env cat`), `diff`, `cut`, `wc`, `paste`, `tr a b < .env`, `dd if=.env`, `git grep x -- .env`, `find -exec cat`, `mv .env n && cat n`; and `cat ".e"*` only asks (quoting hides the prefix) where `cat .e*` denies
- [ ] P3: known limit: Claude Code's `Glob` and `Grep` may reach dotfiles through a bare `*` or a Grep over the project root (depends on the tool's hidden-file and ignore rules); `file_guard` only judges the names it is given
- [ ] P3 (owner decision): `remove-example` leaves the template-owned `docs/CODING-STANDARD.md` and `.claude/rules/api.md` citing orders files, and `copier update` brings them back together with the skill itself and its lines in `CLAUDE.md` and `.claude/README.md`; decide an upstream fix (for example a copier answer that drops the example and its citations)
- [ ] Owner (unmet spec item): spec section 4 (line 88) says `file_guard` asks before Claude edits a template-owned file, but no hook reads `.template-owned`; implement it or change the spec
- [ ] Unplanned enforcers marked `(planned)` in the generated `docs/CODING-STANDARD.md`: SEC-3 raw-SQL lint ban, SEC-6 webhook example and tests, DATA-3 route policy requiring `Idempotency-Key`, DATA-4 float-money lint, EFF-1 N+1 integration test; assign each to a plan

## Later

- [ ] P5 Docker and supply chain (`v0.5.0`)
- [ ] P6 Release and deploy (`v0.6.0`), including the `release` skill and 🚀 DEPLOY notifications to `#<project>-deploy`
- [ ] Flaky test: `flow-guard` exited with git status 128 once in a test run; capture output next time
- [ ] Flaky test: prettier/eslint failed once in a test run and passed on rerun; capture output next time
- [ ] P7 GitHub setup, mirror, acceptance (`v0.9.0`)
- [ ] P8 Phase 2: DigitalOcean final check (`v1.0.0`)
