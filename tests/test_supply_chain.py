import http.server
import json
import os
import re
import threading
import tomllib

import pytest
import yaml
from conftest import ROOT, make, run

HEADER = "# managed by project-template: change it upstream"
IMAGE_PIN = re.compile(
    r"^RENOVATE = ghcr\.io/renovatebot/renovate:\d+\.\d+\.\d+@sha256:[0-9a-f]{64}$"
)
OSV_PIN = re.compile(
    r"^OSV_SCANNER = ghcr\.io/google/osv-scanner:v\d+\.\d+\.\d+@sha256:[0-9a-f]{64}$"
)
GRYPE_PIN = re.compile(r"^GRYPE = anchore/grype:v\d+\.\d+\.\d+@sha256:[0-9a-f]{64}$")
OLD_ALPINE = "alpine:3.12.0@sha256:185518070891758909c9f839cf4ca393ee977ac378609f700f60a771a2dfe321"
GITLEAKS_VERSION = re.compile(r"^\d+\.\d+\.\d+$")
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


# Renovate compiles each matchString with the "g" flag only, so ^ and $ anchor to the whole file.
JS_MATCH_ALL = """
const { pattern, text } = JSON.parse(require("fs").readFileSync(0, "utf8"));
const found = [...text.matchAll(new RegExp(pattern, "g"))].map((m) => m.groups);
process.stdout.write(JSON.stringify(found));
"""
PINNED_IMAGE = re.compile(
    r"^[A-Z][A-Z0-9_]* = ([^\s:@]+):([^\s@]+)@(sha256:[a-f0-9]{64})$", re.MULTILINE
)


def js_match_all(pattern, text):
    """Every match of a Renovate matchString over a whole file, run by node as Renovate does."""
    result = run(
        ["node", "-e", JS_MATCH_ALL],
        stdin=json.dumps({"pattern": pattern, "text": text}),
    )
    assert result.returncode == 0, result.stderr
    return json.loads(result.stdout)


def covers(manager, path):
    return any(re.search(p[1:-1], path) for p in manager["managerFilePatterns"])


def make_files(project):
    return [project / "Makefile", *sorted((project / "make").glob("*.mk"))]


def test_renovate_custom_managers_target_the_right_files(render):
    managers = renovate_config(render(answers_set="full"))["customManagers"]
    assert all(m["customType"] == "regex" for m in managers)
    (image,) = [m for m in managers if covers(m, "Makefile")]
    assert covers(image, "make/docker.mk")
    assert not covers(image, "Dockerfile") and not covers(image, "docs/make/notes.md")
    (pnpm,) = [m for m in managers if m["datasourceTemplate"] == "npm"]
    assert covers(pnpm, "Dockerfile") and not covers(pnpm, "Makefile")
    assert pnpm["depNameTemplate"] == "pnpm"


@pytest.mark.parametrize("answers_set", ["full", "api-only", "web-only", "worker-only"])
def test_renovate_reads_every_image_pin_in_the_make_files(render, answers_set):
    project = render(answers_set=answers_set)
    managers = renovate_config(project)["customManagers"]
    (image,) = [m for m in managers if covers(m, "Makefile")]
    (pattern,) = image["matchStrings"]
    for path in make_files(project):
        text = path.read_text()
        expected = [
            {"depName": d, "currentValue": v, "currentDigest": h}
            for d, v, h in PINNED_IMAGE.findall(text)
        ]
        assert js_match_all(pattern, text) == expected, path.name
    pins = "".join(p.read_text() for p in make_files(project))
    assert len(PINNED_IMAGE.findall(pins)) >= 5
    assert not js_match_all(pattern, "IMAGE_PREFIX = demo-shop\n")


def test_git_cliff_pin_is_read_by_renovate(render):
    project = render(answers_set="full")
    managers = renovate_config(project)["customManagers"]
    (image,) = [m for m in managers if covers(m, "Makefile")]
    assert covers(image, "make/release.mk")
    (pattern,) = image["matchStrings"]
    text = (project / "make/release.mk").read_text()
    [found] = js_match_all(pattern, text)
    assert found["depName"] == "orhunp/git-cliff"
    assert re.fullmatch(r"\d+\.\d+\.\d+", found["currentValue"])
    assert re.fullmatch(r"sha256:[0-9a-f]{64}", found["currentDigest"])
    assert text.count("orhunp/git-cliff") == 1


