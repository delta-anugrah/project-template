# TODO

Open work only. Finished items move to `docs/PROGRESS.md`. Roadmap: `docs/superpowers/plans/2026-10-26-roadmap.md`.

## Now

- [ ] P3 Core, API, database (`v0.3.0`), including the `new-migration` and `remove-example` skills and the error log fields the `infra` Grafana alert reads
  - In progress on `feat/plan-3-core-api-db`: Tasks 1-10 done and reviewed (up to 5130bcd); Task 11 committed (up to 7635a8a), in review; next Task 12. Ledger: `.superpowers/sdd/2026-10-27-plan-3-core-api-db/progress.md` (git-ignored, local only).
  - Task 12 also takes the security-review guard findings: Grep/Glob in the `file_guard` matcher (`tool_input.path`), secret-name check for paths outside the project, wildcard reader args.

## Next

- [ ] P3/P5: rate limit counts per client IP with Fastify `trustProxy` off; behind a reverse proxy all clients share one bucket (needs a `TRUST_PROXY` config key)
- [ ] P3: `bash_guard` and `readonly_bash` do not see through shell globs or `$` expansion (`cat .e*` can reach `.env`); ask or deny reader args with `*?[$`
- [ ] P4 Worker, web, e2e (`v0.4.0`), including the frontend error reporter with server-side source maps

## Later

- [ ] P5 Docker and supply chain (`v0.5.0`)
- [ ] P6 Release and deploy (`v0.6.0`), including the `release` skill and 🚀 DEPLOY notifications to `#<project>-deploy`
- [ ] Flaky test: `flow-guard` exited with git status 128 once in a test run; capture output next time
- [ ] Flaky test: prettier/eslint failed once in a test run and passed on rerun; capture output next time
- [ ] P7 GitHub setup, mirror, acceptance (`v0.9.0`)
- [ ] P8 Phase 2: DigitalOcean final check (`v1.0.0`)
