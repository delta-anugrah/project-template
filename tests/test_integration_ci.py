import pytest
from conftest import ROOT, git, run

ANSWER_SETS = ["full", "api-only", "web-only", "worker-only", "free"]


@pytest.mark.integration
@pytest.mark.parametrize("answers_set", ANSWER_SETS)
def test_generated_project_passes_make_ci(render, answers_set):
    project = render(answers_set=answers_set)
    git(project, "init", "-b", "dev")
    git(project, "config", "user.name", "Test User")
    git(project, "config", "user.email", "test@example.test")
    setup = run(["make", "setup"], cwd=project)
    assert setup.returncode == 0, setup.stdout + setup.stderr
    git(project, "add", "-A")
    git(project, "commit", "--no-verify", "-qm", "init")
    try:
        result = run(["make", "ci"], cwd=project)
    finally:
        if (project / "compose.yml").exists():
            run(["docker", "compose", "down", "-v"], cwd=project)
    assert result.returncode == 0, result.stdout + result.stderr


@pytest.mark.integration
def test_template_ci_passes_workflow_policy(setup_project):
    script = setup_project / "scripts/check-workflows.mjs"
    result = run(["node", str(script), str(ROOT / ".github/workflows")])
    assert result.returncode == 0, result.stdout + result.stderr


@pytest.mark.integration
def test_template_repo_follows_comment_rule(setup_project):
    script = setup_project / "scripts/check-comments.mjs"
    targets = [str(ROOT / "scripts"), str(ROOT / "tests")]
    result = run(["node", str(script), *targets])
    assert result.returncode == 0, result.stdout + result.stderr
