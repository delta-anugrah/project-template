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
