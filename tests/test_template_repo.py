import yaml
from conftest import ROOT


def test_root_nvmrc_matches_template_node_version():
    copier_cfg = yaml.safe_load((ROOT / "copier.yml").read_text())
    expected = str(copier_cfg["node_version"]["default"])
    assert (ROOT / ".nvmrc").read_text().strip() == expected
