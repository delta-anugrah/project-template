import json
import os
import re

import pytest
import yaml
from conftest import ROOT, run

OUTER_MAKE_VARS = ("MAKELEVEL", "MAKEFLAGS", "MFLAGS")
HEADER = "// managed by project-template: change it upstream"
EXACT = re.compile(r"^\d+\.\d+\.\d+$")
RUNTIME = "apps/worker/src/runtime"
RUNTIME_FILES = (
    "boss.ts",
    "run-job.ts",
    "start-worker.ts",
    "start-worker.test.ts",
    "dead-letter.ts",
    "dead-letter.test.ts",
    "shutdown.ts",
    "shutdown.test.ts",
    "run-job.int.test.ts",
    "outbox-relay.ts",
    "outbox-relay.test.ts",
    "outbox-relay.int.test.ts",
    "heartbeat.ts",
    "heartbeat.test.ts",
)
WORKER_PATHS = (
    "apps/worker/package.json",
    "apps/worker/tsconfig.json",
    "apps/worker/src/main.ts",
    *(f"{RUNTIME}/{name}" for name in RUNTIME_FILES),
    "scripts/boss-migrate.mjs",
    "scripts/boss-migrate.test.ts",
)
DEAD_LETTER_MIGRATION = "db/migrations/20261101000000_dead_letter_jobs.sql"


def make(project, *args):
    env = {k: v for k, v in os.environ.items() if k not in OUTER_MAKE_VARS}
    return run(["make", "--no-print-directory", *args], cwd=project, env=env)


def test_worker_renders_only_when_chosen(render):
    project = render(answers_set="worker-only")
    for path in WORKER_PATHS:
        assert (project / path).exists(), path


@pytest.mark.parametrize("answers_set", ["web-only", "api-only"])
def test_worker_is_absent_when_not_chosen(render, answers_set):
    project = render(answers_set=answers_set)
    for path in WORKER_PATHS:
        assert not (project / path).exists(), path
    assert not (project / "apps/worker").exists()


def test_worker_pins_pg_boss(render):
    project = render(answers_set="worker-only")
    package = json.loads((project / "apps/worker/package.json").read_text())
    assert package["name"] == "@demo-shop/worker"
    assert package["dependencies"]["pg-boss"] == "12.38.0"
    assert package["scripts"]["start"] == "node --enable-source-maps dist/main.js"
    deps = {**package["dependencies"], **package["devDependencies"]}
    for name, version in deps.items():
        if name.startswith("@demo-shop/"):
            assert version == "workspace:*", name
        else:
            assert EXACT.match(version), f"{name}@{version}"
    root = json.loads((project / "package.json").read_text())
    assert root["devDependencies"]["pg-boss"] == "12.38.0"


@pytest.mark.parametrize("answers_set", ["web-only", "api-only"])
def test_pg_boss_is_absent_without_worker(render, answers_set):
    assert (
        "pg-boss" not in (render(answers_set=answers_set) / "package.json").read_text()
    )


@pytest.mark.parametrize("answers_set", ["worker-only", "api-only", "full"])
def test_dead_letter_migration_exists_with_postgres(render, answers_set):
    project = render(answers_set=answers_set)
    up = (project / DEAD_LETTER_MIGRATION).read_text().split("-- migrate:down")[0]
    assert "CREATE TABLE dead_letter_jobs" in up
    for column in (
        "id uuid PRIMARY KEY",
        "queue text NOT NULL",
        "payload jsonb NOT NULL",
    ):
        assert column in up, column
    for column in (
        "error text NOT NULL",
        "request_id uuid",
        "failed_at timestamptz NOT NULL",
    ):
        assert column in up, column
    schema = (project / "db/schema.sql").read_text()
    assert "CREATE TABLE public.dead_letter_jobs" in schema
    assert "('20261101000000');" in schema
    types = (project / "packages/core/src/db/schema.gen.ts").read_text()
    assert "export interface DeadLetterJobs {" in types
    assert "  dead_letter_jobs: DeadLetterJobs;" in types


def test_no_dead_letter_migration_without_postgres(render):
    assert not (render(answers_set="web-only") / DEAD_LETTER_MIGRATION).exists()


