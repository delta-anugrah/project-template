import json
import pathlib
import re

import conftest
import pytest
import yaml

ROOT = pathlib.Path(__file__).resolve().parent.parent

DB_KEYS = {"DATABASE_URL", "MIGRATOR_DATABASE_URL"}
API_KEYS = {
    "API_PORT",
    "API_CORS_ORIGINS",
    "API_BODY_LIMIT_BYTES",
    "AUTH_DEV_SESSIONS",
    "LISTEN_HOST",
}
WEB_API_KEYS = {"PUBLIC_API_URL"}
PROXY_KEYS = {"TRUST_PROXY"}
BASE_KEYS = {"APP_ENV", "APP_VERSION", "GIT_SHA", "LOG_LEVEL"}
AUTH_KEYS = {
    "AUTH_SECRET",
    "AUTH_BASE_URL",
    "AUTH_GOOGLE_CLIENT_ID",
    "AUTH_GOOGLE_CLIENT_SECRET",
    "AUTH_COOKIE_DOMAIN",
    "SMTP_URL",
    "MAIL_FROM",
}
WEB_AUTH_KEYS = {"AUTH_GOOGLE_ENABLED"}


def env_example_keys(project):
    text = (project / ".env.example").read_text()
    return set(re.findall(r"^([A-Z][A-Z0-9_]*)=", text, re.MULTILINE))


def test_core_renders_without_db(render):
    project = render(answers_set="web-only")
    core = project / "packages/core/src"
    assert not (core / "db").exists()
    index = (core / "index.ts").read_text()
    assert "./db" not in index and "Database" not in index
    package = json.loads((project / "packages/core/package.json").read_text())
    assert list(package["exports"]) == ["."]
    assert package["exports"]["."]["workspace-source"] == "./src/index.ts"
    assert "kysely" not in package["dependencies"]
    root = (project / "package.json").read_text()
    assert "kysely" not in root
    assert "integrationProject" not in (project / "vitest.config.ts").read_text()


def test_core_exports_db_with_postgres(render):
    project = render(answers_set="full")
    index = (project / "packages/core/src/index.ts").read_text()
    for name in ("createDatabase", "withTransaction", "forUpdate", "type { DB }"):
        assert name in index
    assert "withRollback" not in index and "testing" not in index
    package = json.loads((project / "packages/core/package.json").read_text())
    assert package["exports"]["./testing"] == {
        "workspace-source": "./src/db/testing.ts",
        "types": "./dist/db/testing.d.ts",
        "default": "./dist/db/testing.js",
    }
    for dep in ("kysely", "pg"):
        assert re.fullmatch(r"\d+\.\d+\.\d+", package["dependencies"][dep]), dep
    root = json.loads((project / "package.json").read_text())
    assert re.fullmatch(r"\d+\.\d+\.\d+", root["devDependencies"]["kysely-codegen"])
    assert root["devDependencies"]["kysely"] == package["dependencies"]["kysely"]


CORE_DB_MODULES = {
    "idempotency/store.ts": "idempotency/idempotency.int.test.ts",
    "outbox/outbox.ts": "outbox/outbox.int.test.ts",
    "audit/audit.ts": "audit/audit.int.test.ts",
}
CORE_DB_EXPORTS = (
    "createIdempotencyStore",
    "IDEMPOTENCY_TTL_MS",
    "IdempotencyBegin,",
    "IdempotencyResponse,",
    "IdempotencyStore,",
    "enqueueOutbox",
    "type { OutboxEvent }",
    "writeAudit",
    "type { AuditEntry }",
)


def test_core_exports_idempotency_outbox_and_audit_with_postgres(render):
    core = render(answers_set="full") / "packages/core/src"
    for module, test in CORE_DB_MODULES.items():
        for path in (module, test):
            source = (core / path).read_text()
            assert source.startswith(
                "// managed by project-template: change it upstream"
            ), path
    store = (core / "idempotency/store.ts").read_text()
    assert "onConflict" in store and "release" in store
    index = (core / "index.ts").read_text()
    for name in CORE_DB_EXPORTS:
        assert name in index, name


