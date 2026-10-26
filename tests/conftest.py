import pathlib
import subprocess

import copier
import pytest
import yaml

ROOT = pathlib.Path(__file__).resolve().parent.parent
TEMPLATE_ROOT = ROOT
ANSWERS_DIR = ROOT / "tests" / "answers"


def run(cmd, cwd=None, env=None, stdin=None):
    return subprocess.run(
        cmd, cwd=cwd, env=env, input=stdin, capture_output=True, text=True, check=False
    )


def load_answers(answers_set):
    if answers_set is None:
        return {}
    return yaml.safe_load((ANSWERS_DIR / f"{answers_set}.yml").read_text()) or {}


@pytest.fixture
def render(tmp_path):
    def _render(answers=None, answers_set=None):
        merged = {**load_answers(answers_set), **(answers or {})}
        dst = tmp_path / "project"
        copier.run_copy(
            src_path=str(TEMPLATE_ROOT),
            dst_path=str(dst),
            data=merged,
            defaults=True,
            unsafe=True,
            vcs_ref="HEAD",
            quiet=True,
        )
        return dst

    return _render
