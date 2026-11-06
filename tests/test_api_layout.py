import json
import re

import conftest
from conftest import make

HEADER = "// managed by project-template: change it upstream"
EXACT = re.compile(r"^\d+\.\d+\.\d+$")
ORDERS = "apps/api/src/modules/orders"
ORDERS_FILES = (
    "orders.routes.ts",
    "orders.controller.ts",
    "orders.service.ts",
    "orders.repository.ts",
    "orders.constants.ts",
    "orders.service.test.ts",
    "orders.int.test.ts",
    "orders.concurrency.int.test.ts",
    "orders.idor.int.test.ts",
)
ORDERS_MIGRATION = "db/migrations/20261028000000_orders.sql"
SOFT_DELETE_MIGRATION = "db/migrations/20261105000002_orders_soft_delete.sql"
API_PATHS = (
    "apps/api/package.json",
    "apps/api/tsconfig.json",
    "apps/api/src/main.ts",
    "apps/api/src/app.ts",
    "apps/api/src/auth/session.ts",
    "apps/api/src/auth/policy.ts",
    "apps/api/src/auth/permit.ts",
    "apps/api/src/auth/tenant.ts",
    "apps/api/src/auth/auth.test.ts",
    "apps/api/src/route-allowlist.ts",
    "apps/api/src/route-coverage.int.test.ts",
    "apps/api/src/plugins/request-id.ts",
    "apps/api/src/plugins/errors.ts",
    "apps/api/src/plugins/security.ts",
    "apps/api/src/plugins/shutdown.ts",
    "apps/api/src/health/health.routes.ts",
    "apps/api/src/testing/error-leak.routes.ts",
    "apps/api/src/testing/test-app.ts",
    "apps/api/src/app.int.test.ts",
    "apps/api/src/error-leak.int.test.ts",
    "apps/api/src/pagination.ts",
    "apps/api/src/pagination.test.ts",
    *(f"{ORDERS}/{name}" for name in ORDERS_FILES),
    ORDERS_MIGRATION,
    "packages/contracts/package.json",
    "packages/contracts/tsconfig.json",
    "packages/contracts/src/errors.ts",
    "packages/contracts/src/health.ts",
    "packages/contracts/src/orders.ts",
    "packages/contracts/src/index.ts",
    "make/api.mk",
    "docs/api.md",
)
TEMPLATE_OWNED_API = (
    "apps/api/src/plugins/**",
    "apps/api/src/health/**",
    "apps/api/src/testing/**",
    "apps/api/src/pagination.ts",
    "apps/api/src/listen-host.ts",
    "apps/api/src/listen-host.test.ts",
    "apps/api/src/openapi-document.ts",
    "apps/api/src/auth/policy.ts",
    "apps/api/src/auth/permit.ts",
    "apps/api/src/auth/tenant.ts",
    "apps/api/src/route-coverage.int.test.ts",
)
PROJECT_OWNED_API = (
    "apps/api/src/auth/session.ts",
    "apps/api/src/route-allowlist.ts",
    *(f"{ORDERS}/{name}" for name in ORDERS_FILES),
)


def test_api_files_only_with_api(render):
    web = render(answers_set="web-only")
    for path in API_PATHS:
        assert not (web / path).exists(), path
    assert not (web / "apps/api").exists()
    assert not (web / "packages/contracts").exists()


def test_api_files_render_with_api(render):
    project = render(answers_set="api-only")
    for path in API_PATHS:
        assert (project / path).exists(), path


def test_api_packages_pin_exact_versions(render):
    project = render(answers_set="full")
    for path in ("apps/api/package.json", "packages/contracts/package.json"):
        package = json.loads((project / path).read_text())
        deps = {**package.get("dependencies", {}), **package.get("devDependencies", {})}
        for name, version in deps.items():
            if name.startswith("@demo-shop/"):
                assert version == "workspace:*", name
            else:
                assert EXACT.match(version), f"{path}: {name}@{version}"
    api = json.loads((project / "apps/api/package.json").read_text())
    assert api["name"] == "@demo-shop/api"
    for dep in ("fastify", "fastify-type-provider-zod", "@fastify/helmet"):
        assert dep in api["dependencies"], dep
    assert api["scripts"]["start"] == "node --enable-source-maps dist/main.js"