def test_renovate_reads_the_dockerfile_pnpm_pin(render):
    project = render(answers_set="full")
    managers = renovate_config(project)["customManagers"]
    (pnpm,) = [m for m in managers if m["datasourceTemplate"] == "npm"]
    (pattern,) = pnpm["matchStrings"]
    version = json.loads((project / "package.json").read_text())["packageManager"]
    found = js_match_all(pattern, (project / "Dockerfile").read_text())
    assert found == [{"currentValue": version.split("@")[1]}]


def test_renovate_reads_the_workflow_version_from_the_same_registry_as_make(render):
    project = render(answers_set="full")
    managers = renovate_config(project)["customManagers"]
    (renovate,) = [m for m in managers if covers(m, ".github/workflows/renovate.yml")]
    (pattern,) = renovate["matchStrings"]
    text = (project / ".github/workflows/renovate.yml").read_text()
    (found,) = js_match_all(pattern, text)
    pins = PINNED_IMAGE.findall((project / "make/supply-chain.mk").read_text())
    (make_pin,) = [pin for pin in pins if pin[0].endswith("/renovate")]
    assert renovate["depNameTemplate"] == make_pin[0]
    assert found["currentValue"] == make_pin[1]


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


def test_ci_runs_check_renovate_and_audit_after_check(render):
    project = render(answers_set="full")
    ci = next(
        line
        for line in (project / "Makefile").read_text().splitlines()
        if line.startswith("ci:")
    )
    assert ci.split("##")[0].split() == [
        "ci:",
        "check",
        "check-renovate",
        "audit",
    ]
    dry = make(project, "-n", "ci").stdout
    assert "renovate-config-validator" in dry
    assert "scripts/check-osv.mjs" in dry
    # check stays Docker-free; the validator needs Docker so it belongs to ci only.
    assert "renovate-config-validator" not in make(project, "-n", "check").stdout
    assert "osv-scanner" not in make(project, "-n", "check").stdout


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


def make_lines(project):
    return (project / "make/supply-chain.mk").read_text().splitlines()


def test_audit_runs_the_pinned_osv_scanner_into_the_judge(render):
    project = render(answers_set="full")
    assert any(OSV_PIN.match(line) for line in make_lines(project))
    recipe = make(project, "-n", "audit").stdout
    assert "docker run --rm" in recipe and ":/repo:ro" in recipe
    assert (
        "scan source --lockfile pnpm-lock.yaml --format json"
        " --config osv-scanner.toml --licenses --all-packages"
    ) in recipe
    assert recipe.strip().endswith("| node scripts/check-osv.mjs")


def test_audit_joins_ci_and_leaves_check_free_of_docker(render):
    project = render(answers_set="full")
    assert "check-osv" not in make(project, "-n", "check").stdout
    assert "check-osv" in make(project, "-n", "ci").stdout


def test_secrets_scan_needs_a_range(render):
    project = render(answers_set="full")
    refused = make(project, "secrets-scan")
    assert refused.returncode != 0
    assert "RANGE" in refused.stderr
    blank = make(project, "secrets-scan", "RANGE=")
    assert blank.returncode != 0
    recipe = make(project, "-n", "secrets-scan", "RANGE=aaa..bbb").stdout
    assert 'gitleaks git --log-opts="aaa..bbb" --redact --no-banner' in recipe


def test_osv_config_is_project_data(render):
    copier = yaml.safe_load((ROOT / "copier.yml").read_text())
    assert "osv-scanner.toml" in copier["_skip_if_exists"]
    project = render(answers_set="full")
    assert "osv-scanner.toml" not in (project / ".template-owned").read_text().split()
    text = (project / "osv-scanner.toml").read_text()
    assert HEADER not in text
    assert "project owns" in text.splitlines()[0]
    overrides = tomllib.loads(text)["PackageOverrides"]
    assert overrides
    for override in overrides:
        assert override["reason"] and override["ecosystem"] == "npm"
        assert override["license"]["override"]


def gitleaks_action(project):
    path = project / ".github/actions/setup-gitleaks/action.yml"
    return path.read_text(), yaml.safe_load(path.read_text())


def test_gitleaks_action_verifies_checksum(render):
    text, action = gitleaks_action(render(answers_set="full"))
    assert text.splitlines()[0] == HEADER
    assert action["runs"]["using"] == "composite"
    (step,) = action["runs"]["steps"]
    assert step["shell"] == "bash"
    assert GITLEAKS_VERSION.match(step["env"]["GITLEAKS_VERSION"])
    run = step["run"]
    assert "gitleaks_${GITLEAKS_VERSION}_checksums.txt" in run
    assert "sha256sum -c -" in run
    # The archive is verified before it is unpacked, and it never lands in the checkout.
    assert run.index("sha256sum -c -") < run.index("tar -xzf")
    assert "RUNNER_TEMP" in run or "mktemp" in run


