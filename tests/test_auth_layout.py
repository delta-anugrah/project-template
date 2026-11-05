import json
import re
import tomllib

import pytest
import yaml
from conftest import render_project, run
from test_core import AUTH_KEYS, WEB_AUTH_KEYS, env_example_keys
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


def test_web_gets_better_auth_only_with_api_and_better_auth(render):
    full = render(answers_set="full")
    web = package(full, "apps/web")["dependencies"]["better-auth"]
    assert EXACT.match(web)
    assert web == package(full, "apps/api")["dependencies"]["better-auth"]
    no_auth = package(render({"auth": "none"}, "full"), "apps/web")
    assert "better-auth" not in no_auth["dependencies"]


def test_web_only_has_no_better_auth(tmp_path):
    web = package(render_project(tmp_path / "p", answers_set="web-only"), "apps/web")
    assert "better-auth" not in web["dependencies"]


def test_core_gets_nodemailer_only_with_better_auth(tmp_path):
    core = package(render_project(tmp_path / "a", answers_set="full"), "packages/core")
    assert EXACT.match(core["dependencies"]["nodemailer"])
    assert list(core["dependencies"]) == sorted(core["dependencies"])
    none = package(
        render_project(tmp_path / "b", {"auth": "none"}, answers_set="full"),
        "packages/core",
    )
    assert "nodemailer" not in none["dependencies"]


def test_nodemailer_ships_its_own_types(render):
    core = package(render(answers_set="full"), "packages/core")
    assert "@types/nodemailer" not in core["devDependencies"]


def test_audit_accepts_nodemailers_mit_0_license_through_the_allowlist(render):
    project = render(answers_set="full")
    text = (project / "osv-scanner.toml").read_text()
    names = {o["name"] for o in tomllib.loads(text)["PackageOverrides"]}
    assert "nodemailer" not in names
    script = "import('./scripts/check-osv.mjs').then((m) => console.log(JSON.stringify(m.LICENSE_ALLOWLIST)))"
    allowed = json.loads(run(["node", "-e", script], cwd=project).stdout)
    assert "MIT-0" in allowed
    assert "- MIT-0\n" in (project / "docs/security.md").read_text()


def test_google_placeholder_key_is_named_once(render):
    load = (render(answers_set="full") / "packages/core/src/config/load.ts").read_text()
    assert (
        "[...new Set([...unsafeKeys(result.data), ...halfSetGoogleKeys(result.data)])]"
        in load
    )
    test = (
        render(answers_set="full") / "packages/core/src/config/config.test.ts"
    ).read_text()
    assert "a placeholder google key in prod is named once" in test


def covers(line, path):
    """True when a `.template-owned` line (an exact path or a `dir/**` glob) names path."""
    if line.startswith("!"):
        return False
    if line.endswith("/**"):
        return path.startswith(line[:-2])
    return line == path


def test_better_auth_files_are_template_owned(render):
    project = render(answers_set="full")
    owned = (project / ".template-owned").read_text().splitlines()
    templated = [
        *(f"{AUTH_DIR}/{name}" for name in TEMPLATE_OWNED_AUTH_FILES),
        "apps/api/src/testing/auth-test-kit.ts",
        *(
            str(p.relative_to(project))
            for p in (project / "packages/core/src/mail").iterdir()
        ),
        *(
            str(p.relative_to(project))
            for p in (project / "apps/web/src/platform/auth").iterdir()
        ),
    ]
    assert len(templated) > len(TEMPLATE_OWNED_AUTH_FILES) + 5
    for path in templated:
        assert any(covers(line, path) for line in owned), path
        assert (project / path).read_text().startswith(TEMPLATE_HEADER), path
    for path in (f"{AUTH_DIR}/roles.ts", f"{AUTH_DIR}/better-auth.test.ts"):
        assert not any(covers(line, path) for line in owned), path
    for page in (project / "apps/web/src/app").glob("(auth)/**/*.tsx"):
        path = str(page.relative_to(project))
        assert not any(covers(line, path) for line in owned), path
    for migration in (project / "db/migrations").iterdir():
        path = str(migration.relative_to(project))
        assert not any(covers(line, path) for line in owned), path


def test_env_example_lists_auth_keys(render):
    project = render(answers_set="full")
    full = (project / ".env.example").read_text()
    assert env_example_keys(project) >= AUTH_KEYS | WEB_AUTH_KEYS
    assert "AUTH_SECRET=change-me-change-me-change-me-32\n" in full
    assert "AUTH_BASE_URL=http://localhost:3000\n" in full
    assert "SMTP_URL=smtp://127.0.0.1:1025\n" in full
    assert "MAIL_FROM=no-reply@demo-shop.local\n" in full
    none = env_example_keys(render(answers_set="api-only"))
    assert not none & (AUTH_KEYS | WEB_AUTH_KEYS)


