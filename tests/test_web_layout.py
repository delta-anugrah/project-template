import json
import os
import re

import pytest
import yaml
from conftest import ROOT, render_project, run

OUTER_MAKE_VARS = ("MAKELEVEL", "MAKEFLAGS", "MFLAGS")
HEADER = "// managed by project-template: change it upstream"
EXACT = re.compile(r"^\d+\.\d+\.\d+$")
WEB = "apps/web"
WEB_SOURCE = ROOT / "template/apps/{% if 'web' in components %}web{% endif %}"
PLATFORM = f"{WEB}/src/platform"
ERROR_PAGES = (f"{WEB}/src/app/error.tsx", f"{WEB}/src/app/global-error.tsx")
REPORT_SERVER = (
    f"{PLATFORM}/report-server.ts",
    f"{PLATFORM}/map-stack.ts",
    f"{PLATFORM}/rate-limit.ts",
    f"{PLATFORM}/frontend-log.ts",
    f"{PLATFORM}/request-error.ts",
    f"{PLATFORM}/scrub.ts",
    f"{PLATFORM}/byte-lru.ts",
    f"{PLATFORM}/source-map-guard.ts",
)
# The browser reporter and its limits run in the browser, so they must not import server-only.
BROWSER_MODULES = (
    "report-client.ts",
    "report-limits.ts",
    "test-switches.ts",
    "error-digest.ts",
    "auth-client.ts",
    "auth-errors.ts",
)
ERROR_UI = (
    *ERROR_PAGES,
    f"{WEB}/src/components/error-notice.tsx",
    f"{PLATFORM}/error-digest.ts",
)
TRANSLATED_UI = (
    f"{WEB}/src/app/page.tsx",
    f"{WEB}/src/app/not-found.tsx",
    f"{WEB}/src/components/error-notice.tsx",
)
# Any way to read the error's message: `.message`, a destructured `message`, or `["message"]`.
READS_MESSAGE = re.compile(r"""\.message\b|\bmessage\s*[,}:]|\[\s*["']message["']""")
API_CLIENT_PATHS = (
    f"{WEB}/src/lib/api-client.ts",
    f"{WEB}/src/lib/api-client.test.ts",
    f"{WEB}/src/lib/api-error.ts",
    f"{WEB}/src/lib/api-error.test.ts",
    f"{WEB}/src/lib/public-env.ts",
)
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
    f"{WEB}/messages/en.json",
    f"{WEB}/messages/id.json",
    f"{WEB}/src/i18n/default-locale.ts",
    f"{WEB}/src/i18n/messages.ts",
    f"{WEB}/src/i18n/messages.test.ts",
    f"{WEB}/src/i18n/request.ts",
    f"{PLATFORM}/headers.ts",
    f"{PLATFORM}/headers.test.ts",
    *REPORT_SERVER,
    f"{PLATFORM}/report-client.ts",
    f"{PLATFORM}/report-limits.ts",
    f"{WEB}/src/components/error-reporter.tsx",
    f"{WEB}/src/app/client-errors/route.ts",
    f"{WEB}/src/instrumentation.ts",
    f"{WEB}/scripts/move-source-maps.mjs",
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
    "next-intl": "4.14.9",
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
        assert EXACT.match(version) or version == "workspace:*", f"{name}@{version}"
    tooling = json.loads((project / "packages/tooling/package.json").read_text())
    assert tooling["dependencies"]["eslint-plugin-react-hooks"] == "7.1.1"


def test_web_never_ignores_build_errors(render):
    config = (render(answers_set="web-only") / WEB / "next.config.ts").read_text()
    assert "ignoreBuildErrors" not in config
    assert "poweredByHeader: false" in config
    assert "productionBrowserSourceMaps: true" in config


@pytest.mark.parametrize(
    "source",
    [
        "const { message } = error;",
        "return error.message;",
        'return error["message"];',
        "const { digest, message: text } = error;",
    ],
)
def test_message_pattern_catches_every_way_to_read_it(source):
    assert READS_MESSAGE.search(source), source


def test_error_ui_never_reads_error_message(render):
    project = render(answers_set="web-only")
    for path in ERROR_UI:
        text = (project / path).read_text()
        assert not READS_MESSAGE.search(text), path
    for path in (*ERROR_PAGES, ERROR_UI[2]):
        text = (project / path).read_text()
        assert text.startswith('"use client";'), path
        assert "digest" in text, path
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
        if path.name in BROWSER_MODULES:
            assert "server-only" not in path.read_text(), path
        else:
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


