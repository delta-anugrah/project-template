# TODO

Open work only. Finished items move to `docs/PROGRESS.md`. Roadmap: `docs/superpowers/plans/2026-10-26-roadmap.md`.

## Now

- [ ] Spec PR: align section 16 (Monitoring) with `infra` MON-1 to MON-5: UptimeRobot, healthchecks.io, Grafana Cloud through Alloy; Sentry optional, off by default
- [ ] P3 Core, API, database (`v0.3.0`), including the `new-migration` and `remove-example` skills and the error log fields the `infra` Grafana alert reads

## Next

- [ ] P3: `bash_guard` and `readonly_bash` do not see through shell globs or `$` expansion (`cat .e*` can reach `.env`); ask or deny reader args with `*?[$`
- [ ] P4 Worker, web, e2e (`v0.4.0`), including the frontend error reporter with server-side source maps

## Later

- [ ] P5 Docker and supply chain (`v0.5.0`)
- [ ] P6 Release and deploy (`v0.6.0`), including the `release` skill and 🚀 DEPLOY notifications to `#<project>-deploy`
- [ ] Flaky test: `flow-guard` exited with git status 128 once in a test run; capture output next time
- [ ] Flaky test: prettier/eslint failed once in a test run and passed on rerun; capture output next time
- [ ] P7 GitHub setup, mirror, acceptance (`v0.9.0`)
- [ ] P8 Phase 2: DigitalOcean final check (`v1.0.0`)
