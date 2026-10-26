import pytest
import yaml
from conftest import run


def test_rendered_workflows_keep_github_expressions(render):
    ci = (render(answers_set="full") / ".github/workflows/ci.yml").read_text()
    assert "${{ github.base_ref }}" in ci and "${{ github.head_ref }}" in ci
    yaml.safe_load(ci)


@pytest.mark.parametrize(
    "base,head,ok",
    [
        ("dev", "feat/x", True),
        ("dev", "main", True),
        ("dev", "staging", False),
        ("main", "hotfix/fix-login", True),
        ("main", "feat/x", False),
        ("staging", "dev", False),
    ],
)
def test_flow_guard_rules(render, base, head, ok):
    project = render(answers_set="full")
    result = run(["bash", "scripts/flow-guard.sh", base, head], cwd=project)
    assert (result.returncode == 0) == ok
    if not ok:
        assert f"PRs into {base} from {head} are not allowed" in result.stderr


@pytest.mark.integration
def test_generated_workflows_pass_policy(setup_project):
    assert run(["make", "check-workflows"], cwd=setup_project).returncode == 0


def test_workflows_are_template_owned(render):
    project = render(answers_set="full")
    for name in ("_verify.yml", "ci.yml", "pr-lint.yml"):
        first = (project / ".github/workflows" / name).read_text().splitlines()[0]
        assert first == "# managed by project-template: change it upstream"
    assert (
        ".github/zizmor.yml" in (project / ".template-owned").read_text().splitlines()
    )
