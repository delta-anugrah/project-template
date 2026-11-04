import re
from urllib.parse import urlsplit

import pytest
import yaml
from conftest import make

HEADER = "# managed by project-template: change it upstream"
TARGETS = {
    "full": {"api", "web", "worker", "migrator"},
    "free": {"api", "web", "worker", "migrator"},
    "api-only": {"api", "migrator"},
    "web-only": {"web"},
    "worker-only": {"worker", "migrator"},
}
IMAGE_TARGETS = ("api", "web", "worker", "migrator")
BASE_IMAGE = re.compile(
    r"^ARG NODE_IMAGE=node:\d+\.\d+\.\d+-[a-z]+-slim@sha256:[0-9a-f]{64}$"
)
SECRET_ARG = re.compile(r"^ARG\s+\S*(TOKEN|SECRET|PASSWORD|KEY)\S*", re.IGNORECASE)
PACKAGE_MANAGER_RUN = re.compile(r"\b(npm|npx|pnpm|yarn|corepack)\b")
FROM = re.compile(r"^FROM\s+(\S+)\s+AS\s+(\S+)$", re.IGNORECASE)
NEVER_IN_IMAGE = (".env", ".env.local", ".env.example", ".git", ".claude", "docs")


def dockerfile(project):
    return (project / "Dockerfile").read_text()


def stages(text):
    """Map each stage name to (parent, instruction lines); a parent is another stage or the base image."""
    found, current = {}, None
    for line in logical_lines(text):
        match = FROM.match(line)
        if match:
            current = match.group(2)
            found[current] = (match.group(1), [])
        elif current:
            found[current][1].append(line)
    return found


def logical_lines(text):
    joined = re.sub(r"\\\n\s*", " ", text)
    return [
        line.strip()
        for line in joined.splitlines()
        if line.strip() and not line.startswith("#")
    ]


def chain(found, name):
    """The instruction lines a stage runs with, its ancestors' first."""
    lines = []
    while name in found:
        parent, own = found[name]
        lines = own + lines
        name = parent
    return lines


def roots_at_base(found, name):
    while name in found:
        name = found[name][0]
    return name == "${NODE_IMAGE}"


@pytest.mark.parametrize("answers_set", sorted(TARGETS))
def test_dockerfile_targets_match_components(render, answers_set):
    found = stages(dockerfile(render(answers_set=answers_set)))
    assert set(found) & set(IMAGE_TARGETS) == TARGETS[answers_set]


def test_dockerfile_is_template_owned(render):
    project = render(answers_set="full")
    owned = (project / ".template-owned").read_text().splitlines()
    for path in ("Dockerfile", ".dockerignore", "apps/worker/src/healthcheck.ts"):
        assert path in owned
        assert (
            (project / path)
            .read_text()
            .splitlines()[0]
            .endswith("managed by project-template: change it upstream")
        )
    codeowners = (project / ".github/CODEOWNERS").read_text().splitlines()
    assert any(line.startswith("/.dockerignore ") for line in codeowners)


def test_base_image_is_a_pinned_arg(render):
    lines = dockerfile(render(answers_set="full")).splitlines()
    args = [line for line in lines if line.startswith("ARG NODE_IMAGE")]
    assert len(args) == 1 and BASE_IMAGE.match(args[0]), args
    assert lines.index(args[0]) < min(
        i for i, line in enumerate(lines) if line.startswith("FROM")
    )
    found = stages("\n".join(lines))
    for parent, _ in found.values():
        assert parent == "${NODE_IMAGE}" or parent in found, parent


def test_dockerfile_uses_the_template_pins(render):
    project = render(answers_set="full")
    text = dockerfile(project)
    node = (project / ".nvmrc").read_text().strip()
    pnpm = (project / "package.json").read_text().split('"pnpm@')[1].split('"')[0]
    assert f"ARG NODE_IMAGE=node:{node}-trixie-slim@sha256:" in text
    assert f"ARG PNPM_VERSION={pnpm}" in text.splitlines()


@pytest.mark.parametrize("answers_set", ["full", "web-only"])
def test_no_corepack_and_frozen_prod_install(render, answers_set):
    text = dockerfile(render(answers_set=answers_set))
    assert "corepack" not in text
    found = stages(text)
    deps = found["deps"][1]
    assert "RUN npm install -g pnpm@${PNPM_VERSION}" in deps
    installs = [
        line
        for line in logical_lines(text)
        if re.search(r"pnpm (install|.*deploy)", line)
    ]
    assert installs
    for line in installs:
        assert "--frozen-lockfile" in line and "--ignore-scripts" in line, line
        assert "--mount=type=cache" in line, line
    deploys = [line for line in installs if " deploy " in line]
    assert all("--prod" in line for line in deploys)
    assert len(deploys) == len(TARGETS[answers_set] - {"web", "migrator"})


