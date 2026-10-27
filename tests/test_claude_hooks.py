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
]
SUITE = [sys.executable, "-m", "unittest", "discover", "-s", ".claude/hooks"]


def test_rendered_hook_suite_passes(render):
    result = run([*SUITE, "-p", "test_*.py"], cwd=render(answers_set="full"))
    assert result.returncode == 0, result.stdout + result.stderr


def test_bash_guard_is_registered(render):
    s = json.loads((render(answers_set="full") / ".claude/settings.json").read_text())
    [entry] = s["hooks"]["PreToolUse"]
    assert entry["matcher"] == "Bash"
    assert entry["hooks"] == [
        {
            "type": "command",
            "command": 'python3 "$CLAUDE_PROJECT_DIR/.claude/hooks/bash_guard.py"',
        }
    ]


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
