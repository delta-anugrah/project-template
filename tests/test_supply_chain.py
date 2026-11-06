import datetime
import json
import re
import shutil
import tomllib

import pytest
import yaml
from conftest import ROOT, git, make, run

HEADER = "# managed by project-template: change it upstream"
OSV_PIN = re.compile(
    r"^OSV_SCANNER = ghcr\.io/google/osv-scanner:v\d+\.\d+\.\d+@sha256:[0-9a-f]{64}$"
)
GITLEAKS_VERSION = re.compile(r"^\d+\.\d+\.\d+$")
PINNED_ACTION = re.compile(r"^[\w.-]+/[\w.-]+@[0-9a-f]{40}$")


def renovate_config(project):
    return json.loads((project / ".github/renovate.json").read_text())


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
    # actionlint, zizmor and osv-scanner are the pins every set holds.
    assert len(PINNED_IMAGE.findall(pins)) >= 3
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
    assert ".github/renovate.json" in owned
    assert "make/**" in owned
    text = (project / "make/supply-chain.mk").read_text()
    assert text.splitlines()[0] == HEADER


@pytest.mark.parametrize("answers_set", ["full", "free", "web-only"])
def test_no_check_renovate_target_or_renovate_image(render, answers_set):
    project = render(answers_set=answers_set)
    assert make(project, "-n", "check-renovate").returncode != 0
    assert not any(line.startswith("RENOVATE =") for line in make_lines(project)), (
        "the renovate image pin is gone"
    )
    help_targets = [
        line.split("\t")[0] for line in make(project, "help").stdout.splitlines()
    ]
    assert "check-renovate" not in help_targets
    mentions = [
        str(path.relative_to(project))
        for path in sorted(project.rglob("*"))
        if path.is_file()
        and not path.is_symlink()
        and ".git" not in path.relative_to(project).parts
        and "check-renovate" in path.read_text(errors="ignore")
    ]
    assert mentions == []


def test_ci_runs_audit_after_check_and_leaves_the_renovate_image_out(render):
    project = render(answers_set="full")
    ci = next(
        line
        for line in (project / "Makefile").read_text().splitlines()
        if line.startswith("ci:")
    )
    assert ci.split("##")[0].split() == ["ci:", "check", "audit"]
    dry = make(project, "-n", "ci").stdout
    assert "osv-scanner" in dry
    assert "renovate" not in dry.replace(str(project), "")
    assert "osv-scanner" not in make(project, "-n", "check").stdout


@pytest.mark.parametrize("answers_set", ["full", "free", "web-only"])
def test_renovate_files_render_in_every_set(render, answers_set):
    project = render(answers_set=answers_set)
    assert (project / ".github/renovate.json").is_file()
    assert not (project / "renovate.json").exists()
    assert not (project / ".github/workflows/renovate.yml").exists()
    assert (project / "make/supply-chain.mk").is_file()


def test_renovate_groups_every_pnpm_pin_in_one_pr(render):
    config = renovate_config(render(answers_set="full"))
    (rule,) = rules_for(config, matchPackageNames=["pnpm"])
    assert rule["groupName"] == "pnpm"


def make_lines(project):
    return (project / "make/supply-chain.mk").read_text().splitlines()


def audit_licenses(project):
    """The allowlist `make audit` hands to osv-scanner, in order."""
    recipe = make(project, "-n", "audit").stdout
    (flag,) = re.findall(r"--licenses=(\S+)", recipe)
    return flag.split(",")


def test_osv_uses_native_license_flag(render):
    project = render(answers_set="full")
    assert any(OSV_PIN.match(line) for line in make_lines(project))
    recipe = make(project, "-n", "audit").stdout
    assert "docker run --rm" in recipe and ":/repo:ro" in recipe
    assert (
        "scan source --lockfile pnpm-lock.yaml --config .config/osv-scanner.toml --licenses="
    ) in recipe
    # osv-scanner judges alone: its exit code is the gate, with no JSON report and no pipe.
    assert "check-osv" not in recipe and "|" not in recipe
    assert "--format json" not in recipe and "--all-packages" not in recipe
    assert "MIT-0" not in audit_licenses(project)
    assert audit_licenses(project)[:2] == ["MIT", "ISC"]


def test_audit_joins_ci_and_leaves_check_free_of_docker(render):
    project = render(answers_set="full")
    assert "osv-scanner" not in make(project, "-n", "check").stdout
    assert "osv-scanner" in make(project, "-n", "ci").stdout


def test_secrets_scan_recipe_reads_the_shas_from_the_environment(render):
    recipe = (render(answers_set="full") / "make/supply-chain.mk").read_text()
    # Quoted env vars, never make expansion, so a sha cannot inject shell text.
    assert '"$$BASE_SHA^{commit}"' in recipe and "$${HEAD_SHA:-HEAD}" in recipe
    assert "$(BASE_SHA)" not in recipe and "$(HEAD_SHA)" not in recipe
    assert "RANGE" not in recipe


