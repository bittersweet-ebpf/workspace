#!/usr/bin/env bash
# Import a local git checkout or archive as a submodule.
# The archive may be .tar / .tar.gz / .tgz, even if the suffix is wrong.
# Usage: ./scripts/import.sh <archive-or-git-dir> <target-directory> [url]
set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
ROOT="$(cd "$SCRIPT_DIR/.." && pwd)"

usage() {
  echo "Usage: $0 <archive-or-git-dir> <target-directory> [url]" >&2
  exit 1
}

die() {
  printf 'import: %s\n' "$*" >&2
  exit 1
}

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

find_git_root() {
  local base="$1"
  if git -C "$base" rev-parse --is-inside-work-tree >/dev/null 2>&1; then
    git -C "$base" rev-parse --show-toplevel
    return 0
  fi

  local found=""
  local candidate
  while IFS= read -r candidate; do
    if git -C "$candidate" rev-parse --is-inside-work-tree >/dev/null 2>&1; then
      if [[ -n "$found" ]]; then
        die "archive contains more than one git repository"
      fi
      found="$(git -C "$candidate" rev-parse --show-toplevel)"
    fi
  done < <(find "$base" -mindepth 1 -maxdepth 2 -type d -name .git -printf '%h\n')

  [[ -n "$found" ]] || return 1
  printf '%s\n' "$found"
}

extract_archive() {
  local archive="$1"
  local dest="$2"

  if tar -tf "$archive" >/dev/null 2>&1; then
    tar -xf "$archive" -C "$dest"
    return 0
  fi
  if tar -tzf "$archive" >/dev/null 2>&1; then
    tar -xzf "$archive" -C "$dest"
    return 0
  fi
  die "cannot extract archive: $archive"
}

[[ $# -ge 2 && $# -le 3 ]] || usage

SRC="$1"
DEST="$2"
URL="${3:-}"

[[ -n "$SRC" && -n "$DEST" ]] || usage
[[ "$DEST" != /* ]] || die "target directory must be a relative path: $DEST"
[[ "$DEST" != *..* ]] || die "target directory must not contain '..': $DEST"
[[ -e "$SRC" ]] || die "source does not exist: $SRC"

cd "$ROOT"

ORIGIN_URL="$(git remote get-url origin 2>/dev/null)" || die "cannot read git remote origin"
ORIGIN_ORG="$(parse_org "$ORIGIN_URL")" || die "cannot parse org from origin URL: $ORIGIN_URL"

if [[ -f .gitmodules ]]; then
  existing_url=""
  while read -r key path; do
    if [[ "$path" == "$DEST" ]]; then
      existing_url="$(git config --file .gitmodules --get "${key%.path}.url")"
      break
    fi
  done < <(git config --file .gitmodules --get-regexp '^submodule\..*\.path$')

  if [[ -n "$existing_url" ]]; then
    echo "import: submodule already present at $DEST"
    git submodule update --init -- "$DEST"
    exit 0
  fi
fi

if [[ -e "$DEST" ]]; then
  die "target directory already exists: $DEST"
fi

parent="$(dirname "$DEST")"
if [[ "$parent" != "." && ! -d "$parent" ]]; then
  die "parent directory does not exist: $parent"
fi

WORKDIR=""
cleanup() {
  if [[ -n "$WORKDIR" && -d "$WORKDIR" ]]; then
    rm -rf "$WORKDIR"
  fi
}
trap cleanup EXIT

if [[ -d "$SRC" ]]; then
  REPO="$(find_git_root "$SRC")" || die "source is not a git repository: $SRC"
else
  WORKDIR="$(mktemp -d "${TMPDIR:-/tmp}/aegean-import.XXXXXX")"
  echo "import: extracting $SRC"
  extract_archive "$SRC" "$WORKDIR"
  REPO="$(find_git_root "$WORKDIR")" || die "archive does not contain a git repository: $SRC"
fi

if [[ -z "$URL" ]]; then
  URL="$(git -C "$REPO" remote get-url origin 2>/dev/null)" || die "imported repo has no origin remote; pass a URL"
fi

REPO_ORG="$(parse_org "$URL")" || die "cannot parse org from URL: $URL"
if [[ "${ORIGIN_ORG,,}" != "${REPO_ORG,,}" ]]; then
  die "refusing to import $URL: org '$REPO_ORG' differs from origin org '$ORIGIN_ORG'"
fi

HEAD="$(git -C "$REPO" rev-parse HEAD)"
echo "import: adding $URL as submodule at $DEST (from $SRC, HEAD $HEAD)"
# Local clones need the file transport, which Git disables by default.
git -c protocol.file.allow=always submodule add -- "$REPO" "$DEST"
git -C "$DEST" remote set-url origin "$URL"
git config --file .gitmodules "submodule.${DEST}.url" "$URL"
git add -- .gitmodules "$DEST"
echo "import: done"