def test_api_sources_import_core_by_project_scope(render):
    project = render(answers_set="full")
    app = (project / "apps/api/src/app.ts").read_text()
    assert '"@demo-shop/core"' in app
    assert "listen(" not in app and "process.env" not in app
    main = (project / "apps/api/src/main.ts").read_text()
    assert "loadProcessConfig()" in main and "process.env" not in main
    assert "onPoolError" in main and ".listen(" in main


def test_core_never_imports_fastify(render):
    core = render(answers_set="full") / "packages/core/src"
    for path in core.rglob("*.ts"):
        assert "fastify" not in path.read_text(), path


def test_template_owned_api_files_have_the_header(render):
    project = render(answers_set="full")
    owned = (project / ".template-owned").read_text().splitlines()
    for glob in TEMPLATE_OWNED_API:
        assert glob in owned, glob
        for path in project.glob(glob):
            if path.is_file():
                assert path.read_text().startswith(HEADER), path
    for path in PROJECT_OWNED_API:
        assert path not in owned, path
        assert not (project / path).read_text().startswith(HEADER), path


def test_test_routes_register_only_in_test_env(render):
    project = render(answers_set="full")
    app = (project / "apps/api/src/app.ts").read_text()
    assert 'config.APP_ENV === "test"' in app
    routes = (project / "apps/api/src/testing/error-leak.routes.ts").read_text()
    for route in ("/__test/throw", "/__test/db-error", "/__test/echo"):
        assert f'"{route}"' in routes, route


def test_routes_declare_a_policy_or_an_allowlist_reason(render):
    src = render(answers_set="full") / "apps/api/src"
    app = (src / "app.ts").read_text()
    assert app.index("registerRoutePolicies(") < app.index("registerSecurity(")
    assert "ROUTE_ALLOWLIST" in app
    health = (src / "health/health.routes.ts").read_text()
    assert 'kind: "public"' in health and "rateLimit: false" not in health
    allowlist = (src / "route-allowlist.ts").read_text()
    for route in ("/__test/throw", "/__test/db-error", "/__test/echo"):
        assert f'url: "{route}"' in allowlist, route
    assert '"test-only, registered when APP_ENV=test"' in allowlist
    policy = (src / "auth/policy.ts").read_text()
    assert "export type Permission = `${string}:${string}`;" in policy
    assert 'addHook("onRoute"' in policy


def test_api_listens_on_the_configured_host(render):
    main = (render(answers_set="api-only") / "apps/api/src/main.ts").read_text()
    assert "host: listenHost(config)" in main
    assert "0.0.0.0" not in main and "127.0.0.1" not in main


def test_dev_sessions_are_wired_only_behind_the_flag(tmp_path):
    full = conftest.render_project(tmp_path / "full", answers_set="full")
    main = (full / "apps/api/src/main.ts").read_text()
    assert (
        "config.AUTH_DEV_SESSIONS\n  ? firstOf(devSessionResolver(), cookieSessions)"
        in main
    )
    api_only = conftest.render_project(tmp_path / "api-only", answers_set="api-only")
    main = (api_only / "apps/api/src/main.ts").read_text()
    assert "config.AUTH_DEV_SESSIONS ? devSessionResolver() : anonymous" in main


def test_layering_lint_targets_modules(render):
    eslint = (
        render(answers_set="web-only") / "packages/tooling/eslint.mjs"
    ).read_text()
    assert '"apps/*/src/modules/**/*.ts"' in eslint
    assert "no-restricted-imports" in eslint


