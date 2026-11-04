import re

import pytest
import yaml
from conftest import TEMPLATE_ROOT, git_ok, init_repo, render_project, run

# A conditional file name such as `{% if 'web' in components %}e2e.yml{% endif %}`.
CONDITIONAL_NAME = re.compile(r"^\{%.*?%\}(?P<name>.+?)\{%.*?%\}$")


def test_rendered_workflows_keep_github_expressions(render):
    lint = (render(answers_set="full") / ".github/workflows/pr-lint.yml").read_text()
    assert "${{ github.base_ref }}" in lint and "${{ github.head_ref }}" in lint
    yaml.safe_load(lint)


def test_flow_guard_reruns_when_pr_is_retargeted(render):
    workflows = render(answers_set="full") / ".github/workflows"
    lint = yaml.safe_load((workflows / "pr-lint.yml").read_text())
    assert "flow-guard" in lint["jobs"]
    assert "edited" in lint[True]["pull_request"]["types"]
    assert (
        "flow-guard" not in yaml.safe_load((workflows / "ci.yml").read_text())["jobs"]
    )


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
    names = (
        "_verify.yml",
        "_image.yml",
        "ci.yml",
        "pr-lint.yml",
        "e2e.yml",
        "renovate.yml",
        "eol.yml",
        "ghcr-cleanup.yml",
        "promote.yml",
        "release.yml",
        "backmerge.yml",
        "template-update.yml",
    )
    for name in names:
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


def test_e2e_job_triggers(render):
    text = (render(answers_set="full") / ".github/workflows/e2e.yml").read_text()
    workflow = yaml.safe_load(text)
    triggers = workflow[True]
    assert "workflow_call" in triggers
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


SCHEDULED = {
    "eol.yml": ("0 3 1 * *", {"contents": "read", "issues": "write"}),
    "ghcr-cleanup.yml": ("0 4 * * 0", {"contents": "read", "packages": "write"}),
}


def test_eol_and_cleanup_workflows_follow_policy(render):
    project = render(answers_set="full")
    for name, (cron, permissions) in SCHEDULED.items():
        text = (project / ".github/workflows" / name).read_text()
        flow = yaml.safe_load(text)
        assert (
            text.splitlines()[0] == "# managed by project-template: change it upstream"
        )
        assert flow["permissions"] == {}
        assert flow[True] == {"schedule": [{"cron": cron}], "workflow_dispatch": None}
        for job_name, job in flow["jobs"].items():
            assert job["timeout-minutes"], job_name
            assert job["permissions"] == permissions, job_name
            for step in job["steps"]:
                assert "${{" not in step.get("run", ""), job_name
                if step.get("uses", "").startswith("actions/checkout@"):
                    assert step["with"]["persist-credentials"] is False
    checked = run(["node", "scripts/check-workflows.mjs"], cwd=project)
    assert checked.returncode == 0, checked.stderr


PROMOTE_PERMISSIONS = {
    "checks": {"contents": "read", "checks": "read", "pull-requests": "read"},
    "e2e": {"contents": "read"},
    "image": {"contents": "read", "packages": "write"},
    "move": {"contents": "read"},
}


def promote_workflow(project):
    text = (project / ".github/workflows/promote.yml").read_text()
    return text, yaml.safe_load(text)


def assert_workflow_policy(project, flow):
    assert flow["permissions"] == {}
    for job_name, job in flow["jobs"].items():
        assert "uses" in job or job["timeout-minutes"], job_name
        for step in job.get("steps", []):
            assert "${{" not in step.get("run", ""), job_name
            if step.get("uses", "").startswith("actions/checkout@"):
                assert step["with"]["persist-credentials"] is False, job_name
    checked = run(["node", "scripts/check-workflows.mjs"], cwd=project)
    assert checked.returncode == 0, checked.stderr