def test_gitleaks_version_matches_template_ci(render):
    _, action = gitleaks_action(render(answers_set="full"))
    (step,) = action["runs"]["steps"]
    ci = yaml.safe_load((ROOT / ".github/workflows/template-ci.yml").read_text())
    pins = {
        job["env"]["GITLEAKS_VERSION"]
        for job in ci["jobs"].values()
        if "GITLEAKS_VERSION" in job.get("env", {})
    }
    assert pins == {step["env"]["GITLEAKS_VERSION"]}


@pytest.mark.parametrize("answers_set", ["full", "free", "web-only"])
def test_audit_files_render_in_every_set(render, answers_set):
    project = render(answers_set=answers_set)
    assert (project / "osv-scanner.toml").is_file()
    assert (project / "scripts/check-osv.mjs").is_file()
    assert (project / ".github/actions/setup-gitleaks/action.yml").is_file()


def test_scan_image_runs_the_pinned_grype_with_the_gate_flags(render):
    project = render(answers_set="full")
    assert any(GRYPE_PIN.match(line) for line in make_lines(project))
    recipe = make(project, "-n", "scan-image", "IMAGE=demo:1").stdout
    assert "docker run --rm" in recipe
    assert "/var/run/docker.sock" in recipe
    assert ".grype.yaml" in recipe
    assert "--config .grype.yaml --only-fixed --fail-on high" in recipe
    assert recipe.strip().endswith(" demo:1")
    # One named volume keeps the vulnerability database between scans.
    assert "grype-db" in recipe and "GRYPE_DB_CACHE_DIR" in recipe


def test_scan_image_needs_the_grype_config(render):
    project = render(answers_set="full")
    (project / ".grype.yaml").unlink()
    refused = make(project, "scan-image", "IMAGE=demo:1")
    assert refused.returncode != 0
    assert ".grype.yaml" in refused.stderr
    assert "docker" not in refused.stdout


@pytest.mark.parametrize("image", [None, ""])
def test_scan_image_needs_an_image(render, image):
    project = render(answers_set="full")
    args = [] if image is None else [f"IMAGE={image}"]
    refused = make(project, "scan-image", *args)
    assert refused.returncode != 0
    assert "IMAGE" in refused.stderr


@pytest.mark.parametrize(
    ("answers_set", "targets"),
    [
        ("full", ("api", "web", "worker", "migrator")),
        ("web-only", ("web",)),
    ],
)
def test_scan_checks_every_image_make_build_tags(render, answers_set, targets):
    dry = make(render(answers_set=answers_set), "-n", "scan").stdout
    scanned = re.findall(r"IMAGE=demo-shop-(\w+):local", dry)
    assert scanned == list(targets)


def test_scan_needs_docker_so_check_and_ci_leave_it_out(render):
    project = render(answers_set="full")
    for goal in ("check", "ci"):
        dry = make(project, "-n", goal).stdout
        assert "anchore/grype" not in dry and "scan-image" not in dry
    assert "check-grype-ignores.mjs" in make(project, "-n", "check").stdout
    assert "check-grype-ignores.mjs" in make(project, "-n", "ci").stdout


def test_grype_config_is_project_data(render):
    copier = yaml.safe_load((ROOT / "copier.yml").read_text())
    assert ".grype.yaml" in copier["_skip_if_exists"]
    project = render(answers_set="full")
    assert ".grype.yaml" not in (project / ".template-owned").read_text().split()
    text = (project / ".grype.yaml").read_text()
    assert HEADER not in text
    assert "project owns" in text.splitlines()[0]
    for entry in yaml.safe_load(text)["ignore"]:
        assert entry["reason"].startswith("expires="), entry
    assert (project / "scripts/check-grype-ignores.mjs").is_file()


@pytest.mark.parametrize("answers_set", ["full", "free", "web-only"])
def test_grype_files_render_in_every_set(render, answers_set):
    project = render(answers_set=answers_set)
    assert (project / ".grype.yaml").is_file()
    assert "scan-image" in make(project, "help").stdout


@pytest.mark.integration
def test_scan_image_fails_on_a_known_vulnerable_image(render):
    project = render(answers_set="free")
    scan = make(project, "scan-image", f"IMAGE={OLD_ALPINE}")
    # make reports a failed recipe as 2, which is also grype's fail-on code; the stderr line shows grype caused it.
    assert scan.returncode == 2, scan.stdout + scan.stderr
    assert (
        "discovered vulnerabilities at or above the severity threshold" in scan.stderr
    )
    assert "CVE-" in scan.stdout, scan.stdout + scan.stderr


