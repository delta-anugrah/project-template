# managed by project-template: change it upstream
from __future__ import annotations

import pathlib
import sys
from typing import Callable, Optional

from hooklib import project_dir, read_event, run, session_context

MAX_DIRTY = 10
MAX_TODO = 3
MAX_ENTRY_LINES = 40
TODO_FILE = "docs/TODO.md"
PROGRESS_FILE = "docs/PROGRESS.md"


def read_lines(root: pathlib.Path, rel: str) -> Optional[list[str]]:
    try:
        return (root / rel).read_text().splitlines()
    except OSError:
        return None


def branch_block(root: pathlib.Path, run: Callable) -> str:
    name = run(["git", "branch", "--show-current"], root).stdout.strip()
    return f"Branch: {name or 'unknown'}"


def dirty_block(root: pathlib.Path, run: Callable) -> str:
    lines = [ln for ln in run(["git", "status", "--porcelain"], root).stdout.splitlines() if ln]
    return "\n".join([f"Dirty: {len(lines)} files", *(ln[3:] for ln in lines[:MAX_DIRTY])])


def todo_block(root: pathlib.Path) -> str:
    lines = read_lines(root, TODO_FILE)
    if lines is None:
        return f"{TODO_FILE} not found"
    items, in_now = [], False
    for ln in lines:
        if ln.startswith("## "):
            in_now = ln.strip() == "## Now"
        elif in_now and ln.startswith("- ["):
            items.append(ln)
    return "\n".join(["TODO (Now):", *items[:MAX_TODO]])


def progress_block(root: pathlib.Path) -> str:
    lines = read_lines(root, PROGRESS_FILE)
    if lines is None:
        return f"{PROGRESS_FILE} not found"
    starts = [i for i, ln in enumerate(lines) if ln.startswith("## ")]
    if not starts:
        return "Last PROGRESS entry: none"
    end = next((i for i in starts[1:]), len(lines))
    entry = lines[starts[0]:end][:MAX_ENTRY_LINES]
    return "\n".join(["Last PROGRESS entry:", *entry]).rstrip()


def brief(root: pathlib.Path, run: Callable = run) -> str:
    blocks = [branch_block(root, run), dirty_block(root, run), todo_block(root), progress_block(root)]
    return "\n\n".join(blocks)


def main() -> int:
    try:
        root = project_dir(read_event())
        output = session_context(brief(root, run))
    except Exception:
        return 0
    print(output)
    return 0


if __name__ == "__main__":
    sys.exit(main())