def test_google_enabled_key_needs_web_api_and_better_auth(render):
    api = render({**QUICK, "components": ["api"], "auth": "better-auth"})
    keys = env_example_keys(api)
    assert AUTH_KEYS <= keys and not keys & WEB_AUTH_KEYS
    schema = (api / "packages/core/src/config/schema.ts").read_text()
    assert "AUTH_GOOGLE_ENABLED" not in schema
    full = (
        render(answers_set="full") / "packages/core/src/config/schema.ts"
    ).read_text()
    assert "authSchema" in full and "AUTH_GOOGLE_ENABLED" in full


def test_auth_config_keys_render_only_with_better_auth(render):
    none = render(answers_set="api-only") / "packages/core/src/config"
    assert "authSchema" not in (none / "schema.ts").read_text()
    assert "AUTH_SECRET" not in (none / "load.ts").read_text()
    load = (render(answers_set="full") / "packages/core/src/config/load.ts").read_text()
    assert "AUTH_GOOGLE_CLIENT_ID" in load and "AUTH_GOOGLE_CLIENT_SECRET" in load


def test_openapi_document_builds_with_an_unused_auth_secret(render):
    path = "apps/api/src/openapi-document.ts"
    assert "AUTH_SECRET" in (render(answers_set="full") / path).read_text()
    assert "AUTH_SECRET" not in (render(answers_set="api-only") / path).read_text()


MAIL_FILES = ("mailer.ts", "mailer.test.ts", "mailer.int.test.ts")
MAIL_EXPORTS = ("createMailer", "type { Mailer", "MailMessage")


def test_core_mailer_ships_only_with_better_auth(render):
    full = render(answers_set="full") / "packages/core/src"
    for name in MAIL_FILES:
        text = (full / "mail" / name).read_text()
        assert text.startswith("// managed by project-template: change it upstream")
    index = (full / "index.ts").read_text()
    for export in MAIL_EXPORTS:
        assert export in index, export
    none = render(answers_set="api-only") / "packages/core/src"
    assert not (none / "mail").exists()
    assert "createMailer" not in (none / "index.ts").read_text()


def test_mailer_failure_code_is_in_core_for_every_answer(render):
    for answers_set in ("full", "api-only", "web-only"):
        core = render(answers_set=answers_set) / "packages/core/src/errors"
        assert "MAIL_FAILED: 502" in (core / "codes.ts").read_text(), answers_set
        mapper = (core / "mapper.ts").read_text()
        assert 'MAIL_FAILED: "The email could not be sent."' in mapper, answers_set


TEMPLATE_HEADER = "// managed by project-template: change it upstream"
TEMPLATE_OWNED_AUTH_FILES = (
    "better-auth.ts",
    "auth-mail.ts",
    "auth-cli.ts",
    "auth.routes.ts",
    "better-auth-session.ts",
    "audit-events.ts",
    "audit-hooks.ts",
)
BETTER_AUTH_FILES = (
    *TEMPLATE_OWNED_AUTH_FILES,
    "roles.ts",
    "better-auth.test.ts",
    "auth-mail.test.ts",
    "audit-events.test.ts",
    "audit-hooks.test.ts",
    "auth.routes.int.test.ts",
    "email-password.int.test.ts",
    "better-auth-session.int.test.ts",
    "audit-events.int.test.ts",
)


def test_better_auth_instance_files_ship_only_with_better_auth(render):
    full = render(answers_set="full") / AUTH_DIR
    for name in BETTER_AUTH_FILES:
        assert (full / name).is_file(), name
    for name in TEMPLATE_OWNED_AUTH_FILES:
        assert (full / name).read_text().startswith(TEMPLATE_HEADER), name
    assert not (full / "roles.ts").read_text().startswith(TEMPLATE_HEADER)
    none = render(answers_set="api-only") / AUTH_DIR
    for name in BETTER_AUTH_FILES:
        assert not (none / name).exists(), name


def test_better_auth_reads_the_parsed_config_only(render):
    text = (render(answers_set="full") / AUTH_DIR / "better-auth.ts").read_text()
    assert "process.env" not in text
    assert "console." not in text
    assert "schemaName: AUTH_SCHEMA" in text and 'AUTH_SCHEMA = "auth"' in text
    assert 'ORG_PERSONAL_NAME = "Personal"' in text


