import os
import re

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
