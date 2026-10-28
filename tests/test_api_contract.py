import fnmatch
import json
import os
import re

import pytest
import yaml
from conftest import ROOT, git, run

OUTER_MAKE_VARS = ("MAKELEVEL", "MAKEFLAGS", "MFLAGS")
OPENAPI = "packages/contracts/openapi.json"
COLLECTION = "postman/collections/demo-shop.postman_collection.json"
API_DOCS_PATHS = (
    "scripts/gen-openapi.mjs",
    "scripts/gen-postman.mjs",
    "scripts/gen-postman.test.ts",
    "scripts/write-json.mjs",
    "scripts/write-json.test.ts",
    "apps/api/src/openapi-document.ts",
    "apps/api/src/openapi-document.test.ts",
    "apps/api/src/plugins/openapi.ts",
    OPENAPI,
    COLLECTION,
)
COVERAGE_GLOBS = ("packages/core/src/**", "apps/*/src/modules/**/*.service.ts")
FILE_GUARD_GENERATED = ("postman/collections/**", "**/openapi.json", "**/*.gen.ts")


def make(project, *args):
    env = {k: v for k, v in os.environ.items() if k not in OUTER_MAKE_VARS}
    return run(["make", "--no-print-directory", *args], cwd=project, env=env)


def requests_of(collection):
    for folder in collection["item"]:
        yield from folder["item"]


def test_api_docs_files_render_with_api(render):
    project = render(answers_set="api-only")
    for path in API_DOCS_PATHS:
        assert (project / path).exists(), path


def test_api_docs_files_only_with_api(render):
    web = render(answers_set="web-only")
    for path in API_DOCS_PATHS:
        assert not (web / path).exists(), path
    assert not (web / "postman").exists()


def test_api_docs_targets_join_check(render):
    project = render(answers_set="full")
    mk = (project / "make/api.mk").read_text()
    assert "api-docs:" in mk and "check-api-docs:" in mk
    assert "check: check-api-docs" in mk
    check = make(project, "-n", "check-api-docs").stdout
    assert "scripts/gen-openapi.mjs" in check and "scripts/gen-postman.mjs" in check
    assert "git diff --exit-code" in check
    help_text = make(project, "help").stdout
    assert "api-docs" in help_text and "check-api-docs" in help_text


def test_generated_api_docs_are_project_owned(render):
    project = render(answers_set="full")
    skip = yaml.safe_load((ROOT / "copier.yml").read_text())["_skip_if_exists"]
    for path in (OPENAPI, COLLECTION):
        assert any(fnmatch.fnmatch(path, glob) for glob in skip), path
        assert any(
            fnmatch.fnmatch(path, glob) or fnmatch.fnmatch(path, glob[3:])
            for glob in FILE_GUARD_GENERATED
        ), path
    guard = (project / ".claude/hooks/file_guard.py").read_text()
    guarded = guard.split("GENERATED = ")[1].split("\n")[0]
    for glob in FILE_GUARD_GENERATED:
        assert f'"{glob}"' in guarded, glob


def test_openapi_lists_the_example_routes_and_no_test_routes(render):
    project = render(answers_set="full")
    text = (project / OPENAPI).read_text()
    assert text.endswith("}\n")
    document = json.loads(text)
    assert document["info"]["title"] == "demo-shop"
    assert set(document["paths"]) == {
        "/health",
        "/health/ready",
        "/orders",
        "/orders/{id}",
    }
    assert "/__test" not in text
    assert list(document) == sorted(document)


def test_postman_collection_uses_base_url_and_fresh_idempotency_keys(render):
    project = render(answers_set="full")
    text = (project / COLLECTION).read_text()
    collection = json.loads(text)
    assert collection["info"]["name"] == "demo-shop"
    assert {"key": "baseUrl", "value": "http://localhost:3000"} in collection[
        "variable"
    ]
    assert '"_postman_id"' not in text and not re.search(r'"id": "[0-9a-f-]{36}"', text)
    requests = list(requests_of(collection))
    assert requests
    for item in requests:
        assert item["request"]["url"]["raw"].startswith("{{baseUrl}}/"), item["name"]
    create = next(item for item in requests if item["name"] == "POST /orders")
    headers = {h["key"]: h["value"] for h in create["request"]["header"]}
    assert headers["Idempotency-Key"] == "{{idempotencyKey}}"
    script = "\n".join(create["event"][0]["script"]["exec"])
    assert create["event"][0]["listen"] == "prerequest"
    assert "idempotencyKey" in script and "{{$guid}}" in script


def test_coverage_thresholds_configured(render):
    project = render(answers_set="full")
    config = (project / "vitest.config.ts").read_text()
    assert 'provider: "v8"' in config
    assert "const COVERAGE_GATE = { lines: 80, branches: 75 };" in config
    areas = f"const COVERED_AREAS = {json.dumps(list(COVERAGE_GLOBS), separators=(', ', ': '))};"
    assert areas in config
    assert "thresholds: Object.fromEntries(COVERED_AREAS.map(" in config
    package = json.loads((project / "package.json").read_text())
    dev = package["devDependencies"]
    assert dev["@vitest/coverage-v8"] == dev["vitest"]
    ci = make(project, "-n", "ci").stdout
    assert "APP_ENV=test pnpm exec vitest run --coverage" in ci


def test_unit_tests_gate_coverage_without_postgres(render):
    web = render(answers_set="web-only")
    web_package = json.loads((web / "package.json").read_text())
    assert web_package["scripts"]["test"] == "vitest run --coverage"


def test_verify_timeout_fits_integration(render):
    project = render(answers_set="full")
    verify = yaml.safe_load((project / ".github/workflows/_verify.yml").read_text())
    assert verify["jobs"]["verify"]["timeout-minutes"] >= 30


@pytest.mark.integration
def test_openapi_committed_and_current(render):
    project = render(answers_set="full")
    git(project, "init", "-b", "dev")
    git(project, "config", "user.name", "Test User")
    git(project, "config", "user.email", "test@example.test")
    setup = make(project, "setup")
    assert setup.returncode == 0, setup.stdout + setup.stderr
    git(project, "add", "-A")
    git(project, "commit", "--no-verify", "-qm", "init")
    current = make(project, "check-api-docs")
    assert current.returncode == 0, current.stdout + current.stderr
    orders = project / "packages/contracts/src/orders.ts"
    orders.write_text(
        orders.read_text().replace(
            "CUSTOMER_REF_MAX_LENGTH = 100", "CUSTOMER_REF_MAX_LENGTH = 120"
        )
    )
    stale = make(project, "check-api-docs")
    assert stale.returncode != 0
    assert '"maxLength": 120' in git(project, "diff", OPENAPI).stdout
