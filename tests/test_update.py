from conftest import update_after_edits


def update_with_conflicting_edits(tmp_path, template_file, project_file, project_edit):
    proj = update_after_edits(tmp_path, [(template_file, project_file, project_edit)])
    return (proj / project_file).read_text()


def test_update_keeps_local_edit(tmp_path):
    def insert_after_title(text):
        title, rest = text.split("\n", 1)
        return f"{title}\nLocal line\n{rest}"

    text = update_with_conflicting_edits(
        tmp_path, "README.md.jinja", "README.md", insert_after_title
    )
    assert "Local line" in text and "Template line" in text
    assert "<<<<<<<" not in text


def test_update_skips_progress(tmp_path):
    text = update_with_conflicting_edits(
        tmp_path,
        "docs/PROGRESS.md.jinja",
        "docs/PROGRESS.md",
        lambda text: text + "Local line\n",
    )
    assert "Local line" in text and "Template line" not in text
