import os
import re

import pytest
import yaml
from conftest import run

OUTER_MAKE_VARS = ("MAKELEVEL", "MAKEFLAGS", "MFLAGS")


def make(project, *args):
    env = {k: v for k, v in os.environ.items() if k not in OUTER_MAKE_VARS}
    return run(["make", "--no-print-directory", *args], cwd=project, env=env).stdout


def test_help_lists_targets(render):
    out = make(render(answers_set="full"), "help")
    for target in ("doctor", "setup", "check", "ci"):
        assert target in out


def test_all_targets_phony(render):
    makefile = (render(answers_set="full") / "Makefile").read_text()
    targets = re.findall(r"^([a-z][a-z0-9-]*):", makefile, re.MULTILINE)
    phony = " ".join(re.findall(r"^\.PHONY:(.*)$", makefile, re.MULTILINE)).split()
    assert set(targets) <= set(phony)


def test_makefile_shape(render):
    project = render(answers_set="full")
    lines = (project / "Makefile").read_text().splitlines()
    assert lines[0] == "# managed by project-template: change it upstream"
    assert lines[-1] == "-include project.mk"
    assert (project / "project.mk").read_text().strip() == (
        "# Project-specific make targets. Owned by the project."
    )


def test_help_works_without_project_mk(render):
    project = render(answers_set="full")
    (project / "project.mk").unlink()
    out = make(project, "help")
    assert "check\tRun every check" in out


def test_configure_reasks_questions_with_current_answers(render):
    project = render(answers_set="full")
    out = make(project, "help")
    assert "configure\t" in out
    recipe = [line.strip() for line in make(project, "-n", "configure").splitlines()]
    assert "copier update --trust --vcs-ref=:current:" in recipe
    assert recipe[-1] == "pnpm install --no-frozen-lockfile"


def test_readme_and_contributing_mention_configure(render):
    project = render(answers_set="full")
    assert "make configure" in (project / "README.md").read_text()
    assert "make configure" in (project / "CONTRIBUTING.md").read_text()


def fake_bin(tmp_path, **scripts):
    """A PATH folder of fake commands; each body logs its arguments to calls.log, then runs its extra shell."""
    bin_dir = tmp_path / "fakebin"
    bin_dir.mkdir(exist_ok=True)
    log = tmp_path / "calls.log"
    for name, extra in scripts.items():
        path = bin_dir / name
        path.write_text(f'#!/bin/bash\necho "{name} $*" >> "{log}"\n{extra}\n')
        path.chmod(0o755)
    return bin_dir, log


def make_with(project, bin_dir, *args, env=None, drop=()):
    hidden = (*OUTER_MAKE_VARS, *drop)
    base = {k: v for k, v in os.environ.items() if k not in hidden}
    base["PATH"] = f"{bin_dir}{os.pathsep}{base['PATH']}"
    return run(
        ["make", "--no-print-directory", *args],
        cwd=project,
        env={**base, **(env or {})},
    )


def test_format_targets_renamed_with_aliases(render, tmp_path):
    project = render(answers_set="full")
    package = (project / "package.json").read_text()
    assert '"format": "prettier --write ."' in package
    assert '"format:check": "prettier --check ."' in package
    assert "pnpm run format\n" in make(project, "-n", "format")
    assert "pnpm run format:check" in make(project, "-n", "check-format")
    assert make(project, "-n", "check").startswith("pnpm run format:check\n")
    help_targets = [line.split("\t")[0] for line in make(project, "help").splitlines()]
    assert "format" in help_targets and "check-format" in help_targets
    assert "fmt" not in help_targets and "fmt-check" not in help_targets
    bin_dir, log = fake_bin(tmp_path, pnpm="exit 0")
    for alias, new, args in (
        ("fmt", "format", "run format"),
        ("fmt-check", "check-format", "run format:check"),
    ):
        log.unlink(missing_ok=True)
        result = make_with(project, bin_dir, alias)
        assert result.returncode == 0, result.stderr
        assert f"make {alias} is renamed: use make {new}" in result.stderr
        assert log.read_text().strip() == f"pnpm {args}"


def docker_script(info_ok):
    return "" if info_ok else '[ "$1" = info ] && exit 1\nexit 0'


def test_check_workflows_runs_linters_when_docker_is_available(render, tmp_path):
    project = render(answers_set="full")
    bin_dir, log = fake_bin(tmp_path, docker=docker_script(True), node="exit 0")
    result = make_with(project, bin_dir, "check-workflows", drop=("CI",))
    assert result.returncode == 0, result.stderr
    calls = log.read_text().splitlines()
    assert calls[0] == "node scripts/check-workflows.mjs"
    assert calls[1] == "docker info"
    runs = [c for c in calls if c.startswith("docker run")]
    assert len(runs) == 2
    assert "rhysd/actionlint:" in runs[0] and "ghcr.io/zizmorcore/zizmor:" in runs[1]
    assert "--offline .github/workflows" in runs[1]


