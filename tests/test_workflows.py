import os
import re

import pytest
import yaml
from conftest import TEMPLATE_ROOT, git_ok, init_repo, make, run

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


def test_pr_lint_checks_the_title_with_commitlint(render):
    project = render(answers_set="full")
    flow = yaml.safe_load((project / ".github/workflows/pr-lint.yml").read_text())
    job = flow["jobs"]["pr-lint"]
    # The title reaches the shell through env, never inline in the script.
    assert job["env"] == {"PR_TITLE": "${{ github.event.pull_request.title }}"}
    runs = [step["run"] for step in job["steps"] if "run" in step]
    # printf, not echo: a title such as "-n x" must not read as an echo option.
    lint = "printf '%s\\n' \"$PR_TITLE\" | pnpm exec commitlint"
    assert lint in runs
    assert runs.index("pnpm install --frozen-lockfile --ignore-scripts") < runs.index(
        lint
    )
    assert not any("${{" in run for run in runs)
    assert job["permissions"] == {"contents": "read"}
    for gone in ("check-pr", "check-docs-impact", "PR_BODY", "gh api"):
        assert gone not in (project / ".github/workflows/pr-lint.yml").read_text()


@pytest.mark.parametrize(
    "script",
    [
        "check-attribution",
        "check-comments",
        "check-docs-impact",
        "check-pr",
        "check-osv",
        "conventional",
    ],
)
def test_standard_tools_replace_the_custom_check_scripts(render, script):
    scripts = render(answers_set="full") / "scripts"
    assert not (scripts / f"{script}.mjs").exists()
    assert not (scripts / f"{script}.test.ts").exists()
    assert not (scripts / "secrets-range.sh").exists()


def test_kept_scripts_hold_only_what_no_standard_tool_covers(render):
    scripts = render(answers_set="full") / "scripts"
    policy = (scripts / "check-workflows.mjs").read_text()
    for covered_by_zizmor in (
        "persist-credentials",
        "pull_request_target",
        "[0-9a-f]{40}",
    ):
        assert covered_by_zizmor not in policy, covered_by_zizmor
    for kept in ("timeout-minutes", "cancel-in-progress", "must be exactly {}"):
        assert kept in policy, kept
    lint = (scripts / "ai-lint.mjs").read_text()
    for gone in ("attribution", "AI_LINT_BASE", "PR_BODY", "check-attribution"):
        assert gone.lower() not in lint.lower(), gone


def test_commitlint_config_owns_the_attribution_rule(render):
    project = render(answers_set="full")
    text = (project / "commitlint.config.mjs").read_text()
    assert "no-ai-attribution" in text and '"header-max-length"' in text
    assert (project / ".husky/commit-msg").read_text().splitlines()[1:] == [
        'pnpm exec commitlint --edit "$1"'
    ]


def test_pre_push_runs_the_fast_ci_checks(render):
    hook = render(answers_set="full") / ".husky/pre-push"
    assert hook.read_text().splitlines()[2:] == [
        "pnpm run format:check",
        "node scripts/check-doc-links.mjs",
    ]


@pytest.mark.integration
def test_pre_push_blocks_unformatted_files(setup_project):
    passed = run(["sh", "-e", ".husky/pre-push"], cwd=setup_project)
    assert passed.returncode == 0, passed.stdout + passed.stderr
    (setup_project / "messy.json").write_text('{"a":1,\n"b":   2}\n')
    blocked = run(["sh", "-e", ".husky/pre-push"], cwd=setup_project)
    assert blocked.returncode != 0
    assert "messy.json" in blocked.stdout + blocked.stderr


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
    assert scan["run"] == "make secrets-scan"


@pytest.fixture
def commits(render):
    """A rendered project that is a repo of three commits, oldest first."""
    repo = render(answers_set="full")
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


def fake_gitleaks(tmp_path):
    """A PATH with a gitleaks that only logs its arguments; returns the log file and the PATH."""
    log = tmp_path / "gitleaks.log"
    bin_dir = tmp_path / "fakebin"
    bin_dir.mkdir()
    fake = bin_dir / "gitleaks"
    fake.write_text(f'#!/bin/bash\necho "$*" >> "{log}"\n')
    fake.chmod(0o755)
    return log, f"{bin_dir}{os.pathsep}{os.environ['PATH']}"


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
def test_secrets_scan_falls_back_to_the_head(commits, tmp_path, case, expect):
    repo, (c0, c1, c2) = commits
    bases = {
        "pull request": c0,
        "normal push": c1,
        "new branch": "0" * 40,
        "empty before": "",
        "force-pushed away": "a" * 40,
    }
    log, path = fake_gitleaks(tmp_path)
    # CI hands the shas over as env vars, which make reads as variables.
    env = {"PATH": path, "BASE_SHA": bases[case], "HEAD_SHA": c2}
    result = make(repo, "secrets-scan", extra_env=env)
    assert result.returncode == 0, result.stderr
    assert log.read_text().strip() == (
        f"git --config .config/gitleaks.toml --log-opts={expect.format(c0=c0, c1=c1, c2=c2)}"
        " --redact --no-banner"
    )


def test_secrets_scan_without_shas_scans_the_history_up_to_head(commits, tmp_path):
    repo, _ = commits
    log, path = fake_gitleaks(tmp_path)
    result = make(
        repo, "secrets-scan", extra_env={"PATH": path}, drop=("BASE_SHA", "HEAD_SHA")
    )
    assert result.returncode == 0, result.stderr
    assert log.read_text().strip() == (
        "git --config .config/gitleaks.toml --log-opts=HEAD --redact --no-banner"
    )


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


def test_verify_workflow_has_the_full_history_and_no_ai_lint_base(render):
    text = (render(answers_set="full") / ".github/workflows/_verify.yml").read_text()
    assert "fetch-depth: 0" in text
    assert "AI_LINT_BASE" not in text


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