@pytest.mark.parametrize(
    ("answers_set", "locale"), [("web-only", "en"), ("full", "id")]
)
def test_default_locale_is_rendered(render, answers_set, locale):
    project = render(answers_set=answers_set)
    default = (project / WEB / "src/i18n/default-locale.ts").read_text()
    assert f'DEFAULT_LOCALE: Locale = "{locale}";' in default
    request = (project / WEB / "src/i18n/request.ts").read_text()
    assert "locale: DEFAULT_LOCALE" in request
    assert "messages: MESSAGES[DEFAULT_LOCALE]" in request
    layout = (project / WEB / "src/app/layout.tsx").read_text()
    assert "<html lang={locale}>" in layout and "await getLocale()" in layout
    assert "NextIntlClientProvider" in layout
    config = (project / WEB / "next.config.ts").read_text()
    assert 'createNextIntlPlugin("./src/i18n/request.ts")' in config
    for name in ("en", "id"):
        messages = json.loads((project / WEB / f"messages/{name}.json").read_text())
        assert {"errorNotice", "errors", "home", "notFound"} <= set(messages), name


def test_error_ui_and_pages_use_translations(render):
    project = render(answers_set="web-only")
    for path in TRANSLATED_UI:
        text = (project / path).read_text()
        assert "Translations(" in text, path
        assert not re.search(r">\s*[A-Z][a-z]+(\s+\w+)+[.!]?\s*<", text), path
    tests = (project / WEB / "src/i18n/messages.test.ts").read_text()
    for title in (
        "every locale has the same keys",
        "every error code has a message",
        "every key the pages ask for exists in every locale",
    ):
        assert f'it("{title}"' in tests, title


def test_global_error_brings_its_own_translations(render):
    page = (render(answers_set="web-only") / ERROR_PAGES[1]).read_text()
    assert "<NextIntlClientProvider" in page
    assert "locale={DEFAULT_LOCALE}" in page and "MESSAGES[DEFAULT_LOCALE]" in page
    assert "<html lang={DEFAULT_LOCALE}>" in page
    assert page.index("<html") < page.index("<NextIntlClientProvider")


def test_web_only_has_no_api_client(render):
    project = render(answers_set="web-only")
    for path in API_CLIENT_PATHS:
        assert not (project / path).exists(), path
    deps, _ = web_package(project)
    assert "openapi-fetch" not in deps and "@demo-shop/contracts" not in deps
    for path in (project / WEB / "src").rglob("*"):
        if path.is_file():
            assert "PUBLIC_API_URL" not in path.read_text(), path
    schema = (project / "packages/core/src/config/schema.ts").read_text()
    assert "PUBLIC_API_URL" not in schema
    assert (
        "loadPublicApiUrl" not in (project / "packages/core/src/index.ts").read_text()
    )
    assert "PUBLIC_API_URL" not in (project / "make/web.mk").read_text()
    assert "apiUrl" not in (project / WEB / "src/proxy.ts").read_text()


def test_api_client_is_typed_by_the_contracts(render):
    project = render(answers_set="full")
    for path in API_CLIENT_PATHS:
        assert (project / path).exists(), path
    deps, _ = web_package(project)
    assert deps["openapi-fetch"] == "0.17.0"
    assert deps["@demo-shop/contracts"] == "workspace:*"
    assert deps["@demo-shop/core"] == "workspace:*"
    client = (project / WEB / "src/lib/api-client.ts").read_text()
    assert 'import type { paths } from "@demo-shop/contracts";' in client
    assert "createClient<paths>" in client
    assert "export function createApiClient(" in client
    assert (
        "export function errorMessageKey("
        in (project / WEB / "src/lib/api-error.ts").read_text()
    )
    tests = (project / WEB / "src/lib/api-error.test.ts").read_text()
    assert 'it("unknown error code falls back to the generic key"' in tests


def test_web_tsconfig_resolves_workspace_sources(render):
    tsconfig = (render(answers_set="web-only") / WEB / "tsconfig.json").read_text()
    assert '"customConditions": ["workspace-source"]' in tsconfig


def test_api_url_reaches_the_csp_only_with_the_api(render):
    full = render(answers_set="full")
    proxy = (full / WEB / "src/proxy.ts").read_text()
    assert "apiUrl: publicApiUrl()" in proxy
    public_env = (full / WEB / "src/lib/public-env.ts").read_text()
    assert "return loadPublicApiUrl();" in public_env
    assert "process.env" not in public_env
    assert (
        "PUBLIC_API_URL: z.url({ protocol: /^https?$/ }).default(`http://localhost:${DEFAULT_API_PORT}`)"
        in (full / "packages/core/src/config/schema.ts").read_text()
    )
    load = (full / "packages/core/src/config/load.ts").read_text()
    assert "export function loadPublicApiUrl(env: Env = process.env): string" in load
    assert "loadPublicApiUrl," in (full / "packages/core/src/index.ts").read_text()
    tests = (full / PLATFORM / "headers.test.ts").read_text()
    assert 'it("connect-src adds the origin of the api url, never its path"' in tests
    assert 'it("connect-src is self only without an api url"' in tests
    config_tests = (full / "packages/core/src/config/config.test.ts").read_text()
    assert 'it("loadPublicApiUrl reads the runtime value"' in config_tests
    assert 'it("loadPublicApiUrl rejects ftp"' in config_tests


