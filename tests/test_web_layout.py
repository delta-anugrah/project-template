import json
import os
import re

import pytest
from conftest import ROOT, run

OUTER_MAKE_VARS = ("MAKELEVEL", "MAKEFLAGS", "MFLAGS")
HEADER = "// managed by project-template: change it upstream"
EXACT = re.compile(r"^\d+\.\d+\.\d+$")
WEB = "apps/web"
WEB_SOURCE = ROOT / "template/apps/{% if 'web' in components %}web{% endif %}"
PLATFORM = f"{WEB}/src/platform"
ERROR_PAGES = (f"{WEB}/src/app/error.tsx", f"{WEB}/src/app/global-error.tsx")
WEB_PATHS = (
    f"{WEB}/package.json",
    f"{WEB}/tsconfig.json",
    f"{WEB}/next.config.ts",
    f"{WEB}/postcss.config.mjs",
    f"{WEB}/components.json",
    f"{WEB}/src/app/layout.tsx",
    f"{WEB}/src/app/page.tsx",
    *ERROR_PAGES,
    f"{WEB}/src/app/not-found.tsx",
    f"{WEB}/src/app/globals.css",
    f"{WEB}/src/components/ui/button.tsx",
    f"{WEB}/src/lib/utils.ts",
    f"{PLATFORM}/headers.ts",
    f"{PLATFORM}/headers.test.ts",
    f"{WEB}/src/proxy.ts",
    "make/web.mk",
)
PINS = {
    "next": "16.4.3",
    "react": "19.3.1",
    "react-dom": "19.3.1",
    "tailwindcss": "4.3.3",
    "@tailwindcss/postcss": "4.3.3",
    "class-variance-authority": "0.7.1",
    "clsx": "2.1.1",
    "tailwind-merge": "3.7.0",
}


def make(project, *args):
    env = {k: v for k, v in os.environ.items() if k not in OUTER_MAKE_VARS}
    return run(["make", "--no-print-directory", *args], cwd=project, env=env)


def web_package(project):
    package = json.loads((project / WEB / "package.json").read_text())
    return {**package["dependencies"], **package["devDependencies"]}, package


@pytest.mark.parametrize("answers_set", ["web-only", "full"])
def test_web_renders_only_when_chosen(render, answers_set):
    project = render(answers_set=answers_set)
    for path in WEB_PATHS:
        assert (project / path).exists(), path


@pytest.mark.parametrize("answers_set", ["api-only", "worker-only"])
def test_web_is_absent_when_not_chosen(render, answers_set):
    project = render(answers_set=answers_set)
    assert not (project / WEB).exists()
    assert not (project / "make/web.mk").exists()
    assert (
        "eslint-plugin-react-hooks"
        not in (project / "packages/tooling/package.json").read_text()
    )
    assert 'unitProject("web"' not in (project / "vitest.config.ts").read_text()


def test_web_pins_exact_versions(render):
    project = render(answers_set="web-only")
    deps, package = web_package(project)
    assert package["name"] == "@demo-shop/web"
    for name, version in PINS.items():
        assert deps[name] == version, name
    for name, version in deps.items():
        assert EXACT.match(version), f"{name}@{version}"
    tooling = json.loads((project / "packages/tooling/package.json").read_text())
    assert tooling["dependencies"]["eslint-plugin-react-hooks"] == "7.1.1"


def test_web_never_ignores_build_errors(render):
    config = (render(answers_set="web-only") / WEB / "next.config.ts").read_text()
    assert "ignoreBuildErrors" not in config
    assert "poweredByHeader: false" in config
    assert "productionBrowserSourceMaps: true" in config


def test_error_pages_never_read_error_message(render):
    project = render(answers_set="web-only")
    for page in ERROR_PAGES:
        text = (project / page).read_text()
        assert text.startswith('"use client";'), page
        assert "error.message" not in text and ".message" not in text, page
        assert "digest" in text, page
    assert "<html" in (project / ERROR_PAGES[1]).read_text()


def test_tsx_files_are_not_jinja():
    jinja_tsx = [
        p for p in WEB_SOURCE.rglob("*") if re.search(r"\.[jt]sx(\.jinja)?$", p.name)
    ]
    assert jinja_tsx, "no tsx files found"
    for path in jinja_tsx:
        assert not path.name.endswith(".jinja"), path