@pytest.mark.parametrize("answers_set", ["full", "api-only", "web-only", "worker-only"])
def test_runtime_stages_drop_package_managers(render, answers_set):
    found = stages(dockerfile(render(answers_set=answers_set)))
    for target in TARGETS[answers_set]:
        assert roots_at_base(found, target), target
        lines = chain(found, target)
        assert any(
            line.startswith("RUN rm -rf") and "/usr/local/lib/node_modules/npm" in line
            for line in lines
        ), target
        runs = [
            line
            for line in lines
            if line.startswith("RUN") and not line.startswith("RUN rm -rf")
        ]
        assert not any(PACKAGE_MANAGER_RUN.search(line) for line in runs), (
            target,
            runs,
        )
        assert any(line.startswith("ENV NODE_ENV=production ") for line in lines), (
            target
        )
        assert "WORKDIR /app" in lines, target


@pytest.mark.parametrize("answers_set", ["full", "api-only", "web-only", "worker-only"])
def test_every_runtime_stage_has_user_healthcheck_and_labels(render, answers_set):
    found = stages(dockerfile(render(answers_set=answers_set)))
    for target in TARGETS[answers_set]:
        lines = chain(found, target)
        users = [line for line in lines if line.startswith("USER ")]
        assert users and users[-1] == "USER node", target
        labels = " ".join(line for line in lines if line.startswith("LABEL "))
        for key in ("source", "revision", "version"):
            assert f"org.opencontainers.image.{key}=" in labels, (target, key)
        has_check = any(line.startswith("HEALTHCHECK ") for line in lines)
        assert has_check == (target != "migrator"), target
        assert any(line.startswith("CMD ") for line in found[target][1]), target


@pytest.mark.parametrize(
    ("target", "probe"),
    [("api", "/health`"), ("web", "/health`"), ("worker", '"dist/healthcheck.js"')],
)
def test_healthcheck_probes_each_app(render, target, probe):
    found = stages(dockerfile(render(answers_set="full")))
    checks = [line for line in found[target][1] if line.startswith("HEALTHCHECK ")]
    assert len(checks) == 1 and probe in checks[0], checks


def test_deps_install_from_every_workspace_manifest(render):
    found = stages(dockerfile(render(answers_set="full")))
    deps = found["deps"][1]
    assert "COPY --from=manifests /app ./" in deps
    assert not any(line.startswith("COPY ") and "package.json" in line for line in deps)
    pruned = " ".join(found["manifests"][1])
    for kept in ("package.json", "pnpm-lock.yaml", "pnpm-workspace.yaml"):
        assert f"! -name {kept}" in pruned
    assert "COPY . ." in found["manifests"][1] and "-delete" in pruned


def test_web_image_can_write_the_next_cache(render):
    web = stages(dockerfile(render(answers_set="web-only")))["web"][1]
    cache = "/app/apps/web/.next/cache"
    assert f"RUN mkdir -p {cache} && chown node:node {cache}" in web
    assert web.index("USER root") < web.index("USER node")


@pytest.mark.parametrize("target", ["api", "worker"])
def test_node_apps_start_with_source_maps(render, target):
    found = stages(dockerfile(render(answers_set="full")))
    assert 'CMD ["node", "--enable-source-maps", "dist/main.js"]' in found[target][1]


def test_images_keep_the_workspace_marker(render):
    found = stages(dockerfile(render(answers_set="full")))
    for target in IMAGE_TARGETS:
        assert any("pnpm-workspace.yaml" in line for line in chain(found, target)), (
            target
        )


def test_web_image_keeps_source_maps_private(render):
    project = render(answers_set="web-only")
    web = stages(dockerfile(project))["web"][1]
    maps = [line for line in web if ".sourcemaps" in line]
    assert maps and all(
        "/public" not in line and ".next/static" not in line.split()[-1]
        for line in maps
    )
    config = (project / "apps/web/next.config.ts").read_text()
    assert 'output: "standalone"' in config and "outputFileTracingRoot" in config


@pytest.mark.parametrize("answers_set", ["full", "web-only"])
def test_no_secret_build_args(render, answers_set):
    for line in logical_lines(dockerfile(render(answers_set=answers_set))):
        assert not SECRET_ARG.match(line), line


