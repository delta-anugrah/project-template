import json
import os
import re
import sys

import pytest
import yaml
from conftest import ROOT, run

SECTIONS = [
    "1. What this is",
    "2. How to answer",
    "3. Commands",
    "4. Rules",
    "5. Never do",
    "6. Traps",
    "7. When to read what",
    "8. Final report",
    "9. Where things are",
]


@pytest.mark.parametrize("answers_set", ["full", "api-only", "web-only", "free"])
def test_claude_md_sections_and_length(render, answers_set):
    text = (render(answers_set=answers_set) / "CLAUDE.md").read_text()
    heads = [
        line[3:]
        for line in text.splitlines()
        if line.startswith("## ") and line[3:4].isdigit()
    ]
    assert heads == SECTIONS
    assert len(text.splitlines()) <= 150


def test_claude_md_has_required_rules(render):
    text = (render(answers_set="full") / "CLAUDE.md").read_text()
    for rule in ["MAINT-7", "MAINT-8", "MAINT-9", "MAINT-10", "GIT-1", "write-skill"]:
        assert rule in text


def test_agents_md_is_symlink(render):
    path = render(answers_set="full") / "AGENTS.md"
    assert path.is_symlink() and os.readlink(path) == "CLAUDE.md"


def test_settings_basics(render):
    s = json.loads((render(answers_set="full") / ".claude/settings.json").read_text())
    assert s["attribution"] == {"commit": "", "pr": ""}
    assert s["permissions"]["disableBypassPermissionsMode"] == "disable"
    assert "enableAllProjectMcpServers" not in s
    assert any("git push" in r for r in s["permissions"]["ask"])
    assert any("reset --hard" in r for r in s["permissions"]["deny"])


def test_settings_no_longer_asks_for_package_json_edits(render):
    s = json.loads((render(answers_set="full") / ".claude/settings.json").read_text())
    ask = s["permissions"]["ask"]
    assert not any("package.json" in r for r in ask)
    assert "Edit(./Makefile)" in ask and "Write(./Makefile)" in ask


def test_settings_allows_work_branch_pushes_and_asks_for_the_rest(render):
    project = render(answers_set="full")
    s = json.loads((project / ".claude/settings.json").read_text())
    allow, ask = s["permissions"]["allow"], s["permissions"]["ask"]
    # An ask rule beats a hook "allow", so a broad `git push *` ask would still prompt for a work branch.
    assert "Bash(git push *)" not in ask and "Bash(rtk git push *)" not in ask
    guard = (project / ".claude/hooks/bash_guard.py").read_text()
    prefixes = re.search(r"WORK_PREFIXES = \(([^)]*)\)", guard).group(1)
    for prefix in re.findall(r'"(\w+)"', prefixes):
        for form in ("git push", "git push -u", "rtk git push"):
            assert f"Bash({form} origin {prefix}/*)" in allow
    assert not any(r.startswith("Bash(git push") and "feat" in r for r in ask)
    for form in ("", " --all*", " --mirror*", " --tags*", " origin HEAD*"):
        assert f"Bash(git push{form})" in ask
    for branch in ("dev", "main"):
        assert f"Bash(git push origin {branch}*)" in ask
    assert "Bash(git push origin staging*)" not in ask
    force = [
        "Bash(git push --force *)",
        "Bash(git push -f *)",
        "Bash(rtk git push -f *)",
    ]
    assert set(force) <= set(s["permissions"]["deny"])


def test_settings_asks_before_push_routing_changes(render):
    s = json.loads((render(answers_set="full") / ".claude/settings.json").read_text())
    ask, allow = s["permissions"]["ask"], s["permissions"]["allow"]
    for form in ("git", "rtk git"):
        for rule in (
            "config remote.*",
            "config url.*",
            "config *remote.*",
            "config *url.*",
            "remote add *",
            "remote rename *",
            "remote set-url *",
        ):
            assert f"Bash({form} {rule})" in ask
    assert "Bash(git -c *)" in ask
    assert not any("git config" in r or "git remote" in r for r in allow)


def test_settings_deny_keeps_env_example_readable(render):
    s = json.loads((render(answers_set="full") / ".claude/settings.json").read_text())
    assert not any(r.endswith(".env.*)") for r in s["permissions"]["deny"])
    assert "Read(./.env.example)" in s["permissions"]["allow"]


