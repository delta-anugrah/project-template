import json

import pytest
import yaml
from conftest import ROOT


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


def package_json(project):
    return json.loads((project / "package.json").read_text())


def test_duplication_check_config(render):
    cfg = package_json(render(answers_set="full"))["jscpd"]
    assert cfg["minTokens"] == 70 and cfg["threshold"] == 0
    assert "**/*.test.ts" in cfg["ignore"]


# commitlint stays at the root: its config search (cosmiconfig) never looks inside .config.
LEAN_ROOT = {
    ".claude",
    ".config",
    ".github",
    ".husky",
    "apps",
    "db",
    "docs",
    "e2e",
    "make",
    "packages",
    "postman",
    "scripts",
    ".copier-answers.yml",
    ".dockerignore",
    ".editorconfig",
    ".env.example",
    ".gitattributes",
    ".gitignore",
    ".mcp.json",
    ".nvmrc",
    ".prettierignore",
    ".template-owned",
    "AGENTS.md",
    "CLAUDE.md",
    "CONTRIBUTING.md",
    "Dockerfile",
    "Makefile",
    "README.md",
    "SECURITY.md",
    "commitlint.config.mjs",
    "compose.yml",
    "eslint.config.mjs",
    "package.json",
    "playwright.config.ts",
    "pnpm-workspace.yaml",
    "project.mk",
    "tsconfig.json",
    "vitest.config.ts",
}


def root_names(project):
    return {path.name for path in project.iterdir()}


def test_root_is_lean(render):
    assert root_names(render(answers_set="full")) == LEAN_ROOT


@pytest.mark.parametrize("answers_set", ["web-only", "api-only", "worker-only"])
def test_smaller_roots_are_subsets_of_the_lean_root(render, answers_set):
    assert root_names(render(answers_set=answers_set)) <= LEAN_ROOT


def test_tool_configs_moved_out_of_the_root(render):
    project = render(answers_set="full")
    for moved in (
        ".config/gitleaks.toml",
        ".config/osv-scanner.toml",
        ".github/renovate.json",
    ):
        assert (project / moved).is_file(), moved
    for gone in (
        ".gitleaks.toml",
        "osv-scanner.toml",
        "renovate.json",
        "prettier.config.mjs",
        "lint-staged.config.mjs",
        ".jscpd.json",
    ):
        assert not (project / gone).exists(), gone


def test_package_json_holds_the_prettier_lint_staged_and_jscpd_config(render):
    package = package_json(render(answers_set="full"))
    assert package["prettier"] == "@demo-shop/tooling/prettier"
    assert package["devDependencies"]["@demo-shop/tooling"] == "workspace:*"
    assert package["lint-staged"] == {
        "*.{ts,tsx,js,mjs,cjs}": [
            "eslint --max-warnings=0 --no-warn-ignored --fix",
            "prettier --write",
        ],
        "*.{json,md,yml,yaml,css}": "prettier --write",
    }
    assert set(package["jscpd"]) >= {"minTokens", "threshold", "gitignore", "ignore"}


def test_moved_files_have_the_right_owner(render):
    project = render(answers_set="full")
    owned = (project / ".template-owned").read_text().split()
    assert {".config/gitleaks.toml", ".github/renovate.json"} <= set(owned)
    for stale in (
        ".gitleaks.toml",
        "renovate.json",
        "lint-staged.config.mjs",
        ".config/osv-scanner.toml",
        "package.json",
    ):
        assert stale not in owned, stale
    skipped = yaml.safe_load((ROOT / "copier.yml").read_text())["_skip_if_exists"]
    assert ".config/osv-scanner.toml" in skipped
    assert "osv-scanner.toml" not in skipped


def test_env_example_is_project_owned(render):
    project = render(answers_set="full")
    first = (project / ".env.example").read_text().splitlines()[0]
    assert "managed by project-template" not in first
    assert ".env.example" not in (project / ".template-owned").read_text().splitlines()
