---
name: load-test
description: Guides adding k6 load tests for the api back into this project (a script per critical endpoint, a pinned k6 image, an on-demand make target). A guide, not a script. Use only when the owner asks for load tests.
disable-model-invocation: true
---

<!-- managed by project-template: change it upstream -->

# Load tests

This project ships without load tests. The template had k6 scripts up to the tag v0.7.0 and then removed them (slim-down, v0.8.0), because load tests only make sense once there is a server to aim them at. This skill keeps the rules and the setup steps so you can add them back later.

Nothing here runs by itself. Do the steps with the owner, and ask before the first run against any host.

## Reference code

The old code is in the project-template repo at the tag v0.7.0. The owner creates that tag; until it exists, the same code is on the template's main branch at commit 0ff2d66. Copy from these paths in that checkout:

```text
template/{% if 'api' in components %}tests{% endif %}/load/health.js
template/{% if 'api' in components %}tests{% endif %}/load/orders.js
template/{% if 'api' in components %}tests{% endif %}/load/shared.js
template/{% if 'api' in components %}tests{% endif %}/load/README.md
template/make/{% if 'api' in components %}api.mk{% endif %}
template/packages/tooling/eslint.mjs.jinja
```

The folder name is a Copier condition written out literally: in a project with the api it was the folder tests/load. In api.mk read the K6, LOAD_DIR and LOAD_SCRIPTS lines and the load target. In eslint.mjs.jinja read LOAD_FILES and the disableTypeChecked line.

## Rules

1. `BASE_URL` is required and there is no default host. A script throws without it, and the make target refuses to start. It counts only from the command line, so an exported shell value never picks the target by accident.
2. Never production. Aim at staging, or at a copy of the stack on your own machine (from inside the container that is `http://host.docker.internal:<port>`, not `localhost`).
3. Load tests run on demand and are never in CI, for example against staging before a big release.
4. The k6 image (grafana/k6) is pinned by an exact version and a digest, never `latest` and never a bare tag, like every other image in the make files. Renovate bumps it.
5. k6 runs in Docker, so the machine needs no k6 install.
6. Every script sets `thresholds` (error rate, 95th percentile latency), so k6 exits non-zero when one fails and the make target fails too.
7. Scripts read the host only from one `baseUrl()` helper and hold no URL of their own. `RATE` and `DURATION` override the defaults.
8. The api limits requests per client IP. Keep the default rates under the limit: from one machine a higher rate measures the limiter, not the api.
9. A script that writes data (the orders one creates rows) goes only at a database whose data you can throw away. Dev session headers work only where `AUTH_DEV_SESSIONS=true` (local and test); for staging send real auth, for example a token read from `__ENV`.

## Setup steps

1. Create a branch off dev and read the reference code at v0.7.0.
2. Copy health.js and shared.js into a tests/load folder, and orders.js only while the example module exists. Add one script per critical endpoint of your own: copy health.js and keep `thresholds`.
3. Add the K6, LOAD_DIR and LOAD_SCRIPTS lines and the load target to `make/api.mk`, with `BASE_URL` taken from the command line only. Bump the pinned k6 version and digest first, and check anything unsure with Context7 instead of guessing.
4. Add LOAD_FILES and the disableTypeChecked line to `packages/tooling/eslint.mjs`, because k6 runs the scripts in its own runtime, outside every tsconfig.
5. Add tests for the make target (it refuses without `BASE_URL`, it runs the pinned image) and for the thresholds, next to the existing ones.
6. Update the docs the change touches: README, `docs/api.md`, `docs/DOCS-MAP.md` (a row for the load folder), `CLAUDE.md`, and the remove-example skill if you copied orders.js.
7. Run `make check`, open the pull request with the `pre-pr` skill, and ask the owner before pushing.
