import os
import re

import yaml
from conftest import ROOT, run

FAKES = ROOT / "tests" / "fakes"
SCRIPT = ROOT / "scripts" / "new-project.sh"
PRIVATE = {"FAKE_GH_VISIBILITY": "PRIVATE"}


def wrapper(tmp_path, stdin, **env):
    full_env = {
        **os.environ,
        "PATH": f"{FAKES}{os.pathsep}{os.environ['PATH']}",
        "NEW_PROJECT_SKIP_SETUP": "1",
        "FAKE_COPIER_LOG": str(tmp_path / "log"),
        **env,
    }
    return run(
        ["/bin/bash", str(SCRIPT), str(tmp_path / "dest")], env=full_env, stdin=stdin
    )


def run_wrapper(tmp_path, stdin, **env):
    result = wrapper(tmp_path, stdin, **env)
    assert result.returncode == 0, result.stderr
    return (tmp_path / "log").read_text()


def test_takes_visibility_from_gh(tmp_path):
    log = run_wrapper(tmp_path, "2\nacme\nshop\n", FAKE_GH_VISIBILITY="PRIVATE")
    assert "--data github_owner=acme" in log and "--data visibility=private" in log


def test_asks_visibility_when_gh_cannot_tell(tmp_path):
    log = run_wrapper(tmp_path, "2\nacme\nshop\npublic\n", FAKE_GH_VISIBILITY="")
    assert "--data visibility=public" in log


def test_plan_is_neither_asked_nor_passed(tmp_path):
    result = wrapper(tmp_path, "2\nacme\nshop\n", **PRIVATE)
    assert result.returncode == 0, result.stderr
    assert "plan" not in result.stderr.lower()
    assert "github_plan" not in (tmp_path / "log").read_text()


def test_source_is_never_a_local_path(tmp_path):
    log = run_wrapper(tmp_path, "2\nacme\nshop\n", **PRIVATE)
    assert "gh:delta-anugrah/project-template" in log


def test_empty_repo_name_defaults_to_destination_basename(tmp_path):
    log = run_wrapper(tmp_path, "2\nacme\n\n", **PRIVATE)
    assert "--data github_repo=dest" in log


def test_dot_destination_uses_real_folder_name(tmp_path):
    (tmp_path / "myapp").mkdir()
    log = tmp_path / "log"
    env = {
        **os.environ,
        "PATH": f"{FAKES}{os.pathsep}{os.environ['PATH']}",
        "NEW_PROJECT_SKIP_SETUP": "1",
        "FAKE_COPIER_LOG": str(log),
        **PRIVATE,
    }
    result = run(
        ["/bin/bash", str(SCRIPT), "."],
        cwd=tmp_path / "myapp",
        env=env,
        stdin="2\nacme\n\n",
    )
    assert result.returncode == 0, result.stderr
    assert "--data github_repo=myapp" in log.read_text()


def test_advanced_mode_lets_copier_ask_the_rest(tmp_path):
    log = run_wrapper(tmp_path, "advanced\nacme\nshop\n", **PRIVATE)
    assert "--defaults" not in log and "components" not in log


def test_quick_mode_is_the_default_and_passes_defaults(tmp_path):
    log = run_wrapper(tmp_path, "\nacme\nshop\n\n", FAKE_GH_LOGIN="marco", **PRIVATE)
    assert log.startswith("copy --trust --defaults ")
    for data in (
        "github_owner=acme",
        "github_repo=shop",
        "visibility=private",
        "project_name=shop",
        "maintainers=marco",
        "components=[web, api]",
    ):
        assert f"--data {data} " in log, data


def test_quick_mode_components_by_number_or_name(tmp_path):
    log = run_wrapper(tmp_path, "1\nacme\nshop\n3, web\n", **PRIVATE)
    assert "--data components=[web, worker] " in log


def test_quick_mode_reasks_bad_components(tmp_path):
    result = wrapper(tmp_path, "1\nacme\nshop\nmobile\n,\napi\n", **PRIVATE)
    assert result.returncode == 0, result.stderr
    assert "--data components=[api] " in (tmp_path / "log").read_text()
    assert result.stderr.count("What are you building?") == 3


def test_owner_defaults_to_gh_login_and_says_so(tmp_path):
    result = wrapper(tmp_path, "1\n\nshop\n\n", FAKE_GH_LOGIN="marco", **PRIVATE)
    assert result.returncode == 0, result.stderr
    assert "GitHub owner [marco, from your gh login]: " in result.stderr
    assert "--data github_owner=marco " in (tmp_path / "log").read_text()


