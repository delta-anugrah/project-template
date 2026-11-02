import pytest
from conftest import git, make, run

IMAGE_TARGETS = {
    "full": ("api", "web", "worker", "migrator"),
    "api-only": ("api", "migrator"),
    "web-only": ("web",),
    "worker-only": ("worker", "migrator"),
}


def remove_images(targets):
    run(
        ["docker", "image", "rm", "--force", *(f"demo-shop-{t}:local" for t in targets)]
    )


@pytest.mark.integration
@pytest.mark.parametrize("answers_set", sorted(IMAGE_TARGETS))
def test_images_build(render, answers_set):
    targets = IMAGE_TARGETS[answers_set]
    project = render(answers_set=answers_set)
    git(project, "init", "-b", "dev")
    setup = make(project, "setup")
    assert setup.returncode == 0, setup.stdout + setup.stderr
    remove_images(targets)
    try:
        build = make(project, "build", "APP_VERSION=1.2.3", "GIT_SHA=abc123")
        assert build.returncode == 0, build.stdout + build.stderr
        for target in targets:
            label = run(
                [
                    "docker",
                    "image",
                    "inspect",
                    "--format",
                    '{{ index .Config.Labels "org.opencontainers.image.revision" }} {{ .Config.User }}',
                    f"demo-shop-{target}:local",
                ]
            )
            assert label.returncode == 0, label.stderr
            assert label.stdout.split() == ["abc123", "node"], (target, label.stdout)
    finally:
        remove_images(targets)
