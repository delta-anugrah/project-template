import json

import yaml


def test_lf_line_endings(render):
    assert (
        "* text=auto eol=lf"
        in (render(answers_set="full") / ".gitattributes").read_text()
    )


def test_env_files_ignored_except_example(render):
    lines = (render(answers_set="full") / ".gitignore").read_text().splitlines()
    assert {".env", ".env.*", "!.env.example"} <= set(lines)


def test_pnpm_release_age(render):
    ws = yaml.safe_load(
        (render(answers_set="full") / "pnpm-workspace.yaml").read_text()
    )
    assert ws["minimumReleaseAge"] == 4320
    assert ws["allowBuilds"] == {
        "esbuild": False,
        "@parcel/watcher": False,
        "@swc/core": False,
    }
    assert ws["saveExact"] is True


def test_every_dependency_pinned_exactly(render):
    project = render(answers_set="full")
    for pkg in project.rglob("package.json"):
        data = json.loads(pkg.read_text())
        for section in ("dependencies", "devDependencies"):
            for name, spec in data.get(section, {}).items():
                assert spec.startswith("workspace:") or spec[0].isdigit(), (
                    f"{pkg}: {name}@{spec}"
                )


def test_node_and_pnpm_pinned(render):
    project = render(answers_set="full")
    pkg = json.loads((project / "package.json").read_text())
    assert pkg["packageManager"].startswith("pnpm@")
    assert pkg["engines"]["node"] == (project / ".nvmrc").read_text().strip()


def test_strict_typescript(render):
    base = json.loads(
        (render(answers_set="full") / "packages/tooling/tsconfig.base.json").read_text()
    )
    for flag in (
        "strict",
        "noUncheckedIndexedAccess",
        "noImplicitOverride",
        "verbatimModuleSyntax",
    ):
        assert base["compilerOptions"][flag] is True


def test_duplication_check_config(render):
    cfg = json.loads((render(answers_set="full") / ".jscpd.json").read_text())
    assert cfg["minTokens"] == 70 and cfg["threshold"] == 0
    assert "**/*.test.ts" in cfg["ignore"]


def test_env_example_is_project_owned(render):
    project = render(answers_set="full")
    first = (project / ".env.example").read_text().splitlines()[0]
    assert "managed by project-template" not in first
    assert ".env.example" not in (project / ".template-owned").read_text().splitlines()
