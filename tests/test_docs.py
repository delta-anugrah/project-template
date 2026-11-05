import re

import pytest
from conftest import run

RULE_IDS = (
    [f"SEC-{i}" for i in range(1, 10)]
    + [f"PROD-{i}" for i in range(1, 6)]
    + [f"DATA-{i}" for i in range(1, 10)]
    + [f"SCALE-{i}" for i in range(1, 5)]
    + ["EFF-1", "EFF-2"]
    + [f"MAINT-{i}" for i in range(1, 11)]
    + ["GIT-1", "GIT-2"]
)


def test_coding_standard_lists_all_rule_ids(render):
    text = (render(answers_set="full") / "docs/CODING-STANDARD.md").read_text()
    for rule_id in RULE_IDS:
        assert f"| {rule_id} |" in text


def test_coding_standard_has_no_plan_three_markers(render):
    text = (render(answers_set="full") / "docs/CODING-STANDARD.md").read_text()
    assert "planned: plan 3" not in text
    assert "`make db-check` in CI" in text
    assert "packages/core/src/outbox/outbox.int.test.ts" in text


def test_web_only_coding_standard_has_no_plan_three_markers(render):
    text = (render(answers_set="web-only") / "docs/CODING-STANDARD.md").read_text()
    assert "planned: plan 3" not in text
    assert "jobs and the outbox relay (with worker)" in text
    assert "outbox.int.test.ts" not in text
    assert "`file_guard` denies edits to committed migrations (every render)" in text
    assert "statement_timeout" not in text


def test_coding_standard_names_db_timeouts_and_dev_session_envs(render):
    project = render(answers_set="full")
    text = (project / "docs/CODING-STANDARD.md").read_text()
    assert "15 s `statement_timeout`" in text
    assert "dev sessions outside `local` and `test`" in text
    api = (project / "docs/api.md").read_text()
    assert "staging and prod never trust these headers" in api
    assert "`statementTimeoutMs`" in (project / "db/README.md").read_text()


def standard_row(project, rule_id):
    text = (project / "docs/CODING-STANDARD.md").read_text()
    return next(line for line in text.splitlines() if line.startswith(f"| {rule_id} |"))


def test_coding_standard_lists_data_9(render):
    project = render(answers_set="full")
    row = standard_row(project, "DATA-9")
    for needle in (
        "`deleted_at`",
        "`notDeleted`",
        "`packages/core/src/db/soft-delete.int.test.ts`",
        "`information_schema`",
        "table-wide `UPDATE`",
        "WHERE deleted_at IS NULL",
        "Better Auth's tables",
    ):
        assert needle in row, needle
    assert "Better Auth" not in standard_row(render(answers_set="api-only"), "DATA-9")
    assert "audit-events.int.test.ts" in standard_row(project, "DATA-8")
    assert "DATA-9" in (project / "docs/REVIEW-CHECKLIST.md").read_text()
    assert "DATA-9" in (project / ".claude/agents/db-reviewer.md").read_text()
    api_only = render(answers_set="api-only")
    assert "soft-delete.int.test.ts" in standard_row(api_only, "DATA-9")
    assert "audit-events" not in standard_row(api_only, "DATA-8")
    web_only = standard_row(render(answers_set="web-only"), "DATA-9")
    assert "soft-delete.int.test.ts" not in web_only


def test_coding_standard_records_the_better_auth_prod_1_exception(render):
    full = standard_row(render(answers_set="full"), "PROD-1")
    assert "Better Auth's own 4xx bodies" in full
    assert "apps/api/src/auth/auth.routes.ts" in full
    none = standard_row(render(answers_set="api-only"), "PROD-1")
    assert "Better Auth" not in none and none.rstrip().endswith("| None |")