def test_osv_config_is_project_data(render):
    copier = yaml.safe_load((ROOT / "copier.yml").read_text())
    assert ".config/osv-scanner.toml" in copier["_skip_if_exists"]
    project = render(answers_set="full")
    owned = (project / ".template-owned").read_text().split()
    assert ".config/osv-scanner.toml" not in owned
    text = (project / ".config/osv-scanner.toml").read_text()
    assert HEADER not in text
    assert "project owns" in text.splitlines()[0]
    config = tomllib.loads(text)
    overrides = config["PackageOverrides"]
    assert overrides
    for override in overrides:
        assert override["reason"] and override["ecosystem"] == "npm"
        assert override["license"]["override"]
        # An override only fixes a license; it never hides a package or its vulnerabilities.
        assert not override.get("ignore")
        assert not override.get("vulnerability", {}).get("ignore")
        assert not override.get("license", {}).get("ignore")
    # Any finding fails the audit, so a shipped exception must carry a reason and an expiry date.
    for ignored in config.get("IgnoredVulns", []):
        assert ignored["id"] and ignored["reason"]
        assert isinstance(ignored["ignoreUntil"], datetime.date)
    assert set(config) <= {"PackageOverrides", "IgnoredVulns"}
    # Line 1 does not tell the project to hide vulnerabilities with PackageOverrides.
    assert "[[PackageOverrides]]" not in text.splitlines()[0]
    assert "osv-scanner fails on any finding" in text.splitlines()[1]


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


def planted_leak(project):
    # Built by concatenation so this test file itself never holds a token-shaped string.
    token = "ghp_" + "a1B2c3D4e5F6g7H8i9J0" + "k1L2m3N4o5P6q7R8"
    (project / "leak.txt").write_text(f"GITHUB_TOKEN={token}\n")


@pytest.mark.integration
@pytest.mark.skipif(shutil.which("gitleaks") is None, reason="gitleaks not installed")
def test_gitleaks_uses_the_config_folder(setup_project):
    project = setup_project
    assert not (project / ".gitleaks.toml").exists()
    assert (project / ".config/gitleaks.toml").is_file()
    # The fake keys of the masking tests pass only when gitleaks reads the allowlist in .config.
    git(project, "add", "scripts/mask-secrets.test.ts")
    allowed = run(["sh", "-e", ".husky/pre-commit"], cwd=project)
    assert allowed.returncode == 0, allowed.stdout + allowed.stderr
    git(project, "add", "-A")
    git(project, "commit", "--no-verify", "-qm", "init")
    clean = make(project, "secrets-scan")
    assert clean.returncode == 0, clean.stdout + clean.stderr
    planted_leak(project)
    git(project, "add", "leak.txt")
    blocked = run(["sh", "-e", ".husky/pre-commit"], cwd=project)
    assert blocked.returncode != 0
    assert "leaks found" in blocked.stdout + blocked.stderr
    git(project, "commit", "--no-verify", "-qm", "leak")
    scan = make(project, "secrets-scan")
    assert scan.returncode != 0
    assert "leaks found" in scan.stdout + scan.stderr


@pytest.mark.parametrize("answers_set", ["full", "free", "web-only"])
def test_audit_files_render_in_every_set(render, answers_set):
    project = render(answers_set=answers_set)
    assert (project / ".config/osv-scanner.toml").is_file()
    assert (project / ".config/gitleaks.toml").is_file()
    assert not (project / "scripts/check-osv.mjs").exists()
    assert (project / ".github/actions/setup-gitleaks/action.yml").is_file()


SKILL_WITH_GRYPE_GUIDE = ".claude/skills/release-deploy/SKILL.md"
ALL_SETS = ["full", "free", "web-only", "api-only", "worker-only"]


@pytest.mark.parametrize("answers_set", ALL_SETS)
def test_no_grype_in_any_set(render, answers_set):
    project = render(answers_set=answers_set)
    assert not (project / ".grype.yaml").exists()
    assert not (project / "scripts/check-grype-ignores.mjs").exists()
    assert not (project / "scripts/check-grype-ignores.test.ts").exists()
    for goal in ("scan", "scan-image", "check-grype-ignores"):
        assert make(project, "-n", goal).returncode != 0, goal
    for goal in ("check", "ci"):
        # The project path holds the test name, so cut it out before looking for the word.
        dry = make(project, "-n", goal).stdout.replace(str(project), "")
        assert "grype" not in dry.lower() and "scan-image" not in dry
    listed = [line.split("\t")[0] for line in make(project, "help").stdout.splitlines()]
    assert "scan" not in listed and "scan-image" not in listed
    assert "check-grype-ignores" not in listed
    mentions = [
        str(path.relative_to(project))
        for path in sorted(project.rglob("*"))
        if path.is_file()
        and not path.is_symlink()
        and ".git" not in path.relative_to(project).parts
        and "grype" in path.read_text(errors="ignore").lower()
    ]
    # Grype guidance lives only in the release-deploy skill.
    assert mentions == [SKILL_WITH_GRYPE_GUIDE]


def test_grype_ignore_file_is_no_longer_project_data():
    copier = yaml.safe_load((ROOT / "copier.yml").read_text())
    assert ".grype.yaml" not in copier["_skip_if_exists"]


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
    assert "make scan" not in text
    handling = section("Handling a scan finding")
    exception = section("Adding an osv-scanner exception")
    for part in (handling, exception):
        assert ".config/osv-scanner.toml" in part
        assert "[[IgnoredVulns]]" in part and "ignoreUntil" in part
    # One path for a fixable and an unfixable finding: no text may say a fixable finding is not ignored.
    assert "is not ignored" not in text
    assert "no fix exists yet or a fix exists" in exception
    assert "[[PackageOverrides]]" in section("Adding an osv-scanner exception")
    # osv-scanner fails on any finding, with or without a fix; the one way past is an expiring exception.
    assert "does not fail a gate" not in text
    sla = section("SLA")
    assert "Any finding fails `make audit`" in sla and "with or without a fix" in sla
    assert "owner" in sla and "[[IgnoredVulns]]" in sla


def test_security_doc_license_list_is_the_one_the_gate_uses(render):
    project = render(answers_set="full")
    allowed = audit_licenses(project)
    assert "`OSV_LICENSES`" in (project / "docs/security.md").read_text()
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