def test_context7_is_the_only_mcp_server(render):
    project = render(answers_set="full")
    mcp = json.loads((project / ".mcp.json").read_text())
    assert mcp == {
        "mcpServers": {
            "context7": {"type": "http", "url": "https://mcp.context7.com/mcp"}
        }
    }
    s = json.loads((project / ".claude/settings.json").read_text())
    assert s["enabledMcpjsonServers"] == ["context7"]
    assert "enableAllProjectMcpServers" not in s
    allow = s["permissions"]["allow"]
    assert "mcp__context7__resolve-library-id" in allow
    assert "mcp__context7__query-docs" in allow
    assert not any(r.startswith("mcp__") and "context7" not in r for r in allow)
    assert {"Edit(./.mcp.json)", "Write(./.mcp.json)"} <= set(s["permissions"]["ask"])
    assert "checkMcp(" in (project / "scripts/ai-lint.mjs").read_text()
    claude_md = (project / "CLAUDE.md").read_text()
    assert "look it up with Context7" in claude_md
    assert ".mcp.json" in (project / ".template-owned").read_text().splitlines()


def test_settings_hold_no_release_or_deploy_rules(render):
    s = json.loads((render(answers_set="full") / ".claude/settings.json").read_text())
    rules = [r for kind in ("allow", "ask") for r in s["permissions"][kind]]
    for word in ("deploy", "retag", "rollback", "ghcr", "move-branch", "staging"):
        assert not any(word in r for r in rules), word
    assert "Bash(make release *)" not in rules
    assert "Bash(gh release *)" in s["permissions"]["ask"]


HOOKS = ROOT / "template/.claude/hooks"
# Every CLI script must be in a set, so a new one is never read-only-allowed by default.
READ_ONLY_SCRIPTS = {
    "ai-lint",
    "check-doc-links",
    "check-env-example",
    "check-workflows",
    "mask-secrets",
}
LOCAL_ONLY_SCRIPTS = {
    "smoke-image"
}  # starts containers on this machine: no ask, but not for read-only agents
CLI_ENTRY = re.compile(
    r"^runCli\(|import\.meta\.url === pathToFileURL\(entry\)\.href", re.MULTILINE
)


def _hook_modules():
    sys.path.insert(0, str(HOOKS))
    try:
        import bash_guard
        import readonly_bash
    finally:
        sys.path.remove(str(HOOKS))
    return bash_guard, readonly_bash


def test_every_cli_script_is_read_only_or_local_only():
    bash_guard, readonly_bash = _hook_modules()
    cli = {
        p.stem
        for p in (ROOT / "template/scripts").glob("*.mjs")
        if CLI_ENTRY.search(p.read_text())
    }
    assert not LOCAL_ONLY_SCRIPTS & READ_ONLY_SCRIPTS
    assert cli == READ_ONLY_SCRIPTS | LOCAL_ONLY_SCRIPTS
    for name in sorted(READ_ONLY_SCRIPTS):
        assert readonly_bash.allowed(f"node scripts/{name}.mjs"), name
        assert bash_guard.classify(f"node scripts/{name}.mjs")[0] == "allow", name
    for name in sorted(LOCAL_ONLY_SCRIPTS):
        assert not readonly_bash.allowed(f"node scripts/{name}.mjs"), name
        assert bash_guard.classify(f"node scripts/{name}.mjs")[0] == "allow", name


def test_bash_guard_has_no_deploy_rule(render):
    guard = (render(answers_set="full") / ".claude/hooks/bash_guard.py").read_text()
    for word in ("DEPLOY_SCRIPTS", "DEPLOY_ASK", "deploy-production", "ghcr-cleanup"):
        assert word not in guard, word


def test_ci_cd_rule_does_not_scope_a_deploy_folder(render):
    text = (render(answers_set="full") / ".claude/rules/ci-cd.md").read_text()
    assert "deploy/**" not in text
    assert "# CI and build rules" in text
    assert "deploy" not in text.lower()


def test_settings_denies_reading_env_files_at_any_depth(render):
    s = json.loads((render(answers_set="full") / ".claude/settings.json").read_text())
    assert "Read(**/.env)" in s["permissions"]["deny"]


def test_file_guard_is_registered_for_read(render):
    s = json.loads((render(answers_set="full") / ".claude/settings.json").read_text())
    matchers = [
        m["matcher"]
        for m in s["hooks"]["PreToolUse"]
        if "file_guard" in m["hooks"][0]["command"]
    ]
    assert any("Read" in m.split("|") for m in matchers)


def test_gitignore_ignores_pycache(render):
    assert (
        "__pycache__/"
        in (render(answers_set="full") / ".gitignore").read_text().splitlines()
    )