@pytest.mark.parametrize(
    ("answers_set", "listed"),
    [("full", True), ("web-only", False), ("api-only", False), ("worker-only", False)],
)
def test_env_example_lists_public_api_url_with_web_and_api(render, answers_set, listed):
    project = render(answers_set=answers_set)
    env_example = (project / ".env.example").read_text()
    assert ("PUBLIC_API_URL=http://localhost:3000" in env_example) == listed
    assert "NEXT_PUBLIC_API_URL" not in env_example
    schema = (project / "packages/core/src/config/schema.ts").read_text()
    assert ("PUBLIC_API_URL" in schema) == listed


def test_web_make_targets_pass_the_api_url_at_runtime_only(render):
    web_mk = (render(answers_set="full") / "make/web.mk").read_text()
    assert "NEXT_PUBLIC_API_URL" not in web_mk
    for line in web_mk.splitlines():
        if "run build" in line:
            assert "API_URL" not in line, line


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
    assert re.search(r"^\.PHONY: web-dev web-build e2e$", mk, re.MULTILINE)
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
    assert root["scripts"]["typecheck"] == (
        "tsc -b && pnpm --dir apps/web run typecheck && tsc -p e2e"
    )
    vitest = (project / "vitest.config.ts").read_text()
    assert 'unitProject("web", "apps/web"' in vitest
    _, package = web_package(project)
    assert package["scripts"]["build"] == (
        "tsc -b ../../packages/core && next build && node scripts/move-source-maps.mjs"
    )
    assert package["scripts"]["dev"] == "tsc -b ../../packages/core && next dev"
    assert package["scripts"]["start"] == "next start"
    assert package["scripts"]["typecheck"] == "next typegen && tsc --noEmit"


def test_eslint_bans_raw_html_and_literal_text_in_web(render):
    project = render(answers_set="web-only")
    eslint = (project / "packages/tooling/eslint.mjs").read_text()
    assert "eslint-plugin-react-hooks" in eslint
    assert "dangerouslySetInnerHTML" in eslint
    assert "JSXText[value=/\\p{L}/u]" in eslint
    assert "INNER_HTML_BAN, LITERAL_TEXT_BAN" in eslint
    test = (project / "packages/tooling/eslint-web.test.mjs").read_text()
    assert "bans literal UI text in apps/web JSX" in test
    standard = (project / "docs/CODING-STANDARD.md").read_text()
    maint = next(line for line in standard.splitlines() if "| MAINT-1 |" in line)
    assert "planned" not in maint and "`JSXText`" in maint


def test_web_docs_are_mapped(render):
    project = render(answers_set="web-only")
    docs_map = (project / "docs/DOCS-MAP.md").read_text()
    for area in ("`apps/web/**`", "`make/web.mk`"):
        row = next(line for line in docs_map.splitlines() if area in line)
        assert "`README.md`" in row, area
    assert "## Web" in (project / "README.md").read_text()
    assert "- Web: `apps/web`" in (project / "CLAUDE.md").read_text()


@pytest.mark.parametrize(
    ("answers_set", "dev_line"),
    [
        ("full", "- `make dev`: start the api and the web app in watch mode at once."),
        ("web-only", "- `make dev`: start the web app in watch mode at once."),
    ],
)
def test_claude_md_lists_the_current_dev_and_web_commands(
    render, answers_set, dev_line
):
    text = (render(answers_set=answers_set) / "CLAUDE.md").read_text()
    assert dev_line in text
    assert "- `make web-dev`, `make web-build`:" in text
    assert "apps/web/messages/<locale>.json" in text


def test_readme_explains_the_texts_and_the_api_client(render):
    readme = (render(answers_set="full") / "README.md").read_text()
    assert "apps/web/messages/<locale>.json" in readme
    assert "`createApiClient` in `apps/web/src/lib/api-client.ts`" in readme
    assert "`PUBLIC_API_URL`" in readme and "api-types.gen.ts" in readme
    assert "NEXT_PUBLIC_API_URL" not in readme


@pytest.mark.parametrize("answers_set", ["api-only", "worker-only"])
def test_docs_skip_the_web_without_it(render, answers_set):
    project = render(answers_set=answers_set)
    assert "apps/web" not in (project / "docs/DOCS-MAP.md").read_text()
    assert "## Web" not in (project / "README.md").read_text()


def test_error_code_messages_are_documented_with_the_web(render):
    hint = "needs a message under `errors` in every"
    full = render(answers_set="full")
    assert hint in (full / "README.md").read_text()
    assert hint in (full / "CLAUDE.md").read_text()


@pytest.mark.parametrize("answers_set", ["api-only", "worker-only"])
def test_error_code_message_hint_needs_the_web(render, answers_set):
    project = render(answers_set=answers_set)
    for name in ("README.md", "CLAUDE.md"):
        assert "apps/web/messages" not in (project / name).read_text(), name


