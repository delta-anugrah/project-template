# managed by project-template: change it upstream
from __future__ import annotations

import fnmatch
import os
import pathlib
import re
import sys
from typing import Callable

from hooklib import pre_tool, project_dir, read_event, run

GENERATED = ("postman/collections/**", "**/openapi.json", "**/*.gen.ts")
LOCKFILES = ("pnpm-lock.yaml", "package-lock.json", "uv.lock")
MIGRATIONS = "db/migrations/"
ENV_FILE = re.compile(r"^\.env(\..+)?$")


def _is_generated(rel: str) -> bool:
    # A leading "**/" also covers a file at the project root.
    return any(fnmatch.fnmatch(rel, g) or fnmatch.fnmatch(rel, g.replace("**/", "", 1)) for g in GENERATED)


def check_path(rel: str, is_tracked: Callable[[str], bool]) -> tuple[str, str] | None:
    if not rel or rel.startswith(".."):
        return None
    name = pathlib.PurePosixPath(rel).name
    if ENV_FILE.match(name) and name != ".env.example":
        return "deny", f"{rel} holds secrets; ask the owner to change it by hand."
    if name in LOCKFILES:
        return "deny", f"{name} is written by the package manager; run pnpm install instead."
    if _is_generated(rel):
        return "deny", f"{rel} is generated; regenerate it instead of editing it."
    if rel.startswith(MIGRATIONS) and is_tracked(rel):
        return "deny", f"{rel} is already committed and applied; write a new migration."
    return None


# Project-relative POSIX path, or "" when the path is outside the project.
def relative_path(file_path: str, root: pathlib.Path) -> str:
    rel = os.path.relpath(os.path.normpath(os.path.join(str(root), file_path)), str(root))
    return "" if rel.startswith("..") else rel.replace(os.sep, "/")


def git_tracked(root: pathlib.Path) -> Callable[[str], bool]:
    return lambda rel: run(["git", "ls-files", "--error-unmatch", "--", rel], root, timeout=10).returncode == 0


def main() -> int:
    try:
        event = read_event()
        tool_input = event.get("tool_input", {})
        file_path = tool_input.get("file_path") or tool_input.get("notebook_path")
        if not file_path:
            return 0
        root = project_dir(event)
        verdict = check_path(relative_path(file_path, root), git_tracked(root))
    except Exception:
        return 0
    if verdict:
        print(pre_tool(*verdict))
    return 0


if __name__ == "__main__":
    sys.exit(main())
