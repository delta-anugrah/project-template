#!/bin/bash
# managed by project-template: change it upstream
failed=0

fix() {
  echo "FIX: $1"
  failed=1
}

want_node="$(tr -d '[:space:]' < .nvmrc)"
have_node="$(node -v 2>/dev/null | sed 's/^v//')"
[ "$have_node" = "$want_node" ] || fix "install Node $want_node (for example: fnm install $want_node && fnm use $want_node)"

want_pnpm="$(node -p "require('./package.json').packageManager" 2>/dev/null | sed 's/^pnpm@//')"
have_pnpm="$(pnpm -v 2>/dev/null)"
[ -n "$want_pnpm" ] && [ "$have_pnpm" = "$want_pnpm" ] || fix "npm i -g pnpm@$want_pnpm"

docker info >/dev/null 2>&1 || fix "install and start Docker (https://docs.docker.com/get-docker/)"
gh auth status >/dev/null 2>&1 || fix "gh auth login (install gh first: https://cli.github.com)"
gitleaks version >/dev/null 2>&1 || fix "install gitleaks (for example: brew install gitleaks)"
[ -n "$(git config user.name)" ] || fix "git config --global user.name \"Your Name\""
[ -n "$(git config user.email)" ] || fix "git config --global user.email \"you@example.com\""

exit "$failed"