def test_api_url_comment_says_the_web_reads_it_at_runtime(render):
    env = (render(answers_set="full") / ".env.example").read_text()
    assert "the web reads it at runtime" in env
    assert "next build" not in env and "build time" not in env


def test_web_only_env_example_has_no_api_url_comment(render):
    env = (render(answers_set="web-only") / ".env.example").read_text()
    assert "next build" not in env


def test_readme_says_connect_src_allows_self_and_the_api(render):
    readme = (render(answers_set="full") / "README.md").read_text()
    assert "allows the web app itself and the api's origin" in readme
    assert "allows only its origin" not in readme


def test_source_maps_are_moved_after_build(render):
    project = render(answers_set="web-only")
    config = (project / WEB / "next.config.ts").read_text()
    assert "productionBrowserSourceMaps: true" in config
    _, package = web_package(project)
    assert package["scripts"]["build"].endswith("node scripts/move-source-maps.mjs")
    script = (project / WEB / "scripts/move-source-maps.mjs").read_text()
    assert "source maps are still served from" in script
    assert ".next/static" in script and ".sourcemaps" in script
    assert ".sourcemaps/" in (project / ".gitignore").read_text().splitlines()
    assert (
        "apps/web/scripts/**" in (project / ".template-owned").read_text().splitlines()
    )
    tests = (project / WEB / "scripts/move-source-maps.test.ts").read_text()
    assert (
        'it("moves every map out of the static folder and keeps its relative path"'
        in tests
    )
    vitest = (project / "vitest.config.ts").read_text()
    assert 'const WEB_TESTS = ["src/**/*.test.ts", "scripts/**/*.test.ts"];' in vitest
    assert 'unitProject("web", "apps/web", WEB_TESTS,' in vitest


def test_proxy_answers_404_for_source_maps(render):
    project = render(answers_set="web-only")
    proxy = (project / WEB / "src/proxy.ts").read_text()
    assert "isSourceMapPath(request.nextUrl.pathname)" in proxy
    assert '"/(.*)\\\\.map"' in proxy
    assert "favicon.ico|client-errors$" in proxy
    guard = (project / PLATFORM / "source-map-guard.test.ts").read_text()
    assert 'it("matches any path that ends in .map"' in guard


def test_client_error_reporter_is_wired(render):
    project = render(answers_set="web-only")
    route = (project / WEB / "src/app/client-errors/route.ts").read_text()
    assert "export function POST(" in route
    assert "logger: frontendLogger()," in route and "globalLimiter," in route
    assert "@demo-shop/core" in route
    log = (project / PLATFORM / "frontend-log.ts").read_text()
    assert 'source: "frontend"' in log
    assert "loadProcessLoggerConfigOrDefaults()" in log
    assert "loadProcessConfig" not in route + log
    limits = (project / PLATFORM / "report-limits.ts").read_text()
    assert "REPORTS_PER_MINUTE_PER_CLIENT = 30;" in limits
    assert "REPORTS_PER_MINUTE_TOTAL = 120;" in limits
    server = (project / PLATFORM / "report-server.ts").read_text()
    assert "export async function handleClientError(" in server
    client = (project / PLATFORM / "report-client.ts").read_text()
    assert "export function reportClientError(" in client
    assert "navigator.sendBeacon(" in client
    for name in ("error", "unhandledrejection"):
        assert f'"{name}"' in client, name
    reporter = (project / WEB / "src/components/error-reporter.tsx").read_text()
    assert reporter.startswith('"use client";')
    layout = (project / WEB / "src/app/layout.tsx").read_text()
    assert "<ErrorReporter />" in layout
    for path in ERROR_PAGES:
        assert "<ReportedError error={error} />" in (project / path).read_text(), path
    deps, _ = web_package(project)
    assert deps["@demo-shop/core"] == "workspace:*"
    package = json.loads((project / WEB / "package.json").read_text())
    assert "@demo-shop/core" in package["dependencies"]


def test_reporter_tests_cover_the_endpoint_limits(render):
    project = render(answers_set="web-only")
    server = (project / PLATFORM / "report-server.test.ts").read_text()
    for title in (
        "reporter rejects hostile input",
        "scrubs emails and long digit runs from message and stack",
    ):
        assert f'it("{title}"' in server, title
    maps = (project / PLATFORM / "map-stack.test.ts").read_text()
    for title in (
        "maps a minified frame to source file and line",
        "missing map keeps the raw stack",
    ):
        assert f'it("{title}"' in maps, title
    assert (
        'it("logs the plan 3 fields"'
        in (project / PLATFORM / "report-server.log.test.ts").read_text()
    )
    for title in (
        "names only native error types and calls every other type FrontendError",
        "caps well-formed reports across all clients after the per-client limit",
    ):
        assert f'it("{title}"' in server, title
    assert (
        'it("scrubs emails and long digit runs"'
        in (project / PLATFORM / "scrub.test.ts").read_text()
    )