def test_worker_only_set_has_no_web_or_api(render):
    project = render(answers_set="worker-only")
    for path in (
        "apps/web",
        "apps/api",
        "packages/contracts",
        "make/api.mk",
        "make/web.mk",
    ):
        assert not (project / path).exists(), path
    refs = json.loads((project / "tsconfig.json").read_text())["references"]
    assert [ref["path"] for ref in refs] == ["./packages/core", "./apps/worker"]
    vitest = (project / "vitest.config.ts").read_text()
    assert 'unitProject("worker", "apps/worker")' in vitest
    assert 'integrationProject("worker", "apps/worker")' in vitest
    assert "apps/api" not in vitest


def test_api_only_vitest_and_typecheck_skip_the_worker(render):
    project = render(answers_set="api-only")
    assert "worker" not in (project / "vitest.config.ts").read_text()
    assert "worker" not in (project / "tsconfig.json").read_text()


def test_runtime_is_template_owned_and_main_is_project_owned(render):
    project = render(answers_set="worker-only")
    owned = (project / ".template-owned").read_text().splitlines()
    assert "apps/worker/src/runtime/**" in owned
    for name in RUNTIME_FILES:
        assert (project / RUNTIME / name).read_text().startswith(HEADER), name
    assert "apps/worker/src/main.ts" not in owned
    assert not (project / "apps/worker/src/main.ts").read_text().startswith(HEADER)


def test_main_wires_config_logger_boss_and_shutdown(render):
    project = render(answers_set="worker-only")
    main = (project / "apps/worker/src/main.ts").read_text()
    assert "loadProcessConfig()" in main and "process.env" not in main
    assert 'source: "worker"' in main
    assert "onPoolError" in main
    assert "createBoss(config)" in main and "startWorker(" in main
    assert "installShutdown(" in main
    assert "startHeartbeat(HEARTBEAT_FILE, HEARTBEAT_INTERVAL_MS, systemClock," in main
    assert "heartbeat" in main.split("installShutdown(")[1]
    assert "startOutboxRelay(" in main and "relay" in main.split("installShutdown(")[1]
    shutdown = (project / f"{RUNTIME}/shutdown.ts").read_text()
    assert "installShutdownSteps" in shutdown and "worker.stop()" in shutdown


def test_core_owns_the_signal_handling_the_api_and_worker_share(render):
    project = render(answers_set="full")
    core = (project / "packages/core/src/shutdown.ts").read_text()
    assert core.startswith(HEADER)
    assert '"SIGTERM", "SIGINT"' in core
    assert (
        "installShutdownSteps" in (project / "packages/core/src/index.ts").read_text()
    )
    for path in ("apps/api/src/plugins/shutdown.ts", f"{RUNTIME}/shutdown.ts"):
        text = (project / path).read_text()
        assert "installShutdownSteps(" in text and '"SIGTERM"' not in text, path


def test_boss_never_lets_the_app_role_migrate(render):
    boss = (render(answers_set="worker-only") / f"{RUNTIME}/boss.ts").read_text()
    assert "migrate: false" in boss
    assert "createSchema: false" in boss
    assert "config.DATABASE_URL" in boss and "MIGRATOR_DATABASE_URL" not in boss


def test_queues_get_retries_backoff_and_a_dead_letter_queue(render):
    text = (
        render(answers_set="worker-only") / f"{RUNTIME}/start-worker.ts"
    ).read_text()
    for needle in (
        "retryBackoff: true",
        "deadLetter: dead,",
        "deadLetterQueue(job.queue)",
        'boss.on("warning", (warning) => logger.warn({ warning }, "pg-boss warning"));',
    ):
        assert needle in text, needle
    runtime = (render(answers_set="worker-only") / f"{RUNTIME}/run-job.ts").read_text()
    assert "DEFAULT_RETRY_LIMIT = 5" in runtime
    assert "DEFAULT_RETRY_DELAY_SECONDS = 5" in runtime
    assert "`${queue}.dead`" in runtime


def test_boss_migrate_installs_the_schema_as_the_migrator_and_grants_app(render):
    script = (
        render(answers_set="worker-only") / "scripts/boss-migrate.mjs"
    ).read_text()
    assert script.startswith(HEADER)
    assert "MIGRATOR_DATABASE_URL" in script
    assert 'const APP_ROLE = "app";' in script
    assert "GRANT USAGE ON SCHEMA ${schema} TO ${role}" in script
    assert "ALTER DEFAULT PRIVILEGES IN SCHEMA ${schema}" in script
    assert "BOSS_SCHEMA" in script and "CREATE" not in script


