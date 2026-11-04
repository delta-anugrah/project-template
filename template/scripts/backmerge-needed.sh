#!/usr/bin/env bash
# managed by project-template: change it upstream
set -euo pipefail

if [ "$#" -ne 2 ]; then
  echo "usage: backmerge-needed.sh <main-sha> <dev-ref> (prints needed or not needed)" >&2
  exit 2
fi

# merge-base exits 1 for "not an ancestor" and 128 or more for a real error.
status=0
git merge-base --is-ancestor "$1" "$2" || status=$?
case "$status" in
  0) echo "not needed" ;;
  1) echo "needed" ;;
  *) echo "backmerge-needed: git merge-base failed with exit ${status}" >&2; exit "$status" ;;
esac