@pytest.mark.parametrize("answers_set", ["full", "web-only"])
def test_dockerignore_is_an_allowlist(render, answers_set):
    lines = logical_lines(
        (render(answers_set=answers_set) / ".dockerignore").read_text()
    )
    assert lines[0] == "*"
    allowed = [line[1:] for line in lines if line.startswith("!")]
    assert allowed
    last_allow = max(i for i, line in enumerate(lines) if line.startswith("!"))
    assert lines.index("**/.env*") > last_allow
    for path in NEVER_IN_IMAGE:
        for rule in allowed:
            top = rule.lstrip("/").split("/")[0]
            assert not re.fullmatch(top.replace(".", r"\.").replace("*", ".*"), path), (
                rule,
                path,
            )


@pytest.mark.parametrize(("answers_set", "boss"), [("full", True), ("api-only", False)])
def test_migrator_runs_boss_migrate_with_worker(render, answers_set, boss):
    migrator = stages(dockerfile(render(answers_set=answers_set)))["migrator"][1]
    cmd = next(line for line in migrator if line.startswith("CMD "))
    assert "dbmate" in cmd and " up" in cmd
    assert ("scripts/boss-migrate.mjs" in cmd) == boss
    if boss:
        assert cmd.index(" up") < cmd.index("boss-migrate.mjs")
    assert any("db/migrations" in line for line in migrator)


@pytest.mark.parametrize("answers_set", sorted(TARGETS))
def test_make_build_tags_every_target(render, answers_set):
    project = render(answers_set=answers_set)
    out = make(project, "-n", "build", "APP_VERSION=1.2.3", "GIT_SHA=abc123").stdout
    builds = [line for line in out.splitlines() if line.startswith("docker build")]
    assert len(builds) == len(TARGETS[answers_set]), out
    for target in TARGETS[answers_set]:
        line = next(b for b in builds if f"--target {target} " in b)
        assert f"--tag demo-shop-{target}:local" in line
        assert (
            "--build-arg APP_VERSION=1.2.3" in line
            and "--build-arg GIT_SHA=abc123" in line
        )
    printer = project / "print.mk"
    printer.write_text("print-targets:\n\t@echo $(IMAGE_TARGETS)\n")
    listed = make(project, "-f", "Makefile", "-f", "print.mk", "print-targets")
    assert set(listed.stdout.split()) == TARGETS[answers_set]


def test_make_build_defaults_git_sha_to_head(render):
    project = render(answers_set="web-only")
    out = make(project, "-n", "build").stdout
    assert "git rev-parse --verify -q HEAD" in (project / "make/docker.mk").read_text()
    # the render is not a git repo yet, so the sha falls back to one word
    assert "--build-arg GIT_SHA=unknown " in out + " "


@pytest.mark.parametrize(
    ("answers_set", "api_url", "proxy"),
    [("full", True, True), ("web-only", False, True), ("worker-only", False, False)],
)
def test_docs_name_the_image_settings(render, answers_set, api_url, proxy):
    project = render(answers_set=answers_set)
    readme = (project / "README.md").read_text()
    claude = (project / "CLAUDE.md").read_text()
    for text in (readme, claude):
        assert "NEXT_PUBLIC_API_URL" not in text
        assert ("reads `PUBLIC_API_URL` at runtime" in text) == api_url
        assert ("set `TRUST_PROXY` to the number of proxies" in text) == proxy
    if "worker" in answers_set or answers_set == "full":
        assert (
            "`apps/worker/src/healthcheck.ts`" in readme
            and "`apps/worker/src/healthcheck.ts`" in claude
        )
        assert "`apps/worker/src/runtime/heartbeat.ts`" in readme
    if answers_set != "worker-only":
        assert (
            "`apps/web/src/app/health/**`" in readme
            and "`apps/web/src/app/health/**`" in claude
        )


def compose(project):
    return yaml.safe_load((project / "compose.yml").read_text())


def app_services(found):
    return {
        name: service
        for name, service in found["services"].items()
        if service.get("profiles") == ["full"]
    }


DB_HOST_URLS = {
    "DATABASE_URL": "postgres://app:change-me@postgres:5432/demo-shop?sslmode=disable",
    "MIGRATOR_DATABASE_URL": "postgres://migrator:change-me@postgres:5432/demo-shop?sslmode=disable",
}


