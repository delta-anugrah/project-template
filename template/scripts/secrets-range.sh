#!/usr/bin/env bash
# managed by project-template: change it upstream
set -euo pipefail

base="${1:-}"
head="${2:?usage: secrets-range.sh BASE HEAD}"

# An empty, all-zero or force-pushed-away base cannot start a range, so scan what leads to the head.
if [ -n "$base" ] && git cat-file -e "${base}^{commit}" 2>/dev/null; then
  echo "$base..$head"
else
  echo "$head"
fi
