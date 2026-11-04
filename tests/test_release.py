import json
import os
import pathlib
import shutil

import pytest
from conftest import git_ok, run

BLOCKED_BY_HOTFIX = (
    "main is not an ancestor of staging: merge the back-merge PR (main into dev), "
    "run make deploy-staging, then run make deploy-production again."
)
FAKE_GH = pathlib.Path(__file__).parent / "fakes" / "gh-table" / "gh"
IDENTITY = ("-c", "user.name=t", "-c", "user.email=t@example.test")


def commit(work, message, body=""):
    text = message if body == "" else f"{message}\n\n{body}"
    git_ok(work, *IDENTITY, "commit", "--allow-empty", "-m", text)
    return git_ok(work, "rev-parse", "HEAD").stdout.strip()


class Remote:
    """A bare remote with dev, staging and main, plus a clone that fetched it."""

    def __init__(self, base):
        base.mkdir(parents=True, exist_ok=True)
        self.base = base
        self.bare = base / "remote.git"
        self.work = base / "work"
        self.clone = base / "clone"
        git_ok(base, "init", "--bare", "-b", "main", str(self.bare))
        self.work.mkdir()
        git_ok(self.work, "init", "-b", "main")
        git_ok(self.work, "remote", "add", "origin", str(self.bare))
        self.root = commit(self.work, "chore: init")

    def branch_off(self, name, start):
        git_ok(self.work, "checkout", "-B", name, start)

    def publish(self):
        git_ok(self.work, "push", "--all", "origin")
        git_ok(self.work, "push", "--tags", "origin")
        git_ok(self.base, "clone", str(self.bare), str(self.clone))
        return self.clone


def remote_with_release(tmp_path):
    """main at v1.0.0; dev and staging hold a feat and a fix on top of it."""
    remote = Remote(tmp_path)
    git_ok(remote.work, "tag", "v1.0.0")
    remote.branch_off("staging", "main")
    commit(remote.work, "feat(api): add orders")
    remote.staged = commit(remote.work, "fix: typo (#12)")
    remote.branch_off("dev", "staging")
    return remote


def plan(project, remote, *args):
    script = project / "scripts" / "release-plan.mjs"
    return run(["node", str(script), *args], cwd=remote.clone)


def test_release_plan_normal(render, tmp_path):
    project = render(answers_set="full")
    remote = remote_with_release(tmp_path)
    remote.publish()
    result = plan(project, remote, "--version", "v1.1.0")
    assert result.returncode == 0, result.stderr
    assert json.loads(result.stdout) == {
        "mode": "normal",
        "branch": "staging",
        "target": remote.staged,
        "from": "v1.0.0",
        "suggested": "1.1.0",
        "version": "1.1.0",
    }


def test_release_plan_modes(render, tmp_path):
    project = render(answers_set="full")

    hotfix = remote_with_release(tmp_path / "hotfix")
    git_ok(hotfix.work, "checkout", "main")
    fix = commit(hotfix.work, "fix(api): reject a bad token")
    hotfix.publish()
    result = plan(project, hotfix)
    assert result.returncode == 0, result.stderr
    found = json.loads(result.stdout)
    assert (found["mode"], found["branch"], found["target"]) == ("hotfix", "main", fix)
    assert (found["from"], found["suggested"]) == ("v1.0.0", "1.0.1")
    assert "version" not in found

    blocked = remote_with_release(tmp_path / "blocked")
    git_ok(blocked.work, "checkout", "main")
    commit(blocked.work, "fix(api): reject a bad token")
    git_ok(blocked.work, "tag", "v1.0.1")
    blocked.publish()
    result = plan(project, blocked)
    assert result.returncode == 1
    assert BLOCKED_BY_HOTFIX in (result.stdout + result.stderr).splitlines()


def test_release_plan_without_a_release(render, tmp_path):
    project = render(answers_set="full")
    remote = Remote(tmp_path)
    remote.branch_off("staging", "main")
    commit(remote.work, "feat!: first public api")
    remote.branch_off("dev", "staging")
    remote.publish()
    result = plan(project, remote)
    assert result.returncode == 0, result.stderr
    found = json.loads(result.stdout)
    assert (found["mode"], found["from"], found["suggested"]) == (
        "normal",
        None,
        "0.1.0",
    )


