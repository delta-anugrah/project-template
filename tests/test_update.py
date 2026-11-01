import shutil

import copier
from conftest import ROOT, load_answers, run

IGNORED = (
    ".git",
    ".venv",
    ".render",
    ".superpowers",
    "__pycache__",
    ".pytest_cache",
    ".ruff_cache",
)


def git(cwd, *args):
    result = run(["git", *args], cwd=cwd)
    assert result.returncode == 0, result.stderr
    return result


def init_repo(cwd):
    git(cwd, "init", "-b", "main")
    # Background auto-maintenance can repack objects while copier clones the repo.
    git(cwd, "config", "gc.auto", "0")
    git(cwd, "config", "maintenance.auto", "false")


def commit_all(cwd, message):
    git(cwd, "add", "-A")
    git(
        cwd,
        "-c",
        "user.name=t",
        "-c",
        "user.email=t@example.test",
        "commit",
        "-m",
        message,
    )


def update_with_conflicting_edits(tmp_path, template_file, project_file, project_edit):
    tpl = tmp_path / "tpl"
    shutil.copytree(ROOT, tpl, symlinks=True, ignore=shutil.ignore_patterns(*IGNORED))
    init_repo(tpl)
    commit_all(tpl, "init")
    git(tpl, "tag", "v0.0.1")

    proj = tmp_path / "proj"
    copier.run_copy(
        src_path=str(tpl),
        dst_path=str(proj),
        data=load_answers("full"),
        defaults=True,
        unsafe=True,
        vcs_ref="v0.0.1",
        quiet=True,
    )
    init_repo(proj)
    commit_all(proj, "init")

    path_tpl = tpl / "template" / template_file
    path_tpl.write_text(path_tpl.read_text() + "Template line\n")
    commit_all(tpl, "change template")
    git(tpl, "tag", "v0.0.2")

    path = proj / project_file
    path.write_text(project_edit(path.read_text()))
    commit_all(proj, "local edit")

    copier.run_update(
        dst_path=str(proj),
        defaults=True,
        unsafe=True,
        overwrite=True,
        vcs_ref="v0.0.2",
        quiet=True,
    )
    return path.read_text()


def test_update_keeps_local_edit(tmp_path):
    def insert_after_title(text):
        title, rest = text.split("\n", 1)
        return f"{title}\nLocal line\n{rest}"

    text = update_with_conflicting_edits(
        tmp_path, "README.md.jinja", "README.md", insert_after_title
    )
    assert "Local line" in text and "Template line" in text
    assert "<<<<<<<" not in text


def test_update_skips_progress(tmp_path):
    text = update_with_conflicting_edits(
        tmp_path,
        "docs/PROGRESS.md.jinja",
        "docs/PROGRESS.md",
        lambda text: text + "Local line\n",
    )
    assert "Local line" in text and "Template line" not in text
