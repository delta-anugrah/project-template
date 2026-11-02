import json
import re

import pytest
import yaml
from conftest import make

HEADER = "# managed by project-template: change it upstream"
IMAGE_PIN = re.compile(
    r"^RENOVATE = renovate/renovate:\d+\.\d+\.\d+@sha256:[0-9a-f]{64}$"
)
PINNED_ACTION = re.compile(r"^[\w.-]+/[\w.-]+@[0-9a-f]{40}$")


def renovate_config(project):
    return json.loads((project / "renovate.json").read_text())


def rules_for(config, **match):
    """The packageRules whose match keys equal the given ones."""
    return [
        rule
        for rule in config["packageRules"]
        if all(rule.get(key) == value for key, value in match.items())
    ]


def workflow(project):
    return yaml.safe_load((project / ".github/workflows/renovate.yml").read_text())


def test_renovate_has_spec_keys(render):
    config = renovate_config(render(answers_set="full"))
    assert config["extends"] == ["config:best-practices"]
    assert config["timezone"] == "Asia/Jakarta"
    assert config["schedule"] == ["before 9am on monday"]
    assert config["dependencyDashboard"] is True
    assert config["prConcurrentLimit"] == 5
    assert config["semanticCommits"] == "enabled"
    assert config["osvVulnerabilityAlerts"] is True
    assert config["baseBranchPatterns"] == ["dev"]
    assert "baseBranches" not in config
    assert config["automerge"] is False
    alerts = config["vulnerabilityAlerts"]
    assert alerts["labels"] == ["security"]
    assert alerts["schedule"] == []
    assert alerts["minimumReleaseAge"] is None


def test_renovate_holds_updates_for_three_days(render):
    config = renovate_config(render(answers_set="full"))
    (rule,) = [r for r in config["packageRules"] if "minimumReleaseAge" in r]
    assert rule["minimumReleaseAge"] == "3 days"
    assert {"npm", "docker", "github-tags", "node-version"} <= set(
        rule["matchDatasources"]
    )


def test_renovate_groups_minor_and_patch_per_manager_and_gates_majors(render):
    config = renovate_config(render(answers_set="full"))
    (grouped,) = rules_for(config, matchUpdateTypes=["minor", "patch"])
    assert "{{manager}}" in grouped["groupName"]
    (major,) = rules_for(config, matchUpdateTypes=["major"])
    assert major["dependencyDashboardApproval"] is True


def test_renovate_limits_node_to_lts_majors_in_one_group(render):
    config = renovate_config(render(answers_set="full"))
    (rule,) = rules_for(config, matchPackageNames=["node"])
    assert rule["groupName"] == "node"
    assert rule["matchDatasources"] == ["docker", "node-version"]
    allowed = rule["allowedVersions"]
    assert allowed.startswith("/") and allowed.endswith("/")
    even = re.compile(allowed[1:-1])
    assert all(even.match(v) for v in ("26.12.1", "24.0.0", "22.4.1"))
    assert not any(even.match(v) for v in ("25.1.0", "27.0.0", "23.9.0"))


def test_renovate_never_automerges_action_digests(render):
    config = renovate_config(render(answers_set="full"))
    assert config["automerge"] is False
    (rule,) = rules_for(config, matchManagers=["github-actions"])
    assert rule["matchUpdateTypes"] == ["digest", "pin", "pinDigest"]
    assert rule["automerge"] is False
    automerging = [r for r in config["packageRules"] if r.get("automerge") is True]
    assert automerging == []


def js_search(pattern, text):
    """Renovate runs JavaScript regexes; Python spells a named group (?P<name>...)."""
    return re.search(re.sub(r"\(\?<(?![=!])", "(?P<", pattern), text, re.MULTILINE)


def covers(manager, path):
    return any(re.search(p[1:-1], path) for p in manager["managerFilePatterns"])