def test_db_migrate_runs_boss_migrate_with_worker(render):
    recipe = make(render(answers_set="worker-only"), "-n", "db-migrate").stdout
    assert "node scripts/boss-migrate.mjs" in recipe


def test_db_migrate_skips_boss_migrate_without_worker(render):
    recipe = make(render(answers_set="api-only"), "-n", "db-migrate").stdout
    assert "boss-migrate" not in recipe


def test_integration_targets_install_the_boss_schema_with_worker(render):
    project = render(answers_set="worker-only")
    for target in ("test-integration", "coverage", "db-reset"):
        recipe = make(project, "-n", target).stdout
        assert "node scripts/boss-migrate.mjs" in recipe, target
    check = make(project, "-n", "db-check").stdout
    assert "boss-migrate" not in check


def test_schema_dump_leaves_the_boss_schema_out(render):
    dump = (render(answers_set="worker-only") / "scripts/db-dump-schema.sh").read_text()
    assert "--exclude-schema=pgboss" in dump


def test_worker_only_set_joins_template_ci():
    workflow = yaml.safe_load((ROOT / ".github/workflows/template-ci.yml").read_text())
    assert (
        "worker-only"
        in workflow["jobs"]["integration"]["strategy"]["matrix"]["answers"]
    )


def test_failed_dead_letter_write_is_logged_and_rethrown(render):
    text = (render(answers_set="worker-only") / f"{RUNTIME}/dead-letter.ts").read_text()
    assert '"dead letter write failed"' in text
    assert "throw err" in text


def test_relay_publishes_inside_one_locked_transaction_with_the_request_id(render):
    text = (
        render(answers_set="worker-only") / f"{RUNTIME}/outbox-relay.ts"
    ).read_text()
    assert text.startswith(HEADER)
    for needle in (
        ".forUpdate()",
        ".skipLocked()",
        "withTransaction(",
        "db: joinTransaction(trx)",
        "singletonKey: row.id",
        "id: row.id",
        "toEnvelope(row.payload, row.request_id)",
        "published_at: clock.now()",
        '"outbox event not published"',
        '"outbox event has no queue"',
        "QUEUE_EXISTS",
        'sql.id(BOSS_SCHEMA, "queue")',
        "DEFAULT_BATCH_SIZE = 100",
        "DEFAULT_INTERVAL_MS = 1000",
        "UNROUTABLE_SCAN_INTERVAL_MS = 300_000",
        "if (!claimUnroutableScan(scan, deps.clock.now())) return;",
    ):
        assert needle in text, needle
    assert "new Date(" not in text and "Date.now" not in text


def test_shutdown_stops_the_relay_before_the_worker(render):
    text = (render(answers_set="worker-only") / f"{RUNTIME}/shutdown.ts").read_text()
    assert (
        text.index("relay.stop()")
        < text.index("worker.stop()")
        < text.index("db.destroy()")
    )


def test_standard_names_the_worker_tests_when_the_worker_is_rendered(render):
    standard = (
        render(answers_set="worker-only") / "docs/CODING-STANDARD.md"
    ).read_text()
    rows = {
        line.split("|")[1].strip(): line
        for line in standard.splitlines()
        if line.startswith("| ")
    }
    for name in (
        "redelivered outbox event runs its handler once",
        "parallel relays publish each row once",
    ):
        assert name in rows["SCALE-4"], name
    assert "planned: plan 4" not in rows["SCALE-4"]
    assert "request id reaches the job" in rows["PROD-2"]
    assert "(with worker)" not in rows["SCALE-4"] + rows["PROD-2"]


def test_standard_and_docs_map_skip_the_worker_when_it_is_absent(render):
    project = render(answers_set="api-only")
    standard = (project / "docs/CODING-STANDARD.md").read_text()
    assert "apps/worker" not in standard
    assert "(with worker)" in standard
    assert "apps/worker" not in (project / "docs/DOCS-MAP.md").read_text()


def test_docs_map_has_a_worker_row(render):
    text = (render(answers_set="worker-only") / "docs/DOCS-MAP.md").read_text()
    assert re.search(
        r"^\| `apps/worker/\*\*`\s+\| `README.md`, `docs/CODING-STANDARD.md`",
        text,
        re.MULTILINE,
    )
