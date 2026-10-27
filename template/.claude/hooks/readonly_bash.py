# managed by project-template: change it upstream
from __future__ import annotations

import io
import re
import sys

from bash_guard import expose
from hooklib import pre_tool, read_event

END = r"(?=\s|$)"
ALLOW: list[str] = [
    r"git\s+(?:status|log|diff|show|fetch|merge-base|rev-parse|ls-files|blame|branch)" + END,
    r"(?:grep|rg|cat|head|tail|ls|find|wc|sort|uniq|jq)" + END,
    r"make\s+(?:check|test|lint|typecheck|ai-lint|test-hooks|check-docs|check-comments|check-workflows|doctor)" + END,
    r"pnpm\s+(?:test|run\s+(?:typecheck|lint|test)|exec\s+(?:vitest|playwright|tsc)|outdated|why|view|audit)" + END,
    r"npm\s+view" + END,
    r"node\s+scripts/[\w-]+\.mjs" + END,
    r"python3\s+-m\s+unittest" + END,
    r"gh\s+(?:pr\s+(?:view|diff|checks)|api\s+-X\s+GET|run\s+(?:view|list))" + END,
]
# Read-only commands that can still write or run a program through an option.
DENY_ARGS = re.compile(
    r"\s(?:--output|--ext-diff|--no-index|--upload-pack|-exec|-execdir|-delete|-fprint\w*|-o)(?![\w-])"
    r"|\sgit\s+branch\s+(?:\S+\s+)*-\w*[dDmMcC]\w*"
    r"|^git\s+branch\s+(?:\S+\s+)*-\w*[dDmMcC]\w*"
)
BENIGN_REDIRECT = re.compile(r"\d*>&\d+|\d*>\s*/dev/null")
SEPARATORS = re.compile(r"[;&|\n()]+")


def segments(command: str) -> list[str]:
    code = BENIGN_REDIRECT.sub(" ", expose(command))
    return [s.strip() for s in SEPARATORS.split(code) if s.strip()]


def segment_allowed(segment: str) -> bool:
    if re.search(r"[<>]", segment) or DENY_ARGS.search(segment):
        return False
    return any(re.match(pattern, segment) for pattern in ALLOW)


def first_blocked(command: str) -> str | None:
    return next((s for s in segments(command) if not segment_allowed(s)), None)


def allowed(command: str) -> bool:
    return first_blocked(command) is None


def main() -> int:
    try:
        event = read_event(io.StringIO(sys.stdin.read()))
        if event.get("tool_name", "Bash") != "Bash":
            return 0
        blocked = first_blocked(event.get("tool_input", {}).get("command", ""))
    except Exception:
        blocked = "(unreadable command)"
    if blocked is not None:
        print(pre_tool("deny", f"read-only agent: {blocked} is not on the allowlist"))
    return 0


if __name__ == "__main__":
    sys.exit(main())
