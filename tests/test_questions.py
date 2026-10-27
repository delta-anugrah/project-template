import pytest
import yaml
from conftest import ROOT


def answers(project):
    return yaml.safe_load((project / ".copier-answers.yml").read_text())


def test_full_answers_recorded(render):
    a = answers(render(answers_set="full"))
    assert a["components"] == ["web", "api", "worker"]
    assert a["github_plan"] == "team"


def test_slug_must_be_kebab_case(render):
    with pytest.raises(Exception, match="kebab-case"):
        render({"project_slug": "Demo Shop"}, answers_set="full")


def test_worker_requires_postgres(render):
    with pytest.raises(Exception, match="worker needs postgres"):
        render({"components": ["worker"], "database": "none"}, answers_set="full")


def test_api_requires_postgres(render):
    with pytest.raises(Exception, match="api needs postgres"):
        render({"components": ["api"], "database": "none"}, answers_set="full")


def test_components_cannot_be_empty(render):
    with pytest.raises(Exception, match="at least one component"):
        render({"components": []}, answers_set="full")


def test_invalid_domain_rejected(render):
    with pytest.raises(Exception, match="hostname"):
        render({"domain_staging": "not a domain"}, answers_set="full")


def test_default_locale_only_with_web(render):
    assert "default_locale" not in answers(render(answers_set="api-only"))


def test_template_owned_list_rendered(render):
    owned = (render(answers_set="full") / ".template-owned").read_text().splitlines()
    assert "packages/core/**" in owned and ".github/workflows/**" in owned


QUICK = {"project_name": "shop", "github_owner": "acme", "github_repo": "shop"}


def test_quick_defaults_for_web_on_free_plan(render):
    project = render({**QUICK, "components": ["web"], "github_plan": "free"})
    a = answers(project)
    assert a["database"] == "none"
    assert a["maintainers"] == "acme"
    assert a["required_approvals"] == 0
    assert a["deploy_target"] == "later"
    assert a["domain_staging"] == "" and a["domain_production"] == ""
    assert a["default_locale"] == "id"


def test_quick_defaults_for_api_on_team_plan(render):
    a = answers(render({**QUICK, "components": ["api"], "github_plan": "team"}))
    assert a["database"] == "postgres"
    assert a["required_approvals"] == 1


def test_empty_domains_and_later_render_clean(render):
    project = render({**QUICK, "components": ["web", "api"]})
    readme = (project / "README.md").read_text()
    assert "None" not in readme
    assert (project / ".github/CODEOWNERS").read_text().splitlines()[0] == "* @acme"


def test_slug_default_handles_repo_style_names(render):
    a = answers(render({**QUICK, "project_name": "Coba_Template.v2"}))
    assert a["project_slug"] == "coba-template-v2"


def test_question_wording():
    cfg = yaml.safe_load((ROOT / "copier.yml").read_text())
    assert cfg["components"]["help"].startswith("What are you building?")
    assert cfg["components"]["choices"] == {
        "web: website or UI people open": "web",
        "api: backend server that handles data": "api",
        "worker: background jobs (emails, scheduled tasks)": "worker",
    }
    assert cfg["required_approvals"]["help"].startswith(
        "Number of approvals a PR needs before merge (0 = none)"
    )
    assert cfg["deploy_target"]["choices"]["not decided yet"] == "later"
    for name, question in cfg.items():
        if (
            isinstance(question, dict)
            and "default" in question
            and question.get("when") is not False
        ):
            assert "Enter = " in question["help"], name
