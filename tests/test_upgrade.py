import re

import conftest
import copier
import pytest
import yaml
from conftest import (
    REMOVED_ANSWERS,
    commit_all,
    git,
    git_ok,
    init_repo,
    init_repo_config,
    load_answers,
    make,
    old_tagged_template_repo,
    run,
    tagged_template_repo,
    update_after_edits,
)

# The v0.7.0 tag, the squash merge 0ff2d66 on main.
V0_7_REF = "v0.7.0"
EXTENSION_FILES = (
    "packages/core/src/config/project-schema.ts",
    "packages/core/src/errors/project-codes.ts",
)
FULL_COMPONENTS = {"components": ["web", "api", "worker"], "database": "postgres"}
LOAD_SKILL = ".claude/skills/load-test/SKILL.md"
# Where the k6 scripts sit at v0.7.0: the folder name is a Copier condition, written out literally.
LOAD_REFERENCE_DIR = "template/{% if 'api' in components %}tests{% endif %}/load/"


def skill_body(project):
    return (project / LOAD_SKILL).read_text().split("---\n", 2)[2]


@pytest.mark.parametrize("answers_set", ["full", "api-only", "free"])
def test_load_is_a_skill(render, answers_set):
    project = render(answers_set=answers_set)
    assert not (project / "tests").exists()
    text = (project / LOAD_SKILL).read_text()
    meta = yaml.safe_load(text.split("---\n")[1])
    assert meta["name"] == "load-test"
    assert meta["disable-model-invocation"] is True
    assert "load" in meta["description"] and "owner" in meta["description"]
    body = skill_body(project)
    assert body.lstrip().startswith("<!-- managed by project-template")
    assert "v0.7.0" in body and LOAD_REFERENCE_DIR in body
    for script in ("health.js", "orders.js", "shared.js"):
        assert script in body, script
    # The k6 image rule: an exact version plus a digest, never a bare or latest tag.
    assert "grafana/k6" in body
    assert "exact version" in body and "digest" in body and "latest" in body
    # BASE_URL is required, comes from the command line only, and is never production.
    assert "BASE_URL" in body and "no default host" in body
    assert "never production" in body.lower()
    assert "never in CI" in body
    assert ".claude/skills/load-test/**" in (
        (project / ".template-owned").read_text().splitlines()
    )
    assert "`load-test`" in (project / "CLAUDE.md").read_text()
    assert "`load-test`" in (project / ".claude/README.md").read_text()


@pytest.mark.parametrize("answers_set", ["web-only", "worker-only"])
def test_load_skill_needs_the_api(render, answers_set):
    project = render(answers_set=answers_set)
    assert not (project / ".claude/skills/load-test").exists()
    assert not (project / "tests").exists()
    assert "`load-test`" not in (project / "CLAUDE.md").read_text()


def test_load_machinery_is_gone_from_the_project(render):
    project = render(answers_set="full")
    assert make(project, "load").returncode != 0
    assert "load" not in [
        line.split("\t")[0] for line in make(project, "help").stdout.splitlines()
    ]
    assert "K6" not in (project / "make/api.mk").read_text()
    assert "LOAD_FILES" not in (project / "packages/tooling/eslint.mjs").read_text()
    docs_map = (project / "docs/DOCS-MAP.md").read_text()
    assert "tests/load" not in docs_map
    mentions = [
        str(path.relative_to(project))
        for path in sorted(project.rglob("*"))
        if path.is_file()
        and not path.is_symlink()
        and ".git" not in path.relative_to(project).parts
        and re.search(r"tests/load|make load", path.read_text(errors="ignore"))
    ]
    # The old paths and commands are named only in the load-test skill; other docs just point at it.
    assert mentions == [LOAD_SKILL]


def test_example_removal_has_no_load_script_left(render):
    project = render(answers_set="full")
    skill = (project / ".claude/skills/remove-example/SKILL.md").read_text()
    assert "- e2e/orders.spec.ts (only when" in skill
    assert "tests/load" not in skill and "make load" not in skill
    assert "COPIER_ARGS" in (project / "CONTRIBUTING.md").read_text()


def test_template_update_refreshes_the_lockfile(render):
    project = render(answers_set="web-only")
    recipe = make(project, "-n", "template-update").stdout.splitlines()
    assert recipe[-1].strip() == "pnpm install --no-frozen-lockfile"
    assert not (project / ".claude/skills/template-update").exists()


def test_update_keeps_project_extension_files(tmp_path):
    edits = [
        (path, path, lambda text: text + "// Local edit\n") for path in EXTENSION_FILES
    ]
    proj = update_after_edits(tmp_path, edits)
    for path in EXTENSION_FILES:
        text = (proj / path).read_text()
        assert "// Local edit" in text and "Template line" not in text, path