def test_web_make_targets_prepare_the_reporter(render):
    project = render(answers_set="web-only")
    dev = make(project, "-n", "web-dev").stdout
    assert 'PORT=3001 APP_ENV="${APP_ENV:-local}" pnpm --dir apps/web run dev' in dev
    build = make(project, "-n", "web-build").stdout
    assert "pnpm --dir apps/web run build" in build


def test_web_dev_and_build_compile_core_first(render):
    _, package = web_package(render(answers_set="web-only"))
    for name in ("dev", "build"):
        assert package["scripts"][name].startswith(
            "tsc -b ../../packages/core && next "
        )


@pytest.mark.parametrize("answers_set", ["web-only", "full"])
def test_reporter_route_logs_with_only_the_logger_keys(render, answers_set):
    project = render(answers_set=answers_set)
    tests = (project / WEB / "src/app/client-errors/route.test.ts").read_text()
    for title in (
        "logs a report when only APP_ENV is set, with no database settings",
        "still logs the report, plus a warning, when the env is invalid",
        "keeps env=prod when only LOG_LEVEL is invalid",
    ):
        assert f'it("{title}"' in tests, title
    config = (project / "packages/core/src/config/load.ts").read_text()
    assert "export function loadLoggerConfig(" in config
    assert "export function loadLoggerConfigOrDefaults(" in config
    assert "baseSchema.safeParse(env)" in config


E2E_FILES = (
    "e2e/fixtures.ts",
    "e2e/i18n.ts",
    "e2e/home.spec.ts",
    "e2e/errors.spec.ts",
    "e2e/security.spec.ts",
    "e2e/tsconfig.json",
    "playwright.config.ts",
)
E2E_PINS = {"@playwright/test": "1.64.1", "@axe-core/playwright": "4.14.0"}
SPEC_TITLES = {
    "home.spec.ts": ("home page shows translated text", "key pages pass axe"),
    "errors.spec.ts": (
        "error page hides the canary",
        "reported error reaches the log with source frontend",
        "not found page is translated",
        "global error page is translated",
        "test route is absent outside the test env",
    ),
    "security.spec.ts": (
        "security headers and csp are set",
        "source maps are not served",
    ),
}
TEST_ROUTE = f"{WEB}/src/app/test-only/throw/page.tsx"
TEST_SWITCH = f"{PLATFORM}/test-only.ts"
# Any way a spec could skip or wait a fixed time: `.only(`, `.skip(`, `.fixme(` or `waitForTimeout(`.
SKIP_OR_SLEEP = re.compile(r"\.(only|skip|fixme)\(|waitForTimeout\(")


def e2e_sources(project):
    return list((project / "e2e").rglob("*.ts"))


@pytest.mark.parametrize("answers_set", ["web-only", "full"])
def test_e2e_renders_with_web(render, answers_set):
    project = render(answers_set=answers_set)
    for path in (*E2E_FILES, TEST_ROUTE, TEST_SWITCH):
        assert (project / path).exists(), path
    assert (project / "e2e/orders.spec.ts").exists() == (answers_set == "full")
    assert (project / "e2e/fixtures.ts").read_text().startswith(HEADER)
    owned = (project / ".template-owned").read_text().splitlines()
    assert "e2e/fixtures.ts" in owned
    root = json.loads((project / "package.json").read_text())
    for name, version in E2E_PINS.items():
        assert root["devDependencies"][name] == version, name
    for name, titles in SPEC_TITLES.items():
        spec = (project / "e2e" / name).read_text()
        for title in titles:
            assert f'test("{title}"' in spec, title
        assert 'from "./fixtures.ts"' in spec, name
    ignored = (project / ".gitignore").read_text().splitlines()
    assert "e2e/.output/" in ignored


@pytest.mark.parametrize("answers_set", ["api-only", "worker-only"])
def test_e2e_is_absent_without_web(render, answers_set):
    project = render(answers_set=answers_set)
    assert not (project / "e2e").exists()
    assert not (project / "playwright.config.ts").exists()
    assert not (project / ".github/workflows/e2e.yml").exists()
    package = (project / "package.json").read_text()
    for name in E2E_PINS:
        assert name not in package, name
    assert "e2e" not in json.loads(package)["scripts"]["typecheck"]


def test_playwright_forbids_only(render):
    project = render(answers_set="full")
    config = (project / "playwright.config.ts").read_text()
    for text in (
        "forbidOnly: true",
        'trace: "retain-on-failure"',
        'name: "desktop"',
        'devices["Desktop Chrome"]',
        'name: "mobile"',
        'devices["Pixel 7"]',
        "reuseExistingServer: false",
        "pnpm --dir apps/web run start",
        "pnpm --dir apps/api run start",
    ):
        assert text in config, text
    assert "next dev" not in config and "run dev" not in config
    for path in e2e_sources(project):
        assert not SKIP_OR_SLEEP.search(path.read_text()), path
    eslint = (project / "packages/tooling/eslint.mjs").read_text()
    assert 'const E2E_FILES = ["e2e/**/*.ts"];' in eslint
    assert "waitForTimeout" in eslint and "(only|skip|fixme)" in eslint


