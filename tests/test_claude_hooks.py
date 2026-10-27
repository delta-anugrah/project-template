import json
import os
import sys

import yaml
from conftest import ROOT, run

HOOK_FILES = [
    ".claude/hooks/hooklib.py",
    ".claude/hooks/bash_guard.py",
    ".claude/hooks/test_hooklib.py",
    ".claude/hooks/test_bash_guard.py",
    ".claude/hooks/file_guard.py",
    ".claude/hooks/test_file_guard.py",
    ".claude/hooks/post_edit.py",
    ".claude/hooks/test_post_edit.py",
    ".claude/hooks/stop_gate.py",
    ".claude/hooks/test_stop_gate.py",
    ".claude/hooks/docs_guard.py",
    ".claude/hooks/test_docs_guard.py",
    ".claude/hooks/session_brief.py",
    ".claude/hooks/test_session_brief.py",
    ".claude/hooks/session_guard.py",
    ".claude/hooks/test_session_guard.py",
    ".claude/hooks/readonly_bash.py",
    ".claude/hooks/test_readonly_bash.py",
]
SUITE = [sys.executable, "-m", "unittest", "discover", "-s", ".claude/hooks"]


def test_rendered_hook_suite_passes(render):
    result = run([*SUITE, "-p", "test_*.py"], cwd=render(answers_set="full"))
    assert result.returncode == 0, result.stdout + result.stderr


def _command(name):
    return {
        "type": "command",
        "command": f'python3 "$CLAUDE_PROJECT_DIR/.claude/hooks/{name}.py"',
    }


def test_hooks_are_registered(render):
    s = json.loads((render(answers_set="full") / ".claude/settings.json").read_text())
    pre = {e["matcher"]: e["hooks"] for e in s["hooks"]["PreToolUse"]}
    assert pre == {
        "Bash": [_command("bash_guard")],
        "Edit|Write|MultiEdit|NotebookEdit": [_command("file_guard")],
    }
    [post] = s["hooks"]["PostToolUse"]
    assert post["matcher"] == "Edit|Write|MultiEdit"
    assert post["hooks"] == [_command("post_edit")]
    [stop] = s["hooks"]["Stop"]
    assert stop["hooks"] == [
        _command("stop_gate"),
        _command("docs_guard"),
        _command("session_guard"),
    ]
    [start] = s["hooks"]["SessionStart"]
    assert start["hooks"] == [_command("session_brief")]


def test_hook_files_start_with_managed_header_and_future_import(render):
    project = render(answers_set="full")
    for rel in HOOK_FILES:
        lines = (project / rel).read_text().splitlines()
        assert lines[0] == "# managed by project-template: change it upstream", rel
        assert lines[1] == "from __future__ import annotations", rel


def test_hook_files_are_owned_and_guard_local_is_not(render):
    project = render(answers_set="full")
    owned = (project / ".template-owned").read_text().splitlines()
    assert set(HOOK_FILES) <= set(owned)
    assert not any(p.startswith(".claude/hooks/") and "*" in p for p in owned)
    assert ".claude/hooks/guard_local.py" not in owned
    skip = yaml.safe_load((ROOT / "copier.yml").read_text())["_skip_if_exists"]
    assert ".claude/hooks/guard_local.py" in skip


def test_guard_local_starts_empty(render):
    text = (render(answers_set="full") / ".claude/hooks/guard_local.py").read_text()
    assert "RULES: list[tuple[str, str, str]] = []" in text


def test_make_test_hooks_runs_the_suite(render):
    project = render(answers_set="full")
    env = {k: v for k, v in os.environ.items() if k not in ("MAKELEVEL", "MAKEFLAGS")}
    recipe = run(
        ["make", "--no-print-directory", "-n", "test-hooks"], cwd=project, env=env
    )
    assert (
        "python3 -m unittest discover -s .claude/hooks -p 'test_*.py'"
        in recipe.stdout.splitlines()
    )
    check = run(["make", "--no-print-directory", "-n", "check"], cwd=project, env=env)
    assert "unittest" not in check.stdout
