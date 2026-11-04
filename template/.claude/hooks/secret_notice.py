# managed by project-template: change it upstream
from __future__ import annotations

import json
import pathlib
import re
import sys
from typing import Iterator

from hooklib import post_context, read_event

CATALOG = pathlib.Path(__file__).resolve().parents[2] / "scripts" / "secret-patterns.json"
# Bounds the regex work on a huge output.
MAX_SCAN = 1_000_000
MESSAGE = (
    "This tool output contains secret-shaped values ({kinds}). "
    "Do not repeat them in answers, commits, PRs or docs: show only the first 4 characters plus ****. "
    "Tell the user, in the user's language, that the output contains credentials and must not be copy-pasted raw "
    "into chat, PRs, issues or Discord. "
    "A command whose output the user pastes back is piped through `node scripts/mask-secrets.mjs`."
)


def _expand(text: str, parts: dict) -> str:
    for name, value in parts.items():
        text = text.replace(f"<{name}>", value)
    return text


def _flags(spec: str) -> int:
    return re.IGNORECASE if "i" in spec else 0


# Each rule is (name, compiled pattern, group to check); the catalog is the one list the Node script reads too.
def load_rules(path: pathlib.Path = CATALOG) -> tuple[list[tuple[str, re.Pattern, int]], list[re.Pattern]]:
    catalog = json.loads(path.read_text(encoding="utf-8"))
    parts: dict = {}
    for name, value in catalog["parts"].items():
        parts[name] = _expand(value, parts)
    ignore = [re.compile(i["pattern"], _flags(i["flags"])) for i in catalog["ignoreValue"]]
    rules = [
        (r["name"], re.compile(_expand(r["pattern"], parts), _flags(r["flags"])), r["group"])
        for r in catalog["patterns"]
    ]
    return rules, ignore


def _placeholder(value: str, ignore: list) -> bool:
    return any(regex.search(value) for regex in ignore)


def found_kinds(text: str, rules: list, ignore: list) -> list[str]:
    kinds = []
    for name, regex, group in rules:
        if any(not _placeholder(m.group(group), ignore) for m in regex.finditer(text) if m.group(group) is not None):
            kinds.append(name)
    return kinds


def _strings(value: object) -> Iterator[str]:
    if isinstance(value, str):
        yield value
    elif isinstance(value, dict):
        for item in value.values():
            yield from _strings(item)
    elif isinstance(value, list):
        for item in value:
            yield from _strings(item)


# The reminder text for one tool event, or "" when its output holds nothing secret-shaped or the catalog cannot load.
def notice(event: dict, catalog: pathlib.Path = CATALOG) -> str:
    try:
        rules, ignore = load_rules(catalog)
    except (OSError, ValueError, KeyError, re.error):
        return ""
    text = "\n".join(_strings(event.get("tool_response")))[:MAX_SCAN]
    kinds = found_kinds(text, rules, ignore)
    return MESSAGE.format(kinds=", ".join(kinds)) if kinds else ""


def main() -> int:
    try:
        message = notice(read_event())
        if message:
            print(post_context(message))
    except Exception:
        return 0
    return 0


if __name__ == "__main__":
    sys.exit(main())
