import json
import re

import pytest
import yaml
from conftest import render_project
from test_questions import QUICK

EXACT = re.compile(r"^\d+\.\d+\.\d+$")
AUTH_DIR = "apps/api/src/auth"
TODAYS_AUTH_FILES = {
    "session.ts",
    "policy.ts",
    "permit.ts",
    "tenant.ts",
    "auth.test.ts",
}
BETTER_AUTH_PACKAGES = ("better-auth", "@better-auth/kysely-adapter", "auth")


def answers(project):
    return yaml.safe_load((project / ".copier-answers.yml").read_text())


def package(project, path):
    return json.loads((project / path / "package.json").read_text())


def test_auth_defaults_to_better_auth_with_api(render):
    project = render({**QUICK, "components": ["api"]})
    assert answers(project)["auth"] == "better-auth"


def test_auth_defaults_to_none_without_api(render):
    project = render(answers_set="web-only")
    assert answers(project)["auth"] == "none"


def test_better_auth_needs_api_and_postgres(render):
    with pytest.raises(Exception, match="Better Auth needs the api and postgres"):
        render(
            {"components": ["web"], "database": "none", "auth": "better-auth"},
            answers_set="full",
        )


def test_auth_none_renders_todays_api(render):
    project = render(answers_set="api-only")
    assert answers(project)["auth"] == "none"
    files = {p.name for p in (project / AUTH_DIR).iterdir()}
    assert files == TODAYS_AUTH_FILES
    for pkg in project.rglob("package.json"):
        assert "better-auth" not in pkg.read_text(), pkg
    assert "nodemailer" not in (project / "packages/core/package.json").read_text()
    assert "AUTH_SECRET" not in (project / ".env.example").read_text()


def test_better_auth_pins_are_exact_and_equal(render):
    project = render(answers_set="full")
    api = package(project, "apps/api")
    versions = {
        "better-auth": api["dependencies"]["better-auth"],
        "@better-auth/kysely-adapter": api["dependencies"][
            "@better-auth/kysely-adapter"
        ],
        "auth": api["devDependencies"]["auth"],
    }
    assert set(versions) == set(BETTER_AUTH_PACKAGES)
    for name, version in versions.items():
        assert EXACT.match(version), f"{name}@{version}"
    assert len(set(versions.values())) == 1


def test_web_gets_better_auth_only_with_api(render):
    full = package(render(answers_set="full"), "apps/web")
    assert EXACT.match(full["dependencies"]["better-auth"])


def test_web_only_has_no_better_auth(tmp_path):
    web = package(render_project(tmp_path / "p", answers_set="web-only"), "apps/web")
    assert "better-auth" not in web["dependencies"]


def test_core_gets_nodemailer_only_with_better_auth(tmp_path):
    core = package(render_project(tmp_path / "a", answers_set="full"), "packages/core")
    assert EXACT.match(core["dependencies"]["nodemailer"])
    assert EXACT.match(core["devDependencies"]["@types/nodemailer"])
    none = package(
        render_project(tmp_path / "b", {"auth": "none"}, answers_set="full"),
        "packages/core",
    )
    assert "nodemailer" not in none["dependencies"]
    assert "@types/nodemailer" not in none["devDependencies"]
