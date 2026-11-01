import os
import re

import copier
import pytest
import yaml
from conftest import (
    commit_all,
    git,
    init_repo,
    load_answers,
    run,
    tagged_template_repo,
    update_after_edits,
)

OUTER_MAKE_VARS = ("MAKELEVEL", "MAKEFLAGS", "MFLAGS")
LOAD_SCRIPTS = ("health", "orders")
K6_IMAGE = re.compile(r"grafana/k6:\d+\.\d+\.\d+@sha256:[0-9a-f]{64}")
STAGING = "https://staging.example.test"
EXTENSION_FILES = (
    "packages/core/src/config/project-schema.ts",
    "packages/core/src/errors/project-codes.ts",
)
FULL_COMPONENTS = {"components": ["web", "api", "worker"], "database": "postgres"}


def make(project, *args):
    env = {k: v for k, v in os.environ.items() if k not in OUTER_MAKE_VARS}
    return run(["make", "--no-print-directory", *args], cwd=project, env=env)


def test_load_refuses_without_base_url(render):
    project = render(answers_set="api-only")
    result = make(project, "load", "SCRIPT=health")
    assert result.returncode != 0
    assert "BASE_URL" in result.stderr
    assert "docker" not in result.stdout


def test_load_refuses_an_unknown_script(render):
    project = render(answers_set="api-only")
    result = make(project, "load", "SCRIPT=nope", f"BASE_URL={STAGING}")
    assert result.returncode != 0
    assert "tests/load/nope.js" in result.stderr


def test_load_runs_the_pinned_k6_image_against_base_url(render):
    project = render(answers_set="api-only")
    result = make(project, "-n", "load", "SCRIPT=orders", f"BASE_URL={STAGING}")
    assert result.returncode == 0, result.stderr
    assert K6_IMAGE.search(result.stdout)
    assert f'BASE_URL="{STAGING}"' in result.stdout
    assert "/scripts/orders.js" in result.stdout


def test_k6_scripts_have_thresholds(render):
    project = render(answers_set="api-only")
    for name in LOAD_SCRIPTS:
        script = (project / f"tests/load/{name}.js").read_text()
        assert "thresholds" in script
        assert "http_req_failed" in script and "http_req_duration" in script
        assert "const BASE_URL = baseUrl();" in script
        assert not re.search(r"https?://", script), name
    shared = (project / "tests/load/shared.js").read_text()
    assert "__ENV.BASE_URL" in shared and "throw new Error" in shared
    assert not re.search(r"https?://(?!staging\.example\.com)", shared)
    assert "make load" in (project / "tests/load/README.md").read_text()


def test_load_scripts_lint_without_types(render):
    eslint = (
        render(answers_set="api-only") / "packages/tooling/eslint.mjs"
    ).read_text()
    assert 'const LOAD_FILES = ["tests/load/**/*.js"];' in eslint
    assert "{ ...tseslint.configs.disableTypeChecked, files: LOAD_FILES }" in eslint


def test_load_ships_only_with_the_api(render):
    project = render(answers_set="web-only")
    assert not (project / "tests").exists()
    assert "LOAD_FILES" not in (project / "packages/tooling/eslint.mjs").read_text()
    assert make(project, "load").returncode != 0


def test_template_update_refreshes_the_lockfile(render):
    skill = render(answers_set="web-only") / ".claude/skills/template-update/SKILL.md"
    assert "pnpm install --no-frozen-lockfile" in skill.read_text()


def test_update_keeps_project_extension_files(tmp_path):
    edits = [
        (path, path, lambda text: text + "// Local edit\n") for path in EXTENSION_FILES
    ]
    proj = update_after_edits(tmp_path, edits)
    for path in EXTENSION_FILES:
        text = (proj / path).read_text()
        assert "// Local edit" in text and "Template line" not in text, path


def no_rejects(project):
    return [
        str(path.relative_to(project))
        for path in project.rglob("*.rej")
        if "node_modules" not in path.parts
    ]


@pytest.mark.integration
def test_web_only_upgrades_to_full(tmp_path):
    tpl = tagged_template_repo(tmp_path / "tpl", "v0.0.1")
    proj = tmp_path / "proj"
    copier.run_copy(
        src_path=str(tpl),
        dst_path=str(proj),
        data=load_answers("web-only"),
        defaults=True,
        unsafe=True,
        vcs_ref="v0.0.1",
        quiet=True,
    )
    init_repo(proj, "dev")
    setup = make(proj, "setup")
    assert setup.returncode == 0, setup.stdout + setup.stderr
    commit_all(proj, "init web-only")

    answers = tmp_path / "upgrade.yml"
    answers.write_text(yaml.safe_dump(FULL_COMPONENTS))
    configure = make(proj, "configure", f"COPIER_ARGS=--defaults --data-file {answers}")
    assert configure.returncode == 0, configure.stdout + configure.stderr
    assert no_rejects(proj) == []
    markers = git(proj, "grep", "-n", "^<<<<<<< ")
    assert markers.stdout == "", markers.stdout
    assert (proj / "apps/api").is_dir() and (proj / "apps/worker").is_dir()
    setup = make(proj, "setup")
    assert setup.returncode == 0, setup.stdout + setup.stderr
    commit_all(proj, "add api and worker")
    try:
        result = make(proj, "ci")
    finally:
        run(["docker", "compose", "down", "-v"], cwd=proj)
    assert result.returncode == 0, result.stdout + result.stderr
