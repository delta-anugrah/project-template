import json
import os

import pytest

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
