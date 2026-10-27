# managed by project-template: change it upstream
from __future__ import annotations

import json
import os
import pathlib
import re
import subprocess
import sys

TIMED_OUT = 124
NOT_FOUND = 127


def read_event(stream=sys.stdin) -> dict:
    raw = stream.read()
    if not raw.strip():
        return {}
    event = json.loads(raw)
    if not isinstance(event, dict):
        raise ValueError("hook event is not a JSON object")
    return event


def project_dir(event: dict) -> pathlib.Path:
    root = os.environ.get("CLAUDE_PROJECT_DIR") or event.get("cwd")
    return pathlib.Path(root) if root else pathlib.Path.cwd()


def pre_tool(decision: str, reason: str) -> str:
    output = {"hookEventName": "PreToolUse", "permissionDecision": decision, "permissionDecisionReason": reason}
    return json.dumps({"hookSpecificOutput": output})


def stop_block(reason: str) -> str:
    return json.dumps({"decision": "block", "reason": reason})


def session_context(text: str) -> str:
    return json.dumps({"hookSpecificOutput": {"hookEventName": "SessionStart", "additionalContext": text}})


def run(cmd: list[str], cwd: pathlib.Path, timeout: int = 120) -> subprocess.CompletedProcess:
    try:
        return subprocess.run(cmd, cwd=cwd, text=True, capture_output=True, check=False, timeout=timeout)
    except subprocess.TimeoutExpired:
        return subprocess.CompletedProcess(cmd, TIMED_OUT, "", f"timed out after {timeout}s")
    except FileNotFoundError as error:
        return subprocess.CompletedProcess(cmd, NOT_FOUND, "", str(error))


class State:
    def __init__(self, root: pathlib.Path, hook: str, session_id: str) -> None:
        safe_id = re.sub(r"[^\w-]", "_", session_id)
        self.path = root / ".claude" / "state" / f"{hook}-{safe_id}.json"

    def load(self) -> dict:
        try:
            data = json.loads(self.path.read_text())
        except (OSError, ValueError):
            return {}
        return data if isinstance(data, dict) else {}

    def save(self, data: dict) -> None:
        self.path.parent.mkdir(parents=True, exist_ok=True)
        self.path.write_text(json.dumps(data))
