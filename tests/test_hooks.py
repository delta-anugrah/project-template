import shutil

import pytest
from conftest import git, git_commit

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
    assert "AI attribution is not allowed" in result.stderr + result.stdout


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