def test_renovate_custom_managers_read_make_images_and_pnpm(render):
    managers = renovate_config(render(answers_set="full"))["customManagers"]
    assert all(m["customType"] == "regex" for m in managers)
    (image,) = [m for m in managers if covers(m, "Makefile")]
    assert covers(image, "Makefile") and covers(image, "make/docker.mk")
    assert not covers(image, "Dockerfile") and not covers(image, "docs/make/notes.md")
    digest = "sha256:" + "a1" * 32
    line = f"ZIZMOR = ghcr.io/zizmorcore/zizmor:1.31.1@{digest}"
    (pattern,) = image["matchStrings"]
    found = js_search(pattern, line)
    assert found["depName"] == "ghcr.io/zizmorcore/zizmor"
    assert found["currentValue"] == "1.31.1"
    assert found["currentDigest"] == digest
    assert not js_search(pattern, "IMAGE_PREFIX = demo-shop")
    (pnpm,) = [m for m in managers if m["datasourceTemplate"] == "npm"]
    assert covers(pnpm, "Dockerfile") and not covers(pnpm, "Makefile")
    (pattern,) = pnpm["matchStrings"]
    found = js_search(pattern, "ARG PNPM_VERSION=12.15.0")
    assert found["currentValue"] == "12.15.0"
    assert pnpm["depNameTemplate"] == "pnpm"
    (renovate,) = [m for m in managers if covers(m, ".github/workflows/renovate.yml")]
    (pattern,) = renovate["matchStrings"]
    found = js_search(pattern, "          renovate-version: 44.169.0")
    assert found["currentValue"] == "44.169.0"
    assert renovate["depNameTemplate"] == "ghcr.io/renovatebot/renovate"


def test_pnpm_policy_keys(render):
    project = render(answers_set="full")
    ws = yaml.safe_load((project / "pnpm-workspace.yaml").read_text())
    assert ws["minimumReleaseAge"] == 4320
    assert ws["minimumReleaseAgeExclude"] == ["@demo-shop/*"]
    assert ws["saveExact"] is True
    assert ws["allowBuilds"]
    assert all(value is False for value in ws["allowBuilds"].values())


def test_pnpm_exclude_follows_the_project_slug(render):
    project = render(answers_set="full", answers={"project_slug": "other-shop"})
    ws = yaml.safe_load((project / "pnpm-workspace.yaml").read_text())
    assert ws["minimumReleaseAgeExclude"] == ["@other-shop/*"]


def test_renovate_workflow_triggers_and_permissions(render):
    flow = workflow(render(answers_set="full"))
    assert flow[True]["schedule"] == [{"cron": "0 1 * * 1"}]
    assert "workflow_dispatch" in flow[True]
    assert set(flow[True]) == {"schedule", "workflow_dispatch"}
    assert flow["permissions"] == {}
    (job,) = flow["jobs"].values()
    assert job["permissions"] == {"contents": "read"}
    assert job["timeout-minutes"]


def test_renovate_workflow_skips_without_app_secrets(render):
    flow = workflow(render(answers_set="full"))
    (job,) = flow["jobs"].values()
    gate = next(step for step in job["steps"] if step.get("id") == "gate")
    assert (
        "RENOVATE_APP_ID" in gate["env"] and "RENOVATE_APP_PRIVATE_KEY" in gate["env"]
    )
    assert gate["env"]["RENOVATE_APP_ID"] == "${{ secrets.RENOVATE_APP_ID }}"
    assert (
        gate["env"]["RENOVATE_APP_PRIVATE_KEY"]
        == "${{ secrets.RENOVATE_APP_PRIVATE_KEY }}"
    )
    assert '[ -z "$RENOVATE_APP_ID" ]' in gate["run"]
    assert '[ -z "$RENOVATE_APP_PRIVATE_KEY" ]' in gate["run"]
    assert "::notice::" in gate["run"]
    assert 'echo "run=false"' in gate["run"] and 'echo "run=true"' in gate["run"]
    later = job["steps"][job["steps"].index(gate) + 1 :]
    assert later
    for step in later:
        assert step["if"] == "steps.gate.outputs.run == 'true'", step


