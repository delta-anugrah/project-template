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
SECRET_EXT = (".pem", ".key")


def _is_generated(rel: str) -> bool:
    # A leading "**/" also covers a file at the project root.
    return any(fnmatch.fnmatch(rel, g) or fnmatch.fnmatch(rel, g.replace("**/", "", 1)) for g in GENERATED)


def is_secret_name(name: str) -> bool:
    name = name.lower()
    return (bool(ENV_FILE.match(name)) and name != ".env.example") or name.endswith(SECRET_EXT)


def check_path(rel: str, is_tracked: Callable[[str], bool], read: bool = False) -> tuple[str, str] | None:
    if not rel or rel == ".." or rel.startswith("../"):
        return None
    shown, rel = rel, rel.lower()
    name = pathlib.PurePosixPath(rel).name
    if is_secret_name(name):
        return "deny", f"{shown} holds secrets; ask the owner to change it by hand."
    if read:
        return None
    if name in LOCKFILES:
        return "deny", f"{name} is written by the package manager; run pnpm install instead."
    if _is_generated(rel):
        return "deny", f"{shown} is generated; regenerate it instead of editing it."
    if rel.startswith(MIGRATIONS) and is_tracked(rel):
        return "deny", f"{shown} is already committed and applied; write a new migration."
    return None


def _inside(target: str, base: str) -> str:
    rel = os.path.relpath(target, base)
    return "" if rel == ".." or rel.startswith(".." + os.sep) else rel.replace(os.sep, "/")


# Project-relative POSIX path as written, or "" when the path is outside the project.
def relative_path(file_path: str, root: pathlib.Path) -> str:
    target = os.path.normpath(os.path.join(str(root), file_path))
    return _inside(target, str(root)) or _inside(target, os.path.realpath(str(root)))


# The path as written plus where symlinks really lead, so an alias cannot hide a protected file.
def relative_paths(file_path: str, root: pathlib.Path) -> list[str]:
    real_root = os.path.realpath(str(root))
    real = _inside(os.path.realpath(os.path.join(str(root), file_path)), real_root)
    return [p for p in dict.fromkeys([relative_path(file_path, root), real]) if p]


# Receives a lowercased path and compares it with the lowercased tracked files, as APFS does.
def git_tracked(root: pathlib.Path) -> Callable[[str], bool]:
    listed: list[set] = []

    def is_tracked(rel: str) -> bool:
        if not listed:
            out = run(["git", "ls-files", "-z"], root, timeout=10).stdout
            listed.append({p.lower() for p in out.split("\0") if p})
        return rel.lower() in listed[0]

    return is_tracked


def main() -> int:
    try:
        event = read_event()
        tool_input = event.get("tool_input", {})
        file_path = tool_input.get("file_path") or tool_input.get("notebook_path")
        if not file_path:
            return 0
    except Exception:
        return 0
    try:
        root = project_dir(event)
        read = event.get("tool_name") == "Read"
        tracked = git_tracked(root)
        verdict = next((v for v in (check_path(p, tracked, read) for p in relative_paths(file_path, root)) if v), None)
    except Exception:
        # Fail closed for secrets: judge the raw path when the real check crashes.
        verdict = check_path(str(file_path).replace("\\", "/"), lambda rel: False, True)
    if verdict:
        print(pre_tool(*verdict))
    return 0


if __name__ == "__main__":
    sys.exit(main())
