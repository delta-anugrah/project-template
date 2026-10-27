import os
import stat

from conftest import ROOT, run

FAKES = ROOT / "tests" / "fakes"
INSTALLER = ROOT / "scripts" / "install-cli.sh"
SYSTEM_PATH = "/usr/bin:/bin"


def env_for(tmp_path, path=None, **extra):
    return {
        **os.environ,
        "PATH": path or f"{FAKES}{os.pathsep}{os.environ['PATH']}",
        "NEW_PROJECT_BIN_DIR": str(tmp_path / "bin"),
        "NEW_PROJECT_SKIP_SETUP": "1",
        "FAKE_COPIER_LOG": str(tmp_path / "log"),
        **extra,
    }


def install(tmp_path, **kwargs):
    return run(["/bin/bash", str(INSTALLER)], env=env_for(tmp_path, **kwargs))


def shim_of(tmp_path):
    return tmp_path / "bin" / "new-project"


def test_installer_writes_executable_shim_and_is_idempotent(tmp_path):
    assert install(tmp_path).returncode == 0
    shim = shim_of(tmp_path)
    assert shim.stat().st_mode & stat.S_IXUSR
    first = shim.read_text()
    assert install(tmp_path).returncode == 0
    assert shim.read_text() == first


def test_installer_fails_without_gh_auth(tmp_path):
    result = install(tmp_path, FAKE_GH_AUTH_FAIL="1")
    assert result.returncode == 1
    assert "FIX: install gh and run gh auth login" in result.stdout + result.stderr


def test_installer_fails_without_copier_and_names_pinned_version(tmp_path):
    gh_only = tmp_path / "ghonly"
    gh_only.mkdir()
    (gh_only / "gh").write_text(f'#!/bin/bash\nexec "{FAKES}/gh" "$@"\n')
    (gh_only / "gh").chmod(0o755)
    result = install(tmp_path, path=f"{gh_only}{os.pathsep}{SYSTEM_PATH}")
    assert result.returncode == 1
    assert "FIX: uv tool install copier==9.19.1" in result.stdout + result.stderr


def test_installer_warns_when_bin_dir_not_on_path(tmp_path):
    result = install(tmp_path)
    assert "export PATH=" in result.stdout + result.stderr
    assert ".zshrc" in result.stdout + result.stderr


def test_installer_works_piped_into_bash(tmp_path):
    result = run(["/bin/bash"], env=env_for(tmp_path), stdin=INSTALLER.read_text())
    assert result.returncode == 0, result.stderr
    assert shim_of(tmp_path).exists()


def run_shim(tmp_path, args, stdin="", **extra):
    assert install(tmp_path).returncode == 0
    return run(
        ["/bin/bash", str(shim_of(tmp_path)), *args],
        env=env_for(tmp_path, **extra),
        stdin=stdin,
    )


def test_shim_runs_new_project_flow(tmp_path):
    result = run_shim(
        tmp_path,
        [str(tmp_path / "dest")],
        stdin="2\nacme\nshop\ny\n",
        FAKE_GH_ORG_PLAN="team",
        FAKE_GH_VISIBILITY="PRIVATE",
    )
    assert result.returncode == 0, result.stderr
    log = (tmp_path / "log").read_text()
    assert "--data github_repo=shop" in log and "--data github_plan=team" in log


def test_shim_without_argument_prints_usage(tmp_path):
    result = run_shim(tmp_path, [])
    assert result.returncode == 2
    assert "usage: new-project <dir>" in result.stdout + result.stderr


def test_shim_fetch_failure_prints_access_fix(tmp_path):
    result = run_shim(tmp_path, ["dest"], FAKE_GH_CONTENTS_FAIL="1")
    assert result.returncode == 1
    out = result.stdout + result.stderr
    assert "FIX: ask for access to delta-anugrah/project-template" in out
    assert not (tmp_path / "log").exists()


def test_shim_empty_fetch_is_an_access_failure(tmp_path):
    result = run_shim(tmp_path, ["dest"], FAKE_GH_CONTENTS_EMPTY="1")
    assert result.returncode == 1
    assert "FIX: ask for access to" in result.stdout + result.stderr
    assert not (tmp_path / "log").exists()


def test_shim_without_gh_prints_install_fix(tmp_path):
    assert install(tmp_path).returncode == 0
    empty_bin = tmp_path / "empty-bin"
    empty_bin.mkdir()
    result = run(
        ["/bin/bash", str(shim_of(tmp_path)), "dest"],
        env=env_for(tmp_path, path=str(empty_bin)),
    )
    assert result.returncode == 1
    assert "FIX: install gh and run gh auth login" in result.stderr


def readme_install_line():
    readme = (ROOT / "README.md").read_text()
    lines = [line for line in readme.splitlines() if "install-cli.sh" in line]
    assert len(lines) == 1
    return lines[0]


def test_readme_install_line_installs_on_success(tmp_path):
    result = run(["/bin/bash", "-c", readme_install_line()], env=env_for(tmp_path))
    assert result.returncode == 0, result.stderr
    assert shim_of(tmp_path).exists()


def test_readme_install_line_runs_nothing_when_fetch_fails(tmp_path):
    result = run(
        ["/bin/bash", "-c", readme_install_line()],
        env=env_for(tmp_path, FAKE_GH_CONTENTS_FAIL="1"),
    )
    assert "command not found" not in result.stderr
    assert not shim_of(tmp_path).exists()
