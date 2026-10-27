#!/bin/bash
set -eu

TEMPLATE_SRC="${TEMPLATE_SRC:-gh:delta-anugrah/project-template}"
VALID_PLANS="free pro team enterprise"

if [ $# -ne 1 ]; then
  echo "usage: $0 <dest-dir>" >&2
  exit 2
fi
dest="$1"

lower() {
  printf '%s' "$1" | tr '[:upper:]' '[:lower:]'
}

is_valid_plan() {
  for p in $VALID_PLANS; do
    [ "$1" = "$p" ] && return 0
  done
  return 1
}

detect_plan() {
  local owner="$1" plan="" login=""
  plan=$(gh api "orgs/$owner" --jq .plan.name 2>/dev/null || true)
  if [ -z "$plan" ]; then
    login=$(gh api user --jq .login 2>/dev/null || true)
    if [ "$login" = "$owner" ]; then
      plan=$(gh api user --jq .plan.name 2>/dev/null || true)
    fi
  fi
  plan=$(lower "$plan")
  if is_valid_plan "$plan"; then
    echo "$plan"
  fi
}

ask_plan() {
  local answer=""
  while true; do
    printf 'Choose plan [free/pro/team/enterprise]: ' >&2
    read -r answer || { echo >&2; echo "no plan given" >&2; exit 1; }
    answer=$(lower "$answer")
    if is_valid_plan "$answer"; then
      echo "$answer"
      return
    fi
  done
}

ask_visibility() {
  local answer=""
  while true; do
    printf 'Visibility [private/public]: ' >&2
    read -r answer || { echo >&2; echo "no visibility given" >&2; exit 1; }
    answer=$(lower "$answer")
    case "$answer" in
      private | public)
        echo "$answer"
        return
        ;;
    esac
  done
}

printf 'GitHub owner: '
read -r owner
default_repo=$(basename "$(cd "$dest" 2>/dev/null && pwd -P || echo "$dest")")
printf 'Repository name [%s]: ' "$default_repo"
read -r repo
repo="${repo:-$default_repo}"

plan=$(detect_plan "$owner")
if [ -n "$plan" ]; then
  printf 'Detected GitHub plan for %s: %s. Correct? [y/N] ' "$owner" "$plan"
  read -r confirm || confirm=""
  case "$(lower "$confirm")" in
    y | yes) ;;
    *) plan="" ;;
  esac
fi
if [ -z "$plan" ]; then
  plan=$(ask_plan)
fi

visibility=$(lower "$(gh repo view "$owner/$repo" --json visibility --jq .visibility 2>/dev/null || true)")
case "$visibility" in
  private | public) ;;
  *) visibility=$(ask_visibility) ;;
esac

copier copy --trust \
  --data "github_owner=$owner" \
  --data "github_repo=$repo" \
  --data "github_plan=$plan" \
  --data "visibility=$visibility" \
  "$TEMPLATE_SRC" "$dest"

if [ "${NEW_PROJECT_SKIP_SETUP:-}" = "1" ]; then
  exit 0
fi

cd "$dest"
git init -b dev
make setup
git add -A
git commit -m "chore: start from project-template"
