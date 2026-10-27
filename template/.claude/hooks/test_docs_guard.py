# managed by project-template: change it upstream
from __future__ import annotations

import json
import pathlib
import tempfile
import unittest

import docs_guard


class DocsGuardTest(unittest.TestCase):
    def test_steps_aside_when_global_exists(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            present = pathlib.Path(tmp) / "docs_guard.py"
            present.write_text("")
            self.assertTrue(docs_guard.steps_aside(present))
            self.assertFalse(docs_guard.steps_aside(pathlib.Path(tmp) / "missing.py"))

    def test_is_doc(self) -> None:
        for path in ("README.md", "docs/a.txt", ".claude/skills/x/SKILL.md", "CLAUDE.md"):
            self.assertTrue(docs_guard.is_doc(path), path)
        self.assertFalse(docs_guard.is_doc("src/a.ts"))

    def test_is_code(self) -> None:
        self.assertTrue(docs_guard.is_code("packages/core/src/clock.ts"))
        self.assertTrue(docs_guard.is_code("Makefile"))
        self.assertFalse(docs_guard.is_code("README.md"))
        self.assertFalse(docs_guard.is_code("a/node_modules/x.js"))

    def test_big_reason(self) -> None:
        six = [f"src/f{i}.ts" for i in range(6)]
        self.assertIn("6 code files", docs_guard.big_reason(six, set()))
        self.assertIn("package.json", docs_guard.big_reason(["package.json"], set()))
        self.assertIsNone(docs_guard.big_reason(["src/a.ts", "src/b.ts"], set()))

    def test_big_reason_new_api_route(self) -> None:
        route = "apps/web/api/users.ts"
        self.assertIn("new API route", docs_guard.big_reason([route], {route}))
        self.assertIsNone(docs_guard.big_reason([route], set()))

    def test_transcript_events_in_order(self) -> None:
        def call(name: str, **inp: str) -> str:
            part = {"type": "tool_use", "name": name, "input": inp}
            return json.dumps({"message": {"content": [part]}})

        lines = [call("Edit", file_path="a.ts"), "not json", call("Agent", subagent_type="docs-sync")]
        with tempfile.TemporaryDirectory() as tmp:
            path = pathlib.Path(tmp) / "t.jsonl"
            path.write_text("\n".join(lines))
            self.assertEqual(docs_guard.transcript_events(str(path)), [("edit", "a.ts"), ("agent", "docs-sync")])
        self.assertEqual(docs_guard.transcript_events("/nonexistent/t.jsonl"), [])

    def test_git_changes_outside_a_repo(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            self.assertEqual(docs_guard.git_changes(tmp, 0.0), ([], set()))


if __name__ == "__main__":
    unittest.main()