def test_update_from_v0_7_drops_removed_answers_and_files(tmp_path):
    tpl = old_tagged_template_repo(tmp_path / "tpl", "v0.7.0", V0_7_REF)
    proj = tmp_path / "proj"
    copier.run_copy(
        src_path=str(tpl),
        dst_path=str(proj),
        data={**load_answers("full"), **REMOVED_ANSWERS},
        defaults=True,
        unsafe=True,
        vcs_ref="v0.7.0",
        quiet=True,
    )
    recorded = yaml.safe_load((proj / ".copier-answers.yml").read_text())
    assert set(REMOVED_ANSWERS) <= set(recorded)
    for old_file in (".github/workflows/release.yml", ".grype.yaml"):
        assert (proj / old_file).is_file(), old_file
    init_repo(proj, "dev")
    commit_all(proj, "init v0.7.0")

    copier.run_update(
        dst_path=str(proj),
        defaults=True,
        unsafe=True,
        overwrite=True,
        vcs_ref="HEAD",
        quiet=True,
    )
    updated = yaml.safe_load((proj / ".copier-answers.yml").read_text())
    assert set(REMOVED_ANSWERS).isdisjoint(updated)
    for old_file in (".github/workflows/release.yml", ".grype.yaml"):
        assert not (proj / old_file).exists(), old_file
    assert no_rejects(proj) == []


def root_clone_with_tag(tmp_path, monkeypatch, tag, ref):
    """Stands in for this repo after the owner created `tag`: a clone that carries it."""
    src = tmp_path / "root"
    result = run(["git", "clone", "--quiet", str(conftest.ROOT), str(src)])
    assert result.returncode == 0, result.stderr
    init_repo_config(src)
    # -f because the clone already carries the real tag.
    git_ok(src, "tag", "-f", tag, ref)
    # An uncommitted file, so the helper has a working tree to commit on top of the tag.
    (src / "uncommitted.txt").write_text("x\n")
    monkeypatch.setattr(conftest, "ROOT", src)


def test_old_tagged_repo_accepts_a_tag_the_owner_already_created(tmp_path, monkeypatch):
    root_clone_with_tag(tmp_path, monkeypatch, "v0.7.0", V0_7_REF)
    dst = old_tagged_template_repo(tmp_path / "tpl", "v0.7.0", V0_7_REF)
    tagged = git_ok(dst, "rev-parse", "v0.7.0^{commit}").stdout.strip()
    wanted = git_ok(dst, "rev-parse", f"{V0_7_REF}^{{commit}}").stdout.strip()
    assert tagged == wanted
    assert git_ok(dst, "rev-parse", "HEAD").stdout.strip() != tagged


def test_old_tagged_repo_refuses_a_tag_that_points_elsewhere(tmp_path, monkeypatch):
    root_clone_with_tag(tmp_path, monkeypatch, "v0.7.0", "HEAD")
    with pytest.raises(AssertionError, match="tag v0.7.0 exists at"):
        old_tagged_template_repo(tmp_path / "tpl", "v0.7.0", "0ff2d66")


def no_rejects(project):
    return [
        str(path.relative_to(project))
        for path in project.rglob("*.rej")
        if "node_modules" not in path.parts
    ]


@pytest.mark.integration
def test_web_only_upgrades_to_full(tmp_path):
    tpl = tagged_template_repo(tmp_path / "tpl", "v0.0.1")
    proj = tmp_path / "proj"
    copier.run_copy(
        src_path=str(tpl),
        dst_path=str(proj),
        data=load_answers("web-only"),
        defaults=True,
        unsafe=True,
        vcs_ref="v0.0.1",
        quiet=True,
    )
    init_repo(proj, "dev")
    setup = make(proj, "setup")
    assert setup.returncode == 0, setup.stdout + setup.stderr
    commit_all(proj, "init web-only")

    answers = tmp_path / "upgrade.yml"
    answers.write_text(yaml.safe_dump(FULL_COMPONENTS))
    configure = make(proj, "configure", f"COPIER_ARGS=--defaults --data-file {answers}")
    assert configure.returncode == 0, configure.stdout + configure.stderr
    assert no_rejects(proj) == []
    markers = git(proj, "grep", "--untracked", "-n", "^<<<<<<< ")
    assert markers.stdout == "", markers.stdout
    assert (proj / "apps/api").is_dir() and (proj / "apps/worker").is_dir()
    setup = make(proj, "setup")
    assert setup.returncode == 0, setup.stdout + setup.stderr
    commit_all(proj, "add api and worker")
    try:
        result = make(proj, "ci")
    finally:
        run(["docker", "compose", "down", "-v"], cwd=proj)
    assert result.returncode == 0, result.stdout + result.stderr