IMAGE_SETS = [
    ("full", ["api", "web", "worker", "migrator"]),
    ("api-only", ["api", "migrator"]),
    ("web-only", ["web"]),
    ("worker-only", ["worker", "migrator"]),
]
DIGEST = "sha256:" + "a" * 64


def image_workflow(project):
    path = project / ".github/workflows/_image.yml"
    return path.read_text(), yaml.safe_load(path.read_text())


def build_job(flow):
    return flow["jobs"]["build"]


def step_using(job, action):
    (found,) = [s for s in job["steps"] if s.get("uses", "").startswith(action)]
    return found


def run_texts(flow):
    return [
        s["run"] for job in flow["jobs"].values() for s in job["steps"] if "run" in s
    ]


@pytest.mark.parametrize(("answers_set", "targets"), IMAGE_SETS)
def test_image_workflow_targets_match_components(render, answers_set, targets):
    project = render(answers_set=answers_set)
    _, flow = image_workflow(project)
    assert build_job(flow)["strategy"]["matrix"]["target"] == targets
    # make scan walks IMAGE_TARGETS, so the workflow and make build the same images in the same order.
    dry = make(project, "-n", "scan").stdout
    assert re.findall(r"IMAGE=demo-shop-(\w+):local", dry) == targets
    expected = " ".join(targets)
    (collect,) = [
        s for s in flow["jobs"]["digests"]["steps"] if s.get("id") == "collect"
    ]
    assert collect["env"]["TARGETS"] == expected


def test_image_workflow_only_runs_when_called_or_dispatched(render):
    text, flow = image_workflow(render(answers_set="full"))
    assert text.splitlines()[0] == HEADER
    assert set(flow[True]) == {"workflow_call", "workflow_dispatch"}
    call = flow[True]["workflow_call"]
    assert call["inputs"]["sha"]["required"] is True
    assert call["inputs"]["sha"]["type"] == "string"
    assert call["outputs"]["digests"]["value"] == (
        "${{ jobs.digests.outputs.digests }}"
    )
    assert flow[True]["workflow_dispatch"]["inputs"]["sha"]["type"] == "string"
    assert flow["permissions"] == {}


def test_image_workflow_grants_packages_write_to_the_build_only(render):
    _, flow = image_workflow(render(answers_set="full"))
    assert build_job(flow)["permissions"] == {"contents": "read", "packages": "write"}
    for name, job in flow["jobs"].items():
        assert job["timeout-minutes"], name
        if name != "build":
            assert job["permissions"] == {"contents": "read"}, name
    checkouts = [
        s
        for job in flow["jobs"].values()
        for s in job["steps"]
        if s.get("uses", "").startswith("actions/checkout@")
    ]
    assert len(checkouts) == 3
    for checkout in checkouts:
        assert checkout["with"]["persist-credentials"] is False
        assert checkout["with"]["ref"] == "${{ inputs.sha || github.sha }}"


def test_image_workflow_attests_sbom_and_provenance(render):
    _, flow = image_workflow(render(answers_set="full"))
    job = build_job(flow)
    names = [s.get("uses", "").split("@")[0] for s in job["steps"]]
    assert names.index("docker/setup-buildx-action") < names.index(
        "docker/build-push-action"
    )
    assert names.index("docker/login-action") < names.index("docker/build-push-action")
    login = step_using(job, "docker/login-action")["with"]
    assert login["registry"] == "ghcr.io"
    assert login["password"] == "${{ secrets.GITHUB_TOKEN }}"
    build = step_using(job, "docker/build-push-action")
    with_ = build["with"]
    assert with_["target"] == "${{ matrix.target }}"
    assert with_["push"] is True
    assert with_["sbom"] is True
    assert with_["provenance"] == "mode=max"
    assert (
        with_["tags"]
        == "${{ steps.meta.outputs.image }}:sha-${{ steps.meta.outputs.sha }}"
    )
    assert with_["cache-from"].startswith("type=gha")
    assert with_["cache-to"].startswith("type=gha")
    assert "${{ matrix.target }}" in with_["cache-from"]
    args = with_["build-args"]
    assert "APP_VERSION=${{ steps.meta.outputs.version }}" in args
    assert "GIT_SHA=${{ steps.meta.outputs.sha }}" in args
    assert build["id"] == "build"


