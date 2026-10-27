# managed by project-template: change it upstream
from __future__ import annotations

import json
import os
import pathlib
import subprocess
import sys
import tempfile
import unittest

import file_guard

HOOK = pathlib.Path(__file__).resolve().parent / "file_guard.py"
TRACKED = {"db/migrations/0001_init.sql"}


def tracked(rel: str) -> bool:
    return rel in TRACKED


class CheckPathTest(unittest.TestCase):
    def test_deny(self) -> None:
        paths = [
            ".env",
            "apps/api/.env.local",
            ".env.production",
            "pnpm-lock.yaml",
            "packages/x/package-lock.json",
            "uv.lock",
            "postman/collections/x.yaml",
            "packages/contracts/openapi.json",
            "openapi.json",
            "src/schema.gen.ts",
            "db/migrations/0001_init.sql",
        ]
        for rel in paths:
            with self.subTest(rel=rel):
                result = file_guard.check_path(rel, tracked)
                self.assertIsNotNone(result)
                self.assertEqual(result[0], "deny")

    def test_reasons_name_the_fix(self) -> None:
        self.assertIn("pnpm install", file_guard.check_path("pnpm-lock.yaml", tracked)[1])
        self.assertIn("regenerate", file_guard.check_path("a.gen.ts", tracked)[1])
        self.assertIn("new migration", file_guard.check_path("db/migrations/0001_init.sql", tracked)[1])

    def test_allow(self) -> None:
        paths = [
            ".env.example",
            "db/migrations/0002_new.sql",
            "packages/core/src/clock.ts",
            "docs/env.md",
            "../outside/.env",
            "",
        ]
        for rel in paths:
            with self.subTest(rel=rel):
                self.assertIsNone(file_guard.check_path(rel, tracked))


class RelativePathTest(unittest.TestCase):
    def test_inside_and_outside(self) -> None:
        root = pathlib.Path("/proj")
        self.assertEqual(file_guard.relative_path("/proj/a/b.ts", root), "a/b.ts")
        self.assertEqual(file_guard.relative_path("a/b.ts", root), "a/b.ts")
        self.assertEqual(file_guard.relative_path("/proj/a/../.env", root), ".env")
        self.assertEqual(file_guard.relative_path("/elsewhere/.env", root), "")


class MainTest(unittest.TestCase):
    def run_hook(self, payload: dict, root: str) -> subprocess.CompletedProcess:
        env = {**os.environ, "CLAUDE_PROJECT_DIR": root}
        return subprocess.run(
            [sys.executable, str(HOOK)], input=json.dumps(payload), text=True, capture_output=True, env=env, check=False
        )

    def test_denies_a_secret_file(self) -> None:
        with tempfile.TemporaryDirectory() as root:
            result = self.run_hook({"tool_input": {"file_path": os.path.join(root, ".env")}}, root)
        self.assertEqual(result.returncode, 0)
        out = json.loads(result.stdout)["hookSpecificOutput"]
        self.assertEqual(out["permissionDecision"], "deny")

    def test_reads_the_notebook_path(self) -> None:
        with tempfile.TemporaryDirectory() as root:
            result = self.run_hook({"tool_input": {"notebook_path": os.path.join(root, "uv.lock")}}, root)
        self.assertIn("deny", result.stdout)

    def test_silent_for_a_normal_file_and_bad_input(self) -> None:
        with tempfile.TemporaryDirectory() as root:
            ok = self.run_hook({"tool_input": {"file_path": os.path.join(root, "a.ts")}}, root)
            bad = subprocess.run(
                [sys.executable, str(HOOK)], input="not json", text=True, capture_output=True, check=False
            )
        for result in (ok, bad):
            self.assertEqual(result.returncode, 0)
            self.assertEqual(result.stdout, "")


if __name__ == "__main__":
    unittest.main()
