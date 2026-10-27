import re
import subprocess

from conftest import ROOT

FORBIDDEN_BASH = [
    r"declare -A",
    r"\bmapfile\b",
    r"\breadarray\b",
    r"\$\{[^}]*,,\}",
    r"\$\{[^}]*\^\^\}",
    r"\|&",
    r"&>>",
    r"\bcoproc\b",
]
FORBIDDEN_MAKE = [
    r"^\.ONESHELL",
    r"^[A-Za-z_]+\s*!=",
    r"\$\(file ",
    r"^\.RECIPEPREFIX",
    r"&:",
]


def test_no_bash4_or_make4_features():
    scripts = list(ROOT.glob("scripts/*.sh")) + list((ROOT / "template").rglob("*.sh"))
    assert scripts
    for sh in scripts:
        text = sh.read_text()
        assert not [p for p in FORBIDDEN_BASH if re.search(p, text, re.MULTILINE)], sh
        assert (
            subprocess.run(["/bin/bash", "-n", str(sh)], check=False).returncode == 0
        ), sh
    for mk in [ROOT / "template/Makefile", ROOT / "template/project.mk"]:
        text = mk.read_text()
        assert not [p for p in FORBIDDEN_MAKE if re.search(p, text, re.MULTILINE)], mk
