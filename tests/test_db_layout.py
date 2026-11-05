import os
import re
import stat

import conftest
import yaml
from conftest import ROOT

DB_PATHS = (
    "db",
    "make/db.mk",
    "scripts/db-safety.mjs",
    "scripts/db-safety.test.ts",
    "scripts/db-dump-schema.sh",
    "scripts/db-env.mjs",
    "scripts/db-env.test.ts",
    "packages/core/src/db",
    "packages/tooling/int-global-setup.mjs",
    "packages/tooling/int-global-setup.test.mjs",
    "packages/tooling/vitest-integration.mjs",
)
POSTGRES_IMAGE = re.compile(r"^postgres:18\.\d+@sha256:[0-9a-f]{64}$")
DB_TARGETS = (
    "db-up",
    "db-migrate",
    "db-types",
    "db-new-migration",
    "db-reset",
    "db-check",
    "test-integration",
    "coverage",
)


STUBS = (
    "DB_SAFETY=printenv MIGRATOR_DATABASE_URL",
    "DBMATE=true",
    "BOSS_MIGRATE=true",
    "DB_DUMP=true",
)
DOTENV_URL = (
    "postgres://migrator:p@localhost:5432/demo-shop?sslmode=disable&connect_timeout=5"
)


def make(project, *args, extra_env=None):
    return conftest.make(
        project, *args, extra_env=extra_env, drop=("MIGRATOR_DATABASE_URL",)
    )


def stubbed_migrate(project, *args, extra_env=None):
    bin_dir = project / "stub-bin"
    bin_dir.mkdir(exist_ok=True)
    docker = bin_dir / "docker"
    docker.write_text("#!/bin/sh\nexit 0\n")
    docker.chmod(0o755)
    path = f"{bin_dir}{os.pathsep}{os.environ['PATH']}"
    result = make(
        project,
        "db-migrate",
        *STUBS,
        *args,
        extra_env={"PATH": path, **(extra_env or {})},
    )
    assert result.returncode == 0, result.stdout + result.stderr
    return result.stdout.strip().splitlines()[-1]


def base_migration(project):
    files = sorted((project / "db/migrations").glob("*_base.sql"))
    assert len(files) == 1, files
    return files[0]


def test_db_files_only_with_postgres(render):
    web = render(answers_set="web-only")
    for path in DB_PATHS:
        assert not (web / path).exists(), path


def test_db_files_render_with_postgres(render):
    project = render(answers_set="full")
    for path in DB_PATHS:
        assert (project / path).exists(), path
    assert re.fullmatch(r"\d{14}_base\.sql", base_migration(project).name)
    assert (project / "db/schema.sql").read_text().strip()
    assert (project / "db/README.md").exists()


def test_compose_binds_localhost_and_pins_digest(render):
    project = render(answers_set="full")
    compose = yaml.safe_load((project / "compose.yml").read_text())
    postgres = compose["services"]["postgres"]
    assert POSTGRES_IMAGE.match(postgres["image"]), postgres["image"]
    assert postgres["command"] == ["postgres", "-c", "cluster_name=demo-shop-local"]
    assert postgres["ports"] == ["127.0.0.1:${DB_PORT:-5432}:5432"]
    for service in compose["services"].values():
        for port in service.get("ports", []):
            assert str(port).startswith("127.0.0.1:"), port
    assert "pg_isready" in " ".join(postgres["healthcheck"]["test"])
    assert "./db/init:/docker-entrypoint-initdb.d:ro" in postgres["volumes"]


def test_init_script_creates_both_roles_and_databases(render):
    project = render(answers_set="full")
    script = project / "db/init/00-roles.sh"
    assert script.stat().st_mode & stat.S_IXUSR
    text = script.read_text()
    assert "CREATE ROLE migrator" in text and "CREATE ROLE app" in text
    env = yaml.safe_load((project / "compose.yml").read_text())["services"]["postgres"][
        "environment"
    ]
    assert env["DB_NAMES"] == "demo-shop demo-shop_test"


def test_migrations_never_drop_in_base(render):
    text = base_migration(render(answers_set="full")).read_text()
    assert not re.search(r"\bdrop\b", text, re.IGNORECASE)
    up = text.split("-- migrate:down")[0]
    for table in ("idempotency_keys", "outbox", "audit_log"):
        assert f"CREATE TABLE {table}" in up
    assert re.search(
        r"ALTER DEFAULT PRIVILEGES IN SCHEMA public\s+GRANT SELECT, INSERT, UPDATE, DELETE ON TABLES TO app",
        up,
    )


AUTH_MIGRATION = "db/migrations/20261105000000_auth.sql"
AUDIT_NULLABLE_MIGRATION = "db/migrations/20261105000001_audit_tenant_nullable.sql"
AUTH_TABLES = (
    "user",
    "session",
    "account",
    "verification",
    "rateLimit",
    "organization",
    "member",
    "invitation",
)
GRANT_PATTERN = re.compile(r"^\s*GRANT\b.*?;", re.MULTILINE | re.DOTALL)


