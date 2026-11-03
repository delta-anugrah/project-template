import json
import socket
import time
import urllib.error
import urllib.request

import pytest
from conftest import ROOT, git, make, render_project, run

IMAGE_TARGETS = {
    "full": ("api", "web", "worker", "migrator"),
    "api-only": ("api", "migrator"),
    "web-only": ("web",),
    "worker-only": ("worker", "migrator"),
}
WEB_SETS = ["full", "web-only"]
APP_VERSION = "1.2.3"
GIT_SHA = "abc1234def5678"
RELEASE_ARGS = (f"APP_VERSION={APP_VERSION}", f"GIT_SHA={GIT_SHA}")
HEALTH_TIMEOUT_S = 90
FIND_LEAKS = (
    "find /app -path '*/node_modules' -prune -o "
    r"\( -name '.env*' -o -name .git -o -name .claude -o -name docs \) -print"
)
FETCH = "fetch(process.argv[1]).then((r) => process.stdout.write(String(r.status)))"
API_URLS = ("https://api.one.test", "https://api.two.test")
BROKEN_MIGRATION = "db/migrations/99991231000000_broken.sql"


def free_port():
    with socket.socket() as sock:
        sock.bind(("127.0.0.1", 0))
        return sock.getsockname()[1]


def remove_images(targets):
    run(
        ["docker", "image", "rm", "--force", *(f"demo-shop-{t}:local" for t in targets)]
    )


def docker_ok(*args):
    result = run(["docker", *args])
    assert result.returncode == 0, result.stdout + result.stderr
    return result.stdout


def shell_in(image, script):
    return docker_ok("run", "--rm", "--entrypoint", "sh", image, "-c", script).strip()


def wait_healthy(container):
    deadline = time.monotonic() + HEALTH_TIMEOUT_S
    while time.monotonic() < deadline:
        status = docker_ok(
            "inspect", "--format", "{{.State.Health.Status}}", container
        ).strip()
        if status == "healthy":
            return
        time.sleep(1)
    pytest.fail(f"{container} not healthy: {docker_ok('logs', container)}")


def http_status(url):
    try:
        with urllib.request.urlopen(url, timeout=10) as response:
            return response.status
    except urllib.error.HTTPError as error:
        return error.code


class Stack:
    def __init__(self, project, targets):
        self.project = project
        self.targets = targets
        self.env = {
            "API_PORT": str(free_port()),
            "WEB_PORT": str(free_port()),
            "DB_PORT": str(free_port()),
        }

    def make(self, *args):
        return make(self.project, *args, *RELEASE_ARGS, extra_env=self.env)

    def down(self):
        run(
            ["docker", "compose", "--profile", "full", "down", "--volumes"],
            cwd=self.project,
        )


@pytest.fixture(scope="module")
def stack(answers_set, tmp_path_factory):
    """One render per answer set, built and started once by make up, shared by the tests below."""
    targets = IMAGE_TARGETS[answers_set]
    project = render_project(
        tmp_path_factory.mktemp(answers_set) / "project", answers_set=answers_set
    )
    git(project, "init", "-b", "dev")
    setup = make(project, "setup")
    assert setup.returncode == 0, setup.stdout + setup.stderr
    found = Stack(project, targets)
    remove_images(targets)
    try:
        up = found.make("up")
        assert up.returncode == 0, up.stdout + up.stderr
        yield found
    finally:
        found.down()
        remove_images(targets)


@pytest.mark.integration
@pytest.mark.parametrize("answers_set", sorted(IMAGE_TARGETS), scope="module")
def test_images_build(stack):
    for target in stack.targets:
        label = docker_ok(
            "image",
            "inspect",
            "--format",
            '{{ index .Config.Labels "org.opencontainers.image.revision" }} {{ .Config.User }}',
            f"demo-shop-{target}:local",
        )
        assert label.split() == [GIT_SHA, "node"], (target, label)


@pytest.mark.integration
@pytest.mark.parametrize("answers_set", sorted(IMAGE_TARGETS), scope="module")
def test_images_pass_smoke(stack):
    smoke = stack.make("smoke")
    assert smoke.returncode == 0, smoke.stdout + smoke.stderr
    for target in stack.targets:
        assert f"smoke demo-shop-{target}:local: ok" in smoke.stdout, smoke.stdout


@pytest.mark.integration
@pytest.mark.parametrize("answers_set", ["full"], scope="module")
def test_scan_passes_on_the_built_images(stack):
    scan = stack.make("scan")
    assert scan.returncode == 0, scan.stdout + scan.stderr