def test_readme_lists_every_hook(render):
    root = render(answers_set="full")
    text = (root / ".claude/README.md").read_text()
    for hook in (root / ".claude/hooks").glob("*.py"):
        if not hook.name.startswith("test_") and hook.name not in (
            "hooklib.py",
            "guard_local.py",
        ):
            assert f"`{hook.stem}`" in text


def test_gitignore_has_claude_entries(render):
    text = (render(answers_set="full") / ".gitignore").read_text()
    for entry in [
        ".claude/settings.local.json",
        "CLAUDE.local.md",
        ".claude/worktrees/",
        ".claude/state/",
        ".remember/",
        ".playwright-mcp/",
    ]:
        assert entry in text.splitlines()


def test_claude_files_are_template_owned(render):
    owned = (render(answers_set="full") / ".template-owned").read_text().splitlines()
    assert ".claude/settings.json" in owned and ".claude/README.md" in owned


def test_claude_owned_markdown_has_managed_header(render):
    project = render(answers_set="full")
    owned = (project / ".template-owned").read_text().splitlines()
    mds = [p for p in owned if p.startswith(".claude/") and p.endswith(".md")]
    assert ".claude/README.md" in mds
    for rel in mds:
        first = (project / rel).read_text().splitlines()[0]
        assert first == "<!-- managed by project-template: change it upstream -->"


def test_settings_allow_has_no_command_running_forms(render):
    s = json.loads((render(answers_set="full") / ".claude/settings.json").read_text())
    allow, deny = s["permissions"]["allow"], s["permissions"]["deny"]
    assert not any(r.startswith("Bash(git fetch *") for r in allow)
    assert "Bash(git branch *)" not in allow
    for rule in [
        "Bash(git fetch *--upload-pack*)",
        "Bash(git diff *--ext-diff*)",
        "Bash(git log *--output*)",
        "Bash(git log *--ext-diff*)",
        "Bash(git show *--output*)",
        "Bash(git show *--ext-diff*)",
    ]:
        assert rule in deny


def test_settings_rm_denies_are_exact(render):
    s = json.loads((render(answers_set="full") / ".claude/settings.json").read_text())
    rm = [r for r in s["permissions"]["deny"] if r.startswith("Bash(rm ")]
    assert rm == ["Bash(rm -rf /)", "Bash(rm -rf ~)", "Bash(rm -rf .)"]


AGENTS = [
    "rule-reviewer",
    "security-reviewer",
    "qa-runner",
    "docs-sync",
    "db-reviewer",
    "qa-explorer",
    "deps-reviewer",
]


def _frontmatter(path):
    return yaml.safe_load(path.read_text().split("---\n")[1])


def test_agents_are_read_only(render):
    agents = render(answers_set="full") / ".claude/agents"
    assert sorted(p.stem for p in agents.glob("*.md")) == sorted(AGENTS)
    for name in AGENTS:
        meta = _frontmatter(agents / f"{name}.md")
        assert meta["name"] == name
        assert 20 <= len(meta["description"]) <= 1024
        assert meta["model"] == (
            "opus" if name in ("rule-reviewer", "security-reviewer") else "sonnet"
        )
        tools = [t.strip() for t in meta["disallowedTools"].split(",")]
        assert {"Edit", "Write", "MultiEdit", "NotebookEdit"} <= set(tools)
        hook = meta["hooks"]["PreToolUse"][0]
        assert hook["matcher"] == "Bash"
        assert (
            hook["hooks"][0]["command"]
            == 'python3 "$CLAUDE_PROJECT_DIR/.claude/hooks/readonly_bash.py"'
        )


def test_agents_are_template_owned_with_header(render):
    project = render(answers_set="full")
    owned = (project / ".template-owned").read_text().splitlines()
    for entry in [
        ".claude/agents/**",
        ".claude/hooks/readonly_bash.py",
        ".claude/hooks/test_readonly_bash.py",
    ]:
        assert entry in owned
    for name in AGENTS:
        text = (project / f".claude/agents/{name}.md").read_text()
        assert (
            "<!-- managed by project-template: change it upstream -->"
            in text.split("---\n")[2]
        )


SKILLS = {
    "kickoff",
    "verify",
    "pre-pr",
    "handoff",
    "write-adr",
    "new-module",
    "write-skill",
    "new-migration",
    "remove-example",
    "release-deploy",
    "load-test",
}
SIDE_EFFECTS = {"kickoff", "remove-example", "release-deploy", "load-test"}
MODULE_TEMPLATES = {
    "package.json.tpl",
    "tsconfig.json.tpl",
    "index.ts.tpl",
    "module.ts.tpl",
    "module.test.ts.tpl",
}