def test_auth_bridge_is_wired_only_with_better_auth(render):
    full = render(answers_set="full") / "apps/api/src"
    app = (full / "app.ts").read_text()
    assert "auth?: Auth;" in app
    assert (
        "registerSecurity(app, config, { credentials: deps.auth !== undefined })" in app
    )
    assert "authRoutes(app, { auth: deps.auth, baseUrl: config.AUTH_BASE_URL })" in app
    bridge = (full / "auth/auth.routes.ts").read_text()
    assert 'headers.set("x-forwarded-for", request.ip)' in bridge
    assert "getSetCookie()" in bridge and "schema: { hide: true }" in bridge
    assert "await authRoutes(app" in app
    assert 'scope.addContentTypeParser("application/json"' in bridge
    helper = (full / "testing/test-app.ts").read_text()
    assert "sentMail: MailMessage[];" in helper and "createAuth(" in helper
    none = render(answers_set="api-only") / "apps/api/src"
    app = (none / "app.ts").read_text()
    assert "authRoutes" not in app and "await registerSecurity(app, config);" in app
    assert "sentMail" not in (none / "testing/test-app.ts").read_text()
    security = (none / "plugins/security.ts").read_text()
    assert "options: { credentials: boolean } = { credentials: false }" in security


def test_auth_test_kit_ships_only_with_better_auth(render):
    full = render(answers_set="full") / "apps/api/src/testing"
    kit = (full / "auth-test-kit.ts").read_text()
    assert kit.startswith(TEMPLATE_HEADER)
    assert "export function freshAddress()" in kit and "deleteUsers" in kit
    helper = (full / "test-app.ts").read_text()
    assert "mailer?: Mailer;" in helper and "logDestination?:" in helper
    none = render(answers_set="api-only") / "apps/api/src/testing"
    assert not (none / "auth-test-kit.ts").exists()
    assert "logDestination" not in (none / "test-app.ts").read_text()


def test_email_password_int_test_pins_the_review_focus_cases(render):
    name = "email-password.int.test.ts"
    text = (render(answers_set="full") / AUTH_DIR / name).read_text()
    for title in (
        "sign-up with a taken email looks like success",
        "reset for an unknown email looks like success",
        "reset revokes sessions and burns the token",
        "the sixth wrong password in a minute is 429",
        "mail failure does not fail sign-up",
        "sign-out with the client's empty body works",
    ):
        assert title in text, title


def test_session_resolver_int_test_pins_the_review_focus_cases(render):
    full = render(answers_set="full") / "apps/api/src"
    text = (full / "auth/better-auth-session.int.test.ts").read_text()
    for title in (
        "no cookie is anonymous",
        "a verified user gets the personal organization as tenant with owner permissions",
        "multi-role member gets the union",
        "removed member loses the tenant at once",
        "set-active to a foreign organization is refused",
        "a signed-out cookie is anonymous",
        "a user without an organization gets one at the next sign-in",
        "firstOf prefers dev headers then the cookie",
        "a member removed from a shared personal organization is not re-added at sign-in",
        "a squatted personal slug never makes the user a member of it",
        "racing sign-ins create one personal organization and one owner row",
    ):
        assert title in text, title
    idor = (full / "modules/orders/orders.idor.int.test.ts").read_text()
    assert "another tenant's order is 404 through a real session" in idor
    routes = (full / "auth/auth.routes.int.test.ts").read_text()
    assert "malformed json on an auth route is the core 400 envelope" in routes
    assert "an auth body over the size limit is 413" in routes
    assert "an empty json body on a non-auth route is still 400" in routes
    none = render(answers_set="api-only") / "apps/api/src"
    assert (
        "real session"
        not in (none / "modules/orders/orders.idor.int.test.ts").read_text()
    )


def test_member_lookup_is_parameterised_through_the_auth_schema(render):
    full = render(answers_set="full") / "apps/api/src/auth"
    resolver = (full / "better-auth-session.ts").read_text()
    assert "authTables(deps.db)" in resolver and "sql`" not in resolver
    assert '.where("organizationId", "=", tenantId)' in resolver
    assert "permissionsOf(member.role)" in resolver
    instance = (full / "better-auth.ts").read_text()
    assert "withSchema(AUTH_SCHEMA)" in instance
    assert 'conflict.column("slug").doNothing()' in instance
    assert (
        '.returning("id")' in instance
        and "if (created === undefined) return undefined;" in instance
    )
    assert '.where("slug", "=", slug)' not in instance


def test_main_picks_the_session_resolver_per_auth(render):
    full = (render(answers_set="full") / "apps/api/src/main.ts").read_text()
    assert "createMailer({ smtpUrl: config.SMTP_URL, from: config.MAIL_FROM })" in full
    assert (
        "createAuth({ config, db, mailer, logger, audit: createAuthAudit(db, logger) })"
        in full
    )
    assert "noAuthAudit" not in full
    assert "firstOf(devSessionResolver(), cookieSessions)" in full
    assert "sessions, auth });" in full
    assert "anonymous" not in full
    none = (render(answers_set="api-only") / "apps/api/src/main.ts").read_text()
    assert "config.AUTH_DEV_SESSIONS ? devSessionResolver() : anonymous" in none
    assert "createAuth" not in none and "firstOf" not in none
    assert none.startswith("import { createDatabase, createLogger, loadProcessConfig")


