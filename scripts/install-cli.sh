#!/bin/bash
set -eu

DEFAULT_REPO="delta-anugrah/project-template"
DEFAULT_REF="main"
REPO="${PROJECT_TEMPLATE_REPO:-$DEFAULT_REPO}"
REF="${PROJECT_TEMPLATE_REF:-$DEFAULT_REF}"
BIN_DIR="${NEW_PROJECT_BIN_DIR:-$HOME/.local/bin}"

fail() {
  echo "$1" >&2
  exit 1
}

fetch_repo_file() {
  gh api "repos/$REPO/contents/$1?ref=$REF" -H "Accept: application/vnd.github.raw" </dev/null
}

command -v gh >/dev/null 2>&1 && gh auth status </dev/null >/dev/null 2>&1 ||
  fail "FIX: install gh and run gh auth login"

pyproject=$(fetch_repo_file pyproject.toml) ||
  fail "FIX: ask for access to $REPO and run gh auth login"
copier_pin=$(printf '%s\n' "$pyproject" | sed -n 's/.*"\(copier==[^"]*\)".*/\1/p' | head -n 1)
[ -n "$copier_pin" ] || fail "cannot read the copier pin from pyproject.toml"
command -v copier >/dev/null 2>&1 || fail "FIX: uv tool install $copier_pin"

mkdir -p "$BIN_DIR"
cat >"$BIN_DIR/new-project" <<SHIM
#!/bin/bash
set -eu

repo="\${PROJECT_TEMPLATE_REPO:-$DEFAULT_REPO}"
ref="\${PROJECT_TEMPLATE_REF:-$DEFAULT_REF}"

if [ \$# -lt 1 ]; then
  echo "usage: new-project <dir>" >&2
  exit 2
fi

command -v gh >/dev/null 2>&1 || { echo "FIX: install gh and run gh auth login" >&2; exit 1; }

tmp=\$(mktemp)
trap 'rm -f "\$tmp"' EXIT
if ! gh api "repos/\$repo/contents/scripts/new-project.sh?ref=\$ref" -H "Accept: application/vnd.github.raw" >"\$tmp" || [ ! -s "\$tmp" ]; then
  echo "FIX: ask for access to \$repo and run gh auth login" >&2
  exit 1
fi
bash "\$tmp" "\$@"
SHIM
chmod +x "$BIN_DIR/new-project"
echo "Installed $BIN_DIR/new-project"

case ":$PATH:" in
  *":$BIN_DIR:"*) ;;
  *) echo "WARNING: $BIN_DIR is not on PATH. Add this line to ~/.zshrc: export PATH=\"$BIN_DIR:\$PATH\"" ;;
esac