def test_typecheck_and_vitest_include_api(render):
    full = render(answers_set="full")
    refs = json.loads((full / "tsconfig.json").read_text())["references"]
    paths = [ref["path"] for ref in refs]
    assert "./apps/api" in paths and "./packages/contracts" in paths
    vitest = (full / "vitest.config.ts").read_text()
    assert 'integrationProject("api", "apps/api")' in vitest
    assert 'unitProject("contracts", "packages/contracts")' in vitest


def test_web_only_typecheck_and_vitest_skip_api(render):
    web = render(answers_set="web-only")
    web_refs = json.loads((web / "tsconfig.json").read_text())["references"]
    assert [ref["path"] for ref in web_refs] == ["./packages/core"]
    assert "apps/api" not in (web / "vitest.config.ts").read_text()


def test_dev_target_starts_db_then_api_in_watch_mode(render):
    project = render(answers_set="full")
    mk = (project / "make/api.mk").read_text()
    assert mk.startswith("# managed by project-template: change it upstream")
    assert re.search(
        r"^\.PHONY: api-dev api-docs check-api-docs$",
        mk,
        re.MULTILINE,
    )
    assert re.search(r"^api-dev: db-up ## ", mk, re.MULTILINE)
    assert "DEV_TARGETS += api-dev" in mk
    help_text = make(project, "help").stdout
    assert "dev\t" in help_text and "api-dev\t" in help_text
    api = json.loads((project / "apps/api/package.json").read_text())
    assert api["scripts"]["dev"].startswith("tsx watch ")
    assert "tsx" in api["devDependencies"]


def test_api_docs_are_mapped(render):
    project = render(answers_set="full")
    docs_map = (project / "docs/DOCS-MAP.md").read_text()
    for area in ("`apps/api/**`", "`packages/contracts/**`", "`make/api.mk`"):
        row = next(line for line in docs_map.splitlines() if area in line)
        assert "`docs/api.md`" in row, area
    assert "- API: `docs/api.md`" in (project / "CLAUDE.md").read_text()
    rule = (project / ".claude/rules/api.md").read_text()
    assert "Details: `docs/api.md`" in rule
    api_doc = (project / "docs/api.md").read_text()
    for term in (
        "x-request-id",
        "/health/ready",
        "make dev",
        "requestId",
        "AUTH_DEV_SESSIONS",
        "skipSession",
        "exits 1",
    ):
        assert term in api_doc, term


def test_web_only_docs_map_has_no_api_rows(render):
    web_map = (render(answers_set="web-only") / "docs/DOCS-MAP.md").read_text()
    assert "apps/api" not in web_map


def test_workspace_packages_export_source_for_tests_and_dev(render):
    project = render(answers_set="full")
    for path in ("packages/core", "packages/contracts"):
        package = json.loads((project / path / "package.json").read_text())
        entry = package["exports"]["."]
        assert next(iter(entry)) == "workspace-source", path
        assert entry["workspace-source"] == "./src/index.ts", path
    tooling = (project / "packages/tooling/vitest.mjs").read_text()
    assert 'SOURCE_CONDITION = "workspace-source"' in tooling
    assert (
        "SOURCE_RESOLVE"
        in (project / "packages/tooling/vitest-integration.mjs").read_text()
    )
    api = json.loads((project / "apps/api/package.json").read_text())
    assert "--conditions=workspace-source" in api["scripts"]["dev"]


def test_lockfile_is_not_scanned_for_duplicates(render):
    package = json.loads((render(answers_set="full") / "package.json").read_text())
    assert "pnpm-lock.yaml" in package["jscpd"]["ignore"]


def test_orders_routes_declare_their_permissions(render):
    project = render(answers_set="full")
    app = (project / "apps/api/src/app.ts").read_text()
    assert "ordersRoutes(app, { db, clock, logger });" in app
    constants = (project / ORDERS / "orders.constants.ts").read_text()
    for permission in ('"orders:create"', '"orders:read"'):
        assert permission in constants, permission
    assert "satisfies Record<string, Permission>" in constants
    routes = (project / ORDERS / "orders.routes.ts").read_text()
    for route in ('"/orders"', '"/orders/:id"'):
        assert route in routes, route
    assert 'kind: "auth", permission: ORDER_PERMISSIONS.create' in routes
    assert 'kind: "auth", permission: ORDER_PERMISSIONS.read' in routes
    assert "sessionOf(request)" in routes


