# managed by project-template: change it upstream
from __future__ import annotations

import pathlib
import re
import sys
from typing import Callable, Optional

from hooklib import NOT_FOUND, State, project_dir, read_event, run, stop_block

CODE_EXT = (".ts", ".tsx", ".mts", ".cts", ".js", ".mjs", ".cjs")
MAX_BLOCKS = 2
DB_DOWN = r"ECONNREFUSED[^\n]*:5432"
TAIL_LINES = 40


def changed_code(root: pathlib.Path, run: Callable = run) -> list[str]:
    result = run(["git", "status", "--porcelain"], root)
    files = []
    for line in result.stdout.splitlines():
        status, name = line[:2], line[3:].split(" -> ")[-1].strip().strip('"')
        if "D" not in status and name.endswith(CODE_EXT):
            files.append(name)
    return files


def checks(files: list[str]) -> list[list[str]]:
    return [["pnpm", "run", "typecheck"], ["pnpm", "exec", "vitest", "related", "--run", *files]]


def gate(event: dict, root: pathlib.Path, run: Callable, state: State) -> Optional[str]:
    if event.get("stop_hook_active"):
        return None
    files = changed_code(root, run)
    if not files:
        return None
    data = state.load()
    blocks = int(data.get("blocks", 0))
    if blocks >= MAX_BLOCKS:
        return None
    for cmd in checks(files):
        result = run(cmd, root)
        if result.returncode == 0:
            continue
        output = result.stdout + result.stderr
        if result.returncode == NOT_FOUND:
            print("NOT RUN: stop_gate (pnpm is not installed)", file=sys.stderr)
            return None
        if re.search(DB_DOWN, output):
            print("NOT RUN: tests need the database, start it and rerun", file=sys.stderr)
            return None
        data["blocks"] = blocks + 1
        state.save(data)
        tail = "\n".join(output.strip().splitlines()[-TAIL_LINES:])
        return stop_block(f"{' '.join(cmd)} failed (block {blocks + 1}/{MAX_BLOCKS}):\n{tail}")
    return None


def main() -> int:
    try:
        event = read_event()
        root = project_dir(event)
        state = State(root, "stop_gate", str(event.get("session_id") or "unknown"))
        output = gate(event, root, run, state)
    except Exception:
        return 0
    if output:
        print(output)
    return 0


if __name__ == "__main__":
    sys.exit(main())