def test_promote_workflow_order_and_permissions(render):
    project = render(answers_set="full")
    text, flow = promote_workflow(project)
    assert text.splitlines()[0] == "# managed by project-template: change it upstream"
    assert flow[True] == {
        "workflow_dispatch": {
            "inputs": {
                "sha": {
                    "description": flow[True]["workflow_dispatch"]["inputs"]["sha"][
                        "description"
                    ],
                    "type": "string",
                    "required": False,
                }
            }
        }
    }
    assert flow["concurrency"] == {
        "group": "deploy-staging",
        "cancel-in-progress": False,
    }
    jobs = flow["jobs"]
    assert list(jobs) == ["checks", "e2e", "image", "move"]
    assert "needs" not in jobs["checks"]
    assert jobs["e2e"]["needs"] == "checks"
    assert jobs["image"]["needs"] == ["checks", "e2e"]
    assert jobs["move"]["needs"] == ["checks", "image"]
    for name, permissions in PROMOTE_PERMISSIONS.items():
        assert jobs[name]["permissions"] == permissions, name
    checkout = next(
        s for s in jobs["checks"]["steps"] if "checkout" in s.get("uses", "")
    )
    assert checkout["with"]["fetch-depth"] == 0
    assert jobs["image"]["uses"] == "./.github/workflows/_image.yml"
    assert jobs["image"]["with"] == {
        "sha": "${{ needs.checks.outputs.sha }}",
        "name": "staging",
    }
    runs = "\n".join(s.get("run", "") for s in jobs["checks"]["steps"])
    assert 'make ci-status SHA="$SHA"' in runs
    assert 'make approvals-check RANGE="$RANGE"' in runs
    assert_workflow_policy(project, flow)


def test_promote_runs_e2e_only_with_web(render, tmp_path):
    _, full = promote_workflow(render(answers_set="full"))
    assert full["jobs"]["e2e"]["uses"] == "./.github/workflows/e2e.yml"
    assert full["jobs"]["e2e"]["with"] == {"sha": "${{ needs.checks.outputs.sha }}"}
    project = render_project(tmp_path / "api-only", answers_set="api-only")
    assert not (project / ".github/workflows/e2e.yml").exists()
    _, api_only = promote_workflow(project)
    assert list(api_only["jobs"]) == ["checks", "image", "move"]
    assert api_only["jobs"]["image"]["needs"] == ["checks"]
    assert_workflow_policy(project, api_only)


def test_promote_records_the_staging_digests(render):
    _, flow = promote_workflow(render(answers_set="full"))
    steps = flow["jobs"]["move"]["steps"]
    upload = next(s for s in steps if "upload-artifact" in s.get("uses", ""))
    assert upload["with"]["name"] == "staging-digests-${{ needs.checks.outputs.sha }}"
    assert upload["with"]["retention-days"] == 90
    assert upload["with"]["if-no-files-found"] == "error"
    token = next(s for s in steps if s.get("id") == "token")
    assert {k: v for k, v in token["with"].items() if k.startswith("permission-")} == {
        "permission-contents": "write",
        "permission-workflows": "write",
    }
    assert steps.index(upload) < steps.index(
        next(s for s in steps if s.get("id") == "move")
    )


def image_workflow(project):
    return yaml.safe_load((project / ".github/workflows/_image.yml").read_text())


def test_image_workflow_artifacts_carry_the_caller_name(render):
    flow = image_workflow(render(answers_set="full"))
    for trigger in ("workflow_call", "workflow_dispatch"):
        name = flow[True][trigger]["inputs"]["name"]
        assert (name["type"], name["default"]) == ("string", "image"), trigger
    build = flow["jobs"]["build"]["steps"]
    upload = next(s for s in build if "upload-artifact" in s.get("uses", ""))
    assert upload["with"]["name"] == "digest-${{ inputs.name }}-${{ matrix.target }}"
    digests = flow["jobs"]["digests"]["steps"]
    download = next(s for s in digests if "download-artifact" in s.get("uses", ""))
    assert download["with"]["pattern"] == "digest-${{ inputs.name }}-*"


def test_image_workflow_is_amd64_only(render):
    flow = image_workflow(render(answers_set="full"))
    build = next(s for s in flow["jobs"]["build"]["steps"] if s.get("id") == "build")
    assert build["with"]["platforms"] == "linux/amd64"


def test_e2e_checks_out_the_called_sha(render):
    text = (render(answers_set="full") / ".github/workflows/e2e.yml").read_text()
    flow = yaml.safe_load(text)
    sha = flow[True]["workflow_call"]["inputs"]["sha"]
    assert (sha["type"], sha["required"]) == ("string", False)
    checkout = flow["jobs"]["e2e"]["steps"][0]
    assert checkout["uses"].startswith("actions/checkout@")
    assert checkout["with"]["ref"] == "${{ inputs.sha || github.sha }}"
    assert "later release" not in text


