import json
import os
import pathlib
import re
import shutil
import tomllib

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


def test_release_plan_hotfix_rerun_with_the_tag_at_main_head(render, tmp_path):
    project = render(answers_set="full")
    rerun = remote_with_release(tmp_path)
    git_ok(rerun.work, "checkout", "main")
    fix = commit(rerun.work, "fix(api): reject a bad token")
    git_ok(rerun.work, "tag", "v1.0.1")
    rerun.publish()
    result = plan(project, rerun, "--version", "1.0.1", "--latest", "v1.0.0")
    assert result.returncode == 0, result.stderr
    found = json.loads(result.stdout)
    assert (found["mode"], found["target"], found["version"]) == (
        "hotfix",
        fix,
        "1.0.1",
    )
    released = plan(
        project, rerun, "--version", "1.0.1", "--latest", "v1.0.0", "--release-exists"
    )
    assert released.returncode == 1
    assert BLOCKED_BY_HOTFIX in released.stderr.splitlines()
    other = plan(project, rerun, "--version", "1.0.2", "--latest", "v1.0.0")
    assert other.returncode == 1
    assert BLOCKED_BY_HOTFIX in other.stderr.splitlines()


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


PR_HEAD = "f" * 40


def pull(number, author="dev-a", base="dev", merged="2026-11-01T00:00:00Z"):
    return {
        "number": number,
        "user": {"login": author},
        "merged_at": merged,
        "base": {"ref": base},
        "head": {"sha": PR_HEAD},
    }


def approval(
    user,
    state="APPROVED",
    at="2026-11-01T01:00:00Z",
    association="MEMBER",
    commit_id=PR_HEAD,
):
    return {
        "user": {"login": user},
        "state": state,
        "submitted_at": at,
        "author_association": association,
        "commit_id": commit_id,
    }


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
    caller, caller_job = next(
        (job_id, job)
        for job_id, job in ci.items()
        if job.get("uses") == "./.github/workflows/_verify.yml"
    )
    verify = yaml.safe_load((workflows / "_verify.yml").read_text())["jobs"]
    [(called_id, called)] = verify.items()
    expected = f"{caller_job.get('name', caller)} / {called.get('name', called_id)}"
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


def test_approvals_check_ignores_untrusted_and_stale_approvals(render, tmp_path):
    project = git_project(render)
    root = git_ok(project, "rev-parse", "HEAD").stdout.strip()
    sha = commit(project, "feat: add orders (#1)")
    outsider = approval("stranger", association="CONTRIBUTOR")
    stale = approval("bob", commit_id="e" * 40)
    table = [pulls_entry(sha, pull(1)), reviews_entry(1, outsider, stale)]
    result = approvals(project, FakeGh(tmp_path, table), f"{root}..{sha}")
    assert result.returncode == MAKE_FAILED
    assert result.stderr.strip().splitlines()[:-1] == [
        f"{sha[:7]} feat: add orders (#1): PR #1 has 0 of 1 approvals"
    ]
    table = [
        pulls_entry(sha, pull(1)),
        reviews_entry(1, outsider, stale, approval("eve")),
    ]
    result = approvals(project, FakeGh(tmp_path, table), f"{root}..{sha}")
    assert result.returncode == 0, result.stderr


