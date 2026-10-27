# managed by project-template: change it upstream
from __future__ import annotations

import json
import pathlib
import subprocess
import tempfile
import unittest
from contextlib import redirect_stderr
import io

import stop_gate
from hooklib import State

STATUS = " M src/a.ts\n?? src/b.tsx\n D src/gone.ts\n M README.md\n"


class FakeRun:
    def __init__(self, status: str = STATUS, fail_on: str = "", out: str = "boom", code: int = 1) -> None:
        self.calls: list[list[str]] = []
        self.status, self.fail_on, self.out, self.code = status, fail_on, out, code

    def __call__(self, cmd: list[str], cwd: pathlib.Path, timeout: int = 120) -> subprocess.CompletedProcess:
        self.calls.append(cmd)
        if cmd[:2] == ["git", "status"]:
            return subprocess.CompletedProcess(cmd, 0, self.status, "")
        failed = self.fail_on in cmd
        return subprocess.CompletedProcess(cmd, self.code if failed else 0, self.out if failed else "", "")


class GateTest(unittest.TestCase):
    def setUp(self) -> None:
        self.tmp = tempfile.TemporaryDirectory()
        self.root = pathlib.Path(self.tmp.name)
        self.addCleanup(self.tmp.cleanup)
        self.state = State(self.root, "stop_gate", "s1")

    def test_respects_stop_hook_active(self) -> None:
        fake = FakeRun(fail_on="typecheck")
        self.assertIsNone(stop_gate.gate({"stop_hook_active": True}, self.root, fake, self.state))
        self.assertEqual(fake.calls, [])

    def test_no_code_change_no_run(self) -> None:
        fake = FakeRun(status=" M README.md\n D a.ts\n")
        self.assertIsNone(stop_gate.gate({}, self.root, fake, self.state))
        self.assertEqual(fake.calls, [["git", "status", "--porcelain"]])

    def test_changed_code_filters_deleted_and_non_code(self) -> None:
        self.assertEqual(stop_gate.changed_code(self.root, FakeRun()), ["src/a.ts", "src/b.tsx"])

    def test_blocks_on_typecheck_failure(self) -> None:
        out = stop_gate.gate({}, self.root, FakeRun(fail_on="typecheck", out="TS2322"), self.state)
        decoded = json.loads(out)
        self.assertEqual(decoded["decision"], "block")
        self.assertIn("pnpm run typecheck failed (block 1/2):", decoded["reason"])
        self.assertIn("TS2322", decoded["reason"])

    def test_vitest_gets_the_changed_files(self) -> None:
        fake = FakeRun()
        stop_gate.gate({}, self.root, fake, self.state)
        self.assertEqual(fake.calls[-1], ["pnpm", "exec", "vitest", "related", "--run", "src/a.ts", "src/b.tsx"])

    def test_caps_blocks_per_session(self) -> None:
        fake = FakeRun(fail_on="typecheck")
        self.assertIsNotNone(stop_gate.gate({}, self.root, fake, self.state))
        self.assertIsNotNone(stop_gate.gate({}, self.root, fake, self.state))
        self.assertIsNone(stop_gate.gate({}, self.root, fake, self.state))

    def test_db_down_is_not_run(self) -> None:
        fake, err = FakeRun(fail_on="vitest", out="connect ECONNREFUSED 127.0.0.1:5432"), io.StringIO()
        with redirect_stderr(err):
            self.assertIsNone(stop_gate.gate({}, self.root, fake, self.state))
        self.assertIn("NOT RUN: tests need the database, start it and rerun", err.getvalue())
        self.assertEqual(self.state.load(), {})

    def test_missing_pnpm_is_not_run(self) -> None:
        err = io.StringIO()
        with redirect_stderr(err):
            self.assertIsNone(stop_gate.gate({}, self.root, FakeRun(fail_on="typecheck", code=127), self.state))
        self.assertIn("NOT RUN", err.getvalue())

    def test_passes_when_checks_pass(self) -> None:
        fake = FakeRun()
        self.assertIsNone(stop_gate.gate({}, self.root, fake, self.state))
        self.assertEqual(len(fake.calls), 3)


if __name__ == "__main__":
    unittest.main()