RELEASE_PERMISSIONS = {
    "plan": {"contents": "read", "checks": "read", "pull-requests": "read"},
    "verify": {"contents": "read"},
    "e2e": {"contents": "read"},
    "image": {"contents": "read", "packages": "write"},
    "digests": {"actions": "read", "contents": "read"},
    "publish": {"contents": "read", "packages": "write"},
}
PUBLISH_ORDER = ["main", "tag", "retag", "release", "report"]


def release_workflow(project):
    text = (project / ".github/workflows/release.yml").read_text()
    return text, yaml.safe_load(text)


def step_ids(job):
    return [step["id"] for step in job["steps"] if "id" in step]


def test_release_workflow_order_and_permissions(render):
    project = render(answers_set="full")
    text, flow = release_workflow(project)
    assert text.splitlines()[0] == "# managed by project-template: change it upstream"
    version = flow[True]["workflow_dispatch"]["inputs"]["version"]
    assert (version["type"], version["required"]) == ("string", True)
    assert list(flow[True]) == ["workflow_dispatch"]
    assert flow["run-name"] == "release ${{ inputs.version }}"
    assert flow["concurrency"] == {
        "group": "deploy-production",
        "cancel-in-progress": False,
    }
    jobs = flow["jobs"]
    assert list(jobs) == ["plan", "verify", "e2e", "image", "digests", "publish"]
    for name, permissions in RELEASE_PERMISSIONS.items():
        assert jobs[name]["permissions"] == permissions, name
    hotfix = "needs.plan.outputs.mode == 'hotfix'"
    normal = "needs.plan.outputs.mode == 'normal'"
    # Normal path: plan -> digests -> publish.
    assert (jobs["digests"]["needs"], jobs["digests"]["if"]) == ("plan", normal)
    # Hotfix path: plan -> verify -> e2e -> image -> publish.
    assert (jobs["verify"]["needs"], jobs["verify"]["if"]) == ("plan", hotfix)
    assert jobs["verify"]["uses"] == "./.github/workflows/_verify.yml"
    assert (jobs["e2e"]["needs"], jobs["e2e"]["if"]) == (["plan", "verify"], hotfix)
    assert jobs["e2e"]["with"] == {"sha": "${{ needs.plan.outputs.target }}"}
    assert jobs["image"]["needs"] == ["plan", "verify", "e2e"]
    assert jobs["image"]["if"] == hotfix
    assert jobs["image"]["with"] == {
        "sha": "${{ needs.plan.outputs.target }}",
        "name": "hotfix",
    }
    assert jobs["publish"]["needs"] == ["plan", "digests", "image"]
    assert jobs["publish"]["if"] == (
        "${{ !cancelled() && needs.plan.result == 'success' && "
        "(needs.digests.result == 'success' || needs.image.result == 'success') }}"
    )
    ids = step_ids(jobs["publish"])
    assert [i for i in ids if i in PUBLISH_ORDER] == PUBLISH_ORDER
    steps = {s.get("id"): s for s in jobs["publish"]["steps"]}
    assert steps["main"]["if"] == "needs.plan.outputs.mode == 'normal'"
    assert 'scripts/move-branch.mjs --branch main --sha "$SHA"' in steps["main"]["run"]
    assert {
        k: v for k, v in steps["token"]["with"].items() if k.startswith("permission-")
    } == {"permission-contents": "write", "permission-workflows": "write"}
    assert ids.index("token") < ids.index("main")
    plan_steps = jobs["plan"]["steps"]
    checkout = next(s for s in plan_steps if "checkout" in s.get("uses", ""))
    assert checkout["with"]["fetch-depth"] == 0 and checkout["with"]["fetch-tags"]
    runs = "\n".join(s.get("run", "") for s in plan_steps)
    assert 'node scripts/release-plan.mjs --version "$VERSION"' in runs
    assert 'make ci-status SHA="$SHA"' in runs
    assert 'make approvals-check RANGE="$RANGE"' in runs
    assert 'make release-notes V="$V" FROM="$FROM" TO="$TO"' in runs
    ci = next(s for s in plan_steps if "make ci-status" in s.get("run", ""))
    assert ci["if"] == "steps.plan.outputs.mode == 'normal'"
    digests = "\n".join(s.get("run", "") for s in jobs["digests"]["steps"])
    assert 'node scripts/staging-digests.mjs --sha "$SHA"' in digests
    download = next(
        s for s in jobs["digests"]["steps"] if "download-artifact" in s.get("uses", "")
    )
    assert download["with"]["run-id"] == "${{ steps.find.outputs.run-id }}"
    assert download["with"]["github-token"] == "${{ github.token }}"
    assert_workflow_policy(project, flow)


