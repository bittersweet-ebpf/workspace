#!/usr/bin/env bash
# Check that a git URL belongs to the same org as this repository, then add it as a submodule.
# Usage: ./scripts/merge.sh <url> <target-directory>
set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
ROOT="$(cd "$SCRIPT_DIR/.." && pwd)"

usage() {
  echo "Usage: $0 <url> <target-directory>" >&2
  exit 1
}

die() {
  printf 'merge: %s\n' "$*" >&2
  exit 1
}

# Extract the org from common git URL forms:
#   git@github.com:org/repo.git
#   ssh://git@github.com/org/repo.git
#   https://github.com/org/repo.git
#   https://github.com/org/repo
parse_org() {
  local url="$1"
  local org=""

  url="${url%/}"
  url="${url%.git}"

  if [[ "$url" =~ ^git@[^:]+:([^/]+)/[^/]+$ ]]; then
    org="${BASH_REMATCH[1]}"
  elif [[ "$url" =~ ^ssh://[^/]+/([^/]+)/[^/]+$ ]]; then
    org="${BASH_REMATCH[1]}"
  elif [[ "$url" =~ ^https?://[^/]+/([^/]+)/[^/]+$ ]]; then
    org="${BASH_REMATCH[1]}"
  fi

  [[ -n "$org" ]] || return 1
  printf '%s\n' "$org"
}

normalize_url() {
  local url="$1"
  url="${url%/}"
  url="${url%.git}"
  printf '%s\n' "$url"
}

[[ $# -eq 2 ]] || usage

URL="$1"
DEST="$2"

[[ -n "$URL" && -n "$DEST" ]] || usage
[[ "$DEST" != /* ]] || die "target directory must be a relative path: $DEST"
[[ "$DEST" != *..* ]] || die "target directory must not contain '..': $DEST"

cd "$ROOT"

ORIGIN_URL="$(git remote get-url origin 2>/dev/null)" || die "cannot read git remote origin"
ORIGIN_ORG="$(parse_org "$ORIGIN_URL")" || die "cannot parse org from origin URL: $ORIGIN_URL"
REPO_ORG="$(parse_org "$URL")" || die "cannot parse org from URL: $URL"

if [[ "${ORIGIN_ORG,,}" != "${REPO_ORG,,}" ]]; then
  die "refusing to merge $URL: org '$REPO_ORG' differs from origin org '$ORIGIN_ORG'"
fi

if [[ -f .gitmodules ]]; then
  existing_url=""
  while read -r key path; do
    if [[ "$path" == "$DEST" ]]; then
      existing_url="$(git config --file .gitmodules --get "${key%.path}.url")"
      break
    fi
  done < <(git config --file .gitmodules --get-regexp '^submodule\..*\.path$')

  if [[ -n "$existing_url" ]]; then
    if [[ "$(normalize_url "$existing_url")" == "$(normalize_url "$URL")" ]]; then
      echo "merge: submodule already present at $DEST"
      git submodule update --init -- "$DEST"
      exit 0
    fi
    die "target directory $DEST is already a submodule with a different URL: $existing_url"
  fi
fi

if [[ -e "$DEST" ]]; then
  die "target directory already exists: $DEST (choose a new path, for example ${DEST}/<repo>)"
fi

parent="$(dirname "$DEST")"
if [[ "$parent" != "." && ! -d "$parent" ]]; then
  die "parent directory does not exist: $parent"
fi

echo "merge: adding $URL as submodule at $DEST"
git submodule add -- "$URL" "$DEST"
echo "merge: done"