def test_outside_test_port_never_meets_the_api_port(render):
    config = (render(answers_set="full") / "playwright.config.ts").read_text()
    assert "if (apiPort === webPort) throw new Error(" in config
    assert "webPort + 1 === apiPort ? apiPort + 1 : webPort + 1" in config


def test_web_only_e2e_starts_no_api(render):
    config = (render(answers_set="web-only") / "playwright.config.ts").read_text()
    assert "apps/api" not in config and "apiURL" not in config


def test_page_guard_blocks_outbound_requests_and_fails_on_errors(render):
    fixtures = (render(answers_set="web-only") / "e2e/fixtures.ts").read_text()
    for text in (
        'page.on("console"',
        'page.on("pageerror"',
        'page.on("requestfailed"',
        "route.abort(",
        'page.route("**/*"',
        "allowedConsoleErrors",
        'PREFETCH_HEADER = "next-router-prefetch"',
    ):
        assert text in fixtures, text


def test_axe_checks_the_key_pages(render):
    home = (render(answers_set="web-only") / "e2e/home.spec.ts").read_text()
    assert 'from "@axe-core/playwright"' in home
    assert "new AxeBuilder(" in home
    for page in ('"/"', "/test-only/throw", "/missing"):
        assert page in home, page
    home_axe = home.split('test("key pages pass axe"')[1].split("\n});")[0]
    assert "allowedConsoleErrors" not in home.split("test.describe(")[0]
    assert '"/missing"' not in home_axe


def test_test_route_answers_404_outside_the_test_env(render):
    project = render(answers_set="web-only")
    route = (project / TEST_ROUTE).read_text()
    assert "if (!testRoutesEnabled()) notFound();" in route
    switch = (project / TEST_SWITCH).read_text()
    assert switch.startswith(f'{HEADER}\nimport "server-only";')
    assert 'APP_ENV === "test"' in switch
    assert "export function testRoutesEnabled(" in switch
    assert "export async function failLayoutOnTestSwitch(" in switch
    layout = (project / WEB / "src/app/layout.tsx").read_text()
    assert "await failLayoutOnTestSwitch();" in layout


@pytest.mark.parametrize("answers_set", ["web-only", "full"])
def test_e2e_make_target(render, answers_set):
    project = render(answers_set=answers_set)
    assert "e2e\t" in make(project, "help").stdout
    recipe = make(project, "-n", "e2e").stdout
    assert "pnpm --dir apps/web run build" in recipe
    assert "pnpm exec playwright test" in recipe
    assert "E2E_WEB_PORT=3101" in recipe
    with_api = answers_set == "full"
    assert ("--database-suffix=_test" in recipe) == with_api
    assert ("db-safety.mjs" in recipe) == with_api
    assert ("E2E_API_PORT=3100" in recipe) == with_api
    assert ("PUBLIC_API_URL=http://127.0.0.1:3100" in recipe) == with_api
    assert "NEXT_PUBLIC_API_URL" not in recipe


@pytest.mark.parametrize("answers_set", ["web-only", "full"])
def test_web_port_has_one_source(render, answers_set):
    project = render(answers_set=answers_set)
    found = [
        str(path.relative_to(project))
        for path in project.rglob("*")
        if path.is_file()
        and path.suffix != ".md"
        and not path.name.endswith(".test.ts")
        # compose reads WEB_PORT from the environment and needs its own fallback; test_docker_layout pins it.
        and path.name != "compose.yml"
        and "3001" in path.read_text(errors="ignore")
    ]
    assert found == ["make/web.mk"], found
    mk = (project / "make/web.mk").read_text()
    assert mk.count("3001") == 1 and "WEB_PORT ?= 3001" in mk


def test_e2e_runs_in_template_ci():
    workflow = yaml.safe_load((ROOT / ".github/workflows/template-ci.yml").read_text())
    job = workflow["jobs"]["e2e"]
    assert job["strategy"]["matrix"]["answers"] == ["web-only", "full"]
    runs = "\n".join(step.get("run", "") for step in job["steps"])
    assert "playwright install --with-deps chromium" in runs
    assert "make e2e" in runs and "make render" in runs


def test_server_errors_are_logged_by_instrumentation(render):
    project = render(answers_set="web-only")
    instrumentation = (project / WEB / "src/instrumentation.ts").read_text()
    assert 'if (process.env.NEXT_RUNTIME !== "nodejs") return;' in instrumentation
    assert 'await import("./platform/request-error")' in instrumentation
    assert not instrumentation.startswith(HEADER)
    handler = (project / PLATFORM / "request-error.ts").read_text()
    assert (
        "export const onRequestError = requestErrorHandler(frontendLogger);" in handler
    )
    assert "request.headers[" in handler and "request.path" not in handler
    test = (project / PLATFORM / "request-error.test.ts").read_text()
    assert (
        'it("logs a server error as source=frontend with the digest and the plan 3 fields"'
        in test
    )
    readme = (project / "README.md").read_text()
    assert "`apps/web/src/instrumentation.ts`" in readme
    assert "120 well-formed reports a minute across all clients" in readme


