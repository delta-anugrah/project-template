import os
import re

import pytest
from conftest import run

STEPS = (
    ["git", "init", "-b", "dev"],
    ["make", "setup"],
    ["git", "add", "-A"],
    ["make", "check"],
)


@pytest.mark.integration
def test_baseline_scripts_pass(render):
    project = render(answers_set="full")
    env = {k: v for k, v in os.environ.items() if k != "FORCE_COLOR"} | {
        "NO_COLOR": "1"
    }
    for cmd in STEPS:
        result = run(cmd, cwd=project, env=env)
        assert result.returncode == 0, (
            f"{' '.join(cmd)}\n{result.stdout}\n{result.stderr}"
        )
    output = result.stdout + result.stderr
    assert re.search(r"Tests\s+\d+ passed", output)
    assert re.search(r"check-comments: checked [1-9]\d* files", output)
    assert "ai-lint: ok" in output