def test_core_exports_the_soft_delete_helper_with_postgres(tmp_path):
    full = conftest.render_project(tmp_path / "full", answers_set="full")
    db = full / "packages/core/src/db"
    for name in ("soft-delete.ts", "soft-delete.test.ts", "soft-delete.int.test.ts"):
        text = (db / name).read_text()
        assert text.startswith("// managed by project-template: change it upstream"), (
            name
        )
    source = (db / "soft-delete.ts").read_text()
    assert (
        'SOFT_DELETE_COLUMNS = { at: "deleted_at", by: "deleted_by" } as const'
        in source
    )
    assert "export function notDeleted<QB extends Filterable>(qb: QB): QB" in source
    assert (
        "export function softDeleteValues(clock: Clock, actorId: string): SoftDeleteValues"
        in source
    )
    assert "eslint-disable-next-line" in source and "/* eslint-disable" not in source
    index = (full / "packages/core/src/index.ts").read_text()
    for name in ("notDeleted", "softDeleteValues", "SOFT_DELETE_COLUMNS"):
        assert name in index, name
    integration = (db / "soft-delete.int.test.ts").read_text()
    assert "app role holds no delete on a soft-delete table" in integration
    assert "information_schema.table_privileges" in integration
    assert "information_schema.column_privileges" in integration
    web = conftest.render_project(tmp_path / "web-only", answers_set="web-only")
    assert not (web / "packages/core/src/db").exists()
    assert "notDeleted" not in (web / "packages/core/src/index.ts").read_text()


def test_core_has_no_idempotency_outbox_or_audit_without_db(render):
    core = render(answers_set="web-only") / "packages/core/src"
    for folder in ("idempotency", "outbox", "audit"):
        assert not (core / folder).exists(), folder
    index = (core / "index.ts").read_text()
    for name in ("createIdempotencyStore", "enqueueOutbox", "writeAudit"):
        assert name not in index, name


def test_integration_project_is_separate_from_unit_tests(render):
    project = render(answers_set="full")
    config = (project / "vitest.config.ts").read_text()
    assert 'integrationProject("core", "packages/core")' in config
    root = json.loads((project / "package.json").read_text())
    assert root["scripts"]["test"] == "vitest run --project '!*-int'"
    tooling = project / "packages/tooling"
    assert "**/*.int.test.ts" in (tooling / "vitest.mjs").read_text()
    integration = (tooling / "vitest-integration.mjs").read_text()
    assert "int-global-setup.mjs" in integration and "-int`" in integration
    setup = (tooling / "int-global-setup.mjs").read_text()
    assert '"DATABASE_URL"' in setup and "db-safety.mjs" in setup


@pytest.mark.parametrize(
    ("answers_set", "expected"),
    [
        (
            "full",
            BASE_KEYS
            | DB_KEYS
            | API_KEYS
            | WEB_API_KEYS
            | PROXY_KEYS
            | AUTH_KEYS
            | WEB_AUTH_KEYS,
        ),
        ("api-only", BASE_KEYS | DB_KEYS | API_KEYS | PROXY_KEYS),
        ("web-only", BASE_KEYS | PROXY_KEYS),
    ],
)
def test_env_example_keys_follow_answers(render, answers_set, expected):
    assert env_example_keys(render(answers_set=answers_set)) == expected


@pytest.mark.parametrize(
    ("answers_set", "present"),
    [("full", True), ("api-only", True), ("web-only", True), ("worker-only", False)],
)
def test_trust_proxy_in_env_example_with_api_or_web(render, answers_set, present):
    project = render(answers_set=answers_set)
    assert ("TRUST_PROXY" in env_example_keys(project)) is present
    schema = (project / "packages/core/src/config/schema.ts").read_text()
    assert ("...proxySchema.shape" in schema) is present


@pytest.mark.parametrize("answers_set", ["full", "web-only"])
def test_trust_proxy_docs_warn_about_spoofing(render, answers_set):
    project = render(answers_set=answers_set)
    env = (project / ".env.example").read_text()
    assert "or clients can spoof X-Forwarded-For" in env
    api_md = project / "docs/api.md"
    if answers_set == "full":
        assert "otherwise clients can spoof `X-Forwarded-For`" in api_md.read_text()


def test_env_example_secrets_are_placeholders(render):
    text = (render(answers_set="full") / ".env.example").read_text()
    assert "DATABASE_URL=postgres://app:change-me@localhost:5432/demo-shop" in text


def test_project_constant_uses_slug(render):
    project = render(answers_set="full")
    text = (project / "packages/core/src/config/project.ts").read_text()
    assert 'export const PROJECT = "demo-shop";' in text


def test_schema_keys_follow_answers(render):
    web = (
        render(answers_set="web-only") / "packages/core/src/config/schema.ts"
    ).read_text()
    assert "DATABASE_URL" not in web and "API_PORT" not in web