def test_release_checks_fail_closed(render, tmp_path):
    project = git_project(render)
    root = git_ok(project, "rev-parse", "HEAD").stdout.strip()
    sha = commit(project, "feat: add orders (#1)")
    empty = FakeGh(tmp_path, [])
    nothing = approvals(project, empty, f"{root}..{sha}")
    assert nothing.returncode == MAKE_FAILED
    assert nothing.stdout.strip() == ""
    assert "no table entry" in nothing.stderr
    for bad in ("nosuchref..HEAD", "nosuchref", "--all", "a..b..c"):
        result = approvals(project, empty, bad)
        assert result.returncode == MAKE_FAILED, bad
        assert "approvals: " not in result.stdout, bad
    ci = make(project, "ci-status", f"SHA={'d' * 40}", extra_env=empty.env)
    assert ci.returncode == MAKE_FAILED
    assert ci.stdout.strip() == ""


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

    def check(status, conclusion, at, name="verify / verify", slug="github-actions"):
        return {
            "name": name,
            "status": status,
            "conclusion": conclusion,
            "completed_at": at,
            "app": {"slug": slug},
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
    forged = run_with(
        check("completed", "success", "2026-11-01T01:00:00Z", slug="evil-app")
    )
    assert forged.returncode == MAKE_FAILED
    assert "no check run named verify / verify" in forged.stderr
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


CLIFF_GROUPS = [
    "Breaking changes",
    "Features",
    "Fixes",
    "Security",
    "Performance",
    "Other",
]
HIDDEN_PREFIX = re.compile(r"^<!-- (\d) -->")
GIT_CLIFF_PIN = re.compile(
    r"^GIT_CLIFF = orhunp/git-cliff:\d+\.\d+\.\d+@sha256:[0-9a-f]{64}$", re.MULTILINE
)
CLIFF_BODY = "## v0.2.0 - 2026-11-04\n\n### Features\n\n- Add a\n"


def cliff_config(project):
    return tomllib.loads((project / "cliff.toml").read_text())


def test_cliff_config_groups_in_spec_order(render):
    project = render(answers_set="full")
    text = (project / "cliff.toml").read_text()
    config = cliff_config(project)
    assert text.splitlines()[0] == "# managed by project-template: change it upstream"
    assert config["git"]["conventional_commits"] is True
    parsers = config["git"]["commit_parsers"]
    assert parsers[0] == {"message": "^Merge ", "skip": True}
    grouped = [p for p in parsers if "group" in p]
    names = [HIDDEN_PREFIX.sub("", p["group"]) for p in grouped]
    numbers = {
        HIDDEN_PREFIX.sub("", p["group"]): HIDDEN_PREFIX.match(p["group"]).group(1)
        for p in grouped
    }
    assert sorted(numbers, key=numbers.get) == CLIFF_GROUPS
    assert names.index("Breaking changes") < names.index("Security")
    assert grouped[0]["field"] == "breaking"
    security = [p for p in grouped if p["group"].endswith("Security")]
    assert {p.get("message") or p["pattern"] for p in security} == {
        r"\[SECURITY\]",
        "^security$",
    }
    assert "striptags | trim | upper_first" in config["changelog"]["body"]


def test_cliff_links_pr_numbers_to_this_repo(render):
    project = render(
        answers_set="full", answers={"github_owner": "octo", "github_repo": "widgets"}
    )
    [rule] = cliff_config(project)["git"]["commit_preprocessors"]
    assert rule["pattern"] == r"\(#(\d+)\)"
    assert rule["replace"] == "([#$1](https://github.com/octo/widgets/pull/$1))"


def test_cliff_config_is_template_owned(render):
    project = render(answers_set="full")
    assert "cliff.toml" in (project / ".template-owned").read_text().splitlines()
    assert ".release/" in (project / ".gitignore").read_text().splitlines()


class FakeDocker:
    """A PATH entry whose docker logs its arguments, one per line, and prints a canned git-cliff body."""

    def __init__(self, tmp_path, body=CLIFF_BODY):
        bin_dir = tmp_path / "fake-docker-bin"
        bin_dir.mkdir()
        self.log = tmp_path / "docker.log"
        out = tmp_path / "docker.out"
        out.write_text(body)
        script = bin_dir / "docker"
        script.write_text(
            '#!/bin/bash\nprintf \'%s\\n\' "$@" >> "$FAKE_DOCKER_LOG"\ncat "$FAKE_DOCKER_OUT"\n'
        )
        script.chmod(0o755)
        self.env = {
            "PATH": f"{bin_dir}{os.pathsep}{os.environ['PATH']}",
            "FAKE_DOCKER_LOG": str(self.log),
            "FAKE_DOCKER_OUT": str(out),
        }

    def args(self):
        return self.log.read_text().splitlines() if self.log.exists() else []


def notes_project(render):
    """A git project with v1.0.0, then a feat that adds an env key; origin/staging and origin/main set locally."""
    project = git_project(render)
    git_ok(project, "tag", "v1.0.0")
    env = project / ".env.example"
    env.write_text(env.read_text() + "NEW_KEY=1\n")
    commit_all(project, "feat: add orders (#3)")
    head = git_ok(project, "rev-parse", "HEAD").stdout.strip()
    git_ok(project, "update-ref", "refs/remotes/origin/staging", head)
    git_ok(project, "update-ref", "refs/remotes/origin/main", "v1.0.0")
    return project


def test_release_notes_through_make_with_explicit_range(render, tmp_path):
    project = notes_project(render)
    docker = FakeDocker(tmp_path)
    mk = (project / "make" / "release.mk").read_text()
    [pin] = GIT_CLIFF_PIN.findall(mk)
    result = make(
        project,
        "release-notes",
        "V=v0.2.0",
        "FROM=v1.0.0",
        "TO=HEAD",
        extra_env=docker.env,
    )
    assert result.returncode == 0, result.stderr
    assert docker.args() == [
        "run",
        "--rm",
        "-v",
        f"{project.resolve()}:/app:ro",
        pin.removeprefix("GIT_CLIFF = "),
        "--config",
        "cliff.toml",
        "--tag",
        "v0.2.0",
        "--strip",
        "all",
        "v1.0.0..HEAD",
    ]
    notes = (project / ".release" / "notes.md").read_text()
    assert notes == result.stdout
    assert notes.startswith("## v0.2.0 - 2026-11-04")
    assert "- Env var added: NEW_KEY\n" in notes
    assert notes.rstrip().endswith("- Env var added: NEW_KEY")
    assert (project / ".release" / "cliff.md").read_text() == CLIFF_BODY


def test_release_notes_defaults_to_the_suggestion_the_latest_tag_and_staging(
    render, tmp_path
):
    project = notes_project(render)
    docker = FakeDocker(tmp_path)
    staging = git_ok(project, "rev-parse", "origin/staging").stdout.strip()
    result = make(project, "release-notes", extra_env=docker.env)
    assert result.returncode == 0, result.stderr
    args = docker.args()
    assert args[args.index("--tag") + 1] == "v1.1.0"
    assert args[-1] == f"v1.0.0..{staging}"


def test_release_notes_preview_the_hotfix_range(render, tmp_path):
    project = notes_project(render)
    git_ok(project, "checkout", "-q", "-b", "hotfix", "v1.0.0")
    fix = commit(project, "fix(api): reject a bad token (#9)")
    git_ok(project, "checkout", "-q", "dev")
    git_ok(project, "update-ref", "refs/remotes/origin/main", fix)
    docker = FakeDocker(tmp_path)
    result = make(project, "release-notes", extra_env=docker.env)
    assert result.returncode == 0, result.stderr
    args = docker.args()
    assert args[args.index("--tag") + 1] == "v1.0.1"
    assert args[-1] == f"v1.0.0..{fix}"


def test_release_notes_print_only_the_release_plan_refusal(render, tmp_path):
    project = git_project(render)
    commit(project, "feat: first thing")
    docker = FakeDocker(tmp_path)
    result = make(project, "release-notes", extra_env=docker.env)
    assert result.returncode == MAKE_FAILED
    assert (
        "origin/staging does not exist: run make deploy-staging first" in result.stderr
    )
    assert "SyntaxError" not in result.stderr
    assert docker.args() == []


def test_release_notes_without_a_release_covers_the_full_history(render, tmp_path):
    project = git_project(render)
    commit(project, "feat: first thing")
    git_ok(project, "update-ref", "refs/remotes/origin/staging", "HEAD")
    docker = FakeDocker(tmp_path)
    staging = git_ok(project, "rev-parse", "origin/staging").stdout.strip()
    result = make(project, "release-notes", "V=0.1.0", extra_env=docker.env)
    assert result.returncode == 0, result.stderr
    assert docker.args()[-1] == staging
    assert docker.args()[docker.args().index("--tag") + 1] == "v0.1.0"


def test_release_notes_refuses_bad_input_before_docker(render, tmp_path):
    project = notes_project(render)
    docker = FakeDocker(tmp_path)
    marker = project / "pwned"
    hostile = (
        ("TO=--output=x",),
        ("TO=HEAD", "FROM=-x"),
        ("TO=HEAD", f"FROM=v1.0.0; touch {marker}"),
        ("TO=HEAD", "FROM=v1.0.0", "V=1.0 --output x"),
        ("TO=HEAD", "FROM=v1.0.0", "V=1.2"),
        ("TO=HEAD", "FROM=v1.0.0", "V=01.2.0"),
    )
    for args in hostile:
        result = make(project, "release-notes", *args, extra_env=docker.env)
        assert result.returncode == MAKE_FAILED, args
        assert "usage: make release-notes" in result.stderr, args
    assert docker.args() == []
    assert not marker.exists()


def test_release_notes_fail_on_a_commit_that_is_not_conventional(render, tmp_path):
    project = notes_project(render)
    commit(project, "Update the readme")
    docker = FakeDocker(tmp_path)
    result = make(
        project,
        "release-notes",
        "V=1.1.0",
        "FROM=v1.0.0",
        "TO=HEAD",
        extra_env=docker.env,
    )
    assert result.returncode == MAKE_FAILED
    assert "not Conventional Commits" in result.stderr
    assert "Update the readme" in result.stderr
    assert not (project / ".release" / "notes.md").exists()


def test_release_notes_fail_when_the_notes_are_empty(render, tmp_path):
    project = notes_project(render)
    docker = FakeDocker(tmp_path, body="## v1.1.0 - 2026-11-04\n")
    result = make(
        project,
        "release-notes",
        "V=1.1.0",
        "FROM=v1.0.0",
        "TO=HEAD",
        extra_env=docker.env,
    )
    assert result.returncode == MAKE_FAILED
    assert "release notes are empty" in result.stderr


def test_release_notes_fail_on_a_missing_to_ref(render, tmp_path):
    project = notes_project(render)
    result = make(
        project,
        "release-notes",
        "V=1.1.0",
        "FROM=v1.0.0",
        "TO=nowhere",
        extra_env=FakeDocker(tmp_path).env,
    )
    assert result.returncode == MAKE_FAILED
    assert "nowhere" in result.stderr


def test_release_notes_say_unreviewed_when_no_approvals_are_required(render, tmp_path):
    project = git_project(render, required_approvals=0)
    git_ok(project, "tag", "v1.0.0")
    commit(project, "feat: add a")
    result = make(
        project,
        "release-notes",
        "V=1.1.0",
        "FROM=v1.0.0",
        "TO=HEAD",
        extra_env=FakeDocker(tmp_path).env,
    )
    assert result.returncode == 0, result.stderr
    assert result.stdout.startswith(UNREVIEWED + "\n\n## v0.2.0")


def test_changelog_writes_the_file_from_the_tags(render):
    project = render(answers_set="full")
    recipe = make(project, "-n", "changelog").stdout
    assert "--config cliff.toml --output CHANGELOG.md" in recipe
    assert ":/app:ro" not in recipe
    assert make(project, "-n", "release-notes", "V=1.0.0").stdout.count(":/app:ro") == 1


@pytest.mark.integration
def test_release_notes_from_a_real_history(render):
    project = git_project(render)
    git_ok(project, "tag", "v0.1.0")
    env = project / ".env.example"
    env.write_text(env.read_text() + "NEW_KEY=1\n")
    migration = project / "db" / "migrations" / "20261104000000_orders.sql"
    migration.write_text("-- migrate:up\nselect 1;\n-- migrate:down\nselect 1;\n")
    commit_all(project, "feat: add a (#3)")
    for message in (
        "fix(api): b (#4)",
        "fix(deps): update x [SECURITY] (#5)",
        "perf: c (#6)",
        "chore!: d $(touch pwned) (#7)",
    ):
        commit(project, message)
    git_ok(project, "checkout", "-b", "side")
    commit(project, "docs: side (#8)")
    git_ok(project, "checkout", "dev")
    git_ok(
        project, *IDENTITY, "merge", "--no-ff", "side", "-m", "Merge pull request #8"
    )
    result = make(project, "release-notes", "V=0.2.0", "FROM=v0.1.0", "TO=HEAD")
    assert result.returncode == 0, result.stdout + result.stderr
    notes = result.stdout
    headings = re.findall(r"^### (.+)$", notes, re.MULTILINE)
    assert headings == CLIFF_GROUPS
    assert notes.index("### Breaking changes") < notes.index("### Features")
    pull = "https://github.com/acme/demo-shop/pull"
    for number in range(3, 9):
        assert f"([#{number}]({pull}/{number}))" in notes, number
    assert "**api:** B" in notes
    assert "$(touch pwned)" in notes
    assert not (project / "pwned").exists()
    assert "Merge pull request" not in notes
    assert "- Env var added: NEW_KEY" in notes
    assert "- Migration added: db/migrations/20261104000000_orders.sql" in notes
    assert (project / ".release" / "notes.md").read_text() == notes


@pytest.mark.integration
def test_release_notes_fail_on_an_unconventional_commit(render):
    project = git_project(render)
    git_ok(project, "tag", "v0.1.0")
    commit(project, "feat: add a (#3)")
    commit(project, "Update the readme")
    result = make(project, "release-notes", "V=0.2.0", "FROM=v0.1.0", "TO=HEAD")
    assert result.returncode == MAKE_FAILED
    assert "Update the readme" in result.stderr
    assert not (project / ".release" / "notes.md").exists()


SERVER_DEPLOY_NOT_ACTIVE = (
    "The server deploy is not active yet (phase 2): no server was changed."
)


def promote_step(project, job, step_id):
    flow = yaml.safe_load((project / ".github/workflows/promote.yml").read_text())
    return next(s for s in flow["jobs"][job]["steps"] if s.get("id") == step_id)


def run_step(step, cwd, tmp_path, env):
    output = tmp_path / "github-output"
    output.write_text("")
    full_env = {
        **os.environ,
        "GITHUB_OUTPUT": str(output),
        "GITHUB_STEP_SUMMARY": str(tmp_path / "summary.md"),
        **env,
    }
    result = run(["bash", "-c", step["run"]], cwd=cwd, env=full_env)
    found = dict(
        line.split("=", 1) for line in output.read_text().splitlines() if "=" in line
    )
    return result, found


def promote_remote(tmp_path):
    """dev two commits past staging, plus a commit only on a side branch."""
    remote = Remote(tmp_path)
    remote.branch_off("staging", "main")
    remote.old = commit(remote.work, "feat: on staging")
    remote.branch_off("dev", "staging")
    remote.first = commit(remote.work, "feat: add orders (#1)")
    remote.head = commit(remote.work, "fix: typo (#2)")
    remote.branch_off("side", "main")
    remote.side = commit(remote.work, "feat: not on dev")
    return remote


def test_promote_refuses_a_sha_that_is_not_on_dev(render, tmp_path):
    project = render(answers_set="full")
    step = promote_step(project, "checks", "target")
    remote = promote_remote(tmp_path / "repo")
    clone = remote.publish()

    def target(input_sha, run_sha=remote.head):
        env = {"INPUT_SHA": input_sha, "RUN_SHA": run_sha}
        return run_step(step, clone, tmp_path, env)

    result, found = target(remote.first)
    assert result.returncode == 0, result.stderr
    assert found == {"sha": remote.first, "range": f"origin/staging..{remote.first}"}
    result, found = target("")
    assert result.returncode == 0, result.stderr
    assert found["sha"] == remote.head
    for bad in (remote.side, remote.first[:12], "x" * 40, remote.root, "f" * 40):
        result, found = target(bad)
        assert result.returncode != 0, bad
        assert "::error::" in result.stdout, bad
        assert found == {}, bad
    git_ok(remote.work, "push", "origin", "--delete", "staging")
    git_ok(clone, "fetch", "--prune", "origin")
    result, found = target(remote.first)
    assert result.returncode == 0, result.stderr
    assert found == {"sha": remote.first, "range": remote.first}


def test_promote_fails_without_the_app_secrets(render, tmp_path):
    project = render(answers_set="full")
    gate = promote_step(project, "move", "gate")
    for app_id, key in (("", ""), ("1", ""), ("", "key")):
        env = {"RENOVATE_APP_ID": app_id, "RENOVATE_APP_PRIVATE_KEY": key}
        result, _ = run_step(gate, project, tmp_path, env)
        assert result.returncode == 1, (app_id, key)
        assert result.stdout.startswith("::error::"), (app_id, key)
    env = {"RENOVATE_APP_ID": "1", "RENOVATE_APP_PRIVATE_KEY": "key"}
    result, _ = run_step(gate, project, tmp_path, env)
    assert result.returncode == 0, result.stderr


def test_promote_moves_staging_without_force(render, tmp_path):
    project = render(answers_set="full")
    move = promote_step(project, "move", "move")
    sha = "a" * 40
    refs = f"repos/{OWNER_REPO}/git/matching-refs/heads/staging"
    patch = [
        "api",
        "--method",
        "PATCH",
        f"repos/{OWNER_REPO}/git/refs/heads/staging",
        "-f",
        f"sha={sha}",
        "-F",
        "force=false",
    ]
    post = [
        "api",
        "--method",
        "POST",
        f"repos/{OWNER_REPO}/git/refs",
        "-f",
        "ref=refs/heads/staging",
        "-f",
        f"sha={sha}",
    ]
    writes = [
        {"args": patch[:3], "stdout": "{}\n"},
        {"args": post[:3], "stdout": "{}\n"},
    ]
    for case, current, expected in (
        ("moves", "b" * 40, patch),
        ("creates", "", post),
        ("already there", sha, None),
    ):
        base = tmp_path / case.replace(" ", "-")
        base.mkdir()
        listing = {"args": ["api", refs], "stdout": f"{current}\n" if current else ""}
        gh = FakeGh(base, [listing, *writes])
        result, _ = run_step(move, project, base, {**gh.env, "SHA": sha})
        assert result.returncode == 0, (case, result.stderr)
        calls = gh.calls()
        assert all("force=true" not in call for call in calls), case
        written = [call for call in calls if "--method" in call]
        assert written == ([] if expected is None else [expected]), case


def test_promote_reports_the_digests(render, tmp_path):
    project = render(answers_set="full")
    report = promote_step(project, "move", "report")
    digests = {"api": "sha256:" + "1" * 64, "web": "sha256:" + "2" * 64}
    env = {"SHA": "a" * 40, "DIGESTS": json.dumps(digests)}
    result, _ = run_step(report, project, tmp_path, env)
    assert result.returncode == 0, result.stderr
    assert f"::notice::{SERVER_DEPLOY_NOT_ACTIVE}" in result.stdout.splitlines()
    summary = (tmp_path / "summary.md").read_text()
    for target, digest in digests.items():
        assert f"| {target} | {digest} |" in summary
    assert SERVER_DEPLOY_NOT_ACTIVE in summary


def deploy_project(render, tmp_path):
    """A rendered project on dev with staging one commit behind, pushed to a bare origin."""
    project = git_project(render)
    bare = tmp_path / "origin.git"
    git_ok(tmp_path, "init", "--bare", "-b", "dev", str(bare))
    git_ok(project, "remote", "add", "origin", str(bare))
    git_ok(project, "push", "--quiet", "origin", "dev:staging")
    sha = commit(project, "feat: add orders (#1)")
    git_ok(project, "push", "--quiet", "origin", "dev")
    return project, sha


RUN_URL = f"https://github.com/{OWNER_REPO}/actions/runs/42\n"
NO_RUNS = {"args": ["run", "list"], "stdout": "[]\n"}


def run_listing(workflow):
    return [
        "run",
        "list",
        "--workflow",
        workflow,
        "--event",
        "workflow_dispatch",
        "--json",
        "databaseId,displayTitle",
        "--limit",
        "20",
    ]


def test_deploy_staging_through_make(render, tmp_path):
    project, sha = deploy_project(render, tmp_path)
    table = [
        NO_RUNS,
        {"args": ["workflow", "run", "promote.yml"], "stdout": RUN_URL},
        {"args": ["run", "watch", "42", "--exit-status"], "stdout": "done\n"},
    ]
    gh = FakeGh(tmp_path, table)
    result = make(project, "deploy-staging", extra_env=gh.env)
    assert result.returncode == 0, result.stderr
    dispatch = ["workflow", "run", "promote.yml", "--ref", "dev", "-f", f"sha={sha}"]
    assert gh.calls() == [
        run_listing("promote.yml"),
        dispatch,
        ["run", "watch", "42", "--exit-status"],
    ]
    assert "feat: add orders (#1)" in result.stdout
    assert result.stdout.strip().splitlines()[-1] == SERVER_DEPLOY_NOT_ACTIVE

    root = git_ok(project, "rev-parse", "HEAD~1").stdout.strip()
    (tmp_path / "failed").mkdir()
    failed = FakeGh(
        tmp_path / "failed",
        [
            NO_RUNS,
            {"args": ["workflow", "run", "promote.yml"], "stdout": RUN_URL},
            {"args": ["run", "watch", "42"], "exit": 1},
        ],
    )
    result = make(project, "deploy-staging", f"SHA={root[:12]}", extra_env=failed.env)
    assert result.returncode == MAKE_FAILED
    assert failed.calls()[1][-1] == f"sha={root}"
    assert SERVER_DEPLOY_NOT_ACTIVE not in result.stdout


def test_deploy_staging_refuses_a_bad_sha_before_dispatch(render, tmp_path):
    project, _ = deploy_project(render, tmp_path)
    gh = FakeGh(tmp_path, [])
    for bad in ("main", "--all", "0" * 40):
        result = make(project, "deploy-staging", f"SHA={bad}", extra_env=gh.env)
        assert result.returncode == MAKE_FAILED, bad
    assert gh.calls() == []


def test_deploy_staging_prunes_a_deleted_staging_branch(render, tmp_path):
    project, _ = deploy_project(render, tmp_path)
    git_ok(project, "fetch", "--quiet", "origin")
    git_ok(tmp_path / "origin.git", "update-ref", "-d", "refs/heads/staging")
    table = [
        NO_RUNS,
        {"args": ["workflow", "run", "promote.yml"], "stdout": RUN_URL},
        {"args": ["run", "watch", "42"], "stdout": "done\n"},
    ]
    gh = FakeGh(tmp_path, table)
    result = make(project, "deploy-staging", extra_env=gh.env)
    assert result.returncode == 0, result.stderr
    assert "staging does not exist yet" in result.stdout


def release_step(project, job, step_id):
    flow = yaml.safe_load((project / ".github/workflows/release.yml").read_text())
    return next(s for s in flow["jobs"][job]["steps"] if s.get("id") == step_id)


NOT_RELEASED = {"args": ["release", "view"], "stderr": "release not found\n", "exit": 1}
RELEASE_URL = f"https://github.com/{OWNER_REPO}/releases/tag/v0.1.0\n"


def release_project(render, tmp_path):
    """A rendered project on a bare origin: main at the root commit, dev and staging one feat past it."""
    project = git_project(render)
    bare = tmp_path / "origin.git"
    git_ok(tmp_path, "init", "--bare", "-b", "dev", str(bare))
    git_ok(project, "remote", "add", "origin", str(bare))
    git_ok(project, "push", "--quiet", "origin", "dev:main")
    sha = commit(project, "feat: add orders (#1)")
    git_ok(project, "push", "--quiet", "origin", "dev", "dev:staging")
    return project, sha


def test_release_fails_without_the_app_secrets(render, tmp_path):
    project = render(answers_set="full")
    for job in ("plan", "publish"):
        gate = release_step(project, job, "gate")
        for app_id, key in (("", ""), ("1", ""), ("", "key")):
            env = {"RENOVATE_APP_ID": app_id, "RENOVATE_APP_PRIVATE_KEY": key}
            result, _ = run_step(gate, project, tmp_path, env)
            assert result.returncode == 1, (job, app_id, key)
            assert result.stdout.startswith("::error::"), (job, app_id, key)
        env = {"RENOVATE_APP_ID": "1", "RENOVATE_APP_PRIVATE_KEY": "key"}
        result, _ = run_step(gate, project, tmp_path, env)
        assert result.returncode == 0, result.stderr


def test_release_refuses_a_dispatch_on_the_wrong_ref(render, tmp_path):
    project, sha = release_project(render, tmp_path)
    git_ok(project, "fetch", "--quiet", "origin")
    root = git_ok(project, "rev-parse", "origin/main").stdout.strip()
    step = release_step(project, "plan", "plan")
    gh = FakeGh(tmp_path, [NOT_RELEASED])
    env = {**gh.env, "VERSION": "v0.1.0"}
    result, found = run_step(step, project, tmp_path, {**env, "RUN_SHA": root})
    assert result.returncode == 1
    assert "::error::" in result.stdout
    assert "start it with make deploy-production" in result.stdout
    assert found == {}
    result, found = run_step(step, project, tmp_path, {**env, "RUN_SHA": sha})
    assert result.returncode == 0, result.stderr
    assert found == {
        "mode": "normal",
        "target": sha,
        "version": "0.1.0",
        "from": "",
        "range": sha,
    }


def test_release_refuses_a_version_that_has_a_github_release(render, tmp_path):
    project, sha = release_project(render, tmp_path)
    git_ok(project, "fetch", "--quiet", "origin")
    step = release_step(project, "plan", "plan")
    released = {"args": ["release", "view", "v0.1.0"], "stdout": "v0.1.0\n"}
    gh = FakeGh(tmp_path, [NOT_RELEASED, released])
    env = {**gh.env, "VERSION": "0.1.0", "RUN_SHA": sha}
    result, found = run_step(step, project, tmp_path, env)
    assert result.returncode == 1
    assert "a GitHub Release for v0.1.0 already exists" in result.stderr
    assert found == {}


def test_release_moves_main_without_force(render, tmp_path):
    project = render(answers_set="full")
    step = release_step(project, "publish", "main")
    sha = "a" * 40
    listing = {
        "args": ["api", f"repos/{OWNER_REPO}/git/matching-refs/heads/main"],
        "stdout": "b" * 40 + "\n",
    }
    patch = [
        "api",
        "--method",
        "PATCH",
        f"repos/{OWNER_REPO}/git/refs/heads/main",
        "-f",
        f"sha={sha}",
        "-F",
        "force=false",
    ]
    gh = FakeGh(tmp_path, [listing, {"args": patch[:3], "stdout": "{}\n"}])
    result, _ = run_step(step, project, tmp_path, {**gh.env, "SHA": sha})
    assert result.returncode == 0, result.stderr
    assert [call for call in gh.calls() if "--method" in call] == [patch]


def test_release_tag_step_reads_the_notes_file(render, tmp_path):
    project = git_project(render)
    target = git_ok(project, "rev-parse", "HEAD").stdout.strip()
    marker = tmp_path / "pwned"
    notes = project / ".release" / "notes.md"
    notes.parent.mkdir()
    notes.write_text(f"## v0.1.0\n\n- Add `$(touch {marker})` and <script>\n")
    step = release_step(project, "publish", "tag")
    tag_object = "e" * 40
    table = [
        {
            "args": ["api", "--method", "POST", f"repos/{OWNER_REPO}/git/tags"],
            "stdout": f"{tag_object}\n",
        },
        {
            "args": ["api", "--method", "POST", f"repos/{OWNER_REPO}/git/refs"],
            "stdout": "{}\n",
        },
    ]
    gh = FakeGh(tmp_path, table)
    env = {**gh.env, "VERSION": "0.1.0", "TARGET": target}
    result, _ = run_step(step, project, tmp_path, env)
    assert result.returncode == 0, result.stderr
    assert not marker.exists()
    tag_call, ref_call = gh.calls()
    assert tag_call[tag_call.index("-F") + 1] == "message=@.release/notes.md"
    assert f"object={target}" in tag_call and "tag=v0.1.0" in tag_call
    assert ref_call[-4:] == ["-f", "ref=refs/tags/v0.1.0", "-f", f"sha={tag_object}"]
    git_ok(project, "tag", "v0.1.0")
    (tmp_path / "again").mkdir()
    again = FakeGh(tmp_path / "again", [])
    result, _ = run_step(step, project, tmp_path, {**env, **again.env})
    assert result.returncode == 0, result.stderr
    assert again.calls() == []


def test_release_tag_step_refuses_a_tag_at_another_commit(render, tmp_path):
    project = git_project(render)
    git_ok(project, "tag", "v0.1.0")
    other = commit(project, "fix: later")
    step = release_step(project, "publish", "tag")
    gh = FakeGh(tmp_path, [])
    env = {**gh.env, "VERSION": "0.1.0", "TARGET": other}
    result, _ = run_step(step, project, tmp_path, env)
    assert result.returncode == 1
    assert result.stdout.startswith("::error::v0.1.0 already points at")
    assert gh.calls() == []


def production_table(*extra):
    return [
        *extra,
        NOT_RELEASED,
        NO_RUNS,
        {"args": ["workflow", "run", "release.yml"], "stdout": RUN_URL},
        {"args": ["run", "watch", "42", "--exit-status"], "stdout": "done\n"},
        {"args": ["release", "view", "v0.1.0", "--json", "url"], "stdout": RELEASE_URL},
    ]


def production(project, base, *args, **kwargs):
    base.mkdir()
    gh = FakeGh(base, production_table())
    result = make(project, "deploy-production", *args, extra_env=gh.env, **kwargs)
    return result, gh.calls()


def test_deploy_production_through_make(render, tmp_path):
    project, _ = release_project(render, tmp_path)
    result, calls = production(project, tmp_path / "normal", "V=0.1.0", stdin="")
    assert result.returncode == 0, result.stderr
    dispatch = [
        "workflow",
        "run",
        "release.yml",
        "--ref",
        "staging",
        "-f",
        "version=0.1.0",
    ]
    assert [call for call in calls if call[0] == "workflow"] == [dispatch]
    assert run_listing("release.yml") in calls
    assert "feat: add orders (#1)" in result.stdout
    assert RELEASE_URL.strip() in result.stdout
    assert result.stdout.strip().splitlines()[-1] == SERVER_DEPLOY_NOT_ACTIVE

    result, calls = production(project, tmp_path / "no-terminal", stdin="")
    assert result.returncode == MAKE_FAILED
    assert (
        "usage: make deploy-production V=<x.y.z> (no terminal to ask)" in result.stderr
    )
    assert calls == []

    git_ok(project, "checkout", "--quiet", "-b", "hotfix", "origin/main")
    commit(project, "fix: urgent")
    git_ok(project, "push", "--quiet", "origin", "hotfix:main")
    result, calls = production(project, tmp_path / "hotfix", "V=0.1.0", stdin="")
    assert result.returncode == 0, result.stderr
    dispatch = [
        "workflow",
        "run",
        "release.yml",
        "--ref",
        "main",
        "-f",
        "version=0.1.0",
    ]
    assert [call for call in calls if call[0] == "workflow"] == [dispatch]

    git_ok(project, "tag", "v0.1.0", "hotfix")
    git_ok(project, "push", "--quiet", "origin", "v0.1.0")
    result, calls = production(project, tmp_path / "blocked", "V=0.2.0", stdin="")
    assert result.returncode == MAKE_FAILED
    assert BLOCKED_BY_HOTFIX in result.stdout
    assert [call for call in calls if call[0] == "workflow"] == []


def test_staging_digests_through_the_cli(render, tmp_path):
    project = render(answers_set="full")
    sha = "a" * 40
    name = f"staging-digests-{sha}"

    def artifact(run_id):
        return {
            "name": name,
            "expired": False,
            "workflow_run": {"id": run_id, "head_sha": "d" * 40},
        }

    def workflow_run(run_id, conclusion):
        return {
            "args": ["api", f"repos/{OWNER_REPO}/actions/runs/{run_id}"],
            "stdout": json.dumps(
                {"path": ".github/workflows/promote.yml", "conclusion": conclusion}
            )
            + "\n",
        }

    listing = ["api", "--paginate", f"repos/{OWNER_REPO}/actions/artifacts?name={name}"]
    script = ["node", "scripts/staging-digests.mjs", "--sha", sha]
    gh = FakeGh(
        tmp_path,
        [
            {"args": listing, "stdout": lines(artifact(5), artifact(6))},
            workflow_run(5, "success"),
            workflow_run(6, "failure"),
        ],
    )
    result = run(script, cwd=project, env={**os.environ, **gh.env})
    assert result.returncode == 0, result.stderr
    assert result.stdout == "5\n"
    (tmp_path / "none").mkdir()
    empty = FakeGh(tmp_path / "none", [{"args": listing, "stdout": ""}])
    result = run(script, cwd=project, env={**os.environ, **empty.env})
    assert result.returncode == 1
    assert (
        f"no scanned staging images for {sha}: run make deploy-staging again"
        in result.stderr
    )


def test_retag_images_through_make(render, tmp_path):
    project = render(answers_set="full")
    digest = "sha256:" + "1" * 64
    docker = FakeDocker(tmp_path, body=json.dumps({"digest": digest}) + "\n")
    digests = tmp_path / "digests.json"
    digests.write_text(json.dumps({"api": digest}))
    env = {**docker.env, "GH_REPO": "Acme/Shop"}
    result = make(
        project, "retag-images", "V=1.2.0", f"DIGESTS={digests}", extra_env=env
    )
    assert result.returncode == 0, result.stderr
    create = ["buildx", "imagetools", "create", "--tag", "ghcr.io/acme/shop/api:v1.2.0"]
    assert docker.args()[: len(create) + 1] == [
        *create,
        f"ghcr.io/acme/shop/api@{digest}",
    ]
    other = "sha256:" + "2" * 64
    (tmp_path / "moved").mkdir()
    moved = FakeDocker(tmp_path / "moved", body=json.dumps({"digest": other}) + "\n")
    result = make(
        project,
        "retag-images",
        "V=1.2.0",
        f"DIGESTS={digests}",
        extra_env={**moved.env, "GH_REPO": "acme/shop"},
    )
    assert result.returncode == MAKE_FAILED
    assert f"has digest {other}, not {digest}" in result.stderr
    for args in (("V=1.2.0",), (f"DIGESTS={digests}",), ("V=", f"DIGESTS={digests}")):
        result = make(project, "retag-images", *args, extra_env=env)
        assert result.returncode == MAKE_FAILED, args
        assert (
            "usage: make retag-images V=<x.y.z> DIGESTS=<digests.json>" in result.stderr
        )


def test_retag_images_and_the_image_build_name_the_same_image(render, tmp_path):
    project = render(answers_set="full")
    flow = yaml.safe_load((project / ".github/workflows/_image.yml").read_text())
    meta = next(s for s in flow["jobs"]["build"]["steps"] if s.get("id") == "meta")
    sha = "a" * 40
    env = {"SHA": sha, "REPOSITORY": "Acme/Shop", "TARGET": "api"}
    result, found = run_step(meta, project, tmp_path, env)
    assert result.returncode == 0, result.stderr
    digest = "sha256:" + "1" * 64
    docker = FakeDocker(tmp_path, body=json.dumps({"digest": digest}) + "\n")
    digests = tmp_path / "digests.json"
    digests.write_text(json.dumps({"api": digest}))
    retag = make(
        project,
        "retag-images",
        "V=1.2.0",
        f"DIGESTS={digests}",
        extra_env={**docker.env, "GH_REPO": "Acme/Shop"},
    )
    assert retag.returncode == 0, retag.stderr
    assert retag.stdout.splitlines() == [f"{found['image']}:v1.2.0"]


def test_release_notes_remove_stale_notes_first(render, tmp_path):
    project = notes_project(render)
    stale = project / ".release"
    stale.mkdir()
    (stale / "notes.md").write_text("old notes from a failed run\n")
    (stale / "cliff.md").write_text("old\n")
    result = make(project, "release-notes", "TO=-bad")
    assert result.returncode == MAKE_FAILED
    assert not (stale / "notes.md").exists()
    assert not (stale / "cliff.md").exists()


def test_release_notes_skip_the_tag_being_released(render, tmp_path):
    project = notes_project(render)
    git_ok(project, "tag", "v1.1.0")
    docker = FakeDocker(tmp_path)
    result = make(project, "release-notes", "V=1.1.0", "TO=HEAD", extra_env=docker.env)
    assert result.returncode == 0, result.stderr
    assert docker.args()[-1] == "v1.0.0..HEAD"


def workflow_step(project, name, job, step_id=None, last=False):
    flow = yaml.safe_load((project / ".github/workflows" / name).read_text())
    steps = flow["jobs"][job]["steps"]
    if last:
        return steps[-1]
    return next(s for s in steps if s.get("id") == step_id)


def test_backmerge_needed_only_when_main_has_commits_dev_lacks(render, tmp_path):
    project = render(answers_set="full")
    repo = tmp_path / "repo"
    repo.mkdir()
    init_repo(repo, "main")
    commit(repo, "chore: init")
    git_ok(repo, "branch", "dev")
    git_ok(repo, "checkout", "dev")
    commit(repo, "feat: add orders (#1)")
    git_ok(repo, "branch", "-f", "main", "dev")
    main = git_ok(repo, "rev-parse", "main").stdout.strip()
    # A fast-forward release: main equals a commit dev already holds.
    script = project / "scripts" / "backmerge-needed.sh"
    result = run(["bash", str(script), main, "dev"], cwd=repo)
    assert (result.returncode, result.stdout.strip()) == (0, "not needed")
    git_ok(repo, "checkout", "main")
    hotfix = commit(repo, "fix: patch the release")
    result = run(["bash", str(script), hotfix, "dev"], cwd=repo)
    assert (result.returncode, result.stdout.strip()) == (0, "needed")
    result = run(["bash", str(script), hotfix, "origin/dev"], cwd=repo)
    assert result.returncode != 0 and result.stdout == ""
    assert run(["bash", str(script), hotfix], cwd=repo).returncode == 2


def test_backmerge_workflow_skips_without_the_app_secrets(render, tmp_path):
    project = render(answers_set="full")
    flow = yaml.safe_load((project / ".github/workflows/backmerge.yml").read_text())
    steps = flow["jobs"]["backmerge"]["steps"]
    gate = steps[0]
    assert gate["id"] == "gate"
    assert set(gate["env"]) == {"RENOVATE_APP_ID", "RENOVATE_APP_PRIVATE_KEY"}
    for app_id, key in (("", ""), ("1", ""), ("", "key")):
        env = {"RENOVATE_APP_ID": app_id, "RENOVATE_APP_PRIVATE_KEY": key}
        result, found = run_step(gate, project, tmp_path, env)
        assert result.returncode == 0, (app_id, key)
        assert result.stdout.startswith("::notice::"), (app_id, key)
        assert found == {"ready": "false"}
    env = {"RENOVATE_APP_ID": "1", "RENOVATE_APP_PRIVATE_KEY": "key"}
    result, found = run_step(gate, project, tmp_path, env)
    assert (result.returncode, found) == (0, {"ready": "true"})
    for step in steps[1:]:
        assert "steps.gate.outputs.ready == 'true'" in step["if"]
    checkout = steps[1]
    assert checkout["with"]["fetch-depth"] == 0
    assert checkout["with"]["persist-credentials"] is False


BACKMERGE_TITLE = "chore: back-merge main into dev"


def test_backmerge_workflow_triggers_and_token(render):
    project = render(answers_set="full")
    flow = yaml.safe_load((project / ".github/workflows/backmerge.yml").read_text())
    assert flow[True] == {"push": {"branches": ["main"]}}
    assert flow["concurrency"] == {"group": "backmerge", "cancel-in-progress": False}
    assert list(flow["jobs"]) == ["backmerge"]
    assert flow["jobs"]["backmerge"]["permissions"] == {"contents": "read"}
    steps = flow["jobs"]["backmerge"]["steps"]
    token = next(s for s in steps if s.get("id") == "token")
    assert {k: v for k, v in token["with"].items() if k.startswith("permission-")} == {
        "permission-pull-requests": "write",
        "permission-contents": "read",
    }
    assert token["if"].endswith("steps.needed.outputs.result == 'needed'")
    needed = next(s for s in steps if s.get("id") == "needed")
    assert 'backmerge-needed.sh "$GITHUB_SHA" origin/dev' in needed["run"]


def test_backmerge_opens_one_pr_with_a_conventional_title(render, tmp_path):
    project = render(answers_set="full")
    step = workflow_step(project, "backmerge.yml", "backmerge", last=True)
    list_args = ["pr", "list", "--base", "dev", "--head", "main", "--state", "open"]
    env = {"RUNNER_TEMP": str(tmp_path), "GH_TOKEN": "app-token"}
    gh = FakeGh(
        tmp_path, [{"args": list_args, "stdout": "1\n"}, {"args": ["pr", "create"]}]
    )
    result, _ = run_step(step, project, tmp_path, {**gh.env, **env})
    assert result.returncode == 0, result.stderr
    assert [call[:2] for call in gh.calls()] == [["pr", "list"]]
    gh.log.unlink()
    gh = FakeGh(
        tmp_path, [{"args": list_args, "stdout": "0\n"}, {"args": ["pr", "create"]}]
    )
    result, _ = run_step(step, project, tmp_path, {**gh.env, **env})
    assert result.returncode == 0, result.stderr
    create = gh.calls()[1]
    body_file = str(tmp_path / "backmerge-body.md")
    expected = ["pr", "create", "--base", "dev", "--head", "main"]
    assert create == [*expected, "--title", BACKMERGE_TITLE, "--body-file", body_file]
    body = (tmp_path / "backmerge-body.md").read_text()
    assert "only PR allowed to merge with a merge commit" in body
    check = "import('./scripts/conventional.mjs').then((m) => process.exit(m.CONVENTIONAL_TITLE.test(process.argv[1]) ? 0 : 1))"
    title_check = run(["node", "-e", check, BACKMERGE_TITLE], cwd=project)
    assert title_check.returncode == 0, title_check.stderr


def test_template_update_workflow_skips_without_the_token(render, tmp_path):
    project = render(answers_set="full")
    flow = yaml.safe_load(
        (project / ".github/workflows/template-update.yml").read_text()
    )
    steps = flow["jobs"]["template-update"]["steps"]
    gate = steps[0]
    assert gate["id"] == "gate"
    assert set(gate["env"]) == {"TEMPLATE_READ_TOKEN"}
    result, found = run_step(gate, project, tmp_path, {"TEMPLATE_READ_TOKEN": ""})
    assert result.returncode == 0
    assert result.stdout.startswith("::notice::")
    assert found == {"ready": "false"}
    result, found = run_step(gate, project, tmp_path, {"TEMPLATE_READ_TOKEN": "t"})
    assert (result.returncode, found) == (0, {"ready": "true"})
    for step in steps[1:]:
        assert "steps.gate.outputs.ready == 'true'" in step["if"]


def update_project(render, tmp_path, commit="v0.5.0"):
    project = render(answers_set="full")
    (project / ".copier-answers.yml").write_text(
        f"_commit: {commit}\n_src_path: gh:acme/shop-template\n"
    )
    return project


TAGS_ARGS = ["api", "--paginate", "repos/acme/shop-template/tags"]


def test_template_update_finds_the_newer_tag_with_the_read_token(render, tmp_path):
    project = update_project(render, tmp_path)
    step = workflow_step(project, "template-update.yml", "template-update", "newer")
    assert step["env"] == {"GH_TOKEN": "${{ secrets.TEMPLATE_READ_TOKEN }}"}
    table = [{"args": TAGS_ARGS, "stdout": "v0.6.0\nv0.7.0-rc.1\nv0.5.0\n"}]
    gh = FakeGh(tmp_path, table)
    result, found = run_step(step, project, tmp_path, gh.env)
    assert result.returncode == 0, result.stderr
    assert found == {"tag": "v0.6.0"}
    assert gh.calls() == [[*TAGS_ARGS, "--jq", ".[].name"]]
    table = [{"args": TAGS_ARGS, "stdout": "v0.5.0\n"}]
    result, found = run_step(step, project, tmp_path, FakeGh(tmp_path, table).env)
    assert (result.returncode, found) == (0, {"tag": ""})
    assert "up to date" in result.stdout


def test_template_update_lookup_failure_opens_no_issue(render, tmp_path):
    project = update_project(render, tmp_path)
    step = workflow_step(project, "template-update.yml", "template-update", "newer")
    table = [{"args": TAGS_ARGS, "stderr": "HTTP 404\n", "exit": 1}]
    result, found = run_step(step, project, tmp_path, FakeGh(tmp_path, table).env)
    assert result.returncode != 0
    assert found == {}


def test_template_update_skips_a_local_template_source(render, tmp_path):
    project = update_project(render, tmp_path)
    (project / ".copier-answers.yml").write_text(
        "_commit: v0.5.0\n_src_path: /Users/dev/project-template\n"
    )
    step = workflow_step(project, "template-update.yml", "template-update", "newer")
    gh = FakeGh(tmp_path, [])
    result, found = run_step(step, project, tmp_path, gh.env)
    assert result.returncode == 0, result.stderr
    assert found == {"tag": ""}
    assert "not a GitHub repository" in result.stdout + result.stderr
    assert gh.calls() == []


def test_template_update_opens_or_edits_one_issue(render, tmp_path):
    project = update_project(render, tmp_path)
    step = workflow_step(project, "template-update.yml", "template-update", last=True)
    assert step["env"]["GH_TOKEN"] == "${{ secrets.GITHUB_TOKEN }}"
    title = "Template update: v0.6.0 is available"
    base = [
        {"args": ["label", "create"]},
        {"args": ["issue", "create"]},
        {"args": ["issue", "edit"]},
    ]
    env = {"TAG": "v0.6.0"}
    gh = FakeGh(tmp_path, [*base, {"args": ["issue", "list"], "stdout": ""}])
    result, _ = run_step(step, project, tmp_path, {**gh.env, **env})
    assert result.returncode == 0, result.stderr
    calls = gh.calls()
    assert (
        calls[0][:3] == ["label", "create", "template-update"] and "--force" in calls[0]
    )
    create = calls[2]
    assert create[:4] == ["issue", "create", "--title", title]
    assert create[-2:] == ["--label", "template-update"]
    body = create[create.index("--body") + 1]
    assert "v0.5.0" in body and "make template-update" in body
    gh.log.unlink()
    gh = FakeGh(tmp_path, [*base, {"args": ["issue", "list"], "stdout": "7\n"}])
    result, _ = run_step(step, project, tmp_path, {**gh.env, **env})
    assert result.returncode == 0, result.stderr
    calls = gh.calls()
    assert [c[:2] for c in calls] == [
        ["label", "create"],
        ["issue", "list"],
        ["issue", "edit"],
    ]
    assert calls[2][2] == "7" and title in calls[2]