def test_orders_create_begins_before_the_transaction_and_releases_on_failure(render):
    service = (render(answers_set="full") / ORDERS / "orders.service.ts").read_text()
    create = service[service.index("async function create(") :]
    assert create.index("idempotency.begin(") < create.index("insertOrder(deps")
    assert "await deps.transaction(" in service
    for step in (
        "repository.insert(trx",
        "enqueueOutbox(trx",
        "writeAudit(trx",
        "idempotency.complete(",
    ):
        assert step in service, step
    catch = service[service.index("} catch (error) {") :]
    assert catch.index("releaseKey(deps") < catch.index("throw error;")
    assert "await deps.idempotency.release(key, scope);" in service
    assert (
        '"IDEMPOTENCY_IN_PROGRESS"' in service and '"IDEMPOTENCY_MISMATCH"' in service
    )


def test_orders_repository_filters_by_tenant_in_sql(render):
    repository = (
        render(answers_set="full") / ORDERS / "orders.repository.ts"
    ).read_text()
    assert repository.count('.where("tenant_id", "=", tenantId)') == 3
    assert "toMinor(" in repository


def test_cursor_is_validated_strictly(render):
    pagination = (render(answers_set="full") / "apps/api/src/pagination.ts").read_text()
    assert 'toString("base64url")' in pagination
    assert "z.strictObject({ createdAt: z.iso.datetime(), id: z.uuid() })" in pagination
    assert 'new AppError("VALIDATION"' in pagination
    contract = (
        render(answers_set="full") / "packages/contracts/src/orders.ts"
    ).read_text()
    assert "ORDER_PAGE_LIMIT = { default: 20, max: 100 }" in contract
    assert "/^[A-Z]{3}$/" in contract


def test_orders_table_only_with_api(render):
    project = render(answers_set="full")
    migration = (project / ORDERS_MIGRATION).read_text()
    assert "CREATE TABLE orders" in migration
    assert "amount_minor bigint NOT NULL CHECK (amount_minor > 0)" in migration
    assert "ON orders (tenant_id, created_at DESC, id DESC)" in migration
    assert "REVOKE UPDATE, DELETE ON orders FROM app;" in migration
    schema = (project / "db/schema.sql").read_text()
    assert "CREATE TABLE public.orders" in schema
    assert (
        "    ('20261027000000'),\n    ('20261028000000'),\n    ('20261101000000'),\n"
        "    ('20261105000000'),\n    ('20261105000001'),\n    ('20261105000002');"
        in schema
    )
    types = (project / "packages/core/src/db/schema.gen.ts").read_text()
    assert "export interface Orders {" in types and "  orders: Orders;" in types
    assert "  deleted_at: Timestamp | null;\n  deleted_by: string | null;" in types


def test_orders_soft_delete_migration_grants_columns_only(render):
    project = render(answers_set="full")
    original = (project / ORDERS_MIGRATION).read_text()
    assert "REVOKE UPDATE, DELETE ON orders FROM app;" in original
    text = (project / SOFT_DELETE_MIGRATION).read_text()
    up = text.split("-- migrate:down")[0]
    assert up.lstrip().startswith("-- migrate:up")
    assert "-- migrate:down" in text
    assert "ADD COLUMN deleted_at timestamptz" in up
    assert "ADD COLUMN deleted_by text" in up
    assert "GRANT UPDATE (deleted_at, deleted_by) ON orders TO app;" in up
    grants = re.findall(r"^\s*GRANT\b.*?;", up, re.MULTILINE | re.DOTALL)
    assert grants == ["GRANT UPDATE (deleted_at, deleted_by) ON orders TO app;"]
    assert not re.search(r"\bDELETE\b", " ".join(grants))
    assert not re.search(r"\bdrop\b", text, re.IGNORECASE)
    schema = (project / "db/schema.sql").read_text()
    assert "    deleted_at timestamp with time zone,\n    deleted_by text," in schema


