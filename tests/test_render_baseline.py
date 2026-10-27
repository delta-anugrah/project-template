def test_readme_has_project_name(render):
    project = render(
        {
            "project_name": "Demo Shop",
            "project_slug": "demo-shop",
            "description": "Sells demos",
        },
        answers_set="full",
    )
    readme = (project / "README.md").read_text()
    assert readme.startswith("# Demo Shop\n")
    assert "Sells demos" in readme
    assert (project / ".copier-answers.yml").exists()
