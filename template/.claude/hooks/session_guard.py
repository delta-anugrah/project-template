# managed by project-template: change it upstream
from __future__ import annotations

import json
import os
import pathlib
import sys
from typing import Optional

from hooklib import State, project_dir, read_event, stop_block

DEFAULT_WINDOW = 200000
SOFT = 0.60
HARD = 0.75
SOFT_MSG = "Context is about {pct}% full. Finish the current task, then recommend a new session at the next task boundary."
HARD_MSG = "Context is about {pct}% full. Hand off now: run the handoff skill (update docs/PROGRESS.md and docs/TODO.md), then end your reply with the New session block."
USAGE_KEYS = ("input_tokens", "cache_read_input_tokens", "cache_creation_input_tokens")


def context_window() -> int:
    try:
        return int(os.environ.get("CLAUDE_CONTEXT_WINDOW", DEFAULT_WINDOW))
    except ValueError:
        return DEFAULT_WINDOW


WINDOW = context_window()


def usage_tokens(transcript: pathlib.Path) -> Optional[int]:
    try:
        lines = transcript.read_text().splitlines()
    except OSError:
        return None
    for raw in reversed(lines):
        try:
            message = json.loads(raw)["message"]
            usage = message["usage"]
            if message["role"] == "assistant" and isinstance(usage, dict):
                return sum(int(usage.get(key) or 0) for key in USAGE_KEYS)
        except (ValueError, KeyError, TypeError):
            continue
    return None


def decide(tokens: Optional[int], window: int, fired: list[str], stop_hook_active: bool) -> tuple[Optional[str], Optional[str]]:
    if stop_hook_active or tokens is None:
        return None, None
    pct = round(tokens * 100 / window)
    if tokens >= HARD * window and "hard" not in fired:
        return "hard", HARD_MSG.format(pct=pct)
    if tokens >= SOFT * window and "soft" not in fired:
        return "soft", SOFT_MSG.format(pct=pct)
    return None, None


def guard(event: dict, state: State) -> Optional[str]:
    path = event.get("transcript_path")
    tokens = usage_tokens(pathlib.Path(path)) if path else None
    data = state.load()
    fired = list(data.get("fired", []))
    level, reason = decide(tokens, context_window(), fired, bool(event.get("stop_hook_active")))
    if level is None:
        return None
    data["fired"] = [*fired, level]
    state.save(data)
    return stop_block(reason)


def main() -> int:
    try:
        event = read_event()
        state = State(project_dir(event), "session_guard", str(event.get("session_id") or "unknown"))
        output = guard(event, state)
    except Exception:
        return 0
    if output:
        print(output)
    return 0


if __name__ == "__main__":
    sys.exit(main())
