import os
import pathlib
import shutil
import subprocess

import copier
import pytest
import yaml

ROOT = pathlib.Path(__file__).resolve().parent.parent
TEMPLATE_ROOT = ROOT
ANSWERS_DIR = ROOT / "tests" / "answers"
# The deploy questions v0.7.0 asked and the release-deploy skill asks now, with the values the old `full` set used.
REMOVED_ANSWERS = {
    "github_plan": "team",
    "required_approvals": 1,
    "domain_staging": "staging.example.test",
    "domain_production": "app.example.test",
    "deploy_target": "do-droplet",
    "notifications_discord": False,
}


def run(cmd, cwd=None, env=None, stdin=None):
    return subprocess.run(
        cmd, cwd=cwd, env=env, input=stdin, capture_output=True, text=True, check=False
    )


def git(project, *args):
    return run(["git", *args], cwd=project)


def git_commit(project, message, allow_empty=False):
    cmd = ["commit", "-m", message] + (["--allow-empty"] if allow_empty else [])
    return git(project, *cmd)


OUTER_MAKE_VARS = ("MAKELEVEL", "MAKEFLAGS", "MFLAGS")


def make(project, *args, extra_env=None, drop=(), stdin=None):
    """Runs make in a rendered project without the outer make's variables or the `drop` env vars."""
    hidden = (*OUTER_MAKE_VARS, *drop)
    env = {k: v for k, v in os.environ.items() if k not in hidden}
    return run(
        ["make", "--no-print-directory", *args],
        cwd=project,
        env={**env, **(extra_env or {})},
        stdin=stdin,
    )


TEMPLATE_COPY_IGNORE = (
    ".git",
    ".venv",
    ".render",
    ".superpowers",
    "__pycache__",
    ".pytest_cache",
    ".ruff_cache",
)


def git_ok(cwd, *args):
    result = git(cwd, *args)
    assert result.returncode == 0, result.stderr
    return result


def init_repo_config(cwd):
    # Background auto-maintenance can repack objects while copier clones the repo.
    git_ok(cwd, "config", "gc.auto", "0")
    git_ok(cwd, "config", "maintenance.auto", "false")


def init_repo(cwd, branch="main"):
    git_ok(cwd, "init", "-b", branch)
    init_repo_config(cwd)


def commit_all(cwd, message, *extra):
    git_ok(cwd, "add", "-A")
    git_ok(
        cwd,
        "-c",
        "user.name=t",
        "-c",
        "user.email=t@example.test",
        "commit",
        "--no-verify",
        *extra,
        "-m",
        message,
    )


def tagged_template_repo(dst, tag):
    """A git copy of this repo with one commit tagged `tag`, so copier can update from it."""
    shutil.copytree(
        ROOT, dst, symlinks=True, ignore=shutil.ignore_patterns(*TEMPLATE_COPY_IGNORE)
    )
    init_repo(dst)
    commit_all(dst, "init")
    git_ok(dst, "tag", tag)
    return dst


def tag_at(repo, tag, ref):
    """Makes `tag` point at `ref`; a clone already carries the tag once the owner has created it."""
    existing = git(
        repo, "rev-parse", "--verify", "--quiet", f"refs/tags/{tag}^{{commit}}"
    )
    if existing.returncode != 0:
        git_ok(repo, "tag", tag, ref)
        return
    wanted = git_ok(repo, "rev-parse", f"{ref}^{{commit}}").stdout.strip()
    found = existing.stdout.strip()
    assert found == wanted, f"tag {tag} exists at {found} but the test needs {wanted}"


def old_tagged_template_repo(dst, tag, ref):
    """A clone of this repo where `tag` points at `ref` and the working tree sits on top as a new commit."""
    git_ok(ROOT, "rev-parse", "--verify", f"{ref}^{{commit}}")
    result = run(["git", "clone", "--quiet", str(ROOT), str(dst)])
    assert result.returncode == 0, result.stderr
    init_repo_config(dst)
    tag_at(dst, tag, ref)
    git_ok(dst, "rm", "-rq", "--", ".")
    shutil.copytree(
        ROOT,
        dst,
        symlinks=True,
        dirs_exist_ok=True,
        ignore=shutil.ignore_patterns(*TEMPLATE_COPY_IGNORE),
    )
    # A clean CI checkout equals the cloned HEAD, so the commit may be empty.
    commit_all(dst, "current working tree", "--allow-empty")
    return dst


def update_after_edits(tmp_path, edits, answers_set="full"):
    """Render v0.0.1, add a template line and a project edit per (template, project, edit), update to v0.0.2."""
    tpl = tagged_template_repo(tmp_path / "tpl", "v0.0.1")
    proj = tmp_path / "proj"
    copier.run_copy(
        src_path=str(tpl),
        dst_path=str(proj),
        data=load_answers(answers_set),
        defaults=True,
        unsafe=True,
        vcs_ref="v0.0.1",
        quiet=True,
    )
    init_repo(proj)
    commit_all(proj, "init")
    for template_file, project_file, project_edit in edits:
        path_tpl = tpl / "template" / template_file
        path_tpl.write_text(path_tpl.read_text() + "Template line\n")
        path = proj / project_file
        path.write_text(project_edit(path.read_text()))
    commit_all(tpl, "change template")
    git_ok(tpl, "tag", "v0.0.2")
    commit_all(proj, "local edit")
    copier.run_update(
        dst_path=str(proj),
        defaults=True,
        unsafe=True,
        overwrite=True,
        vcs_ref="v0.0.2",
        quiet=True,
    )
    return proj


def load_answers(answers_set):
    if answers_set is None:
        return {}
    return yaml.safe_load((ANSWERS_DIR / f"{answers_set}.yml").read_text()) or {}


def render_project(dst, answers=None, answers_set=None):
    """Renders the working tree of this template into dst with an answer set plus extra answers."""
    copier.run_copy(
        src_path=str(TEMPLATE_ROOT),
        dst_path=str(dst),
        data={**load_answers(answers_set), **(answers or {})},
        defaults=True,
        unsafe=True,
        vcs_ref="HEAD",
        quiet=True,
    )
    return dst


@pytest.fixture
def render(tmp_path):
    renders = []

    def _render(answers=None, answers_set=None):
        # Each call gets its own folder, so one test can compare answer sets.
        name = "project" if not renders else f"project-{len(renders)}"
        renders.append(name)
        return render_project(tmp_path / name, answers, answers_set)

    return _render


@pytest.fixture
def setup_project(render):
    project = render(answers_set="full")
    git(project, "init", "-b", "dev")
    git(project, "config", "user.name", "Test User")
    git(project, "config", "user.email", "test@example.test")
    result = run(["make", "setup"], cwd=project)
    assert result.returncode == 0, result.stdout + result.stderr
    return project
