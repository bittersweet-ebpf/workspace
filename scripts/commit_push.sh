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

commit_repo() {
  local repo="$1"
  (
    cd "$repo"
    if ! repo_dirty; then
      echo "commit_push: clean, skip commit: $repo"
      return 0
    fi
    git add -A
    if git diff --cached --quiet; then
      echo "commit_push: nothing staged, skip commit: $repo"
      return 0
    fi
    echo "commit_push: committing $repo"
    git_id commit -m "$MSG"
  )
}

push_repo() {
  local repo="$1"
  (
    cd "$repo"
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
    commit_repo "$ROOT/$path"
    push_repo "$ROOT/$path"
  done < <(git submodule foreach --quiet --recursive 'echo "$sm_path"')
fi

commit_repo "$ROOT"
push_repo "$ROOT"
echo "commit_push: done"