def test_api_docs_describe_better_auth_only_when_chosen(render):
    full = (render(answers_set="full") / "docs/api.md").read_text()
    for needle in (
        "## Login with Better Auth",
        "### Roles and permissions",
        "`ROLE_PERMISSIONS`",
        "422 `USER_ALREADY_EXISTS_USE_ANOTHER_EMAIL`",
        "shares its id by hand",
        "`RESET_PASSWORD_DISABLED`",
        "https://www.better-auth.com/docs",
        "SSO, passkeys and 2FA",
        "plain-text body",
        "Better Auth's 4xx bodies",
        "never come from the client",
        "`AUTH_COOKIE_DOMAIN`",
        "betterAuthSessionResolver",
    ):
        assert needle in full, needle
    for needle in (
        "`notDeleted`",
        "`softDeleteValues(clock, userId)`",
        "partial unique index",
    ):
        assert needle in full, needle
    none = (render(answers_set="api-only") / "docs/api.md").read_text()
    assert "Better Auth" not in none
    assert "## Login with Better Auth" not in none
    assert "## Soft delete (DATA-9)" in none


def test_other_docs_describe_better_auth_only_when_chosen(render):
    full = render(answers_set="full")
    none = render(answers_set="api-only")
    security = (full / "docs/security.md").read_text()
    for needle in (
        "## Login (Better Auth)",
        "`AUTH_SECRET`",
        "the worker too",
        "`USER_ALREADY_EXISTS_USE_ANOTHER_EMAIL`",
    ):
        assert needle in security, needle
    assert "MIT-0" not in security and "AUTH_GOOGLE" not in security
    assert "## Login (Better Auth)" not in (none / "docs/security.md").read_text()
    readme = (full / "README.md").read_text()
    assert "http://localhost:3001/sign-up" in readme
    assert "8025" not in readme and "Mailpit" not in readme
    assert "### Login" not in (none / "README.md").read_text()
    claude = "permissions come from `apps/api/src/auth/roles.ts`, never from the client"
    assert claude in (full / "CLAUDE.md").read_text()
    assert "roles.ts" not in (none / "CLAUDE.md").read_text()
    docs_map = (full / "docs/DOCS-MAP.md").read_text()
    assert "packages/core/src/mail" not in docs_map
    for area in ("apps/api/src/auth/**",):
        row = re.search(
            rf"^\| `{re.escape(area)}`\s+\|(?P<docs>.*)\|$", docs_map, re.MULTILINE
        )
        assert row, area
        assert "`docs/api.md`" in row.group("docs") or "`README.md`" in row.group(
            "docs"
        )
    assert "apps/api/src/auth/**" not in (none / "docs/DOCS-MAP.md").read_text()
    assert "soft-delete.ts" in (none / "docs/DOCS-MAP.md").read_text()
    db_readme = (full / "db/README.md").read_text()
    assert "## Soft delete" in db_readme and "## Auth schema" in db_readme
    assert "## Auth schema" not in (none / "db/README.md").read_text()
    assert "## Soft delete" in (none / "db/README.md").read_text()


def test_codeowners_lists_maintainers(render):
    path = render(answers_set="full") / ".github/CODEOWNERS"
    assert path.read_text().splitlines()[0] == "* @alice @bob"
    assert "/.mcp.json @alice @bob" in path.read_text().splitlines()


def test_pr_template_has_verification_table(render):
    path = render(answers_set="full") / ".github/pull_request_template.md"
    assert "| Command | Result |" in path.read_text()


def test_pr_template_sections_in_order(render):
    path = render(answers_set="full") / ".github/pull_request_template.md"
    headings = [
        line for line in path.read_text().splitlines() if line.startswith("## ")
    ]
    assert headings == [
        "## Summary",
        "## Changes",
        "## Verification",
        "## Risk & rollback",
        "## Checklist",
    ]


def test_generated_docs_have_no_broken_links(render):
    result = run(
        ["node", "scripts/check-doc-links.mjs"], cwd=render(answers_set="full")
    )
    assert result.returncode == 0, result.stdout + result.stderr


def test_web_only_docs_have_no_broken_links(render):
    project = render(answers_set="web-only")
    result = run(["node", "scripts/check-doc-links.mjs"], cwd=project)
    assert result.returncode == 0, result.stdout + result.stderr
    standard = (project / "docs/CODING-STANDARD.md").read_text()
    assert "packages/core/src/outbox" not in standard
    assert "core's outbox module (with postgres)" in standard