def test_vitest_refuses_web_tsx_tests(render):
    project = render(answers_set="web-only")
    vitest = (project / "vitest.config.ts").read_text()
    assert vitest.startswith(
        'import { globSync } from "node:fs";\nimport { defineConfig }'
    )
    assert 'globSync("apps/web/**/*.test.tsx", {' in vitest
    assert (
        "write web tests as .test.ts (they run under the react-server condition)"
        in vitest
    )
    readme = (project / "README.md").read_text()
    assert "Write web tests as .test.ts files for now" in readme


def test_vitest_has_no_web_guard_without_the_web(render):
    vitest = (render(answers_set="api-only") / "vitest.config.ts").read_text()
    assert vitest.startswith('import { defineConfig } from "vitest/config";')
    assert "globSync" not in vitest


def test_platform_never_imports_project_owned_lib(render):
    project = render(answers_set="full")
    platform = sorted(
        path
        for path in (project / PLATFORM).rglob("*")
        if path.suffix in {".ts", ".tsx", ".mjs"}
    )
    assert (project / PLATFORM / "error-digest.ts").exists()
    assert not (project / WEB / "src/lib/error-digest.ts").exists()
    lib_import = re.compile(r"""["'](?:(?:\.\./)+|@/)lib\b""")
    for path in platform:
        assert not lib_import.search(path.read_text()), path
    for page in ERROR_PAGES:
        text = (project / page).read_text()
        assert 'import { errorDigest } from "@/platform/error-digest";' in text, page


AUTH_PAGES = ("sign-in", "sign-up", "forgot-password", "reset-password", "account")
AUTH_PLATFORM = f"{PLATFORM}/auth"
AUTH_ROUTES = f"{WEB}/src/app/(auth)"
AUTH_WEB_FILES = (
    f"{AUTH_PLATFORM}/auth-client.ts",
    f"{AUTH_PLATFORM}/auth-errors.ts",
    f"{AUTH_PLATFORM}/auth-errors.test.ts",
    f"{AUTH_PLATFORM}/auth-provider.tsx",
    f"{AUTH_ROUTES}/layout.tsx",
    *(f"{AUTH_ROUTES}/{page}/page.tsx" for page in AUTH_PAGES),
    "e2e/auth.spec.ts",
    "e2e/mailpit.ts",
)
BETTER_AUTH_CODES = (
    "INVALID_EMAIL_OR_PASSWORD",
    "EMAIL_NOT_VERIFIED",
    "PASSWORD_TOO_SHORT",
    "PASSWORD_TOO_LONG",
    "INVALID_EMAIL",
    "INVALID_TOKEN",
    "TOKEN_EXPIRED",
)


def auth_web_sources(project):
    roots = (project / AUTH_PLATFORM, project / AUTH_ROUTES)
    return [p for root in roots for p in root.rglob("*") if p.is_file()]


def test_auth_pages_only_with_better_auth(render):
    full = render(answers_set="full")
    for path in AUTH_WEB_FILES:
        assert (full / path).is_file(), path
    for path in (f"{AUTH_PLATFORM}/auth-client.ts", f"{AUTH_PLATFORM}/auth-errors.ts"):
        assert (full / path).read_text().startswith(HEADER), path
    assert (full / AUTH_PLATFORM / "auth-provider.tsx").read_text().startswith(HEADER)
    assert (full / AUTH_PLATFORM / "auth-provider.tsx").read_text().count(
        '"use client";'
    ) == 1
    owned = (full / ".template-owned").read_text().splitlines()
    assert "apps/web/src/platform/**" in owned
    assert not (full / AUTH_ROUTES / "sign-in/page.tsx").read_text().startswith(HEADER)


@pytest.mark.parametrize(
    ("answers", "answers_set"), [(None, "web-only"), ({"auth": "none"}, "full")]
)
def test_no_auth_pages_without_better_auth(render, answers, answers_set):
    project = render(answers, answers_set)
    assert not (project / AUTH_PLATFORM).exists()
    assert not (project / AUTH_ROUTES).exists()
    assert not (project / "e2e/auth.spec.ts").exists()
    assert not (project / "e2e/mailpit.ts").exists()
    assert "better-auth" not in (project / WEB / "package.json").read_text()
    layout = (project / WEB / "src/app/layout.tsx").read_text()
    assert "AuthProvider" not in layout
    env = project / WEB / "src/lib/public-env.ts"
    assert not env.exists() or "authGoogleEnabled" not in env.read_text()


