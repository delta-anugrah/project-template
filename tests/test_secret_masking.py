import json
import shutil

import pytest
from conftest import run

ANSWER_SETS = ["full", "api-only", "web-only", "worker-only", "free"]
# Built from pieces so this file holds no token-shaped string for a secrets scanner to flag.
TOKEN = "ghp_" + "aB3dE5gH7jK9mN1pQ3sT5vW7yZ1bD3fH5jL7"


@pytest.mark.parametrize("answers_set", ANSWER_SETS)
def test_masking_script_and_hook_exist_in_every_answer_set(render, answers_set):
    project = render(answers_set=answers_set)
    for rel in (
        "scripts/mask-secrets.mjs",
        "scripts/mask-secrets.test.ts",
        "scripts/secret-patterns.json",
        ".claude/hooks/secret_notice.py",
        ".claude/hooks/test_secret_notice.py",
    ):
        assert (project / rel).is_file(), rel


def test_patterns_have_one_source_read_by_node_and_python(render):
    project = render(answers_set="full")
    catalog = json.loads((project / "scripts/secret-patterns.json").read_text())
    assert catalog["patterns"] and all(i["pattern"] for i in catalog["ignoreValue"])
    for rel in ("scripts/mask-secrets.mjs", ".claude/hooks/secret_notice.py"):
        text = (project / rel).read_text()
        assert "secret-patterns.json" in text or "secret_patterns" in text
        for shape in ("AKIA", "ghp", "xox", "AIza", "PRIVATE KEY"):
            assert shape not in text, f"{rel} copies a pattern: {shape}"


def test_settings_registers_the_secret_notice_hook(render):
    s = json.loads((render(answers_set="full") / ".claude/settings.json").read_text())
    [entry] = [
        e
        for e in s["hooks"]["PostToolUse"]
        if "secret_notice" in e["hooks"][0]["command"]
    ]
    assert entry["matcher"] == "Bash|Read"
    assert entry["hooks"][0]["command"] == (
        'python3 "$CLAUDE_PROJECT_DIR/.claude/hooks/secret_notice.py"'
    )


def test_masking_files_are_template_owned(render):
    owned = (render(answers_set="full") / ".template-owned").read_text().splitlines()
    assert ".claude/hooks/secret_notice.py" in owned
    assert ".claude/hooks/test_secret_notice.py" in owned
    assert "scripts/**" in owned


@pytest.mark.parametrize("answers_set", ANSWER_SETS)
def test_claude_md_has_the_secret_rules_and_the_pipe(render, answers_set):
    text = (render(answers_set=answers_set) / "CLAUDE.md").read_text()
    assert "never show a raw secret" in text
    assert "`****`" in text
    assert "`node scripts/mask-secrets.mjs`" in text
    assert "must not be copy-pasted raw into chat, PRs, issues or Discord" in text
    assert len(text.splitlines()) <= 150


def test_security_doc_has_the_sharing_section(render):
    text = (render(answers_set="full") / "docs/security.md").read_text()
    assert "## Sharing output safely" in text
    assert "| node scripts/mask-secrets.mjs" in text
    section = text.split("## Sharing output safely")[1].split("\n## ")[0]
    assert "Do not paste it raw" in section
    assert "secret_notice" in section


def test_readme_mentions_the_masker_and_docs_map_covers_it(render):
    project = render(answers_set="full")
    assert "mask-secrets" in (project / "README.md").read_text()
    docs_map = (project / "docs/DOCS-MAP.md").read_text()
    assert "scripts/mask-secrets.mjs" in docs_map and "docs/security.md" in docs_map


@pytest.mark.skipif(shutil.which("node") is None, reason="node not installed")
def test_make_mask_and_the_script_mask_piped_text(render):
    project = render(answers_set="full")
    result = run(
        ["node", "scripts/mask-secrets.mjs"],
        cwd=project,
        stdin=f"GITHUB_TOKEN={TOKEN}\nplain line\n",
    )
    assert result.returncode == 0, result.stderr
    assert result.stdout == "GITHUB_TOKEN=ghp_****\nplain line\n"
    makefile = (project / "Makefile").read_text()
    assert "mask: ##" in makefile and "node scripts/mask-secrets.mjs" in makefile


def test_docs_name_make_mask_the_tests_and_the_substitution_rule(render):
    project = render(answers_set="full")
    claude = (project / "CLAUDE.md").read_text()
    assert "`make mask`: mask secrets in text piped to it" in claude
    assert "$(...)" in claude
    contributing = (project / "CONTRIBUTING.md").read_text()
    for name in ("docs/security.md", "scripts/mask-secrets.test.ts"):
        assert name in contributing
    assert ".claude/hooks/test_secret_notice.py" in contributing
    readme = (project / ".claude/README.md").read_text()
    assert "git push [-u|--set-upstream] origin feat/<name>" in readme
    assert "not been verified in a live session" in readme
    assert "$(...)" in readme
    assert "is denied: the user runs it" in claude
    assert "push the work branch alone, or run it yourself" in readme
    assert "is not verified" in readme
