import json
import os
import pathlib
import shutil

import pytest
import yaml
from conftest import commit_all, git_ok, init_repo, make, run

BLOCKED_BY_HOTFIX = (
    "main is not an ancestor of staging: merge the back-merge PR (main into dev), "
    "run make deploy-staging, then run make deploy-production again."
)
FAKE_GH = pathlib.Path(__file__).parent / "fakes" / "gh-table" / "gh"
MAKE_FAILED = 2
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


OWNER_REPO = "acme/shop"
UNREVIEWED = "Unreviewed release: required_approvals is 0, so no commit in it needed an approval."


def lines(*items):
    return "".join(json.dumps(item) + "\n" for item in items)


def pull(number, author="dev-a", base="dev", merged="2026-11-01T00:00:00Z"):
    return {
        "number": number,
        "user": {"login": author},
        "merged_at": merged,
        "base": {"ref": base},
    }


def approval(user, state="APPROVED", at="2026-11-01T01:00:00Z"):
    return {"user": {"login": user}, "state": state, "submitted_at": at}


class FakeGh:
    """A PATH entry with the table fake and the log of the calls it answered."""

    def __init__(self, tmp_path, table):
        self.log = tmp_path / "gh.log"
        table_file = tmp_path / "gh-table.json"
        table_file.write_text(json.dumps(table))
        self.env = {
            "PATH": f"{FAKE_GH.parent}{os.pathsep}{os.environ['PATH']}",
            "FAKE_GH_TABLE": str(table_file),
            "FAKE_GH_LOG": str(self.log),
            "GH_REPO": OWNER_REPO,
        }

    def calls(self):
        if not self.log.exists():
            return []
        return [json.loads(line)["args"] for line in self.log.read_text().splitlines()]


def git_project(render, **answers):
    project = render(answers_set="full", answers=answers)
    init_repo(project, "dev")
    commit_all(project, "chore: init")
    return project


def reviews_entry(number, *reviews):
    return {
        "args": ["api", "--paginate", f"repos/{OWNER_REPO}/pulls/{number}/reviews"],
        "stdout": lines(*reviews),
    }


def pulls_entry(sha, *pulls):
    return {
        "args": ["api", f"repos/{OWNER_REPO}/commits/{sha}/pulls"],
        "stdout": lines(*pulls),
    }


def approvals(project, gh, range_, **kwargs):
    return make(
        project, "approvals-check", f"RANGE={range_}", extra_env=gh.env, **kwargs
    )


def test_ci_check_name_matches_the_workflows(render):
    project = render(answers_set="full")
    workflows = project / ".github" / "workflows"
    ci = yaml.safe_load((workflows / "ci.yml").read_text())["jobs"]
    caller = next(
        job_id
        for job_id, job in ci.items()
        if job.get("uses") == "./.github/workflows/_verify.yml"
    )
    verify = yaml.safe_load((workflows / "_verify.yml").read_text())["jobs"]
    [(called_id, called)] = verify.items()
    expected = f"{caller} / {called.get('name', called_id)}"
    script = (
        'import { CI_CHECK } from "./scripts/ci-status.mjs"; console.log(CI_CHECK);'
    )
    found = run(["node", "--input-type=module", "-e", script], cwd=project)
    assert found.returncode == 0, found.stderr
    assert found.stdout.strip() == expected == "verify / verify"


def test_approvals_check_through_make(render, tmp_path):
    project = git_project(render)
    root = git_ok(project, "rev-parse", "HEAD").stdout.strip()
    first = commit(project, "feat: add orders (#1)")
    second = commit(project, "fix: reject a bad token (#1)")
    direct = commit(project, "fix: typo")
    table = [
        pulls_entry(first, pull(1)),
        pulls_entry(second, pull(1)),
        pulls_entry(direct),
        reviews_entry(1, approval("bob"), approval("dev-a")),
    ]
    gh = FakeGh(tmp_path, table)

    ok = approvals(project, gh, f"{root}..{second}")
    assert ok.returncode == 0, ok.stderr
    assert ok.stdout.strip() == "approvals: 2 commits checked"
    reviews_calls = [c for c in gh.calls() if c[2].endswith("/reviews")]
    assert len(reviews_calls) == 1
    assert len(gh.calls()) == 3

    failed = approvals(project, gh, f"{root}..{direct}")
    assert failed.returncode == MAKE_FAILED
    assert failed.stderr.strip().splitlines()[:-1] == [
        f"{direct[:7]} fix: typo: no merged PR into dev or main"
    ]

    shallow = approvals(project, gh, second)
    assert shallow.returncode == 0, shallow.stderr
    assert shallow.stdout.strip() == "approvals: 2 commits checked"


