import os
import re
import stat

import yaml
from conftest import run

DB_PATHS = (
    "db",
    "compose.yml",
    "make/db.mk",
    "scripts/db-safety.mjs",
    "scripts/db-safety.test.ts",
    "scripts/db-dump-schema.sh",
)
OUTER_MAKE_VARS = ("MAKELEVEL", "MAKEFLAGS", "MFLAGS")
POSTGRES_IMAGE = re.compile(r"^postgres:18\.\d+@sha256:[0-9a-f]{64}$")
DB_TARGETS = ("db-up", "db-migrate", "db-new-migration", "db-reset", "db-check")


def make(project, *args):
    env = {k: v for k, v in os.environ.items() if k not in OUTER_MAKE_VARS}
    return run(["make", "--no-print-directory", *args], cwd=project, env=env)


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


def test_db_targets_are_listed_and_phony(render):
    project = render(answers_set="full")
    help_out = make(project, "help").stdout
    for target in DB_TARGETS:
        assert f"{target}\t" in help_out
    mk = (project / "make/db.mk").read_text()
    assert mk.startswith("# managed by project-template: change it upstream")
    targets = re.findall(r"^([a-z][a-z0-9-]*):", mk, re.MULTILINE)
    phony = " ".join(re.findall(r"^\.PHONY:(.*)$", mk, re.MULTILINE)).split()
    assert set(targets) == set(DB_TARGETS) <= set(phony)


def test_makefile_includes_make_dir_before_project_mk(render):
    lines = (render(answers_set="web-only") / "Makefile").read_text().splitlines()
    assert lines[-2:] == ["-include make/*.mk", "-include project.mk"]


def test_db_new_migration_rejects_bad_names(render):
    project = render(answers_set="full")
    for name in ("Bad", "add-orders", "", "x;touch pwned", "ok\nbad"):
        result = make(project, "db-new-migration", f"NAME={name}")
        assert result.returncode != 0, name
        assert "NAME must match" in result.stderr
    assert not (project / "pwned").exists()
    assert len(list((project / "db/migrations").iterdir())) == 1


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
    assert "db/README.md" not in web_map and "compose.yml" not in web_map


def test_dbmate_and_pg_are_pinned_with_postgres(render):
    full = (render(answers_set="full") / "package.json").read_text()
    for package in ("dbmate", "pg", "@types/pg"):
        assert re.search(rf'"{re.escape(package)}": "\d+\.\d+\.\d+"', full), package


def test_web_only_has_no_db_packages(render):
    web = (render(answers_set="web-only") / "package.json").read_text()
    assert "dbmate" not in web and '"pg"' not in web
