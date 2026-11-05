import pytest
import yaml
from conftest import REMOVED_ANSWERS, ROOT


def answers(project):
    return yaml.safe_load((project / ".copier-answers.yml").read_text())


def test_full_answers_recorded(render):
    a = answers(render(answers_set="full"))
    assert a["components"] == ["web", "api", "worker"]
    assert a["maintainers"] == "alice,bob"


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


def test_removed_questions_are_gone():
    cfg = yaml.safe_load((ROOT / "copier.yml").read_text())
    assert set(REMOVED_ANSWERS).isdisjoint(cfg)
    assert {"maintainers", "image_targets"} <= set(cfg)


def test_rendered_project_never_names_a_removed_answer(render):
    project = render(answers_set="full")
    mentions = [
        str(path.relative_to(project))
        for path in sorted(project.rglob("*"))
        if path.is_file()
        and not path.is_symlink()
        and ".git" not in path.relative_to(project).parts
        and any(key in path.read_text(errors="ignore") for key in REMOVED_ANSWERS)
    ]
    assert mentions == []


def test_default_locale_only_with_web(render):
    assert "default_locale" not in answers(render(answers_set="api-only"))


def test_template_owned_list_rendered(render):
    owned = (render(answers_set="full") / ".template-owned").read_text().splitlines()
    assert "packages/core/**" in owned and ".github/workflows/**" in owned


QUICK = {"project_name": "shop", "github_owner": "acme", "github_repo": "shop"}


def test_quick_defaults_for_web(render):
    a = answers(render({**QUICK, "components": ["web"]}))
    assert a["database"] == "none"
    assert a["maintainers"] == "acme"
    assert a["default_locale"] == "id"
    assert a["auth"] == "none"


def test_quick_defaults_for_api(render):
    a = answers(render({**QUICK, "components": ["api"]}))
    assert a["database"] == "postgres"
    assert a["auth"] == "better-auth"


def test_quick_render_is_clean(render):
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
    for name, question in cfg.items():
        if (
            isinstance(question, dict)
            and "default" in question
            and question.get("when") is not False
        ):
            assert "Enter = " in question["help"], name
