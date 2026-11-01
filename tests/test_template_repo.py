import shlex

import yaml
from conftest import ROOT, run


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
    dry = run(["make", "-n", "test-integration", *make_args], cwd=ROOT)
    assert dry.returncode == 0, dry.stderr
    cmd = shlex.split(dry.stdout.strip()) + ["--collect-only", "-q"]
    out = run(cmd, cwd=ROOT).stdout
    return [line for line in out.splitlines() if "::" in line]


def test_template_ci_runs_every_integration_test_once():
    workflow = yaml.safe_load((ROOT / ".github/workflows/template-ci.yml").read_text())
    job = workflow["jobs"]["integration"]
    entries = job["strategy"]["matrix"]["answers"]
    runs = [
        step["run"]
        for step in job["steps"]
        if "test-integration" in step.get("run", "")
    ]
    assert runs == ['make test-integration ANSWERS="$ANSWERS"']
    answer_sets = sorted(p.stem for p in (ROOT / "tests/answers").glob("*.yml"))
    assert sorted(entries) == sorted([*answer_sets, "other"])
    selected = [t for e in entries for t in collected_integration_tests(f"ANSWERS={e}")]
    every = collected_integration_tests()
    assert len(every) > len(answer_sets)
    assert sorted(selected) == sorted(every)
