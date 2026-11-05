import os
import re
from pathlib import Path

from conftest import ROOT, run

FAKES = ROOT / "tests" / "fakes"


def run_doctor(project: Path, fake_node_version=None, fake_pnpm_version=None):
    gitconfig = project.parent / "gitconfig"
    gitconfig.write_text("[user]\n\tname = Test\n\temail = test@example.com\n")
    env = {
        **os.environ,
        "PATH": f"{FAKES}:{os.environ['PATH']}",
        "GIT_CONFIG_GLOBAL": str(gitconfig),
    }
    for name, value in (
        ("FAKE_NODE_VERSION", fake_node_version),
        ("FAKE_PNPM_VERSION", fake_pnpm_version),
    ):
        env.pop(name, None)
        if value:
            env[name] = value
    return run(["bash", "scripts/doctor.sh"], cwd=project, env=env)


def test_doctor_reports_wrong_node(render):
    project = render(answers_set="full")
    result = run_doctor(project, fake_node_version="v20.0.0")
    assert result.returncode == 1
    expected = (project / ".nvmrc").read_text().strip()
    assert "FIX:" in result.stdout and expected in result.stdout


def test_doctor_reports_wrong_pnpm(render):
    project = render(answers_set="full")
    result = run_doctor(project, fake_pnpm_version="9.0.0")
    assert result.returncode == 1
    wanted = re.search(
        r'"packageManager": "pnpm@([^"]+)"', (project / "package.json").read_text()
    )
    assert f"FIX: npm i -g pnpm@{wanted.group(1)}" in result.stdout


def test_doctor_names_pnpm_version_even_without_node(render, monkeypatch):
    project = render(answers_set="full")
    monkeypatch.setenv("FAKE_NODE_MISSING", "1")
    result = run_doctor(project, fake_pnpm_version="9.0.0")
    wanted = re.search(
        r'"packageManager": "pnpm@([^"]+)"', (project / "package.json").read_text()
    )
    assert f"FIX: npm i -g pnpm@{wanted.group(1)}" in result.stdout
    assert "install Node" in result.stdout


def test_doctor_passes_when_all_good(render):
    project = render(answers_set="full")
    result = run_doctor(project)
    assert result.returncode == 0, result.stdout


def test_doctor_reports_missing_git_identity(render):
    project = render(answers_set="full")
    (project.parent / "empty").write_text("")
    env = {
        **os.environ,
        "PATH": f"{FAKES}:{os.environ['PATH']}",
        "GIT_CONFIG_GLOBAL": str(project.parent / "empty"),
        "GIT_CONFIG_SYSTEM": os.devnull,
    }
    result = run(["bash", "scripts/doctor.sh"], cwd=project, env=env)
    assert result.returncode == 1
    assert "git config --global user.name" in result.stdout


def test_doctor_gh_login_is_info_only(render, monkeypatch):
    project = render(answers_set="full")
    monkeypatch.setenv("FAKE_GH_AUTH_FAIL", "1")
    result = run_doctor(project)
    assert result.returncode == 0, result.stdout
    assert "INFO: run gh auth login" in result.stdout
    assert "FIX:" not in result.stdout


def test_doctor_has_no_deploy_hint(render):
    project = render(answers_set="full")
    assert "deploy is not configured" not in run_doctor(project).stdout
    assert "copier-answers" not in (project / "scripts/doctor.sh").read_text()


def test_doctor_missing_copier_is_info_only(render, tmp_path):
    project = render(answers_set="full")
    no_copier = tmp_path / "no-copier"
    no_copier.mkdir()
    for fake in FAKES.iterdir():
        if fake.name != "copier":
            (no_copier / fake.name).symlink_to(fake)
    gitconfig = tmp_path / "gitconfig"
    gitconfig.write_text("[user]\n\tname = Test\n\temail = test@example.com\n")
    env = {
        **os.environ,
        "PATH": f"{no_copier}:/usr/bin:/bin",
        "GIT_CONFIG_GLOBAL": str(gitconfig),
    }
    result = run(["bash", "scripts/doctor.sh"], cwd=project, env=env)
    assert result.returncode == 0, result.stdout
    assert "INFO: install copier" in result.stdout


def test_doctor_reports_old_or_missing_python(render, monkeypatch):
    project = render(answers_set="full")
    for flag in ("FAKE_PYTHON_OLD", "FAKE_PYTHON_MISSING"):
        monkeypatch.setenv(flag, "1")
        result = run_doctor(project)
        monkeypatch.delenv(flag)
        assert result.returncode == 1
        assert "FIX: install Python 3.9 or newer" in result.stdout
