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
    make,
    run,
    tagged_template_repo,
    update_after_edits,
)

LOAD_SCRIPTS = ("health", "orders")
K6_IMAGE = re.compile(r"grafana/k6:\d+\.\d+\.\d+@sha256:[0-9a-f]{64}")
STAGING = "https://staging.example.test"
EXTENSION_FILES = (
    "packages/core/src/config/project-schema.ts",
    "packages/core/src/errors/project-codes.ts",
)
FULL_COMPONENTS = {"components": ["web", "api", "worker"], "database": "postgres"}


FAKE_DOCKER = '#!/bin/sh\necho "docker $* BASE_URL=$BASE_URL RATE=$RATE"\n'


def load(project, *args, base_url_env=None):
    """Runs make load with a fake docker that prints what k6 would get; BASE_URL comes only from base_url_env."""
    bin_dir = project / ".fake-bin"
    bin_dir.mkdir(exist_ok=True)
    (bin_dir / "docker").write_text(FAKE_DOCKER)
    (bin_dir / "docker").chmod(0o755)
    env = {"PATH": f"{bin_dir}:{os.environ['PATH']}"}
    if base_url_env:
        env["BASE_URL"] = base_url_env
    return make(project, "load", *args, extra_env=env, drop=("BASE_URL",))


def test_load_refuses_without_base_url(render):
    project = render(answers_set="api-only")
    result = load(project, "SCRIPT=health")
    assert result.returncode != 0
    assert "BASE_URL on the command line" in result.stderr
    assert "docker" not in result.stdout


def test_load_ignores_an_exported_base_url(render):
    project = render(answers_set="api-only")
    result = load(project, "SCRIPT=health", base_url_env=STAGING)
    assert result.returncode != 0
    assert "an exported BASE_URL is ignored" in result.stderr
    assert "docker" not in result.stdout


def test_load_refuses_an_unknown_script(render):
    project = render(answers_set="api-only")
    result = load(project, "SCRIPT=nope", f"BASE_URL={STAGING}")
    assert result.returncode != 0
    assert "tests/load/nope.js" in result.stderr


def test_load_runs_the_pinned_k6_image_against_base_url(render):
    project = render(answers_set="api-only")
    result = load(
        project,
        "SCRIPT=orders",
        f"BASE_URL={STAGING}",
        "RATE=3",
        base_url_env="https://elsewhere.example.test",
    )
    assert result.returncode == 0, result.stderr
    assert K6_IMAGE.search(result.stdout)
    assert "-e BASE_URL -e RATE -e DURATION" in result.stdout
    assert "/scripts/orders.js" in result.stdout
    assert f"BASE_URL={STAGING} RATE=3" in result.stdout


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


def test_load_docs_are_mapped_and_removed_with_the_example(render):
    project = render(answers_set="full")
    docs_map = (project / "docs/DOCS-MAP.md").read_text()
    row = next(line for line in docs_map.splitlines() if "`tests/load/**`" in line)
    assert "`tests/load/README.md`" in row
    assert "`tests/load/README.md`" in (project / "docs/api.md").read_text()
    assert "COPIER_ARGS" in (project / "CONTRIBUTING.md").read_text()
    skill = (project / ".claude/skills/remove-example/SKILL.md").read_text()
    assert (
        "`tests/load/orders.js`" in skill and "- e2e/orders.spec.ts (only when" in skill
    )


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
    project = render(answers_set="web-only")
    recipe = make(project, "-n", "template-update").stdout.splitlines()
    assert recipe[-1].strip() == "pnpm install --no-frozen-lockfile"
    skill = (project / ".claude/skills/template-update/SKILL.md").read_text()
    assert "2. Run `make template-update`" in skill
    assert 'COPIER_ARGS="--data auth=none"' in skill
    assert "4. Run `make check`." in skill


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
    markers = git(proj, "grep", "--untracked", "-n", "^<<<<<<< ")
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
