---
name: remove-example
description: Removes the orders example module (code, contract, table, API docs, Postman requests) once the project has its own modules. Use only when the owner asks to remove the example.
disable-model-invocation: true
---

<!-- managed by project-template: change it upstream -->

# Remove the example module

The orders module shows every API pattern on one table. Remove it once a real module of yours covers the same ground, so the docs keep a working reference.

1. Start from a clean branch off `dev`: `git status --short` must be empty. Create a branch named chore/remove-example.
2. Delete the code and the contract:
   - the whole `apps/api/src/modules/orders/` folder (routes, controller, service, repository, constants, the service unit test and the three `*.int.test.ts` files)
   - `packages/contracts/src/orders.ts`
   - the k6 script `tests/load/orders.js`, and its two lines in `tests/load/README.md`: the `SCRIPT=orders` example command and the bullet about the orders script
   - e2e/orders.spec.ts (only when the project has the web app; it posts and reads orders through the api; not in backticks because api-only projects have no e2e folder and the doc check reads backticked paths)
3. Remove what pointed at them:
   - `apps/api/src/app.ts`: the `ordersRoutes` import and its call.
   - `packages/contracts/src/index.ts`: the export lines that import from the orders file.
   - `apps/api/src/openapi-document.test.ts`: the orders paths and the create test; assert on one of your own routes instead.
   - `postman/environments/local.yaml`: set `devPermissions` to your own permissions.
4. Drop the table with a new migration. Never delete or edit `db/migrations/20261028000000_orders.sql`: it is applied, and every database that ran it would drift (DATA-7). Run `make db-new-migration NAME=drop_orders` and write `DROP TABLE orders;` under `-- migrate:up`. On a deployed database this deletes the rows: check with the owner that none are needed. Then run `make db-migrate` and `make db-types` (it rewrites `packages/core/src/db/schema.gen.ts` without the table).
5. Run `make api-docs`. It regenerates `packages/contracts/openapi.json`, the Postman collection under `postman/collections/` and `packages/contracts/src/api-types.gen.ts`, which drops the orders folder and types.
6. Update the docs:
   - `docs/api.md`: the "Example module: orders" section, the module row in the layout table and the other orders mentions (dev permissions, tests).
   - `README.md` and `db/README.md`: the sentences about the example module and the orders table, and the `orders` script named in the README's `make load` sentence.
   - `docs/DOCS-MAP.md`: remove any row you added for the orders module (the api rows stay).
   - `docs/CODING-STANDARD.md` and `.claude/rules/api.md` cite orders files as evidence and as the module to copy. They are template-owned: point the citations at your own module and note the change in `docs/TODO.md` so the next template update does not bring them back unnoticed.
7. Delete this skill (`.claude/skills/remove-example/`), its line in `CLAUDE.md` section 7 and its line in `.claude/README.md`, since it cites files that no longer exist. All three are template-owned, so the next template update brings them back: note that in `docs/TODO.md`.
8. `git grep -n -i orders` must show only the two migrations, `db/schema.sql`, the sample names in template-owned tests and comments (`apps/api/src/auth/auth.test.ts`, `apps/api/src/auth/policy.ts`, `packages/core/src/logger/logger.test.ts`, `packages/tooling/eslint.test.mjs`, `scripts/check-pr.test.ts`, `scripts/gen-postman.mjs`, `scripts/gen-postman.test.ts`, `make/db.mk`, the `make load` example in `make/api.mk`) and lines you chose to keep.
9. Commit, then run `make check` and `make test-integration` (needs Docker) and fix what breaks. Run `make db-check` after the commit too.
