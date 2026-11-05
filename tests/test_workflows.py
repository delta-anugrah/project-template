import re

import pytest
import yaml
from conftest import TEMPLATE_ROOT, git_ok, init_repo, run

# A conditional file name such as `{% if 'web' in components %}e2e.yml{% endif %}`.
CONDITIONAL_NAME = re.compile(r"^\{%.*?%\}(?P<name>.+?)\{%.*?%\}$")
LEAN_WORKFLOWS = {"ci.yml", "_verify.yml", "pr-lint.yml", "e2e.yml"}


def test_only_lean_workflows_render(render):
    workflows = render(answers_set="full") / ".github/workflows"
    assert {p.name for p in workflows.iterdir()} == LEAN_WORKFLOWS


def test_pr_lint_checks_the_title_and_never_the_branch_flow(render):
    text = (render(answers_set="full") / ".github/workflows/pr-lint.yml").read_text()
    assert "${{ github.event.pull_request.title }}" in text
    assert "github.base_ref" not in text and "github.head_ref" not in text
    lint = yaml.safe_load(text)
    assert list(lint["jobs"]) == ["pr-lint"]
    assert "edited" in lint[True]["pull_request"]["types"]


def test_check_pr_uses_the_shared_parser(render):
    project = render(answers_set="full")
    script = (project / "scripts" / "check-pr.mjs").read_text()
    assert 'import { CONVENTIONAL_TITLE } from "./conventional.mjs";' in script
    assert "build|chore" not in script
    assert "new RegExp" not in script
    shared = (project / "scripts" / "conventional.mjs").read_text()
    assert shared.count("export const CONVENTIONAL_TITLE") == 1
    assert "parseCommit" not in shared


@pytest.mark.integration
def test_generated_workflows_pass_policy(setup_project):
    assert run(["make", "check-workflows"], cwd=setup_project).returncode == 0


def test_verify_scans_the_commit_range_for_secrets(render):
    flow = yaml.safe_load(
        (render(answers_set="full") / ".github/workflows/_verify.yml").read_text()
    )
    steps = flow["jobs"]["verify"]["steps"]
    uses = [step.get("uses", "") for step in steps]
    assert steps[0]["uses"].startswith("actions/checkout@")
    assert steps[0]["with"]["fetch-depth"] == 0
    setup = uses.index("./.github/actions/setup-gitleaks")
    (scan,) = [step for step in steps if "make secrets-scan" in step.get("run", "")]
    assert 0 < setup < steps.index(scan)
    assert scan["env"]["BASE_SHA"] == (
        "${{ github.event.pull_request.base.sha || github.event.before }}"
    )
    assert scan["env"]["HEAD_SHA"] == (
        "${{ github.event.pull_request.head.sha || github.sha }}"
    )
    # Event values reach the shell through env, never inline in the script.
    assert "${{" not in scan["run"]
    assert 'bash scripts/secrets-range.sh "$BASE_SHA" "$HEAD_SHA"' in scan["run"]


@pytest.fixture
def commits(tmp_path):
    """A repo of three commits, oldest first."""
    repo = tmp_path / "repo"
    repo.mkdir()
    init_repo(repo)
    shas = []
    for n in range(3):
        git_ok(
            repo,
            "-c",
            "user.name=t",
            "-c",
            "user.email=t@example.test",
            "commit",
            "--allow-empty",
            "-m",
            f"c{n}",
        )
        shas.append(git_ok(repo, "rev-parse", "HEAD").stdout.strip())
    return repo, shas


@pytest.mark.parametrize(
    "case,expect",
    [
        ("pull request", "{c0}..{c2}"),
        ("normal push", "{c1}..{c2}"),
        ("new branch", "{c2}"),
        ("empty before", "{c2}"),
        ("force-pushed away", "{c2}"),
    ],
)
def test_secrets_range_falls_back_to_the_head(render, commits, case, expect):
    repo, (c0, c1, c2) = commits
    bases = {
        "pull request": c0,
        "normal push": c1,
        "new branch": "0" * 40,
        "empty before": "",
        "force-pushed away": "a" * 40,
    }
    script = render(answers_set="full") / "scripts/secrets-range.sh"
    result = run(["bash", str(script), bases[case], c2], cwd=repo)
    assert result.returncode == 0, result.stderr
    assert result.stdout.strip() == expect.format(c0=c0, c1=c1, c2=c2)