def test_orders_soft_delete_follows_the_api(tmp_path):
    api_only = conftest.render_project(tmp_path / "api-only", answers_set="api-only")
    assert (api_only / SOFT_DELETE_MIGRATION).is_file()
    worker = conftest.render_project(
        tmp_path / "worker-only", answers_set="worker-only"
    )
    assert not (worker / SOFT_DELETE_MIGRATION).exists()
    assert "deleted_at" not in (worker / "db/schema.sql").read_text()


def test_delete_route_declares_orders_delete(render):
    project = render(answers_set="full")
    constants = (project / ORDERS / "orders.constants.ts").read_text()
    assert 'delete: "orders:delete"' in constants
    assert 'ORDER_DELETED_EVENT = "order.deleted"' in constants
    routes = (project / ORDERS / "orders.routes.ts").read_text()
    assert 'routes.delete(\n    "/orders/:id"' in routes
    assert 'kind: "auth", permission: ORDER_PERMISSIONS.delete' in routes
    assert "params: orderParamsSchema" in routes
    assert "[NO_CONTENT]" in routes
    service = (project / ORDERS / "orders.service.ts").read_text()
    deletion = service[service.index("async function deleteOrder(") :]
    assert deletion.index("repository.softDelete(trx") < deletion.index(
        "enqueueOutbox(trx"
    )
    assert "writeAudit(trx" in deletion and "ORDER_DELETED_EVENT" in deletion
    assert 'new AppError("NOT_FOUND"' in deletion
    repository = (project / ORDERS / "orders.repository.ts").read_text()
    assert repository.count("notDeleted(") == 3
    assert ".set(values)" in repository and "deleted_by" not in repository
    assert "softDeleteValues(deps.clock, userId)" in service


def test_orders_delete_permission_reaches_roles_and_dev_headers(tmp_path):
    project = conftest.render_project(tmp_path / "full", answers_set="full")
    roles = (project / "apps/api/src/auth/roles.ts").read_text()
    assert "ORDER_PERMISSIONS.delete" in roles and '"orders:delete"' not in roles
    e2e = (project / "e2e/orders.spec.ts").read_text()
    assert '"orders:create,orders:read,orders:delete"' in e2e
    api_only = conftest.render_project(tmp_path / "api-only", answers_set="api-only")
    assert not (api_only / "apps/api/src/auth/roles.ts").exists()
    assert (
        'delete: "orders:delete"'
        in (api_only / ORDERS / "orders.constants.ts").read_text()
    )


def test_postgres_without_api_has_no_orders_table(render):
    worker = render(
        answers={"components": ["worker"], "auth": "none"}, answers_set="full"
    )
    assert not (worker / ORDERS_MIGRATION).exists()
    schema = (worker / "db/schema.sql").read_text()
    assert "orders" not in schema
    assert (
        "    ('20261027000000'),\n    ('20261101000000'),\n    ('20261105000001');"
        in schema
    )
    assert "deleted_at" not in schema
    assert "Orders" not in (worker / "packages/core/src/db/schema.gen.ts").read_text()


def test_orders_int_tests_share_the_test_app(render):
    project = render(answers_set="full")
    helper = (project / "apps/api/src/testing/test-app.ts").read_text()
    assert "export async function buildTestApp(" in helper
    assert "devSessionResolver()" in helper
    for name in ORDERS_FILES:
        if name.endswith(".int.test.ts"):
            test = (project / ORDERS / name).read_text()
            assert "await buildTestApp(" in test, name
            assert "createDatabase(" not in test, name


def test_orders_release_failure_is_logged_not_thrown(render):
    service = (render(answers_set="full") / ORDERS / "orders.service.ts").read_text()
    release = service[service.index("async function releaseKey(") :]
    assert "} catch (err) {" in release and "deps.logger.error(" in release