@pytest.mark.parametrize("answers_set", sorted(TARGETS))
def test_compose_full_profile_runs_every_image(render, answers_set):
    found = compose(render(answers_set=answers_set))
    services = app_services(found)
    assert set(services) == TARGETS[answers_set]
    for target, service in services.items():
        assert service["image"] == f"demo-shop-{target}:local"
        assert service["build"]["context"] == "."
        assert service["build"]["target"] == target
        assert service["build"]["args"] == {
            "APP_VERSION": "${APP_VERSION:-0.0.0}",
            "GIT_SHA": "${GIT_SHA:-unknown}",
        }
        assert service["env_file"] == [
            {"path": ".env.example"},
            {"path": ".env", "required": False},
        ]
        env = service["environment"]
        assert env["APP_VERSION"] == "${APP_VERSION:-0.0.0}"
        assert env["GIT_SHA"] == "${GIT_SHA:-unknown}"
        assert "APP_ENV" not in env
        assert (env.get("LISTEN_HOST") == "0.0.0.0") == (target == "api")


def test_web_image_has_no_api_url_build_arg(render):
    project = render(answers_set="full")
    for path in project.rglob("*"):
        if (
            path.is_file()
            and "node_modules" not in path.parts
            and ".git" not in path.parts
        ):
            assert "NEXT_PUBLIC_API_URL" not in path.read_text(errors="ignore"), path
    args = [line for line in dockerfile(project).splitlines() if line.startswith("ARG")]
    assert not [line for line in args if "API_URL" in line], args
    assert "API_URL" not in (project / "make/docker.mk").read_text()


@pytest.mark.parametrize("answers_set", sorted(TARGETS))
def test_compose_ports_bind_localhost(render, answers_set):
    ports = [
        port
        for service in compose(render(answers_set=answers_set))["services"].values()
        for port in service.get("ports", [])
    ]
    assert ports
    for port in ports:
        assert str(port).startswith("127.0.0.1:"), port


@pytest.mark.parametrize("answers_set", ["full", "worker-only"])
def test_compose_database_urls_match_env_example(render, answers_set):
    project = render(answers_set=answers_set)
    env = dict(
        line.split("=", 1)
        for line in (project / ".env.example").read_text().splitlines()
        if line and not line.startswith("#")
    )
    services = app_services(compose(project))
    for key in DB_HOST_URLS:
        local = urlsplit(env[key])
        container = urlsplit(services["migrator"]["environment"][key])
        assert container.hostname == "postgres" and local.hostname == "localhost"
        for part in ("username", "password", "path", "query"):
            assert getattr(container, part) == getattr(local, part), (key, part)


def test_compose_full_profile_binds_localhost(render):
    found = compose(render(answers_set="full"))
    services = app_services(found)
    assert "profiles" not in found["services"]["postgres"]
    assert services["api"]["ports"] == ["127.0.0.1:${API_PORT:-3000}:3000"]
    assert services["api"]["environment"]["API_PORT"] == "3000"
    assert services["web"]["ports"] == ["127.0.0.1:${WEB_PORT:-3001}:3000"]
    assert "ports" not in services["worker"] and "ports" not in services["migrator"]
    for target in ("migrator", "api", "worker"):
        env = services[target]["environment"]
        for key, url in DB_HOST_URLS.items():
            assert env[key] == url, (target, key)
    assert "DATABASE_URL" not in services["web"]["environment"]
    assert services["migrator"]["depends_on"] == {
        "postgres": {"condition": "service_healthy"}
    }
    for target in ("api", "worker"):
        assert services[target]["depends_on"] == {
            "migrator": {"condition": "service_completed_successfully"}
        }


def test_compose_renders_in_web_only_without_postgres(render):
    project = render(answers_set="web-only")
    text = (project / "compose.yml").read_text()
    assert text.startswith(HEADER)
    found = yaml.safe_load(text)
    assert set(found["services"]) == {"web"}
    assert "volumes" not in found
    assert "DATABASE_URL" not in text and "depends_on" not in text


@pytest.mark.parametrize("answers_set", ["full", "web-only"])
def test_make_up_builds_then_starts_the_full_profile(render, answers_set):
    project = render(answers_set=answers_set)
    out = make(project, "-n", "up", "APP_VERSION=1.2.3", "GIT_SHA=abc1234").stdout
    lines = out.splitlines()
    builds = [i for i, line in enumerate(lines) if line.startswith("docker build")]
    ups = [i for i, line in enumerate(lines) if "docker compose" in line]
    assert len(builds) == len(TARGETS[answers_set]) and len(ups) == 1, out
    assert max(builds) < ups[0]
    up = lines[ups[0]]
    assert up.endswith("docker compose --profile full up --detach --wait")
    assert "APP_VERSION=1.2.3" in up and "GIT_SHA=abc1234" in up
    down = make(project, "-n", "down").stdout.strip()
    assert down.endswith("docker compose --profile full down")


