#!/bin/bash
set -eu

TEMPLATE_SRC="${TEMPLATE_SRC:-gh:delta-anugrah/project-template}"
VALID_PLANS="free pro team enterprise"
DEFAULT_COMPONENTS="web,api"
SLUG_PATTERN='^[a-z][a-z0-9-]{1,38}[a-z0-9]$'
SLUG_HINT="3 to 40 characters: lowercase letters, digits and -, starting with a letter"
AUTO_KEYS="project_slug database auth maintainers required_approvals deploy_target domain_staging domain_production default_locale notifications_discord"

if [ $# -ne 1 ]; then
  echo "usage: $0 <dest-dir>" >&2
  exit 2
fi
dest="$1"

lower() {
  printf '%s' "$1" | tr '[:upper:]' '[:lower:]'
}

read_answer() {
  local answer=""
  printf '%s' "$1" >&2
  read -r answer || { echo >&2; echo "no answer given, stopping" >&2; exit 1; }
  printf '%s' "$answer"
}

prompt_with_default() {
  if [ -n "$2" ]; then
    printf '%s [%s, %s]: ' "$1" "$2" "$3"
  else
    printf '%s: ' "$1"
  fi
}

is_valid_plan() {
  for p in $VALID_PLANS; do
    [ "$1" = "$p" ] && return 0
  done
  return 1
}

owner_problem() {
  if [ ${#1} -gt 39 ] || ! printf '%s' "$1" | grep -Eq '^[A-Za-z0-9](-?[A-Za-z0-9])*$'; then
    echo "a GitHub owner has only letters, digits and single hyphens (max 39), for example acme-inc"
  elif ! gh api "users/$1" --jq .login >/dev/null 2>&1; then
    echo "GitHub has no user or organization named $1 (or gh cannot see it)"
  fi
}

repo_problem() {
  if [ "$1" = "." ] || [ "$1" = ".." ] || ! printf '%s' "$1" | grep -Eq '^[A-Za-z0-9._-]{1,100}$'; then
    echo "a repository name has only letters, digits, dots, hyphens and underscores (max 100), for example shop-api"
  fi
}

ask_checked() {
  local label="$1" default="$2" source="$3" check="$4" answer="" problem=""
  while true; do
    answer=$(read_answer "$(prompt_with_default "$label" "$default" "$source")") || exit 1
    answer="${answer:-$default}"
    problem=$("$check" "$answer")
    if [ -z "$problem" ]; then
      echo "$answer"
      return
    fi
    echo "Not valid: $problem" >&2
  done
}

ask_mode() {
  local answer=""
  while true; do
    answer=$(read_answer 'Setup mode: [1] quick  [2] advanced [1]: ') || exit 1
    case "$(lower "$answer")" in
      "" | 1 | quick) echo quick && return ;;
      2 | advanced) echo advanced && return ;;
    esac
    echo "Not valid: choose 1 (quick) or 2 (advanced)" >&2
  done
}

component_name() {
  case "$(lower "$1")" in
    1 | web) echo web ;;
    2 | api) echo api ;;
    3 | worker) echo worker ;;
  esac
}

parse_components() {
  local item="" name="" picked=" " out=""
  for item in $(printf '%s' "$1" | tr ',' ' '); do
    name=$(component_name "$item")
    [ -n "$name" ] || return 1
    picked="$picked$name "
  done
  for name in web api worker; do
    case "$picked" in
      *" $name "*) out="${out:+$out, }$name" ;;
    esac
  done
  [ -n "$out" ] || return 1
  echo "[$out]"
}

ask_components() {
  local answer="" parsed=""
  while true; do
    {
      echo "What are you building? Pick one or more, separated by commas:"
      echo "  1) web: website or UI people open"
      echo "  2) api: backend server that handles data"
      echo "  3) worker: background jobs (emails, scheduled tasks)"
    } >&2
    answer=$(read_answer "Components [$DEFAULT_COMPONENTS, the usual pair]: ") || exit 1
    if parsed=$(parse_components "${answer:-$DEFAULT_COMPONENTS}"); then
      echo "$parsed"
      return
    fi
    echo "Not valid: use web, api, worker or 1, 2, 3, for example web,api" >&2
  done
}

slug_from() {
  lower "$1" | sed -E 's/[^a-z0-9]+/-/g; s/^-+//; s/-+$//'
}

