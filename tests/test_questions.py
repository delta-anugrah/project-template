import pytest
import yaml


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