MAILPIT_IMAGE = re.compile(r"^axllent/mailpit:v\d+\.\d+\.\d+@sha256:[0-9a-f]{64}$")


def test_compose_runs_mailpit_on_loopback_with_better_auth(render):
    found = compose(render(answers_set="full"))
    mailpit = found["services"]["mailpit"]
    assert MAILPIT_IMAGE.match(mailpit["image"]), mailpit["image"]
    assert mailpit["ports"] == [
        "127.0.0.1:${MAIL_PORT:-1025}:1025",
        "127.0.0.1:${MAIL_UI_PORT:-8025}:8025",
    ]
    assert "profiles" not in mailpit
    assert "readyz" in " ".join(mailpit["healthcheck"]["test"])
    api = app_services(found)["api"]["environment"]
    assert api["SMTP_URL"] == "smtp://mailpit:1025"


def test_compose_has_no_mailpit_without_better_auth(render):
    text = (render(answers_set="api-only") / "compose.yml").read_text()
    assert "mailpit" not in text.lower() and "SMTP_URL" not in text


def test_make_db_up_starts_postgres_and_mailpit_with_better_auth(render):
    out = make(render(answers_set="full"), "-n", "db-up").stdout.strip()
    assert out == "docker compose up --detach --wait postgres mailpit"


def test_make_db_up_starts_only_postgres_without_better_auth(render):
    out = make(render(answers_set="api-only"), "-n", "db-up").stdout.strip()
    assert out == "docker compose up --detach --wait postgres"


@pytest.mark.parametrize("answers_set", ["full", "web-only", "worker-only"])
def test_make_smoke_checks_every_target(render, answers_set):
    project = render(answers_set=answers_set)
    out = make(project, "-n", "smoke", "APP_VERSION=1.2.3", "GIT_SHA=abc1234").stdout
    steps = [step.strip() for step in out.replace("\\\n", " ").split(";")]
    smokes = [step for step in steps if "scripts/smoke-image.mjs" in step]
    assert len(smokes) == len(TARGETS[answers_set]), out
    assert all(step.endswith("|| status=1") for step in smokes), smokes
    assert not any(line.startswith("docker build") for line in out.splitlines())
    assert steps[-2:] == ["docker compose --profile full stop", "exit $status"], steps
    for target in TARGETS[answers_set]:
        line = next(s for s in smokes if f" demo-shop-{target}:local " in s)
        assert f"--service {target}" in line
        assert "--app-version 1.2.3 --git-sha abc1234" in line
        has_url = "--health-url http://127.0.0.1:3000/health" in line
        assert has_url == (target in ("api", "web")), line


@pytest.mark.parametrize(("answers_set", "db"), [("full", True), ("web-only", False)])
def test_docs_name_make_up_and_smoke(render, answers_set, db):
    project = render(answers_set=answers_set)
    readme = (project / "README.md").read_text()
    assert "`make up` builds the images" in readme and "`make smoke` checks" in readme
    assert ("a failed migration stops `make up`" in readme) == db
    assert "`make up`, `make down`, `make smoke`" in (project / "CLAUDE.md").read_text()
    standard = (project / "docs/CODING-STANDARD.md").read_text()
    prod4 = next(line for line in standard.splitlines() if line.startswith("| PROD-4"))
    assert "`make smoke`" in prod4
    assert ("The `migrator` image has no `HEALTHCHECK`" in readme) == db
    assert "apps/web/src/platform/health.test.ts" in prod4


def test_docs_name_the_bind_host_and_the_make_up_release(render):
    project = render(answers_set="full")
    readme = (project / "README.md").read_text()
    assert "sets `LISTEN_HOST` to 0.0.0.0" in readme
    assert "sets `HOSTNAME` to 0.0.0.0" in readme
    assert "`0.0.0+unknown`" in readme and "Use `make up`" in readme
    assert "`LISTEN_HOST`" in (project / "docs/api.md").read_text()


def test_docs_name_the_ci_gates_and_the_renovate_app(render):
    project = render(answers_set="full")
    readme = (project / "README.md").read_text()
    for fact in ("RENOVATE_APP_ID", "RENOVATE_APP_PRIVATE_KEY", "`make audit`"):
        assert fact in readme, fact
    assert "`make secrets-scan RANGE=<a>..<b>`" in readme
    assert "`make check-renovate`" in readme
    contributing = (project / "CONTRIBUTING.md").read_text()
    assert "secrets with gitleaks (`make secrets-scan`)" in contributing
    assert ".github/workflows/ghcr-cleanup.yml" in contributing
    assert (
        "pulls the renovate, osv-scanner, actionlint and zizmor images" in contributing
    )