def test_release_without_web_skips_e2e(render, tmp_path):
    project = render_project(tmp_path / "api-only", answers_set="api-only")
    _, flow = release_workflow(project)
    assert "e2e" not in flow["jobs"]
    assert flow["jobs"]["image"]["needs"] == ["plan", "verify"]
    assert_workflow_policy(project, flow)


def test_release_passes_notes_through_files_only(render):
    _, flow = release_workflow(render(answers_set="full"))
    for job_name, job in flow["jobs"].items():
        for step in job.get("steps", []):
            assert "${{" not in step.get("run", ""), job_name
        assert "notes" not in str(job.get("outputs", {})), job_name
    upload = next(
        s
        for s in flow["jobs"]["plan"]["steps"]
        if "upload-artifact" in s.get("uses", "")
    )
    assert upload["with"]["name"] == "release-notes"
    assert upload["with"]["path"] == ".release/notes.md"
    assert upload["with"]["include-hidden-files"] is True
    publish = {s.get("id"): s for s in flow["jobs"]["publish"]["steps"]}
    assert "-F message=@.release/notes.md" in publish["tag"]["run"]
    assert "message=$" not in publish["tag"]["run"]
    release = publish["release"]["run"]
    assert "--notes-file .release/notes.md" in release
    assert "--verify-tag" in release and "--notes " not in release


@pytest.mark.parametrize(
    ("name", "first_job", "app_job"),
    [("promote.yml", "checks", "move"), ("release.yml", "plan", "publish")],
)
def test_deploy_workflows_check_the_app_secrets_first(render, name, first_job, app_job):
    flow = yaml.safe_load(
        (render(answers_set="full") / ".github/workflows" / name).read_text()
    )
    first = flow["jobs"][first_job]["steps"][0]
    assert first["id"] == "gate"
    assert set(first["env"]) == {"RENOVATE_APP_ID", "RENOVATE_APP_PRIVATE_KEY"}
    gate = next(s for s in flow["jobs"][app_job]["steps"] if s.get("id") == "gate")
    assert gate["run"] == first["run"]


def plain_workflow(project, name):
    text = (project / ".github/workflows" / name).read_text()
    return text, yaml.safe_load(text)


def test_template_update_workflow_triggers_and_permissions(render):
    project = render(answers_set="full")
    text, flow = plain_workflow(project, "template-update.yml")
    assert text.splitlines()[0] == "# managed by project-template: change it upstream"
    assert flow[True] == {
        "schedule": [{"cron": "0 5 * * 1"}],
        "workflow_dispatch": None,
    }
    assert flow["concurrency"] == {
        "group": "template-update",
        "cancel-in-progress": False,
    }
    assert list(flow["jobs"]) == ["template-update"]
    job = flow["jobs"]["template-update"]
    assert job["permissions"] == {"contents": "read", "issues": "write"}
    newer = next(s for s in job["steps"] if s.get("id") == "newer")
    assert newer["env"] == {"GH_TOKEN": "${{ secrets.TEMPLATE_READ_TOKEN }}"}
    issue = job["steps"][-1]
    assert issue["env"]["GH_TOKEN"] == "${{ secrets.GITHUB_TOKEN }}"
    assert "gh label create template-update" in issue["run"]
    assert_workflow_policy(project, flow)


def test_backmerge_and_template_update_pass_workflow_policy(render):
    project = render(answers_set="full")
    for name in ("backmerge.yml", "template-update.yml"):
        _, flow = plain_workflow(project, name)
        assert_workflow_policy(project, flow)