def test_release_plan_version_problems(render, tmp_path):
    project = render(answers_set="full")
    remote = remote_with_release(tmp_path)
    git_ok(remote.work, "tag", "v1.1.0", remote.root)
    git_ok(remote.work, "tag", "v1.2.0", remote.staged)
    remote.publish()
    lines = {"1.0.0": 2, "1.2": 1, "1.1.0": 1}
    for version, count in lines.items():
        result = plan(project, remote, "--version", version, "--latest", "v1.0.0")
        assert result.returncode == 1, version
        assert result.stdout == ""
        assert len(result.stderr.strip().splitlines()) == count, result.stderr
    elsewhere = plan(project, remote, "--version", "1.1.0", "--latest", "v1.0.0")
    assert "v1.1.0" in elsewhere.stderr
    rerun = plan(project, remote, "--version", "v1.2.0")
    assert rerun.returncode == 0, rerun.stderr
    assert json.loads(rerun.stdout)["from"] == "v1.1.0"


def test_release_plan_main_only_no_staging(render, tmp_path):
    project = render(answers_set="full")
    remote = Remote(tmp_path)
    remote.publish()
    result = plan(project, remote)
    assert result.returncode == 1
    assert result.stdout == ""
    assert (
        "origin/staging does not exist: run make deploy-staging first" in result.stderr
    )


@pytest.mark.parametrize("token", ["--merged", "log", "--points-at", "--is-ancestor"])
def test_release_plan_fails_on_a_git_error(render, tmp_path, token):
    project = render(answers_set="full")
    remote = remote_with_release(tmp_path / "repo")
    if token == "--is-ancestor":
        git_ok(remote.work, "checkout", "main")
        commit(remote.work, "fix: on main only")
    remote.publish()
    shim = tmp_path / "shim"
    shim.mkdir()
    real_git = shutil.which("git")
    (shim / "git").write_text(
        "#!/bin/sh\n"
        'for arg in "$@"; do\n'
        f'  if [ "$arg" = "{token}" ]; then echo "fatal: simulated" >&2; exit 128; fi\n'
        "done\n"
        f'exec "{real_git}" "$@"\n'
    )
    (shim / "git").chmod(0o755)
    env = {**os.environ, "PATH": f"{shim}{os.pathsep}{os.environ['PATH']}"}
    script = project / "scripts" / "release-plan.mjs"
    result = run(["node", str(script)], cwd=remote.clone, env=env)
    assert result.returncode == 1
    assert result.stdout == ""
    assert token in result.stderr
    assert "failed" in result.stderr and "simulated" in result.stderr


def test_release_plan_rejects_a_non_version_latest(render, tmp_path):
    project = render(answers_set="full")
    remote = remote_with_release(tmp_path)
    remote.publish()
    result = plan(project, remote, "--latest", "vfoo")
    assert result.returncode == 1
    assert result.stdout == ""
    assert "--latest must be x.y.z or vx.y.z, got: vfoo" in result.stderr
    assert "does not exist" not in result.stderr


def test_check_pr_uses_the_shared_parser(render):
    project = render(answers_set="full")
    script = (project / "scripts" / "check-pr.mjs").read_text()
    assert 'import { CONVENTIONAL_TITLE } from "./conventional.mjs";' in script
    assert "build|chore" not in script
    assert "new RegExp" not in script
    shared = (project / "scripts" / "conventional.mjs").read_text()
    assert shared.count("export const CONVENTIONAL_TITLE") == 1


def run_gh(table, tmp_path, *args):
    table_file = tmp_path / "table.json"
    table_file.write_text(json.dumps(table))
    log = tmp_path / "gh.log"
    env = {
        "PATH": "/usr/bin:/bin",
        "FAKE_GH_TABLE": str(table_file),
        "FAKE_GH_LOG": str(log),
    }
    result = run([str(FAKE_GH), *args], env=env)
    return result, log


def test_fake_gh_table_longest_prefix_wins_and_logs(tmp_path):
    table = [
        {"args": ["pr"], "stdout": "any pr\n"},
        {"args": ["pr", "list"], "json": [{"number": 7}]},
        {"args": ["pr", "view"], "stdout": "x", "stderr": "boom\n", "exit": 3},
    ]
    result, log = run_gh(table, tmp_path, "pr", "list", "--state", "open")
    assert result.returncode == 0
    assert json.loads(result.stdout) == [{"number": 7}]
    result, _ = run_gh(table, tmp_path, "pr", "view", "7")
    assert (result.returncode, result.stdout, result.stderr) == (3, "x", "boom\n")
    result, _ = run_gh(table, tmp_path, "pr", "close")
    assert result.stdout == "any pr\n"
    calls = [json.loads(line) for line in log.read_text().splitlines()]
    assert calls[0] == {"args": ["pr", "list", "--state", "open"]}
    assert len(calls) == 3


def test_fake_gh_table_exits_1_without_a_match(tmp_path):
    result, log = run_gh([{"args": ["pr"]}], tmp_path, "release", "list")
    assert result.returncode == 1
    assert "no table entry" in result.stderr
    assert json.loads(log.read_text()) == {"args": ["release", "list"]}
