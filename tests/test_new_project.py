import os

from conftest import ROOT, run

FAKES = ROOT / "tests" / "fakes"
SCRIPT = ROOT / "scripts" / "new-project.sh"


def run_wrapper(tmp_path, stdin, **env):
    log = tmp_path / "log"
    full_env = {
        **os.environ,
        "PATH": f"{FAKES}{os.pathsep}{os.environ['PATH']}",
        "NEW_PROJECT_SKIP_SETUP": "1",
        "FAKE_COPIER_LOG": str(log),
        **env,
    }
    result = run(
        ["/bin/bash", str(SCRIPT), str(tmp_path / "dest")], env=full_env, stdin=stdin
    )
    assert result.returncode == 0, result.stderr
    return log.read_text()


def test_uses_detected_team_plan_after_confirmation(tmp_path):
    log = run_wrapper(
        tmp_path,
        "acme\nshop\ny\n",
        FAKE_GH_ORG_PLAN="team",
        FAKE_GH_VISIBILITY="PRIVATE",
    )
    assert "--data github_plan=team" in log and "--data github_owner=acme" in log
    assert "--data visibility=private" in log


def test_asks_when_plan_hidden(tmp_path):
    log = run_wrapper(
        tmp_path,
        "acme\nshop\nfree\nprivate\n",
        FAKE_GH_ORG_PLAN="",
        FAKE_GH_LOGIN="someone-else",
        FAKE_GH_VISIBILITY="",
    )
    assert "--data github_plan=free" in log and "--data visibility=private" in log


def test_user_rejects_detected_plan(tmp_path):
    log = run_wrapper(
        tmp_path,
        "acme\nshop\nn\nfree\n",
        FAKE_GH_ORG_PLAN="team",
        FAKE_GH_VISIBILITY="PRIVATE",
    )
    assert "--data github_plan=free" in log


def test_personal_account_plan(tmp_path):
    log = run_wrapper(
        tmp_path,
        "marco\nshop\ny\n",
        FAKE_GH_ORG_PLAN="",
        FAKE_GH_LOGIN="marco",
        FAKE_GH_USER_PLAN="pro",
        FAKE_GH_VISIBILITY="PRIVATE",
    )
    assert "--data github_plan=pro" in log


def test_source_is_never_a_local_path(tmp_path):
    log = run_wrapper(
        tmp_path,
        "acme\nshop\ny\n",
        FAKE_GH_ORG_PLAN="team",
        FAKE_GH_VISIBILITY="PRIVATE",
    )
    assert "gh:delta-anugrah/project-template" in log


def test_empty_repo_name_defaults_to_destination_basename(tmp_path):
    log = run_wrapper(
        tmp_path,
        "acme\n\ny\n",
        FAKE_GH_ORG_PLAN="team",
        FAKE_GH_VISIBILITY="PRIVATE",
    )
    assert "--data github_repo=dest" in log


def test_dot_destination_uses_real_folder_name(tmp_path):
    (tmp_path / "myapp").mkdir()
    log = tmp_path / "log"
    env = {
        **os.environ,
        "PATH": f"{FAKES}{os.pathsep}{os.environ['PATH']}",
        "NEW_PROJECT_SKIP_SETUP": "1",
        "FAKE_COPIER_LOG": str(log),
        "FAKE_GH_ORG_PLAN": "team",
        "FAKE_GH_VISIBILITY": "PRIVATE",
    }
    result = run(
        ["/bin/bash", str(SCRIPT), "."],
        cwd=tmp_path / "myapp",
        env=env,
        stdin="acme\n\ny\n",
    )
    assert result.returncode == 0, result.stderr
    assert "--data github_repo=myapp" in log.read_text()
