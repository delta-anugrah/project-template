import os
import re
import shlex
import tomllib

import yaml
from conftest import OUTER_MAKE_VARS, ROOT, run


def test_root_nvmrc_matches_template_node_version():
    copier_cfg = yaml.safe_load((ROOT / "copier.yml").read_text())
    expected = str(copier_cfg["node_version"]["default"])
    assert (ROOT / ".nvmrc").read_text().strip() == expected


def test_render_refuses_unknown_answer_set(tmp_path):
    work = tmp_path / "repo"
    (work / "tests" / "answers").mkdir(parents=True)
    (work / "Makefile").write_text((ROOT / "Makefile").read_text())
    (work / "keep.txt").write_text("keep")
    result = run(["make", "render", "ANSWERS=.."], cwd=work)
    assert result.returncode != 0
    assert "unknown answer set" in result.stdout + result.stderr
    assert (work / "keep.txt").read_text() == "keep"


def collected_integration_tests(*make_args):
    # An outer make (make test) would make the dry run print "Entering directory" lines.
    env = {k: v for k, v in os.environ.items() if k not in OUTER_MAKE_VARS}
    dry = run(
        ["make", "--no-print-directory", "-n", "test-integration", *make_args],
        cwd=ROOT,
        env=env,
    )
    assert dry.returncode == 0, dry.stderr
    cmd = shlex.split(dry.stdout.strip()) + ["--collect-only", "-q"]
    out = run(cmd, cwd=ROOT).stdout
    return [line for line in out.splitlines() if "::" in line]


def test_template_ci_runs_every_integration_test_once():
    workflow = yaml.safe_load((ROOT / ".github/workflows/template-ci.yml").read_text())
    job = workflow["jobs"]["integration"]
    entries = job["strategy"]["matrix"]["answers"]
    steps = [s for s in job["steps"] if "test-integration" in s.get("run", "")]
    assert [s["run"] for s in steps] == ['make test-integration ANSWERS="$ANSWERS"']
    assert steps[0]["env"] == {"ANSWERS": "${{ matrix.answers }}"}
    answer_sets = sorted(p.stem for p in (ROOT / "tests/answers").glob("*.yml"))
    assert sorted(entries) == sorted([*answer_sets, "other"])
    selected = [t for e in entries for t in collected_integration_tests(f"ANSWERS={e}")]
    every = collected_integration_tests()
    assert len(every) > len(answer_sets)
    assert sorted(selected) == sorted(every)


def make_recipe(target):
    lines = (ROOT / "Makefile").read_text().splitlines()
    start = lines.index(f"{target}:")
    body = []
    for line in lines[start + 1 :]:
        if not line.startswith("\t"):
            break
        body.append(line)
    return "\n".join(body)


def test_make_test_runs_in_parallel():
    assert "-n auto" in make_recipe("test")
    # test_images.py shares fixed image tags, so integration stays serial.
    assert " -n " not in make_recipe("test-integration")
    project = tomllib.loads((ROOT / "pyproject.toml").read_text())
    dev = project["dependency-groups"]["dev"]
    assert any(re.fullmatch(r"pytest-xdist==\d+\.\d+\.\d+", dep) for dep in dev)


def test_template_ci_unit_job_checks_out_the_full_history():
    # The upgrade test renders an old template commit, so a shallow checkout would not have it.
    workflow = yaml.safe_load((ROOT / ".github/workflows/template-ci.yml").read_text())
    steps = workflow["jobs"]["unit"]["steps"]
    checkout = next(
        s for s in steps if s.get("uses", "").startswith("actions/checkout@")
    )
    assert checkout["with"]["fetch-depth"] == 0
    assert checkout["with"]["persist-credentials"] is False
    assert any(s.get("run") == "make test" for s in steps)


def test_template_ci_integration_has_time_for_image_builds():
    workflow = yaml.safe_load((ROOT / ".github/workflows/template-ci.yml").read_text())
    assert workflow["jobs"]["integration"]["timeout-minutes"] >= 60
