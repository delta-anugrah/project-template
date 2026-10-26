import os

import pytest
from conftest import run

STEPS = (
    ["git", "init", "-b", "dev"],
    ["pnpm", "install"],
    ["pnpm", "run", "format:check"],
    ["pnpm", "run", "lint"],
    ["pnpm", "run", "typecheck"],
    ["pnpm", "test", "--reporter=verbose"],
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
    assert result.stdout.count("✓ |core| src/clock.test.ts") == 3, result.stdout
