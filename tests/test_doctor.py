import os
from pathlib import Path

from conftest import ROOT, run

FAKES = ROOT / "tests" / "fakes"


def run_doctor(project: Path, fake_node_version: str | None = None):
    gitconfig = project.parent / "gitconfig"
    gitconfig.write_text("[user]\n\tname = Test\n\temail = test@example.com\n")
    env = {
        **os.environ,
        "PATH": f"{FAKES}:{os.environ['PATH']}",
        "GIT_CONFIG_GLOBAL": str(gitconfig),
    }
    env.pop("FAKE_NODE_VERSION", None)
    if fake_node_version:
        env["FAKE_NODE_VERSION"] = fake_node_version
    return run(["bash", "scripts/doctor.sh"], cwd=project, env=env)


def test_doctor_reports_wrong_node(render):
    project = render(answers_set="full")
    result = run_doctor(project, fake_node_version="v20.0.0")
    assert result.returncode == 1
    expected = (project / ".nvmrc").read_text().strip()
    assert "FIX:" in result.stdout and expected in result.stdout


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