def test_image_workflow_names_images_after_the_lowercased_repository(render):
    _, flow = image_workflow(render(answers_set="full"))
    (meta,) = [s for s in build_job(flow)["steps"] if s.get("id") == "meta"]
    assert meta["env"]["REPOSITORY"] == "${{ github.repository }}"
    assert meta["env"]["SHA"] == "${{ inputs.sha || github.sha }}"
    run = meta["run"]
    assert "ghcr.io/${repo}/${TARGET}" in run
    assert "tr '[:upper:]' '[:lower:]'" in run
    assert "[0-9a-f]{40}" in run
    assert "package.json" in run


def test_image_workflow_scans_by_digest(render):
    _, flow = image_workflow(render(answers_set="full"))
    job = build_job(flow)
    steps = job["steps"]
    (scan,) = [s for s in steps if "make scan-image" in s.get("run", "")]
    assert scan["run"].strip() == 'make scan-image IMAGE="registry:${IMAGE}@${DIGEST}"'
    assert scan["env"]["IMAGE"] == "${{ steps.meta.outputs.image }}"
    assert scan["env"]["DIGEST"] == "${{ steps.build.outputs.digest }}"
    # grype pulls from the registry, so the image need not be in the local daemon.
    assert scan["env"]["GRYPE_REGISTRY_AUTH_AUTHORITY"] == "ghcr.io"
    assert scan["env"]["GRYPE_REGISTRY_AUTH_USERNAME"] == "${{ github.actor }}"
    assert scan["env"]["GRYPE_REGISTRY_AUTH_PASSWORD"] == "${{ secrets.GITHUB_TOKEN }}"
    assert steps.index(step_using(job, "docker/build-push-action")) < steps.index(scan)
    # A digest that is not the build's own never reaches the scan or the output.
    upload = step_using(job, "actions/upload-artifact")
    assert steps.index(scan) < steps.index(upload)


def test_image_workflow_keeps_the_token_out_of_scripts(render):
    text, flow = image_workflow(render(answers_set="full"))
    for script in run_texts(flow):
        assert "secrets." not in script and "${{" not in script
    token = "${{ secrets.GITHUB_TOKEN }}"
    job = build_job(flow)
    holders = [
        step.get("name") or step["uses"].split("@")[0]
        for step in job["steps"]
        if token in str(step.get("with", {})) or token in str(step.get("env", {}))
    ]
    assert holders == ["docker/login-action", "Scan the pushed digest"]
    assert step_using(job, "docker/login-action")["with"]["password"] == token
    (scan,) = [s for s in job["steps"] if s.get("name") == "Scan the pushed digest"]
    assert scan["env"]["GRYPE_REGISTRY_AUTH_PASSWORD"] == token
    assert text.count(token) == len(holders)


def test_image_workflow_checks_grype_ignores_before_any_build(render):
    _, flow = image_workflow(render(answers_set="full"))
    assert build_job(flow)["needs"] == "ignores"
    runs = "\n".join(s.get("run", "") for s in flow["jobs"]["ignores"]["steps"])
    assert "make check-grype-ignores" in runs
    assert "pnpm install --frozen-lockfile" in runs


def test_image_workflow_digests_job_collects_every_target(render):
    _, flow = image_workflow(render(answers_set="full"))
    job = flow["jobs"]["digests"]
    assert job["needs"] == "build"
    upload = step_using(build_job(flow), "actions/upload-artifact")
    assert upload["with"]["name"] == "digest-${{ inputs.name }}-${{ matrix.target }}"
    assert upload["with"]["if-no-files-found"] == "error"
    download = step_using(job, "actions/download-artifact")
    assert download["with"]["pattern"] == "digest-${{ inputs.name }}-*"
    assert download["with"]["merge-multiple"] is True
    assert job["outputs"] == {"digests": "${{ steps.collect.outputs.digests }}"}
    (collect,) = [s for s in job["steps"] if s.get("id") == "collect"]
    assert "node scripts/collect-image-digests.mjs" in collect["run"]


def test_image_workflow_pins_every_action(render):
    text, flow = image_workflow(render(answers_set="full"))
    uses = {
        s["uses"] for job in flow["jobs"].values() for s in job["steps"] if "uses" in s
    }
    assert uses
    for ref in uses:
        assert PINNED_ACTION.match(ref), ref
    for line in text.splitlines():
        if "uses:" in line and "@" in line:
            assert re.search(r"# v\d+\.\d+\.\d+$", line), line


def test_image_workflow_never_uses_cosign_keyless(render):
    text, flow = image_workflow(render(answers_set="full"))
    lowered = text.lower()
    assert "sigstore" not in lowered
    assert "id-token" not in lowered
    for script in run_texts(flow):
        assert "cosign sign" not in script or "--key" in script
    # BuildKit attestations are the only signature-like output.
    assert "cosign" not in lowered