def test_server_modules_import_server_only(render):
    project = render(answers_set="web-only")
    modules = [
        p for p in (project / PLATFORM).rglob("*.ts") if not p.name.endswith(".test.ts")
    ]
    assert modules
    for path in modules:
        lines = path.read_text().splitlines()
        assert lines[0] == HEADER, path
        assert lines[1] == 'import "server-only";', path
    deps, _ = web_package(project)
    assert deps["server-only"] == "0.0.1"


def test_platform_is_template_owned(render):
    project = render(answers_set="web-only")
    owned = (project / ".template-owned").read_text().splitlines()
    assert "apps/web/src/platform/**" in owned
    for path in (project / PLATFORM).rglob("*.ts"):
        assert path.read_text().startswith(HEADER), path
    assert not (project / WEB / "src/app/page.tsx").read_text().startswith(HEADER)


def test_proxy_sets_the_security_headers_with_a_nonce(render):
    project = render(answers_set="web-only")
    assert not (project / WEB / "src/middleware.ts").exists()
    proxy = (project / WEB / "src/proxy.ts").read_text()
    assert "export function proxy(" in proxy
    assert "securityHeaders(" in proxy and "x-nonce" in proxy
    headers = (project / PLATFORM / "headers.ts").read_text()
    assert "export function securityHeaders(" in headers
    assert "'unsafe-inline'" not in headers.split("development")[0]
    tests = (project / PLATFORM / "headers.test.ts").read_text()
    assert 'it("csp holds the nonce and no unsafe-inline"' in tests
    assert 'it("sets the standard security headers"' in tests


def test_web_make_targets(render):
    project = render(answers_set="web-only")
    mk = (project / "make/web.mk").read_text()
    assert mk.startswith("# managed by project-template: change it upstream")
    assert re.search(r"^\.PHONY: web-dev web-build$", mk, re.MULTILINE)
    help_text = make(project, "help").stdout
    for target in ("dev", "web-dev", "web-build"):
        assert f"{target}\t" in help_text, target
    assert "pnpm --dir apps/web run dev" in make(project, "-n", "web-dev").stdout
    assert "pnpm --dir apps/web run build" in make(project, "-n", "web-build").stdout
    assert "pnpm --dir apps/web run build" in make(project, "-n", "check").stdout


@pytest.mark.parametrize(
    ("answers_set", "jobs"),
    [("full", "-j 2 api-dev web-dev"), ("web-only", "-j 1 web-dev")],
)
def test_dev_starts_every_app(render, answers_set, jobs):
    recipe = make(render(answers_set=answers_set), "-n", "dev").stdout
    assert jobs in recipe, recipe


def test_web_typecheck_and_tests_are_wired(render):
    project = render(answers_set="web-only")
    root = json.loads((project / "package.json").read_text())
    assert root["scripts"]["typecheck"] == "tsc -b && pnpm --dir apps/web run typecheck"
    vitest = (project / "vitest.config.ts").read_text()
    assert 'unitProject("web", "apps/web"' in vitest
    _, package = web_package(project)
    assert package["scripts"]["build"] == "next build"
    assert package["scripts"]["typecheck"] == "next typegen && tsc --noEmit"


def test_eslint_bans_dangerously_set_inner_html_in_web(render):
    eslint = (
        render(answers_set="web-only") / "packages/tooling/eslint.mjs"
    ).read_text()
    assert "eslint-plugin-react-hooks" in eslint
    assert "dangerouslySetInnerHTML" in eslint


def test_web_docs_are_mapped(render):
    project = render(answers_set="web-only")
    docs_map = (project / "docs/DOCS-MAP.md").read_text()
    for area in ("`apps/web/**`", "`make/web.mk`"):
        row = next(line for line in docs_map.splitlines() if area in line)
        assert "`README.md`" in row, area
    assert "## Web" in (project / "README.md").read_text()
    assert "- Web: `apps/web`" in (project / "CLAUDE.md").read_text()


@pytest.mark.parametrize("answers_set", ["api-only", "worker-only"])
def test_docs_skip_the_web_without_it(render, answers_set):
    project = render(answers_set=answers_set)
    assert "apps/web" not in (project / "docs/DOCS-MAP.md").read_text()
    assert "## Web" not in (project / "README.md").read_text()
