import json
import re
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


def test_renovate_reads_the_dockerfile_pnpm_pin(render):
    project = render(answers_set="full")
    managers = renovate_config(project)["customManagers"]
    (pnpm,) = [m for m in managers if m["datasourceTemplate"] == "npm"]
    (pattern,) = pnpm["matchStrings"]
    version = json.loads((project / "package.json").read_text())["packageManager"]
    found = js_match_all(pattern, (project / "Dockerfile").read_text())
    assert found == [{"currentValue": version.split("@")[1]}]


def test_renovate_has_no_custom_manager_for_a_workflow(render):
    managers = renovate_config(render(answers_set="full"))["customManagers"]
    assert not any(covers(m, ".github/workflows/renovate.yml") for m in managers)
    assert len(managers) == 2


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
    assert not (project / ".github/workflows/renovate.yml").exists()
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
    for word in ("CVE", "weekly", "monthly"):
        assert word in intervals
    flow = section("Flow")
    assert "hosted Renovate GitHub App" in flow
    assert "release-deploy" in text
    for gone in (
        "make deploy-staging",
        "make deploy-production",
        "_image.yml",
        "promote.yml",
        "release.yml",
        "RENOVATE_APP_ID",
        "RENOVATE_APP_PRIVATE_KEY",
        "TEMPLATE_READ_TOKEN",
        "GHCR_CLEANUP_APPLY",
        "eol.yml",
        "ghcr-cleanup.yml",
    ):
        assert gone not in text, gone
    assert "expires=YYYY-MM-DD; owner=@handle; why=" in section(
        "Adding an expiring ignore"
    )
    assert "make check-grype-ignores" in section("Adding an expiring ignore")
    assert "osv-scanner.toml" in section("Adding an osv-scanner exception")
    assert "[[PackageOverrides]]" in section("Adding an osv-scanner exception")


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
