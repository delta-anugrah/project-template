import shutil

import pytest
from conftest import git, git_commit, run

pytestmark = [
    pytest.mark.integration,
    pytest.mark.skipif(
        shutil.which("gitleaks") is None, reason="gitleaks not installed"
    ),
]


def test_precommit_blocks_fake_secret(setup_project):
    # built by concatenation so this test file itself never contains a token-shaped string
    token = "ghp_" + "a1B2c3D4e5F6g7H8i9J0" + "k1L2m3N4o5P6q7R8"
    (setup_project / "leak.txt").write_text(f"GITHUB_TOKEN={token}\n")
    git(setup_project, "add", "leak.txt")
    result = git_commit(setup_project, "chore: add file")
    assert result.returncode != 0
    assert "leaks found" in result.stdout + result.stderr


def test_first_commit_of_a_fresh_project_passes_the_hooks(setup_project):
    git(setup_project, "add", "-A")
    result = git_commit(setup_project, "chore: start from project-template")
    assert result.returncode == 0, result.stdout + result.stderr


def test_commit_msg_blocks_attribution(setup_project):
    message = "feat: x\n\nCo-Authored-By: Claude <noreply@anthropic.com>"
    result = git_commit(setup_project, message, allow_empty=True)
    assert result.returncode != 0
    assert "no-ai-attribution" in result.stderr + result.stdout


ATTRIBUTION_LINES = [
    "Co-Authored-By: Claude <noreply@anthropic.com>",
    "co-authored-by: Claude Code <someone@example.test>",
    "Generated with [Claude Code](https://claude.com/claude-code)",
    "\U0001f916 Generated with an assistant",
    "Sent from noreply@anthropic.com",
]


def commitlint(project, message):
    return run(["pnpm", "exec", "commitlint"], cwd=project, stdin=message)


def test_commitlint_rejects_ai_attribution(setup_project):
    for line in ATTRIBUTION_LINES:
        rejected = commitlint(setup_project, f"feat: add a module\n\n{line}\n")
        assert rejected.returncode != 0, line
        assert "no-ai-attribution" in rejected.stdout + rejected.stderr, line
    clean = commitlint(
        setup_project, "feat: add a module\n\nExplain the .claude folder.\n"
    )
    assert clean.returncode == 0, clean.stdout + clean.stderr


GIT_MERGE_HEADERS = [
    "Merge branch 'x'",
    "Merge branch 'x' into dev",
    "Merge remote-tracking branch 'origin/dev' into feat/x",
    # What git pull writes when it merges a remote branch.
    "Merge branch 'dev' of github.com:org/repo",
    "Merge branch 'dev' of https://github.com/org/repo into feat/x",
]
REJECTED_HEADERS = [
    'Revert "feat: add a module"',
    "fixup! feat: add a module",
    "squash! feat: add a module",
    "Automatic merge of x into dev",
    "Merge pull request #1 from a/b",
    "Merge branch x",
    "Merge branch 'x' of",
]
TRAILER = "Co-Authored-By: Claude <noreply@anthropic.com>"


def test_commitlint_has_no_default_ignores(setup_project):
    # Devs merge dev into their branch, so git's own merge headers pass...
    for header in GIT_MERGE_HEADERS:
        passed = commitlint(setup_project, f"{header}\n")
        assert passed.returncode == 0, header + passed.stdout + passed.stderr
    # ...but never with AI attribution, and no other auto header skips the rules.
    for header in [*GIT_MERGE_HEADERS, *REJECTED_HEADERS]:
        rejected = commitlint(setup_project, f"{header}\n\n{TRAILER}\n")
        assert rejected.returncode != 0, header
        assert "no-ai-attribution" in rejected.stdout + rejected.stderr, header
    for header in REJECTED_HEADERS:
        assert commitlint(setup_project, f"{header}\n").returncode != 0, header


def test_commitlint_caps_the_header_at_72_characters(setup_project):
    result = commitlint(setup_project, "feat: " + "x" * 67)
    assert result.returncode != 0
    assert "header-max-length" in result.stdout + result.stderr
    exact = commitlint(setup_project, "feat: " + "x" * 66)
    assert exact.returncode == 0, exact.stdout + exact.stderr


def test_conventional_commit_accepted(setup_project):
    result = git_commit(setup_project, "feat: add first module", allow_empty=True)
    assert result.returncode == 0, result.stdout + result.stderr


def test_precommit_blocks_real_looking_value_in_env_example(setup_project):
    token = "ghp_" + "a1B2c3D4e5F6g7H8i9J0" + "k1L2m3N4o5P6q7R8"
    (setup_project / ".env.example").write_text(f"GITHUB_TOKEN={token}\n")
    git(setup_project, "add", ".env.example")
    result = git_commit(setup_project, "chore: change env example")
    assert result.returncode != 0
    assert "leaks found" in result.stdout + result.stderr


def test_precommit_allows_placeholder_in_env_example(setup_project):
    (setup_project / ".env.example").write_text("API_KEY=changeme\nDB_URL=<your url>\n")
    git(setup_project, "add", ".env.example")
    result = git_commit(setup_project, "chore: change env example")
    assert result.returncode == 0, result.stdout + result.stderr