def test_approvals_check_counts_the_required_approvals(render, tmp_path):
    project = git_project(render, required_approvals=2)
    root = git_ok(project, "rev-parse", "HEAD").stdout.strip()
    sha = commit(project, "feat: add orders (#1)")
    table = [pulls_entry(sha, pull(1)), reviews_entry(1, approval("bob"))]
    result = approvals(project, FakeGh(tmp_path, table), f"{root}..{sha}")
    assert result.returncode == MAKE_FAILED
    assert result.stderr.strip().splitlines()[:-1] == [
        f"{sha[:7]} feat: add orders (#1): PR #1 has 1 of 2 approvals"
    ]


def test_approvals_check_finds_the_repository_without_gh_repo(render, tmp_path):
    project = git_project(render)
    root = git_ok(project, "rev-parse", "HEAD").stdout.strip()
    sha = commit(project, "feat: add orders (#1)")
    table = [
        {
            "args": ["repo", "view", "--json", "nameWithOwner"],
            "stdout": f"{OWNER_REPO}\n",
        },
        pulls_entry(sha, pull(1)),
        reviews_entry(1, approval("bob")),
    ]
    gh = FakeGh(tmp_path, table)
    result = approvals(project, gh, f"{root}..{sha}", drop=("GH_REPO",))
    assert result.returncode == 0, result.stderr
    assert result.stdout.strip() == "approvals: 1 commits checked"


def test_required_approvals_zero_prints_unreviewed(render, tmp_path):
    project = git_project(render, required_approvals=0)
    root = git_ok(project, "rev-parse", "HEAD").stdout.strip()
    sha = commit(project, "fix: typo")
    gh = FakeGh(tmp_path, [])
    result = approvals(project, gh, f"{root}..{sha}", drop=("GH_REPO",))
    assert result.returncode == 0, result.stderr
    assert result.stdout.strip() == UNREVIEWED
    assert gh.calls() == []


def test_ci_status_through_make(render, tmp_path):
    project = render(answers_set="full")
    sha = "c" * 40
    path = f"repos/{OWNER_REPO}/commits/{sha}/check-runs"

    def run_with(*runs):
        entry = {"args": ["api", "--paginate", path], "stdout": lines(*runs)}
        gh = FakeGh(tmp_path, [entry])
        return make(project, "ci-status", f"SHA={sha}", extra_env=gh.env)

    def check(status, conclusion, at, name="verify / verify"):
        return {
            "name": name,
            "status": status,
            "conclusion": conclusion,
            "completed_at": at,
        }

    green = run_with(check("completed", "success", "2026-11-01T01:00:00Z"))
    assert green.returncode == 0, green.stderr
    assert green.stdout.strip() == "ci: verify / verify succeeded"
    pending = run_with(check("in_progress", None, None))
    assert pending.returncode == MAKE_FAILED
    assert "in_progress" in pending.stderr
    other = run_with(check("completed", "success", "2026-11-01T01:00:00Z", "lint"))
    assert other.returncode == MAKE_FAILED
    assert "no check run named verify / verify" in other.stderr
    bad = make(project, "ci-status", "SHA=main", extra_env=FakeGh(tmp_path, []).env)
    assert bad.returncode == MAKE_FAILED
    assert "usage: ci-status.mjs --sha" in bad.stderr


def test_release_targets_refuse_empty_variables(render, tmp_path):
    project = render(answers_set="full")
    gh = FakeGh(tmp_path, [])
    for target, variable in (("approvals-check", "RANGE"), ("ci-status", "SHA")):
        for args in ((target,), (target, f"{variable}=")):
            result = make(project, *args, extra_env=gh.env)
            assert result.returncode == MAKE_FAILED, args
            assert f"usage: make {target} {variable}=" in result.stderr
    assert gh.calls() == []
    marker = project / "pwned"
    hostile = make(
        project,
        "approvals-check",
        f'RANGE=x"; touch {marker}; echo "',
        extra_env=gh.env,
    )
    assert hostile.returncode == MAKE_FAILED
    assert not marker.exists()


def test_required_approvals_is_rendered_once(render):
    project = render(answers_set="full", answers={"required_approvals": 3})
    mk = (project / "make" / "release.mk").read_text()
    assert mk.count("REQUIRED_APPROVALS = 3") == 1
    assert mk.splitlines()[0] == "# managed by project-template: change it upstream"
