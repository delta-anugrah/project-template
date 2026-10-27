import re

from conftest import run


def test_help_lists_targets(render):
    out = run(["make", "help"], cwd=render(answers_set="full")).stdout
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
    out = run(["make", "help"], cwd=project).stdout
    assert "check\tRun every check" in out


def test_configure_reasks_questions_with_current_answers(render):
    project = render(answers_set="full")
    out = run(["make", "help"], cwd=project).stdout
    assert "configure\t" in out
    recipe = run(["make", "-n", "configure"], cwd=project).stdout
    assert recipe.strip() == "copier update --trust --vcs-ref=:current:"


def test_readme_and_contributing_mention_configure(render):
    project = render(answers_set="full")
    assert "make configure" in (project / "README.md").read_text()
    assert "make configure" in (project / "CONTRIBUTING.md").read_text()