def test_skills_frontmatter(render):
    root = render(answers_set="full") / ".claude/skills"
    assert {p.name for p in root.iterdir()} == SKILLS
    for name in SKILLS:
        meta = _frontmatter(root / name / "SKILL.md")
        assert meta["name"] == name and 20 <= len(meta["description"]) <= 1024
        assert bool(meta.get("disable-model-invocation")) == (name in SIDE_EFFECTS)


def test_skills_are_template_owned_with_header(render):
    project = render(answers_set="full")
    owned = (project / ".template-owned").read_text().splitlines()
    for name in SKILLS:
        assert f".claude/skills/{name}/**" in owned
        text = (project / f".claude/skills/{name}/SKILL.md").read_text()
        assert (
            "<!-- managed by project-template: change it upstream -->"
            in text.split("---\n")[2]
        )


@pytest.mark.parametrize(
    "answers,expected",
    [
        (
            {"components": ["worker"], "database": "postgres", "auth": "none"},
            {"new-migration"},
        ),
        ({"components": ["web"], "database": "none", "auth": "none"}, set()),
    ],
)
def test_db_skills_follow_answers(render, answers, expected):
    root = render(answers_set="full", answers=answers) / ".claude/skills"
    names = {p.name for p in root.iterdir()}
    assert names & {"new-migration", "remove-example"} == expected
    claude = (root.parent.parent / "CLAUDE.md").read_text()
    for name in ("new-migration", "remove-example"):
        assert (f"`{name}`" in claude) == (name in expected)


def test_new_migration_skill_steps(render):
    text = (
        render(answers_set="full") / ".claude/skills/new-migration/SKILL.md"
    ).read_text()
    for step in (
        "make db-new-migration NAME=",
        "make db-migrate",
        "make db-types",
        "make db-check",
        "DATA-7",
        "DATA-9",
        "REVOKE DELETE, UPDATE ON <table> FROM app;",
    ):
        assert step in text
    assert text.index("make db-migrate") < text.index("make db-check")


def test_db_and_api_rules_name_soft_delete(render):
    rules = render(answers_set="full") / ".claude/rules"
    assert "- DATA-9:" in (rules / "db.md").read_text()
    assert "soft delete" in (rules / "api.md").read_text()


RELEASE_REFERENCE_PATHS = [
    "template/.github/workflows/release",
    "template/.github/workflows/promote",
    "template/.github/workflows/backmerge",
    "template/.github/workflows/_image",
    "template/.github/workflows/ghcr-cleanup",
    "template/.github/workflows/eol",
    "template/.github/workflows/template-update.yml",
    "template/scripts/",
    "template/make/release.mk.jinja",
    "template/cliff.toml.jinja",
]
# Edits the slim-down made to files that stayed: a rebuild restores them by diffing against v0.7.0.
RELEASE_KEPT_FILE_EDITS = [
    "e2e.yml",
    "workflow_call",
    "pr-lint.yml",
    "flow-guard",
    ".claude/hooks/bash_guard.py",
    ".claude/settings.json",
    ".github/renovate.json",
    "customManager",
    "make/release.mk",
    "Makefile",
]
# The Grype files the slim-down deleted, named so a rebuild finds them at v0.7.0.
GRYPE_REFERENCE_PATHS = [
    ".grype.yaml",
    "scripts/check-grype-ignores.mjs",
    "scan-image",
    "make/supply-chain.mk",
    "make/docker.mk.jinja",
]


def test_release_deploy_skill_is_a_guide(render):
    path = render(answers_set="full") / ".claude/skills/release-deploy/SKILL.md"
    meta = _frontmatter(path)
    assert meta["name"] == "release-deploy"
    assert meta["disable-model-invocation"] is True
    assert "release" in meta["description"] and "deploy" in meta["description"]
    body = path.read_text().split("---\n")[2]
    assert "v0.7.0" in body and "0ff2d66" in body
    for reference in RELEASE_REFERENCE_PATHS:
        assert reference in body, reference
    for section in ("Rules", "Questions to ask", "Setup steps", "Grype"):
        assert f"\n## {section}\n" in body, section
    assert ".template-owned" in body
    assert "opt-in" in body
    assert "TEMPLATE_READ_TOKEN" in body