@pytest.mark.parametrize("answers_set", ["api-only", "worker-only", "free"])
def test_docs_of_every_answer_set_cite_only_rendered_paths(render, answers_set):
    result = run(
        ["node", "scripts/check-doc-links.mjs"], cwd=render(answers_set=answers_set)
    )
    assert result.returncode == 0, result.stdout + result.stderr


def test_generated_scripts_obey_comment_rule(render):
    project = render(answers_set="full")
    result = run(
        ["node", "scripts/check-comments.mjs", "scripts", ".claude/hooks"], cwd=project
    )
    assert result.returncode == 0, result.stdout + result.stderr
    assert "checked" in result.stdout and "checked 0 " not in result.stdout


def test_docs_map_has_plan_one_rows(render):
    project = render(answers_set="full")
    text = (project / "docs/DOCS-MAP.md").read_text()
    assert re.search(r"^\| `Makefile`\s+\|", text, re.MULTILINE)
    assert re.search(r"^\| `.github/workflows/\*\*`\s+\|", text, re.MULTILINE)


def test_docs_map_covers_supply_chain_files(render):
    text = (render(answers_set="full") / "docs/DOCS-MAP.md").read_text()
    for area in (
        "Dockerfile",
        ".dockerignore",
        "make/supply-chain.mk",
        "pnpm-workspace.yaml",
        ".github/workflows/**",
        "renovate.json",
        ".grype.yaml",
        "osv-scanner.toml",
    ):
        row = re.search(
            rf"^\| `{re.escape(area)}`\s+\|(?P<docs>.*)\|$", text, re.MULTILINE
        )
        assert row, area
        assert "docs/security.md" in row.group("docs"), area


def test_readme_documents_the_release_commands(render):
    text = (render(answers_set="full") / "README.md").read_text()
    assert "## Release" in text
    for name in (
        "make deploy-staging",
        "make deploy-production",
        "make release-notes",
        "make changelog",
        "make template-update",
        "RENOVATE_APP_ID",
        "RENOVATE_APP_PRIVATE_KEY",
        "TEMPLATE_READ_TOKEN",
        "backmerge.yml",
        "The server deploy is not active yet (phase 2): no server was changed.",
        "main is not an ancestor of staging",
    ):
        assert name in text, name


def test_readme_release_section_names_hotfix_and_contents_permissions(render):
    text = (render(answers_set="full") / "README.md").read_text()
    section = text.split("## Release", 1)[1].split("\n## ", 1)[0]
    assert "hotfix" in section
    for permission in ("contents", "workflows", "pull-requests"):
        assert permission in section, permission


def test_contributing_documents_branch_flow_and_approvals(render):
    text = (render(answers_set="full") / "CONTRIBUTING.md").read_text()
    assert "dev` → `staging` → `main`" in text
    assert "make deploy-staging" in text
    assert "make deploy-production" in text
    assert "approval" in text


def test_security_flow_no_longer_says_next_release(render):
    text = (render(answers_set="full") / "docs/security.md").read_text()
    flow = text.split("## Flow", 1)[1].split("\n## ", 1)[0]
    assert "next template release" not in flow
    assert "5. Staging: `make deploy-staging`" in flow
    assert "6. Production: `make deploy-production`" in flow
    assert "arrives with the next" not in flow


def test_docs_map_has_release_rows(render):
    text = (render(answers_set="full") / "docs/DOCS-MAP.md").read_text()
    rows = {
        "make/release.mk": ("README.md", "CONTRIBUTING.md"),
        "cliff.toml": ("README.md",),
    }
    for area, docs in rows.items():
        row = re.search(
            rf"^\| `{re.escape(area)}`\s+\|(?P<docs>.*)\|$", text, re.MULTILINE
        )
        assert row, area
        for doc in docs:
            assert f"`{doc}`" in row.group("docs"), (area, doc)