def test_repo_prompt_names_the_folder_default(tmp_path):
    result = wrapper(tmp_path, "1\nacme\n\n\n", **PRIVATE)
    assert "Repository name [dest, from the folder name]: " in result.stderr


def test_owner_with_spaces_is_rejected_and_asked_again(tmp_path):
    result = wrapper(tmp_path, "1\nAbel - Test\nacme\nshop\n\n", **PRIVATE)
    assert result.returncode == 0, result.stderr
    assert "only letters, digits and single hyphens" in result.stderr
    assert "--data github_owner=acme " in (tmp_path / "log").read_text()


def test_unknown_owner_is_rejected_and_asked_again(tmp_path):
    result = wrapper(
        tmp_path, "1\nghost\nacme\nshop\n\n", FAKE_GH_MISSING_USER="ghost", **PRIVATE
    )
    assert result.returncode == 0, result.stderr
    assert "GitHub has no user or organization named ghost" in result.stderr
    assert "--data github_owner=acme " in (tmp_path / "log").read_text()


def test_bad_repo_names_are_rejected(tmp_path):
    result = wrapper(tmp_path, "1\nacme\n..\nmy shop\nshop\n\n", **PRIVATE)
    assert result.returncode == 0, result.stderr
    assert result.stderr.count("Repository name") == 3
    assert "--data github_repo=shop " in (tmp_path / "log").read_text()


def test_input_ending_early_stops_without_copier(tmp_path):
    result = wrapper(tmp_path, "1\nacme\n", **PRIVATE)
    assert result.returncode == 1
    assert not (tmp_path / "log").exists()


def test_quick_mode_prints_auto_answers_and_configure_hint(tmp_path):
    result = wrapper(
        tmp_path,
        "\nacme\nshop\n\n",
        FAKE_COPIER_ANSWERS="database: postgres\nauth: better-auth\n"
        "maintainers: acme\ndefault_locale: id\n",
        **PRIVATE,
    )
    assert result.returncode == 0, result.stderr
    assert "  database: postgres" in result.stdout
    assert "  auth: better-auth" in result.stdout
    assert "  maintainers: acme" in result.stdout
    assert "  default_locale: id" in result.stdout
    assert "make configure" in result.stdout


SLUG_PROMPT = "Short project name for files and URLs"


def test_wrapper_slug_rule_matches_copier():
    script = SCRIPT.read_text()
    wrapper_regex = re.search(r"^SLUG_PATTERN='([^']+)'$", script, re.MULTILINE)
    cfg = yaml.safe_load((ROOT / "copier.yml").read_text())
    copier_regex = re.search(
        r"regex_search\('([^']+)'\)", cfg["project_slug"]["validator"]
    )
    assert wrapper_regex.group(1) == copier_regex.group(1)


def test_good_repo_name_passes_slug_without_extra_prompt(tmp_path):
    result = wrapper(tmp_path, "\nacme\nCoba_Template\n\n", **PRIVATE)
    assert result.returncode == 0, result.stderr
    assert SLUG_PROMPT not in result.stderr
    assert "--data project_slug=coba-template " in (tmp_path / "log").read_text()


def test_bad_slug_from_repo_name_asks_for_one(tmp_path):
    result = wrapper(tmp_path, "\nacme\n1app\n\n9x\nmy-app\n", **PRIVATE)
    assert result.returncode == 0, result.stderr
    assert f"{SLUG_PROMPT} [app-1app]: " in result.stderr
    assert "starting with a letter" in result.stderr
    log = (tmp_path / "log").read_text()
    assert "--data project_slug=my-app " in log and "--data github_repo=1app " in log


def test_slug_suggestion_is_taken_on_enter(tmp_path):
    result = wrapper(tmp_path, "\nacme\nab\n\n\n", **PRIVATE)
    assert result.returncode == 0, result.stderr
    assert "--data project_slug=ab-app " in (tmp_path / "log").read_text()


def test_bad_mode_and_visibility_say_why(tmp_path):
    result = wrapper(
        tmp_path,
        "3\n2\nacme\nshop\nhidden\nprivate\n",
        FAKE_GH_VISIBILITY="",
    )
    assert result.returncode == 0, result.stderr
    assert result.stderr.count("Not valid: choose") == 2