def _skill_section(body, name):
    return body.split(f"\n## {name}\n", 1)[1].split("\n## ", 1)[0]


def test_release_deploy_skill_lists_edits_to_kept_files(render):
    path = render(answers_set="full") / ".claude/skills/release-deploy/SKILL.md"
    setup = _skill_section(path.read_text(), "Setup steps")
    step = next(line for line in setup.splitlines() if "stayed" in line)
    assert "v0.7.0" in step
    for edit in RELEASE_KEPT_FILE_EDITS:
        assert edit in step, edit


def test_release_deploy_skill_names_the_deleted_grype_files(render):
    path = render(answers_set="full") / ".claude/skills/release-deploy/SKILL.md"
    grype = _skill_section(path.read_text(), "Grype")
    assert "v0.7.0" in grype
    for reference in GRYPE_REFERENCE_PATHS:
        assert reference in grype, reference


def test_release_deploy_skill_limits_the_app_secrets_to_the_release_workflows(render):
    path = render(answers_set="full") / ".claude/skills/release-deploy/SKILL.md"
    rule = next(
        line
        for line in _skill_section(path.read_text(), "Rules").splitlines()
        if "RENOVATE_APP_ID" in line
    )
    assert "RENOVATE_APP_PRIVATE_KEY" in rule
    assert "branch-move and tag workflows only" in rule
    assert "hosted GitHub App" in rule


@pytest.mark.parametrize("answers_set", ["full", "api-only", "web-only", "free"])
def test_release_machinery_is_not_rendered(render, answers_set):
    project = render(answers_set=answers_set)
    for rel in (
        "cliff.toml",
        "make/release.mk",
        "scripts/release-plan.mjs",
        "scripts/deploy-production.mjs",
        "scripts/flow-guard.sh",
        ".claude/agents/release-gate.md",
        ".claude/skills/release",
        ".claude/skills/template-update",
    ):
        assert not (project / rel).exists(), rel


def test_remove_example_skill_lists_the_orders_files(render):
    project = render(answers_set="full")
    text = (project / ".claude/skills/remove-example/SKILL.md").read_text()
    for path in (
        "apps/api/src/modules/orders/",
        "packages/contracts/src/orders.ts",
        "packages/contracts/src/index.ts",
        "apps/api/src/app.ts",
        "apps/api/src/openapi-document.test.ts",
        "db/migrations/20261028000000_orders.sql",
        "postman/environments/local.yaml",
        "docs/DOCS-MAP.md",
        "docs/api.md",
        "make check",
        "make test-integration",
        "make api-docs",
        "make db-types",
        "DROP TABLE orders",
    ):
        assert path in text
        if "/" in path and not path.startswith("make"):
            assert (project / path).exists(), path


def test_remove_example_mentions_roles(render):
    full = render(answers_set="full")
    text = (full / ".claude/skills/remove-example/SKILL.md").read_text()
    assert "`apps/api/src/auth/roles.ts`: drop the `ORDER_PERMISSIONS` import" in text
    for path in (
        "apps/api/src/auth/roles.ts",
        "apps/api/src/auth/better-auth.test.ts",
        "apps/api/src/auth/better-auth-session.int.test.ts",
        "apps/api/src/auth/auth.routes.int.test.ts",
    ):
        assert f"`{path}`" in text, path
        assert (full / path).exists(), path
    none = (
        render(answers_set="api-only") / ".claude/skills/remove-example/SKILL.md"
    ).read_text()
    assert "roles.ts" not in none and "better-auth" not in none


def test_remove_example_drops_the_soft_delete_migration(render):
    for answers_set in ("full", "api-only"):
        project = render(answers_set=answers_set)
        text = (project / ".claude/skills/remove-example/SKILL.md").read_text()
        migration = "db/migrations/20261105000002_orders_soft_delete.sql"
        assert (project / migration).exists(), answers_set
        step = text[
            text.index("4. Drop the table") : text.index("5. Run `make api-docs`")
        ]
        assert f"`{migration}`" in step and "DATA-7" in step
        assert "DROP TABLE orders;" in step and "soft-delete columns" in step
        soft_delete_test = "`packages/core/src/db/soft-delete.int.test.ts`"
        assert soft_delete_test in text
        bullet = text[text.index(soft_delete_test) : text.index("4. Drop the table")]
        assert "`docs/TODO.md`" in bullet
        assert (project / "packages/core/src/db/soft-delete.int.test.ts").exists()
        assert "the three migrations" in text