def test_auth_base_url_must_be_an_origin(render):
    core = render(answers_set="full") / "packages/core/src/config"
    assert "new URL(value).origin === value" in (core / "schema.ts").read_text()
    assert "auth base url must be an origin" in (core / "config.test.ts").read_text()


def test_better_auth_keeps_origin_checks_on_in_tests(render):
    text = (render(answers_set="full") / AUTH_DIR / "better-auth.ts").read_text()
    assert "disableOriginCheck: false," in text and "disableCSRFCheck: false," in text


def test_auth_schema_int_test_ships_only_with_better_auth(render):
    name = "better-auth.schema.int.test.ts"
    text = (render(answers_set="full") / AUTH_DIR / name).read_text()
    assert "auth schema matches the config" in text
    assert 'from "better-auth/db/migration"' in text
    assert not (render(answers_set="api-only") / AUTH_DIR / name).exists()


def test_auth_mail_subjects_are_the_fixed_copy(render):
    text = (render(answers_set="full") / AUTH_DIR / "auth-mail.ts").read_text()
    for subject in (
        '"Verify your email"',
        '"Reset your password"',
        "`You are invited to ${",
    ):
        assert subject in text, subject


def test_auth_cli_config_is_named_in_its_comment(render):
    text = (render(answers_set="full") / AUTH_DIR / "auth-cli.ts").read_text()
    assert "auth generate --config src/auth/auth-cli.ts" in text
    assert "export const auth = createAuth(" in text


def test_web_messages_cover_the_mail_failed_code(render):
    messages = render(answers_set="full") / "apps/web/messages"
    for locale in ("en", "id"):
        errors = json.loads((messages / f"{locale}.json").read_text())["errors"]
        assert errors["MAIL_FAILED"], locale


AUDIT_ACTIONS = (
    "auth.sign_up",
    "auth.sign_in",
    "auth.sign_in_failed",
    "auth.sign_out",
    "auth.email_verified",
    "auth.password_reset_requested",
    "auth.password_reset",
    "auth.member_role_changed",
    "auth.member_removed",
    "auth.member_added",
)


def test_auth_audit_events_are_the_decision_16_list(render):
    text = (render(answers_set="full") / AUTH_DIR / "audit-events.ts").read_text()
    for action in AUDIT_ACTIONS:
        assert f'| "{action}"' in text, action
    assert "withTransaction(db, (trx) => writeAudit(trx, event))" in text
    assert '"auth audit write failed"' in text
    assert "process.env" not in text and "console." not in text


def test_auth_audit_is_wired_into_better_auth(render):
    full = render(answers_set="full") / "apps/api/src"
    instance = (full / "auth/better-auth.ts").read_text()
    for needle in (
        "hooks: auditHooks({ audit, logger, scope }),",
        "organizationHooks: memberAuditHooks(scope),",
        "onPasswordReset:",
        "scope.run(() => auth.handler(request))",
        "signUpEvent(user.id, signUpVia(context))",
    ):
        assert needle in instance, needle
    assert "noAuthAudit" not in instance
    hooks = (full / "auth/audit-hooks.ts").read_text()
    for hook in (
        "afterAddMember",
        "afterAcceptInvitation",
        "afterRemoveMember",
        "afterUpdateMemberRole",
    ):
        assert hook in hooks, hook
    assert "createAuthAudit(db, logger)" in (full / "testing/test-app.ts").read_text()
    int_test = (full / "auth/audit-events.int.test.ts").read_text()
    for title in (
        "sign-up, verify, sign-in, wrong password, sign-out and reset each write one row",
        "a role change writes previous and new role with the tenant",
        "a failed audit write logs level error and never fails the auth request",
        "audit rows never hold an email, a password or a token",
    ):
        assert title in int_test, title
    unit = (full / "auth/audit-events.test.ts").read_text()
    for title in (
        "paths map to the decision 16 events",
        "an unknown path records nothing",
        "event data never holds an email, token or ip",
    ):
        assert title in unit, title


def test_auth_audit_ships_only_with_better_auth(render):
    none = render(answers_set="api-only") / "apps/api/src"
    for name in ("audit-events.ts", "audit-hooks.ts", "audit-events.int.test.ts"):
        assert not (none / "auth" / name).exists(), name
    assert "audit" not in (none / "testing/test-app.ts").read_text()
    assert "audit" not in (none / "main.ts").read_text()


def test_mail_failed_literal_is_checked_against_core_codes(render):
    text = (render(answers_set="full") / AUTH_DIR / "auth-mail.ts").read_text()
    assert 'const MAIL_FAILED = "MAIL_FAILED" satisfies ErrorCode;' in text
    assert "export function invitationSender(" in text