def test_web_never_inlines_the_auth_url(render):
    project = render(answers_set="full")
    for path in auth_web_sources(project):
        text = path.read_text()
        assert "NEXT_PUBLIC_" not in text, path
        assert "process.env" not in text, path
    client = (project / AUTH_PLATFORM / "auth-client.ts").read_text()
    assert "baseURL: `${apiUrl}/auth`" in client
    assert "plugins: [organizationClient()]" in client
    assert 'credentials: "include"' in client
    layout = (project / AUTH_ROUTES / "layout.tsx").read_text()
    assert "apiUrl={publicApiUrl()}" in layout
    assert "googleEnabled={authGoogleEnabled()}" in layout
    env = (project / WEB / "src/lib/public-env.ts").read_text()
    assert "loadAuthGoogleEnabled" in env


def test_auth_provider_refreshes_the_session_cookie(render):
    provider = (
        render(answers_set="full") / AUTH_PLATFORM / "auth-provider.tsx"
    ).read_text()
    assert "export function AuthProvider(" in provider
    assert "export function useAuthClient(" in provider
    assert "export function useGoogleEnabled(" in provider
    assert "useSession()" in provider


def test_account_page_restores_the_active_organization(render):
    routes = render(answers_set="full") / AUTH_ROUTES
    page = (routes / "account/page.tsx").read_text()
    assert "useActiveOrganizationName(" in page
    assert "signOut(" in page and "useActiveOrganization()" not in page
    hook = (routes / "_components/use-active-organization.ts").read_text()
    assert "organization.setActive(" in hook and "organization.list(" in hook


def test_core_loads_the_google_flag_for_the_web_only_with_better_auth(tmp_path):
    full = render_project(tmp_path / "a", answers_set="full")
    load = (full / "packages/core/src/config/load.ts").read_text()
    assert "export function loadAuthGoogleEnabled(" in load
    assert "loadAuthGoogleEnabled" in (full / "packages/core/src/index.ts").read_text()
    none = render_project(tmp_path / "b", {"auth": "none"}, answers_set="full")
    assert (
        "loadAuthGoogleEnabled"
        not in (none / "packages/core/src/config/load.ts").read_text()
    )


def test_auth_messages_cover_the_pages_and_every_error_code(render):
    messages = render(answers_set="full") / WEB / "messages"
    loaded = {n: json.loads((messages / f"{n}.json").read_text()) for n in ("en", "id")}
    for name, found in loaded.items():
        auth = found["auth"]
        assert {"signIn", "signUp", "forgot", "reset", "account", "errors"} <= set(auth)
        assert set(BETTER_AUTH_CODES) | {"RATE_LIMITED", "generic"} <= set(
            auth["errors"]
        )
        assert all(auth["errors"].values()), name


def test_auth_pages_use_translations_and_the_error_map(render):
    project = render(answers_set="full")
    for page in AUTH_PAGES:
        text = (project / AUTH_ROUTES / page / "page.tsx").read_text()
        assert 'useTranslations("auth")' in text, page
        assert not re.search(r">\s*[A-Z][a-z]+(\s+\w+)+[.!]?\s*<", text), page
    hook = (project / AUTH_ROUTES / "_components/use-auth-action.ts").read_text()
    assert "authErrorKey(" in hook
    errors = (project / AUTH_PLATFORM / "auth-errors.ts").read_text()
    for code in BETTER_AUTH_CODES:
        assert code in errors, code
    for text in (hook, errors):
        assert not READS_MESSAGE.search(text)


def test_auth_e2e_covers_the_flows_through_mailpit(render):
    project = render(answers_set="full")
    spec = (project / "e2e/auth.spec.ts").read_text()
    for title in (
        "sign up, verify through mailpit, sign in, see the account, sign out",
        "reset password through mailpit",
        "wrong password shows the translated error",
        "auth pages pass axe",
    ):
        assert f'test("{title}"' in spec, title
    assert 'from "./fixtures.ts"' in spec and 'from "./mailpit.ts"' in spec
    mailpit = (project / "e2e/mailpit.ts").read_text()
    assert "/api/v1/search" in mailpit and "/api/v1/message/" in mailpit
    assert "page." not in mailpit
    config = (project / "playwright.config.ts").read_text()
    for text in (
        "AUTH_SECRET:",
        "AUTH_BASE_URL: apiURL",
        "API_CORS_ORIGINS: baseURL",
        "SMTP_URL:",
        'testIgnore: "auth.spec.ts"',
    ):
        assert text in config, text
    for path in e2e_sources(project):
        assert not SKIP_OR_SLEEP.search(path.read_text()), path


def test_auth_e2e_config_is_absent_without_better_auth(render):
    config = (render({"auth": "none"}, "full") / "playwright.config.ts").read_text()
    for text in ("AUTH_SECRET", "AUTH_BASE_URL", "SMTP_URL", "testIgnore"):
        assert text not in config, text
