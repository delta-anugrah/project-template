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


def test_update_keeps_local_edit(tmp_path):
    tpl = tmp_path / "tpl"
    shutil.copytree(ROOT, tpl, ignore=shutil.ignore_patterns(*IGNORED))
    git(tpl, "init", "-b", "main")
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
    git(proj, "init", "-b", "main")
    commit_all(proj, "init")

    readme_tpl = tpl / "template" / "README.md.jinja"
    readme_tpl.write_text(readme_tpl.read_text() + "Template line\n")
    commit_all(tpl, "change readme")
    git(tpl, "tag", "v0.0.2")

    readme = proj / "README.md"
    title, rest = readme.read_text().split("\n", 1)
    readme.write_text(f"{title}\nLocal line\n{rest}")
    commit_all(proj, "local edit")

    copier.run_update(
        dst_path=str(proj),
        defaults=True,
        unsafe=True,
        overwrite=True,
        vcs_ref="v0.0.2",
        quiet=True,
    )

    text = readme.read_text()
    assert "Local line" in text and "Template line" in text
    assert "<<<<<<<" not in text