def test_scan_image_forwards_registry_auth_by_name_only(render):
    project = render(answers_set="full")
    plain = make(project, "-n", "scan-image", "IMAGE=demo:1").stdout
    assert "GRYPE_REGISTRY_AUTH" not in plain
    secret = "ghs_notarealtoken"
    env = {
        "GRYPE_REGISTRY_AUTH_AUTHORITY": "ghcr.io",
        "GRYPE_REGISTRY_AUTH_USERNAME": "octocat",
        "GRYPE_REGISTRY_AUTH_PASSWORD": secret,
    }
    auth = make(project, "-n", "scan-image", "IMAGE=demo:1", extra_env=env).stdout
    for name in env:
        assert f" -e {name} " in auth
    # docker run -e NAME reads the value from the environment, so it stays off the command line.
    assert secret not in auth and "octocat" not in auth


def test_collect_image_digests_prints_one_json_object(render, tmp_path):
    project = render(answers_set="full")
    out = tmp_path / "digests"
    out.mkdir()
    for target in ("web", "api"):
        (out / target).write_text(DIGEST + "\n")
    done = run(
        ["node", "scripts/collect-image-digests.mjs", str(out), "api", "web"],
        cwd=project,
    )
    assert done.returncode == 0, done.stderr
    assert json.loads(done.stdout) == {"api": DIGEST, "web": DIGEST}
    assert done.stdout == f'{{"api":"{DIGEST}","web":"{DIGEST}"}}\n'
    (out / "web").unlink()
    missing = run(
        ["node", "scripts/collect-image-digests.mjs", str(out), "api", "web"],
        cwd=project,
    )
    assert missing.returncode == 1 and missing.stdout == ""
    assert "web: no digest was recorded" in missing.stderr


@pytest.mark.parametrize("answers_set", ["full", "free", "web-only"])
def test_image_workflow_renders_in_every_set(render, answers_set):
    project = render(answers_set=answers_set)
    text = (project / ".github/workflows/_image.yml").read_text()
    # prettier --check in make ci rejects a trailing blank line.
    assert text.endswith("\n") and not text.endswith("\n\n")
    assert not list((project / ".github/workflows").glob("*.jinja"))
    checked = run(["node", "scripts/check-workflows.mjs"], cwd=project)
    assert checked.returncode == 0, checked.stderr


def scheduled_workflow(project, name):
    return yaml.safe_load((project / ".github/workflows" / name).read_text())


def step_runs(flow, job):
    return "\n".join(s.get("run", "") for s in flow["jobs"][job]["steps"])


@pytest.mark.parametrize(("answers_set", "targets"), IMAGE_SETS)
def test_cleanup_workflow_covers_the_image_targets(render, answers_set, targets):
    flow = scheduled_workflow(render(answers_set=answers_set), "ghcr-cleanup.yml")
    assert flow["jobs"]["cleanup"]["strategy"]["matrix"]["target"] == targets
    assert flow["jobs"]["cleanup"]["strategy"]["fail-fast"] is False


