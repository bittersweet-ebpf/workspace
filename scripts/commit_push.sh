#!/usr/bin/env bash
# Commit and push this repository, including dirty submodules.
# Identity comes from config.yaml: git_user / git_email.
# Usage: ./scripts/commit_push.sh "commit message"
set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
ROOT="$(cd "$SCRIPT_DIR/.." && pwd)"
CONFIG="$ROOT/config.yaml"

die() {
  printf 'commit_push: %s\n' "$*" >&2
  exit 1
}

[[ $# -ge 1 ]] || die "Usage: $0 \"commit message\""
MSG="$1"
[[ -n "$MSG" ]] || die "commit message must not be empty"
[[ -f "$CONFIG" ]] || die "missing $CONFIG"

read_config() {
  python3 - "$CONFIG" "$1" <<'PY'
import sys, yaml
cfg = yaml.safe_load(open(sys.argv[1])) or {}
val = cfg.get(sys.argv[2])
if val is None or str(val).strip() == "":
    sys.exit(1)
print(val)
PY
}

GIT_USER="$(read_config git_user)" || die "config.yaml missing git_user"
GIT_EMAIL="$(read_config git_email)" || die "config.yaml missing git_email"

git_id() {
  git -c "user.name=$GIT_USER" -c "user.email=$GIT_EMAIL" "$@"
}

repo_dirty() {
  [[ -n "$(git status --porcelain)" ]]
}

repo_needs_push() {
  git rev-parse --verify --quiet HEAD >/dev/null 2>&1 || return 1
  local branch
  branch="$(git rev-parse --abbrev-ref HEAD)"
  if [[ "$branch" == "HEAD" ]]; then
    # Detached HEAD: only needs pushing if HEAD is not on any remote tracking branch.
    if [[ -z "$(git branch -r --contains HEAD 2>/dev/null)" ]]; then
      return 0
    fi
    return 1
  fi
  if ! git rev-parse --verify --quiet '@{u}' >/dev/null 2>&1; then
    return 0
  fi
  [[ "$(git rev-list --count '@{u}..HEAD')" -gt 0 ]]
}

sync_repo() {
  local repo="$1"
  (
    cd "$repo"
    local committed=0
    if repo_dirty; then
      git add -A
      if ! git diff --cached --quiet; then
        echo "commit_push: committing $repo"
        git_id commit -m "$MSG"
        committed=1
      fi
    fi

    if ! repo_needs_push; then
      if [[ "$committed" -eq 0 ]]; then
        echo "commit_push: up-to-date, skip: $repo"
      fi
      return 0
    fi

    local branch
    branch="$(git rev-parse --abbrev-ref HEAD)"
    [[ "$branch" != "HEAD" ]] || die "cannot push detached HEAD in $repo"
    echo "commit_push: pushing $repo ($branch)"
    git push -u origin "$branch"
  )
}

cd "$ROOT"

# Commit and push nested repositories first so the parent can record new SHAs.
if [[ -f .gitmodules ]]; then
  while read -r path; do
    [[ -n "$path" ]] || continue
    [[ -d "$path/.git" || -f "$path/.git" ]] || die "submodule not checked out: $path"
    sync_repo "$ROOT/$path"
  # $displaypath is relative to the workspace root; $sm_path is not for nested modules.
  done < <(git submodule foreach --quiet --recursive 'echo "$displaypath"')
fi

sync_repo "$ROOT"
echo "commit_push: done"
