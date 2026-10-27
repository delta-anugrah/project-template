import re

import pytest

DB_KEYS = {"DATABASE_URL", "MIGRATOR_DATABASE_URL"}
API_KEYS = {"API_PORT", "API_CORS_ORIGINS", "API_BODY_LIMIT_BYTES", "AUTH_DEV_SESSIONS"}
BASE_KEYS = {"APP_ENV", "APP_VERSION", "GIT_SHA", "LOG_LEVEL"}


def env_example_keys(project):
    text = (project / ".env.example").read_text()
    return set(re.findall(r"^([A-Z][A-Z0-9_]*)=", text, re.MULTILINE))


def test_core_renders_without_db(render):
    project = render(answers_set="web-only")
    core = project / "packages/core/src"
    assert not (core / "db").exists()
    index = (core / "index.ts").read_text()
    assert "./db" not in index and "Database" not in index


@pytest.mark.parametrize(
    ("answers_set", "expected"),
    [
        ("full", BASE_KEYS | DB_KEYS | API_KEYS),
        ("api-only", BASE_KEYS | DB_KEYS | API_KEYS),
        ("web-only", BASE_KEYS),
    ],
)
def test_env_example_keys_follow_answers(render, answers_set, expected):
    assert env_example_keys(render(answers_set=answers_set)) == expected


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