def test_remove_example_skill_names_the_matches_that_stay(render):
    project = render(answers_set="full")
    text = (project / ".claude/skills/remove-example/SKILL.md").read_text()
    grep_step = text[text.index("`git grep -n -i orders`") :]
    assert text.index(".claude/README.md") < text.index("`git grep -n -i orders`")
    for path in (
        "apps/api/src/auth/auth.test.ts",
        "apps/api/src/auth/policy.ts",
        "packages/core/src/logger/logger.test.ts",
        "packages/tooling/eslint.test.mjs",
        "scripts/gen-postman.mjs",
        "scripts/gen-postman.test.ts",
        "make/db.mk",
    ):
        assert path in grep_step, path
        assert "orders" in (project / path).read_text().lower(), path


def test_new_module_templates(render):
    folder = render(answers_set="full") / ".claude/skills/new-module/templates"
    assert {p.name for p in folder.iterdir()} == MODULE_TEMPLATES
    for path in folder.iterdir():
        if path.name != "tsconfig.json.tpl":
            assert "{{name}}" in path.read_text()
    assert "{{scope}}" in (folder / "package.json.tpl").read_text()
    for name in ("index.ts.tpl", "module.ts.tpl", "module.test.ts.tpl"):
        assert "{{Name}}" in (folder / name).read_text()


@pytest.mark.integration
def test_new_module_scaffold_typechecks_and_tests_full(setup_project):
    skill = setup_project / ".claude/skills/new-module/templates"
    pkg = setup_project / "packages/demo"
    (pkg / "src").mkdir(parents=True)
    scope = json.loads((setup_project / "packages/core/package.json").read_text())[
        "name"
    ][1:].split("/")[0]
    targets = {
        "package.json.tpl": "package.json",
        "tsconfig.json.tpl": "tsconfig.json",
        "index.ts.tpl": "src/index.ts",
        "module.ts.tpl": "src/demo.ts",
        "module.test.ts.tpl": "src/demo.test.ts",
    }
    for tpl, dest in targets.items():
        text = (skill / tpl).read_text()
        text = text.replace("{{name}}", "demo").replace("{{Name}}", "Demo")
        (pkg / dest).write_text(text.replace("{{scope}}", scope))
    root_ts = setup_project / "tsconfig.json"
    ts = json.loads(root_ts.read_text())
    ts["references"].append({"path": "./packages/demo"})
    root_ts.write_text(json.dumps(ts, indent=2))
    vitest = setup_project / "vitest.config.ts"
    patched = vitest.read_text().replace(
        '      unitProject("core", "packages/core"),\n',
        '      unitProject("core", "packages/core"),\n'
        '      unitProject("demo", "packages/demo"),\n',
    )
    assert "packages/demo" in patched
    vitest.write_text(patched)
    for cmd in (["pnpm", "install"], ["make", "typecheck"], ["make", "test"]):
        result = run(cmd, cwd=setup_project)
        assert result.returncode == 0, result.stdout + result.stderr
    verbose = run(
        ["pnpm", "exec", "vitest", "run", "--project", "!*-int", "--reporter=verbose"],
        cwd=setup_project,
    )
    assert "demo.test.ts" in verbose.stdout + verbose.stderr
    assert (pkg / "dist/index.d.ts").exists()


@pytest.mark.parametrize(
    "answers_set,expected",
    [
        ("full", {"api", "web", "worker", "db", "testing", "ci-cd", "security"}),
        ("free", {"api", "web", "worker", "db", "testing", "ci-cd", "security"}),
        ("api-only", {"api", "db", "testing", "ci-cd", "security"}),
        ("web-only", {"web", "testing", "ci-cd", "security"}),
    ],
)
def test_rules_follow_components(render, answers_set, expected):
    root = render(answers_set=answers_set) / ".claude/rules"
    assert {p.stem for p in root.glob("*.md")} == expected


def test_rule_paths_are_quoted(render):
    for path in (render(answers_set="full") / ".claude/rules").glob("*.md"):
        head = path.read_text().split("---")[1]
        globs = [
            ln.strip()[2:] for ln in head.splitlines() if ln.strip().startswith("- ")
        ]
        assert globs and all(g.startswith('"') and g.endswith('"') for g in globs)


def test_rules_are_short_and_owned(render):
    project = render(answers_set="full")
    for path in (project / ".claude/rules").glob("*.md"):
        assert len(path.read_text().splitlines()) <= 20 + 8, path
    assert ".claude/rules/**" in (project / ".template-owned").read_text().splitlines()