is_valid_slug() {
  printf '%s' "$1" | grep -Eq "$SLUG_PATTERN"
}

suggest_slug() {
  local slug="$1"
  case "$slug" in
    [a-z]*) ;;
    *) slug="app${slug:+-$slug}" ;;
  esac
  slug=$(printf '%s' "$slug" | cut -c1-40 | sed -E 's/-+$//')
  [ ${#slug} -ge 3 ] || slug="$slug-app"
  echo "$slug"
}

ask_slug() {
  local slug="" suggestion="" answer=""
  slug=$(slug_from "$1")
  if is_valid_slug "$slug"; then
    echo "$slug"
    return
  fi
  suggestion=$(suggest_slug "$slug")
  echo "The repository name $1 does not give a valid short project name ($SLUG_HINT)." >&2
  while true; do
    answer=$(read_answer "Short project name for files and URLs [$suggestion]: ") || exit 1
    answer="${answer:-$suggestion}"
    if is_valid_slug "$answer"; then
      echo "$answer"
      return
    fi
    echo "Not valid: $SLUG_HINT" >&2
  done
}

detect_plan() {
  local owner="$1" login="$2" plan=""
  plan=$(gh api "orgs/$owner" --jq .plan.name 2>/dev/null || true)
  if [ -z "$plan" ] && [ "$login" = "$owner" ]; then
    plan=$(gh api user --jq .plan.name 2>/dev/null || true)
  fi
  plan=$(lower "$plan")
  if is_valid_plan "$plan"; then
    echo "$plan"
  fi
}

ask_plan() {
  local answer=""
  while true; do
    answer=$(read_answer 'Choose plan [free/pro/team/enterprise]: ') || exit 1
    answer=$(lower "$answer")
    if is_valid_plan "$answer"; then
      echo "$answer"
      return
    fi
    echo "Not valid: choose free, pro, team or enterprise" >&2
  done
}

ask_visibility() {
  local answer=""
  while true; do
    answer=$(read_answer 'Visibility [private/public]: ') || exit 1
    answer=$(lower "$answer")
    case "$answer" in
      private | public)
        echo "$answer"
        return
        ;;
    esac
    echo "Not valid: choose private or public" >&2
  done
}

print_quick_summary() {
  local answers="$1/.copier-answers.yml" key=""
  echo
  echo "Quick setup chose these answers for you:"
  if [ -f "$answers" ]; then
    for key in $AUTO_KEYS; do
      sed -n "s/^\($key:\) *''$/  \1 decide later/p; s/^\($key: .*[^']\)$/  \1/p" "$answers"
    done
  fi
  echo "To change any answer later, run make configure inside the project."
}

mode=$(ask_mode)
login=$(gh api user --jq .login 2>/dev/null || true)
owner=$(ask_checked "GitHub owner" "$login" "from your gh login" owner_problem)
default_repo=$(basename "$(cd "$dest" 2>/dev/null && pwd -P || echo "$dest")")
repo=$(ask_checked "Repository name" "$default_repo" "from the folder name" repo_problem)
if [ "$mode" = "quick" ]; then
  components=$(ask_components)
  slug=$(ask_slug "$repo")
fi

plan=$(detect_plan "$owner" "$login")
if [ -n "$plan" ]; then
  confirm=$(read_answer "Detected GitHub plan for $owner: $plan. Correct? [y/N] ") || exit 1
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

set -- --trust
if [ "$mode" = "quick" ]; then
  set -- "$@" --defaults \
    --data "components=$components" \
    --data "project_name=$repo" \
    --data "project_slug=$slug"
  [ -z "$login" ] || set -- "$@" --data "maintainers=$login"
fi
set -- "$@" \
  --data "github_owner=$owner" \
  --data "github_repo=$repo" \
  --data "github_plan=$plan" \
  --data "visibility=$visibility"
copier copy "$@" "$TEMPLATE_SRC" "$dest"

if [ "${NEW_PROJECT_SKIP_SETUP:-}" = "1" ]; then
  [ "$mode" = "advanced" ] || print_quick_summary "$dest"
  exit 0
fi

cd "$dest"
git init -b dev
make setup
git add -A
git commit -m "chore: start from project-template"
[ "$mode" = "advanced" ] || print_quick_summary .