def test_cleanup_is_dry_run_without_the_variable(render, tmp_path):
    project = render(answers_set="full")
    flow = scheduled_workflow(project, "ghcr-cleanup.yml")
    (step,) = [
        s
        for s in flow["jobs"]["cleanup"]["steps"]
        if "ghcr-cleanup" in s.get("run", "")
    ]
    assert step["env"]["APPLY"] == "${{ vars.GHCR_CLEANUP_APPLY }}"
    assert step["env"]["GH_TOKEN"] == "${{ secrets.GITHUB_TOKEN }}"
    assert step["env"]["REPOSITORY"] == "${{ github.repository }}"
    assert step["env"]["TARGET"] == "${{ matrix.target }}"

    versions = tmp_path / "versions.ndjson"
    lines = [
        {"id": i, "tags": [f"sha-{i:040d}"], "created": f"2026-01-01T00:{i:02d}:00Z"}
        for i in range(1, 23)
    ]
    lines.append({"id": 900, "tags": ["v0.1.0"], "created": "2020-01-01T00:00:00Z"})
    versions.write_text("\n".join(json.dumps(line) for line in lines) + "\n")
    fake = tmp_path / "bin"
    fake.mkdir()
    gh = fake / "gh"
    gh.write_text(
        "#!/bin/bash\n"
        'echo "$*" >> "$FAKE_GH_LOG"\n'
        'case "$*" in\n'
        '  "api users/acme --jq .type") echo Organization ;;\n'
        '  *"-X DELETE"*) ;;\n'
        '  *"--paginate"*) [ -n "$FAKE_GH_MISSING" ] && { echo "gh: Not Found (HTTP 404)" >&2; exit 1; }; cat "$FAKE_GH_VERSIONS" ;;\n'
        "  *) exit 9 ;;\n"
        "esac\n"
    )
    gh.chmod(0o755)

    def cleanup(apply=None, missing=""):
        log = tmp_path / "gh.log"
        log.write_text("")
        env = {
            **os.environ,
            "PATH": f"{fake}:{os.environ['PATH']}",
            "FAKE_GH_LOG": str(log),
            "FAKE_GH_VERSIONS": str(versions),
            "FAKE_GH_MISSING": missing,
        }
        if apply is not None:
            env["APPLY"] = apply
        done = run(
            ["node", "scripts/ghcr-cleanup.mjs", "acme/Demo-Shop", "api"],
            cwd=project,
            env=env,
        )
        return done, log.read_text().splitlines()

    package = "orgs/acme/packages/container/demo-shop%2Fapi/versions"
    for apply in (None, "", "false", "TRUE", "1"):
        done, calls = cleanup(apply)
        assert done.returncode == 0, done.stderr
        assert not [c for c in calls if "DELETE" in c], apply
        assert "would delete 2 versions" in done.stdout
        assert "GHCR_CLEANUP_APPLY" in done.stdout
        assert [c for c in calls if "--paginate" in c and package in c]

    done, calls = cleanup("true")
    assert done.returncode == 0, done.stderr
    assert [c for c in calls if "DELETE" in c] == [
        f"api -X DELETE {package}/2",
        f"api -X DELETE {package}/1",
    ]

    done, calls = cleanup("true", missing="1")
    assert done.returncode == 0, done.stderr
    assert "::warning::" in done.stdout and "::notice::" not in done.stdout
    assert "missing or the token cannot see it" in done.stdout
    assert "Actions access" in done.stdout
    assert not [c for c in calls if "DELETE" in c]


def serve_eol(tmp_path, payloads):
    """Serves {product: json} like endoflife.date/api; a product missing from the map answers 404."""

    class Handler(http.server.BaseHTTPRequestHandler):
        def do_GET(self):
            product = self.path.rsplit("/", 1)[-1].removesuffix(".json")
            body = payloads.get(product)
            self.send_response(200 if body is not None else 404)
            self.end_headers()
            self.wfile.write(json.dumps(body).encode() if body is not None else b"{}")

        def log_message(self, *args):
            pass

    server = http.server.HTTPServer(("127.0.0.1", 0), Handler)
    threading.Thread(target=server.serve_forever, daemon=True).start()
    return server


def run_eol(project, base):
    env = {**os.environ, "EOL_API_BASE": base}
    return run(["node", "scripts/check-eol.mjs"], cwd=project, env=env)


def test_check_eol_prints_findings_as_json(render, tmp_path):
    project = render(answers_set="full")
    payloads = {
        "nodejs": [{"cycle": "26", "eol": "2000-01-01"}],
        "postgresql": [{"cycle": "18", "eol": "2999-01-01"}],
        "debian": [{"cycle": "13", "codename": "Trixie", "eol": False}],
    }
    server = serve_eol(tmp_path, payloads)
    try:
        done = run_eol(project, f"http://127.0.0.1:{server.server_port}")
    finally:
        server.shutdown()
    assert done.returncode == 0, done.stderr
    (finding,) = json.loads(done.stdout)
    assert finding["name"] == "nodejs" and finding["cycle"] == "26"
    assert finding["eol"] == "2000-01-01" and finding["daysLeft"] < 0


def test_check_eol_fails_without_findings_when_the_api_is_down(render, tmp_path):
    project = render(answers_set="full")
    server = serve_eol(tmp_path, {})
    try:
        missing = run_eol(project, f"http://127.0.0.1:{server.server_port}")
    finally:
        server.shutdown()
    unreachable = run_eol(project, "http://127.0.0.1:1")
    for done in (missing, unreachable):
        assert done.returncode == 1 and done.stdout == ""
        assert "check-eol:" in done.stderr


def test_check_eol_fails_when_a_cycle_is_unknown_to_the_api(render, tmp_path):
    project = render(answers_set="full")
    payloads = {
        "nodejs": [{"cycle": "26", "eol": False}],
        "postgresql": [{"cycle": "99", "eol": False}],
        "debian": [{"cycle": "13", "codename": "Trixie", "eol": False}],
    }
    server = serve_eol(tmp_path, payloads)
    try:
        done = run_eol(project, f"http://127.0.0.1:{server.server_port}")
    finally:
        server.shutdown()
    assert done.returncode == 1 and done.stdout == ""
    assert "postgresql 18" in done.stderr