@pytest.mark.integration
@pytest.mark.parametrize("answers_set", sorted(IMAGE_TARGETS), scope="module")
def test_images_hold_no_env_git_claude_or_docs(stack):
    for target in stack.targets:
        image = f"demo-shop-{target}:local"
        assert shell_in(image, FIND_LEAKS) == "", target
        assert "pnpm-workspace.yaml" in shell_in(image, "ls -A /app"), target


@pytest.mark.integration
@pytest.mark.parametrize("answers_set", WEB_SETS, scope="module")
def test_web_image_keeps_maps_private(stack):
    image = "demo-shop-web:local"
    web = "/app/apps/web"
    maps = shell_in(image, f"cd {web}/.sourcemaps && find . -name '*.js.map'")
    assert maps, "the web image has no private source maps"
    served = f"find {web}/.next/static -name '*.map'; [ ! -d {web}/public ] || find {web}/public -name '*.map'"
    assert shell_in(image, served) == ""
    chunks = shell_in(image, f"cd {web}/.next/static && find . -name '*.js'")
    static = f"http://127.0.0.1:{stack.env['WEB_PORT']}/_next/static/"
    assert http_status(static + chunks.splitlines()[0].removeprefix("./")) == 200
    assert http_status(static + maps.splitlines()[0].removeprefix("./")) == 404


def csp_connect_src(url):
    with urllib.request.urlopen(url, timeout=10) as response:
        csp = response.headers["Content-Security-Policy"]
    return next(d for d in csp.split(";") if d.strip().startswith("connect-src"))


@pytest.mark.integration
@pytest.mark.parametrize("answers_set", ["full"], scope="module")
def test_one_web_image_serves_two_api_urls(stack):
    for api_url in API_URLS:
        port = free_port()
        container = docker_ok(
            "run",
            "--detach",
            "--env-file",
            str(stack.project / ".env.example"),
            "--env",
            f"PUBLIC_API_URL={api_url}",
            "--publish",
            f"127.0.0.1:{port}:3000",
            "demo-shop-web:local",
        ).strip()
        try:
            wait_healthy(container)
            connect_src = csp_connect_src(f"http://127.0.0.1:{port}/")
            assert api_url in connect_src, connect_src
            other = API_URLS[1 - API_URLS.index(api_url)]
            assert other not in connect_src, connect_src
        finally:
            run(["docker", "rm", "--force", container])


@pytest.mark.integration
@pytest.mark.parametrize("answers_set", ["full"], scope="module")
def test_container_error_lines_keep_repo_relative_frames(stack):
    container = docker_ok(
        "run",
        "--detach",
        "--env-file",
        str(stack.project / ".env.example"),
        "--env",
        "APP_ENV=test",
        "demo-shop-api:local",
    ).strip()
    try:
        wait_healthy(container)
        url = "http://127.0.0.1:3000/__test/throw"
        status = docker_ok("exec", container, "node", "-e", FETCH, url)
        assert status == "500"
        lines = [
            json.loads(line)
            for line in run(["docker", "logs", container]).stdout.splitlines()
            if line.startswith("{")
        ]
        errors = [line for line in lines if "err" in line]
        assert errors, lines
        assert errors[0]["err"]["at"].startswith("apps/api/"), errors[0]
    finally:
        run(["docker", "rm", "--force", container])


@pytest.mark.integration
@pytest.mark.parametrize(
    ("fixture", "failures"),
    [
        (
            "bad-image",
            ['runs as root (user "")', "package managers found: /usr/local/bin/npm"],
        ),
        ("pnpm-image", ["package managers found: /usr/local/bin/pnpm"]),
    ],
)
def test_smoke_refuses_the_bad_test_image(render, fixture, failures):
    project = render(answers_set="web-only")
    image = f"demo-shop-{fixture}:test"
    docker_ok("build", "--tag", image, str(ROOT / "tests/fakes" / fixture))
    try:
        smoke = run(["node", "scripts/smoke-image.mjs", image], cwd=project)
    finally:
        run(["docker", "image", "rm", "--force", image])
    assert smoke.returncode == 1, smoke.stdout + smoke.stderr
    for failure in failures:
        assert f"smoke {image}: {failure}" in smoke.stderr, smoke.stderr


@pytest.mark.integration
@pytest.mark.parametrize("answers_set", ["full"], scope="module")
def test_up_fails_when_the_migrator_fails(stack):
    broken = stack.project / BROKEN_MIGRATION
    broken.write_text(
        "-- migrate:up\nSELECT missing_column FROM missing_table;\n\n-- migrate:down\n"
    )
    try:
        up = stack.make("up")
    finally:
        broken.unlink()
        restored = stack.make("up")
    assert up.returncode != 0, up.stdout + up.stderr
    assert "migrator" in up.stderr, up.stderr
    assert restored.returncode == 0, restored.stdout + restored.stderr
