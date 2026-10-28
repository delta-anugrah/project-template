import json
import os
import re

from conftest import run

OUTER_MAKE_VARS = ("MAKELEVEL", "MAKEFLAGS", "MFLAGS")
HEADER = "// managed by project-template: change it upstream"
EXACT = re.compile(r"^\d+\.\d+\.\d+$")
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
    "apps/api/src/app.int.test.ts",
    "apps/api/src/error-leak.int.test.ts",
    "packages/contracts/package.json",
    "packages/contracts/tsconfig.json",
    "packages/contracts/src/errors.ts",
    "packages/contracts/src/health.ts",
    "packages/contracts/src/index.ts",
    "make/api.mk",
    "docs/api.md",
)
TEMPLATE_OWNED_API = (
    "apps/api/src/plugins/**",
    "apps/api/src/health/**",
    "apps/api/src/testing/**",
    "apps/api/src/auth/policy.ts",
    "apps/api/src/auth/permit.ts",
    "apps/api/src/auth/tenant.ts",
    "apps/api/src/route-coverage.int.test.ts",
)
PROJECT_OWNED_API = ("apps/api/src/auth/session.ts", "apps/api/src/route-allowlist.ts")


def make(project, *args):
    env = {k: v for k, v in os.environ.items() if k not in OUTER_MAKE_VARS}
    return run(["make", "--no-print-directory", *args], cwd=project, env=env)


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


def test_dev_sessions_are_wired_only_behind_the_flag(render):
    main = (render(answers_set="full") / "apps/api/src/main.ts").read_text()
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
    assert re.search(r"^\.PHONY: dev$", mk, re.MULTILINE)
    assert re.search(r"^dev: db-up ## ", mk, re.MULTILINE)
    assert "dev\t" in make(project, "help").stdout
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
    cfg = json.loads((render(answers_set="full") / ".jscpd.json").read_text())
    assert "pnpm-lock.yaml" in cfg["ignore"]