def test_check_runs_env_example_check(render):
    makefile = (render(answers_set="full") / "Makefile").read_text()
    assert "node scripts/check-env-example.mjs" in makefile
    check = re.search(r"^check:(.*)##", makefile, re.MULTILINE).group(1).split()
    assert "check-env-example" in check


def test_core_exports_errors_and_context(render):
    core = render(answers_set="web-only") / "packages/core/src"
    index = (core / "index.ts").read_text()
    for name in ("AppError", "toErrorResponse", "runWithContext", "ERROR_CODES"):
        assert name in index
    assert "fastify" not in (core / "errors/mapper.ts").read_text().lower()


def test_core_exports_the_logger_with_pinned_pino(render):
    core = render(answers_set="web-only") / "packages/core"
    index = (core / "src/index.ts").read_text()
    for name in ("createLogger", "serializeError", "REDACT_PATHS"):
        assert name in index
    assert re.search(r'"pino": "\d+\.\d+\.\d+"', (core / "package.json").read_text())


def test_prod2_names_the_grafana_log_fields(render):
    text = (render(answers_set="full") / "docs/CODING-STANDARD.md").read_text()
    row = next(line for line in text.splitlines() if line.startswith("| PROD-2 |"))
    for field in ("`project`", "`env`", "`release`", "`source`", "`at`", "`errorCode`"):
        assert field in row
    assert "or the error's own `at` when it carries one" in row
    assert "`service`" not in row and "`version`" not in row


def test_core_exports_the_http_client(render):
    core = render(answers_set="web-only") / "packages/core/src"
    index = (core / "index.ts").read_text()
    for name in ("createHttpClient", "assertPublicUrl"):
        assert name in index
    for module in ("client.ts", "breaker.ts", "ssrf.ts", "pinned.ts", "redirect.ts"):
        assert "fastify" not in (core / "http" / module).read_text().lower()
    package = (core.parent / "package.json").read_text()
    assert re.search(r'"undici": "\d+\.\d+\.\d+"', package)


def test_eslint_bans_bare_fetch_in_the_api(render):
    eslint = (render(answers_set="full") / "packages/tooling/eslint.mjs").read_text()
    assert 'API_FILES = ["apps/api/**/*.ts"]' in eslint
    assert '"no-restricted-globals": ["error", { name: "fetch"' in eslint


def test_config_refuses_dev_sessions_outside_local_and_test(render):
    core = render(answers_set="full") / "packages/core/src/config"
    load = (core / "load.ts").read_text()
    assert 'DEV_ENVS: readonly string[] = ["local", "test"]' in load
    assert "!devEnv && DEV_ONLY_FLAGS.includes(key)" in load
    tests = (core / "config.test.ts").read_text()
    assert "staging refuses dev sessions" in tests
    assert "local and test allow dev sessions" in tests


def test_db_pool_sets_connection_and_statement_timeouts(render):
    db = render(answers_set="full") / "packages/core/src/db"
    source = (db / "database.ts").read_text()
    assert "DEFAULT_CONNECTION_TIMEOUT_MS = 5_000" in source
    assert "DEFAULT_STATEMENT_TIMEOUT_MS = 15_000" in source
    assert "connectionTimeoutMillis: opts.connectionTimeoutMs" in source
    assert "statement_timeout: opts.statementTimeoutMs" in source
    assert (
        "sets connection and statement timeouts by default"
        in (db / "database.test.ts").read_text()
    )
    assert "pg_sleep" in (db / "db.int.test.ts").read_text()


@pytest.mark.parametrize(
    "rel",
    [
        "packages/core/src/config/project-schema.ts",
        "packages/core/src/errors/project-codes.ts",
    ],
)
def test_project_extension_files_are_project_owned(render, rel):
    project = render(answers_set="web-only")
    assert "managed by project-template" not in (project / rel).read_text()
    owned = (project / ".template-owned").read_text().splitlines()
    assert "packages/core/**" in owned and f"!{rel}" in owned
    skip = yaml.safe_load((ROOT / "copier.yml").read_text())["_skip_if_exists"]
    assert rel in skip


def test_core_merges_project_extensions_with_core_last(render):
    core = render(answers_set="web-only") / "packages/core/src"
    assert (
        "{ ...projectEnvSchema.shape, ...coreEnvSchema.shape }"
        in (core / "config/load.ts").read_text()
    )
    assert (
        "{ ...PROJECT_ERROR_CODES, ...CORE_ERROR_CODES }"
        in (core / "errors/codes.ts").read_text()
    )
