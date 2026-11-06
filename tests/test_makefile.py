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
    for target in ("doctor", "setup", "check", "ci", "template-update"):
        assert target in out


def test_help_lists_no_release_targets(render):
    help_targets = [
        line.split("\t")[0]
        for line in make(render(answers_set="full"), "help").splitlines()
    ]
    for gone in (
        "approvals-check",
        "ci-status",
        "release-notes",
        "changelog",
        "deploy-staging",
        "deploy-production",
        "retag-images",
    ):
        assert gone not in help_targets, gone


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


def test_make_template_update_runs_copier_then_install(render, tmp_path):
    project = render(answers_set="full")
    assert "template-update\t" in make(project, "help")
    bin_dir, log = fake_bin(tmp_path, copier="exit 0", pnpm="exit 0")
    result = make_with(project, bin_dir, "template-update")
    assert result.returncode == 0, result.stderr
    assert log.read_text().splitlines() == [
        "copier update --trust --defaults --conflict rej",
        "pnpm install --no-frozen-lockfile",
    ]
    log.unlink()
    result = make_with(
        project, bin_dir, "template-update", "COPIER_ARGS=--vcs-ref=v9.9.9"
    )
    assert result.returncode == 0, result.stderr
    assert log.read_text().splitlines()[0] == (
        "copier update --trust --defaults --conflict rej --vcs-ref=v9.9.9"
    )


def test_make_template_update_skips_install_when_copier_fails(render, tmp_path):
    project = render(answers_set="full")
    bin_dir, log = fake_bin(tmp_path, copier="exit 3", pnpm="exit 0")
    result = make_with(project, bin_dir, "template-update")
    assert result.returncode != 0
    assert log.read_text().splitlines() == [
        "copier update --trust --defaults --conflict rej"
    ]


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


def test_check_no_longer_has_the_comment_check(render):
    project = render(answers_set="full")
    text = (project / "Makefile").read_text()
    assert "check-comments" not in text
    assert run(["make", "-n", "check-comments"], cwd=project).returncode != 0
    help_targets = [line.split("\t")[0] for line in make(project, "help").splitlines()]
    assert "check-comments" not in help_targets
    assert "check-comments" not in make(project, "-n", "check")


def test_lint_workflows_alias_prints_rename(render, tmp_path):
    project = render(answers_set="full")
    bin_dir, log = fake_bin(tmp_path, docker=docker_script(True), node="exit 0")
    result = make_with(project, bin_dir, "lint-workflows", drop=("CI",))
    assert result.returncode == 0, result.stderr
    assert "make lint-workflows is renamed: use make check-workflows" in result.stderr
    assert "node scripts/check-workflows.mjs" in log.read_text()


@pytest.mark.parametrize(
    "answers_set", ["full", "api-only", "web-only", "worker-only", "free"]
)
def test_start_is_the_same_as_up(render, answers_set):
    project = render(answers_set=answers_set)
    up = make(project, "-n", "up")
    assert "docker compose --profile full up" in up
    assert make(project, "-n", "start") == up
    help_lines = make(project, "help").splitlines()
    assert (
        "start\tSame as make up: build the images and run the whole stack in Docker"
        in help_lines
    )


@pytest.mark.parametrize("answers_set", ["full", "web-only"])
def test_claude_md_says_start_runs_in_docker(render, answers_set):
    text = (render(answers_set=answers_set) / "CLAUDE.md").read_text()
    (start,) = [line for line in text.splitlines() if line.startswith("- `make start`")]
    assert "the same as `make up`" in start and "Docker" in start


def test_verify_workflow_runs_make_ci_on_a_docker_runner(render):
    flow = yaml.safe_load(
        (render(answers_set="full") / ".github/workflows/_verify.yml").read_text()
    )
    job = flow["jobs"]["verify"]
    # Hosted ubuntu runners ship Docker, so CI=true never meets the skip in check-workflows.
    assert job["runs-on"].startswith("ubuntu-")
    assert any(step.get("run") == "make ci" for step in job["steps"])
