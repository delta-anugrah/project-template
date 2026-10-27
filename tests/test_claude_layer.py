import json
import os

import pytest
import yaml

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


def test_settings_deny_keeps_env_example_readable(render):
    s = json.loads((render(answers_set="full") / ".claude/settings.json").read_text())
    assert not any(r.endswith(".env.*)") for r in s["permissions"]["deny"])
    assert "Read(./.env.example)" in s["permissions"]["allow"]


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
    "release-gate",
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
    "template-update",
    "write-skill",
}
SIDE_EFFECTS = {"kickoff", "template-update"}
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


def test_new_module_templates(render):
    folder = render(answers_set="full") / ".claude/skills/new-module/templates"
    assert {p.name for p in folder.iterdir()} == MODULE_TEMPLATES
    for path in folder.iterdir():
        assert "{{name}}" in path.read_text() or path.name == "tsconfig.json.tpl"