def test_auth_migration_uses_schema_auth_and_grants_app(render):
    project = render(answers_set="full")
    text = (project / AUTH_MIGRATION).read_text()
    up = text.split("-- migrate:down")[0]
    assert up.lstrip().startswith("-- migrate:up")
    assert "-- migrate:down" in text
    assert "CREATE SCHEMA auth;" in up
    assert "GRANT USAGE ON SCHEMA auth TO app;" in up
    assert re.search(
        r"ALTER DEFAULT PRIVILEGES IN SCHEMA auth\s+GRANT SELECT, INSERT, UPDATE, DELETE ON TABLES TO app;",
        up,
    )
    for grant in GRANT_PATTERN.findall(up):
        assert not re.search(
            r"\b(CREATE|ALL PRIVILEGES|TRUNCATE|REFERENCES|TRIGGER)\b", grant
        ), grant
    created = re.findall(r"CREATE TABLE (\S+)", up)
    assert created, "no tables"
    assert all(name.startswith("auth.") for name in created), created
    assert {name.removeprefix("auth.").strip('"') for name in created} == set(
        AUTH_TABLES
    )
    assert not re.search(r"\bdrop\b", text, re.IGNORECASE)
    assert re.search(r"^-- .*Better Auth \d+\.\d+\.\d+", up, re.MULTILINE)


def test_no_auth_migration_without_better_auth(render):
    project = render(answers_set="api-only")
    assert not (project / AUTH_MIGRATION).exists()
    assert "CREATE SCHEMA" not in (project / "db/schema.sql").read_text()


def test_audit_tenant_migration_follows_postgres(tmp_path):
    for answers_set in ("full", "api-only", "worker-only"):
        project = conftest.render_project(
            tmp_path / answers_set, answers_set=answers_set
        )
        text = (project / AUDIT_NULLABLE_MIGRATION).read_text()
        up = text.split("-- migrate:down")[0]
        assert up.lstrip().startswith("-- migrate:up")
        assert "ALTER TABLE audit_log ALTER COLUMN tenant_id DROP NOT NULL;" in up
        assert not re.search(r"\bdrop (table|column)\b", text, re.IGNORECASE)
        schema = (project / "db/schema.sql").read_text()
        assert "    tenant_id text NOT NULL,\n    target_type" not in schema
    web = conftest.render_project(tmp_path / "web-only", answers_set="web-only")
    assert not (web / AUDIT_NULLABLE_MIGRATION).exists()


def test_audit_tenant_type_is_nullable_in_core(render):
    project = render(answers_set="full")
    audit = (project / "packages/core/src/audit/audit.ts").read_text()
    assert "tenantId: string | null;" in audit
    types = (project / "packages/core/src/db/schema.gen.ts").read_text()
    assert "  tenant_id: string | null;\n}\n\nexport interface DeadLetterJobs" in types
    assert "AuthUser" not in types and "auth." not in types


def test_schema_sql_has_the_auth_schema_only_with_better_auth(render):
    full = (render(answers_set="full") / "db/schema.sql").read_text()
    assert "CREATE SCHEMA auth;" in full
    for table in AUTH_TABLES:
        assert re.search(rf'CREATE TABLE auth\."?{table}"? \(', full), table
    assert (
        "    ('20261105000000'),\n    ('20261105000001'),\n    ('20261105000002');"
        in full
    )


def test_db_targets_are_listed_and_phony(render):
    project = render(answers_set="full")
    help_out = make(project, "help").stdout
    for target in DB_TARGETS:
        assert f"{target}\t" in help_out
    mk = (project / "make/db.mk").read_text()
    assert mk.startswith("# managed by project-template: change it upstream")
    targets = re.findall(r"^([a-z][a-z0-9-]*):", mk, re.MULTILINE)
    phony = " ".join(re.findall(r"^\.PHONY:(.*)$", mk, re.MULTILINE)).split()
    assert set(targets) == {*DB_TARGETS, "ci"}
    assert set(DB_TARGETS) <= set(phony)


def test_makefile_includes_make_dir_before_project_mk(render):
    lines = (render(answers_set="web-only") / "Makefile").read_text().splitlines()
    assert lines[-2:] == ["-include make/*.mk", "-include project.mk"]


def test_db_new_migration_rejects_bad_names(render):
    project = render(answers_set="full")
    before = sorted((project / "db/migrations").iterdir())
    for name in ("Bad", "add-orders", "", "x;touch pwned", "ok\nbad"):
        result = make(project, "db-new-migration", f"NAME={name}")
        assert result.returncode != 0, name
        assert "NAME must match" in result.stderr
    assert not (project / "pwned").exists()
    assert sorted((project / "db/migrations").iterdir()) == before