def test_renovate_workflow_runs_renovate_for_this_repo(render):
    flow = workflow(render(answers_set="full"))
    (job,) = flow["jobs"].values()
    token = next(
        s for s in job["steps"] if "create-github-app-token" in s.get("uses", "")
    )
    assert token["with"]["private-key"] == "${{ secrets.RENOVATE_APP_PRIVATE_KEY }}"
    assert token["with"]["app-id"] == "${{ secrets.RENOVATE_APP_ID }}"
    granted = {k: v for k, v in token["with"].items() if k.startswith("permission-")}
    assert granted == {
        "permission-checks": "write",
        "permission-contents": "write",
        "permission-issues": "write",
        "permission-pull-requests": "write",
        "permission-statuses": "write",
        "permission-vulnerability-alerts": "read",
        "permission-workflows": "write",
    }
    run = next(
        s for s in job["steps"] if "renovatebot/github-action" in s.get("uses", "")
    )
    assert run["with"]["token"] == f"${{{{ steps.{token['id']}.outputs.token }}}}"
    assert re.fullmatch(r"\d+\.\d+\.\d+", run["with"]["renovate-version"])
    assert run["env"]["RENOVATE_REPOSITORIES"] == "${{ github.repository }}"
    for step in job["steps"]:
        if "uses" in step:
            assert PINNED_ACTION.match(step["uses"]), step["uses"]


def test_renovate_files_are_template_owned(render):
    project = render(answers_set="full")
    owned = (project / ".template-owned").read_text().splitlines()
    assert "renovate.json" in owned
    assert "make/**" in owned
    text = (project / "make/supply-chain.mk").read_text()
    assert text.splitlines()[0] == HEADER


def test_check_renovate_runs_the_pinned_strict_validator(render):
    project = render(answers_set="full")
    text = (project / "make/supply-chain.mk").read_text()
    assert any(IMAGE_PIN.match(line) for line in text.splitlines())
    recipe = make(project, "-n", "check-renovate").stdout
    assert "--entrypoint renovate-config-validator" in recipe
    assert recipe.strip().endswith("--strict renovate.json")
    assert "docker run --rm" in recipe and ":/repo" in recipe


def test_ci_runs_check_renovate_next_to_lint_workflows(render):
    project = render(answers_set="full")
    ci = next(
        line
        for line in (project / "Makefile").read_text().splitlines()
        if line.startswith("ci:")
    )
    assert ci.split("##")[0].split() == [
        "ci:",
        "check",
        "lint-workflows",
        "check-renovate",
    ]
    dry = make(project, "-n", "ci").stdout
    assert "renovate-config-validator" in dry
    # check stays Docker-free; the validator needs Docker so it belongs to ci only.
    assert "renovate-config-validator" not in make(project, "-n", "check").stdout


@pytest.mark.parametrize("answers_set", ["full", "free", "web-only"])
def test_renovate_files_render_in_every_set(render, answers_set):
    project = render(answers_set=answers_set)
    assert (project / "renovate.json").is_file()
    assert (project / ".github/workflows/renovate.yml").is_file()
    assert (project / "make/supply-chain.mk").is_file()


@pytest.mark.integration
def test_check_renovate_accepts_the_config_and_rejects_a_bad_one(render):
    project = render(answers_set="free")
    ok = make(project, "check-renovate")
    assert ok.returncode == 0, ok.stdout + ok.stderr
    config = renovate_config(project)
    config["notARenovateKey"] = True
    (project / "renovate.json").write_text(json.dumps(config))
    bad = make(project, "check-renovate")
    assert bad.returncode != 0


def test_renovate_groups_every_pnpm_pin_in_one_pr(render):
    config = renovate_config(render(answers_set="full"))
    (rule,) = rules_for(config, matchPackageNames=["pnpm"])
    assert rule["groupName"] == "pnpm"