def test_eol_workflow_opens_one_idempotent_issue_per_product(render):
    flow = scheduled_workflow(render(answers_set="full"), "eol.yml")
    assert list(flow["jobs"]) == ["eol"]
    steps = flow["jobs"]["eol"]["steps"]
    assert steps[0]["uses"].startswith("actions/checkout@")
    (check,) = [s for s in steps if "check-eol.mjs" in s.get("run", "")]
    assert check["id"] == "findings"
    text = step_runs(flow, "eol")
    # The check runs first and alone: when it fails, no later step runs, so no issue is created.
    assert steps.index(check) < min(
        i for i, s in enumerate(steps) if "gh issue" in s.get("run", "")
    )
    assert "set -euo pipefail" in check["run"]
    assert "gh label create eol" in text and "--force" in text
    list_at, edit_at, create_at = (
        text.index("gh issue list"),
        text.index("gh issue edit"),
        text.index("gh issue create"),
    )
    assert list_at < edit_at and list_at < create_at
    assert "--state open" in text and "--label eol" in text
    assert "EOL: " in text
    # Only the job token is used.
    for step in steps:
        if "gh " in step.get("run", ""):
            assert step["env"]["GH_TOKEN"] == "${{ secrets.GITHUB_TOKEN }}"


def doc_section(text, name):
    return text.split(f"## {name}\n", 1)[1].split("\n## ", 1)[0]


def test_security_doc_has_spec_sections(render):
    project = render(answers_set="full")
    text = (project / "docs/security.md").read_text()
    assert (
        text.splitlines()[0]
        == "<!-- managed by project-template: change it upstream -->"
    )
    assert "docs/security.md" in (project / ".template-owned").read_text().splitlines()
    headings = re.findall(r"^## (.+)$", text, re.MULTILINE)
    assert headings == [
        "Flow",
        "Intervals",
        "SLA",
        "Handling a scan finding",
        "Adding an expiring ignore",
        "Rollback",
        "License allowlist",
        "Adding an osv-scanner exception",
        "Login (Better Auth)",
        "Sharing output safely",
    ]

    def section(name):
        return doc_section(text, name)

    sla = section("SLA")
    assert re.search(r"critical.*48 ?h", sla, re.IGNORECASE) and re.search(
        r"high.*7 ?d", sla, re.IGNORECASE
    )
    assert re.search(r"medium.*30 ?d", sla, re.IGNORECASE)
    intervals = section("Intervals")
    for word in ("CVE", "weekly", "monthly", "daily"):
        assert word in intervals
    phase_two = "arrives with deploy (phase 2)"
    assert phase_two in section("Rollback")
    assert phase_two in next(
        line for line in intervals.splitlines() if "deployed" in line
    )
    flow = section("Flow")
    assert "make deploy-staging" in flow and "make deploy-production" in flow
    assert "A merge into `dev` builds no image" in flow
    assert "next template release" not in flow
    assert ".github/workflows/release.yml" in flow
    assert "RENOVATE_APP_ID" in flow and "RENOVATE_APP_PRIVATE_KEY" in flow
    for old in ("promote-staging", "release V="):
        assert old not in text
    assert "expires=YYYY-MM-DD; owner=@handle; why=" in section(
        "Adding an expiring ignore"
    )
    assert "make check-grype-ignores" in section("Adding an expiring ignore")
    assert "osv-scanner.toml" in section("Adding an osv-scanner exception")
    assert "[[PackageOverrides]]" in section("Adding an osv-scanner exception")
    assert "GHCR_CLEANUP_APPLY" in text
    assert "never deletes untagged versions" in text
    assert "opens a new issue next month" in text


def test_security_doc_license_list_is_the_one_the_gate_uses(render):
    project = render(answers_set="full")
    script = "import('./scripts/check-osv.mjs').then((m) => console.log(JSON.stringify(m.LICENSE_ALLOWLIST)))"
    allowed = json.loads(run(["node", "-e", script], cwd=project).stdout)
    listed = re.findall(
        r"^- (\S+)$",
        (project / "docs/security.md")
        .read_text()
        .split("## License allowlist\n", 1)[1]
        .split("\n## ", 1)[0],
        re.MULTILINE,
    )
    assert listed == allowed


def test_security_policy_links_the_security_doc(render):
    text = (render(answers_set="full") / "SECURITY.md").read_text()
    assert "(docs/security.md)" in text