def test_db_paths_are_template_owned_and_mapped(render):
    project = render(answers_set="full")
    owned = (project / ".template-owned").read_text().splitlines()
    for glob in ("make/**", "db/init/**", "compose.yml"):
        assert glob in owned
    docs_map = (project / "docs/DOCS-MAP.md").read_text()
    assert "| `db/**`" in docs_map and "`db/README.md`" in docs_map
    assert "| `compose.yml`" in docs_map


def test_web_only_docs_map_has_no_db_rows(render):
    web_map = (render(answers_set="web-only") / "docs/DOCS-MAP.md").read_text()
    assert "db/README.md" not in web_map and "`db/**`" not in web_map
    assert "| `compose.yml`" in web_map


def test_dbmate_and_pg_are_pinned_with_postgres(render):
    full = (render(answers_set="full") / "package.json").read_text()
    for package in ("dbmate", "pg", "@types/pg"):
        assert re.search(rf'"{re.escape(package)}": "\d+\.\d+\.\d+"', full), package


def test_web_only_has_no_db_packages(render):
    web = (render(answers_set="web-only") / "package.json").read_text()
    assert "dbmate" not in web and '"pg"' not in web


def test_db_env_reads_env_example_without_dotenv(render):
    project = render(answers_set="full")
    assert stubbed_migrate(project) == (
        "postgres://migrator:change-me@localhost:5432/demo-shop?sslmode=disable"
    )


def test_db_env_dotenv_beats_example_and_keeps_ampersand(render):
    project = render(answers_set="full")
    (project / ".env").write_text(f"MIGRATOR_DATABASE_URL={DOTENV_URL}\n")
    assert stubbed_migrate(project) == DOTENV_URL


def test_db_env_shell_beats_files(render):
    project = render(answers_set="full")
    (project / ".env").write_text(f"MIGRATOR_DATABASE_URL={DOTENV_URL}\n")
    shell_url = "postgres://migrator:p@127.0.0.1:5432/from_shell"
    assert (
        stubbed_migrate(project, extra_env={"MIGRATOR_DATABASE_URL": shell_url})
        == shell_url
    )


def test_db_env_make_command_line_beats_files(render):
    project = render(answers_set="full")
    (project / ".env").write_text(f"MIGRATOR_DATABASE_URL={DOTENV_URL}\n")
    cli_url = "postgres://migrator:p@127.0.0.1:5432/from_cli"
    assert stubbed_migrate(project, f"MIGRATOR_DATABASE_URL={cli_url}") == cli_url


def test_db_check_compares_with_head(render):
    mk = (render(answers_set="full") / "make/db.mk").read_text()
    check = mk.split("db-check:")[1]
    assert "git show HEAD:db/schema.sql | diff -u -" in check
    assert "$(DB_DUMP) db/schema.sql" not in check


def test_ci_runs_db_check_and_integration_with_postgres(render):
    full = make(render(answers_set="full"), "-n", "ci").stdout
    assert "--database-suffix=_scratch" in full
    assert "--database-suffix=_test" in full
    assert "APP_ENV=test pnpm exec vitest run --coverage" in full


def test_web_only_ci_has_no_db_steps(render):
    web = make(render(answers_set="web-only"), "-n", "ci").stdout
    assert "database-suffix" not in web and "*-int" not in web


def test_suffixed_targets_check_the_unsuffixed_url_first(render):
    mk = (render(answers_set="full") / "make/db.mk").read_text()
    for target in ("db-check:", "test-integration:", "coverage:"):
        recipe = mk.split(target)[1].split("\n\t")[1]
        assert recipe.startswith(
            "@$(DB_ENV) $(DB_SAFETY) && $(DB_ENV) --database-suffix="
        ), target


def test_db_types_regenerates_the_kysely_schema(render):
    project = render(answers_set="full")
    mk = (project / "make/db.mk").read_text()
    assert "db-types: db-migrate" in mk
    assert "kysely-codegen" in mk and "packages/core/src/db/schema.gen.ts" in mk
    schema = (project / "packages/core/src/db/schema.gen.ts").read_text()
    for table in ("audit_log", "idempotency_keys", "outbox"):
        assert f"  {table}: " in schema
    assert "schema_migrations" not in schema


def test_schema_types_are_project_owned(render):
    project = render(answers_set="full")
    owned = (project / ".template-owned").read_text().splitlines()
    assert "packages/core/**" in owned
    assert "!packages/core/src/db/schema.gen.ts" in owned
    copier_conf = yaml.safe_load((ROOT / "copier.yml").read_text())
    assert "packages/core/src/db/schema.gen.ts" in copier_conf["_skip_if_exists"]
    readme = (project / "db/README.md").read_text()
    assert "`make db-types` rewrites it" in readme


def test_integration_tests_run_with_app_env_test(render):
    mk = (render(answers_set="full") / "make/db.mk").read_text()
    recipe = mk.split("test-integration:")[1]
    assert 'APP_ENV=test pnpm exec vitest run --project "*-int"' in recipe