def test_workflows_are_template_owned(render):
    project = render(answers_set="full")
    for name in sorted(LEAN_WORKFLOWS):
        first = (project / ".github/workflows" / name).read_text().splitlines()[0]
        assert first == "# managed by project-template: change it upstream"
    assert (
        ".github/zizmor.yml" in (project / ".template-owned").read_text().splitlines()
    )


def test_rendered_workflow_files_match_template_sources(render):
    project = render(answers_set="full")
    source = TEMPLATE_ROOT / "template" / ".github"
    names = [*sorted((source / "workflows").glob("*")), source / "zizmor.yml"]
    assert len(names) > 3
    for path in names:
        match = CONDITIONAL_NAME.match(path.name)
        name = match.group("name") if match else path.name
        rendered = project / path.parent.relative_to(TEMPLATE_ROOT / "template") / name
        if name.endswith(".jinja"):
            # A file with variables is rendered, so it only has to exist under its plain name.
            assert (
                project / ".github/workflows" / name.removesuffix(".jinja")
            ).is_file()
            continue
        assert rendered.read_bytes() == path.read_bytes(), path.name


def test_verify_workflow_gives_ai_lint_the_commit_history(render):
    text = (render(answers_set="full") / ".github/workflows/_verify.yml").read_text()
    assert "fetch-depth: 0" in text
    assert "AI_LINT_BASE: origin/${{ github.base_ref || 'dev' }}" in text


def test_every_workflow_follows_policy(render):
    project = render(answers_set="full")
    for name in sorted(LEAN_WORKFLOWS):
        flow = yaml.safe_load((project / ".github/workflows" / name).read_text())
        assert flow["permissions"] == {}, name
        for job_name, job in flow["jobs"].items():
            assert "uses" in job or job["timeout-minutes"], (name, job_name)
            for step in job.get("steps", []):
                assert "${{" not in step.get("run", ""), (name, job_name)
                if step.get("uses", "").startswith("actions/checkout@"):
                    assert step["with"]["persist-credentials"] is False, name
    checked = run(["node", "scripts/check-workflows.mjs"], cwd=project)
    assert checked.returncode == 0, checked.stderr


def test_e2e_job_triggers(render):
    text = (render(answers_set="full") / ".github/workflows/e2e.yml").read_text()
    workflow = yaml.safe_load(text)
    triggers = workflow[True]
    assert set(triggers) == {"schedule", "pull_request"}
    assert triggers["schedule"] == [{"cron": "0 2 * * *"}]
    assert triggers["pull_request"]["branches"] == ["dev", "main"]
    assert triggers["pull_request"]["paths"] == [
        "apps/web/**",
        "e2e/**",
        "playwright.config.ts",
        "packages/core/**",
        "pnpm-lock.yaml",
    ]
    assert workflow["permissions"] == {}
    assert workflow["concurrency"]["group"] == (
        "e2e-${{ github.event_name }}-${{ github.ref }}"
    )
    job = workflow["jobs"]["e2e"]
    assert job["timeout-minutes"] and job["permissions"] == {"contents": "read"}
    runs = "\n".join(step.get("run", "") for step in job["steps"])
    assert "pnpm exec playwright install --with-deps chromium" in runs
    assert "make e2e" in runs
    upload = next(s for s in job["steps"] if "upload-artifact" in s.get("uses", ""))
    assert upload["if"] == "failure()" and upload["with"]["path"] == "e2e/.output/"


def test_e2e_tests_the_commit_it_started_on(render):
    text = (render(answers_set="full") / ".github/workflows/e2e.yml").read_text()
    checkout = yaml.safe_load(text)["jobs"]["e2e"]["steps"][0]
    assert checkout["uses"].startswith("actions/checkout@")
    assert "ref" not in checkout["with"]
    assert "inputs" not in text and "workflow_call" not in text