def test_check_workflows_skips_linters_without_docker_locally_and_fails_in_ci(
    render, tmp_path
):
    project = render(answers_set="full")
    bin_dir, log = fake_bin(tmp_path, docker=docker_script(False), node="exit 0")
    local = make_with(project, bin_dir, "check-workflows", drop=("CI",))
    assert local.returncode == 0, local.stderr
    assert "Docker is not running" in local.stderr and "skipped" in local.stderr
    assert not [c for c in log.read_text().splitlines() if c.startswith("docker run")]
    log.unlink()
    in_ci = make_with(project, bin_dir, "check-workflows", env={"CI": "true"})
    assert in_ci.returncode != 0
    assert "Docker is required" in in_ci.stderr
    assert "node scripts/check-workflows.mjs" in log.read_text()


def test_check_workflows_policy_failure_still_fails_without_docker(render, tmp_path):
    project = render(answers_set="full")
    bin_dir, _ = fake_bin(tmp_path, docker=docker_script(False), node="exit 1")
    result = make_with(project, bin_dir, "check-workflows", drop=("CI",))
    assert result.returncode != 0


def test_ci_no_longer_lists_lint_workflows_and_help_text_is_new(render):
    project = render(answers_set="full")
    ci = next(
        line
        for line in (project / "Makefile").read_text().splitlines()
        if line.startswith("ci:")
    )
    assert "lint-workflows" not in ci
    help_lines = make(project, "help").splitlines()
    assert (
        "check-workflows\tCheck workflow policy, then actionlint and zizmor (those need Docker)"
        in help_lines
    )
    assert not [line for line in help_lines if line.startswith("lint-workflows\t")]


def test_lint_workflows_alias_prints_rename(render, tmp_path):
    project = render(answers_set="full")
    bin_dir, log = fake_bin(tmp_path, docker=docker_script(True), node="exit 0")
    result = make_with(project, bin_dir, "lint-workflows", drop=("CI",))
    assert result.returncode == 0, result.stderr
    assert "make lint-workflows is renamed: use make check-workflows" in result.stderr
    assert "node scripts/check-workflows.mjs" in log.read_text()


START_COMMANDS = {
    "api": ("pnpm exec tsc -b apps/api", "pnpm --dir apps/api run start"),
    "web": (
        "pnpm --dir apps/web run build",
        "cd apps/web/.next/standalone/apps/web && PORT=",
    ),
    "worker": ("pnpm exec tsc -b apps/worker", "pnpm --dir apps/worker run start"),
}


@pytest.mark.parametrize(
    ("answers_set", "apps"),
    [
        ("full", ["api", "web", "worker"]),
        ("api-only", ["api"]),
        ("web-only", ["web"]),
        ("worker-only", ["worker"]),
    ],
)
def test_start_builds_then_starts_every_app(render, answers_set, apps):
    project = render(answers_set=answers_set)
    recipe = make(project, "-n", "start")
    assert f"-j {len(apps)} " in recipe, recipe
    builds = {app: recipe.index(START_COMMANDS[app][0]) for app in apps}
    starts = {app: recipe.index(START_COMMANDS[app][1]) for app in apps}
    assert max(builds.values()) < min(starts.values()), recipe
    for app in set(START_COMMANDS) - set(apps):
        assert f"apps/{app}" not in recipe, app
    assert "docker" not in recipe
    help_lines = make(project, "help").splitlines()
    assert (
        "start\tBuild every app for production, then start them (no Docker)"
        in help_lines
    )


def test_start_refuses_without_apps(render):
    project = render(answers_set="full")
    result = run(
        [
            "make",
            "--no-print-directory",
            "start",
            "START_TARGETS=",
            "START_BUILD_TARGETS=",
        ],
        cwd=project,
        env={k: v for k, v in os.environ.items() if k not in OUTER_MAKE_VARS},
    )
    assert result.returncode != 0
    assert (
        "make start: this project has no api, web or worker app to start"
        in result.stderr
    )


def test_verify_workflow_runs_make_ci_on_a_docker_runner(render):
    flow = yaml.safe_load(
        (render(answers_set="full") / ".github/workflows/_verify.yml").read_text()
    )
    job = flow["jobs"]["verify"]
    # Hosted ubuntu runners ship Docker, so CI=true never meets the skip in check-workflows.
    assert job["runs-on"].startswith("ubuntu-")
    assert any(step.get("run") == "make ci" for step in job["steps"])


def test_start_web_runs_the_standalone_server_with_its_static_files(render):
    mk = (render(answers_set="web-only") / "make/web.mk").read_text()
    recipe = mk[mk.index("start-web:") :]
    assert "node server.js" in recipe and "next start" not in recipe
    assert "ln -sfn ../../../../static $(WEB_STANDALONE)/.next/static" in recipe
    assert "ln -sfn ../../../../.sourcemaps $(WEB_STANDALONE)/.sourcemaps" in recipe
    assert "HOSTNAME=127.0.0.1" in recipe


@pytest.mark.parametrize(
    ("answers_set", "with_database"), [("web-only", False), ("full", True)]
)
def test_claude_md_mentions_postgres_for_start_only_with_a_database(
    render, answers_set, with_database
):
    text = (render(answers_set=answers_set) / "CLAUDE.md").read_text()
    start = next(
        line for line in text.splitlines() if line.startswith("- `make start`")
    )
    assert ("need Postgres already running and migrated" in start) == with_database
    assert ("Postgres" in start) == with_database
    assert start.endswith(".")
