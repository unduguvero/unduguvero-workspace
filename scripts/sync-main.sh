#!/usr/bin/env bash
set -Eeuo pipefail

repo_root="$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")/.." && pwd -P)"
workspace_root="${UNDUGUVERO_WORKSPACE_ROOT:-/home/mianni/Projects/unduguvero}"
apply=0
[[ "${1:-}" == "" || "${1:-}" == --check ]] || [[ "${1:-}" == --apply ]] || { echo "Usage: scripts/sync-main.sh [--check|--apply]" >&2; exit 2; }
[[ "${1:-}" != --apply ]] || apply=1
export GIT_PAGER=cat GIT_TERMINAL_PROMPT=0

mapfile -t repos < <(python3 - "$repo_root/config/repositories.json" <<'PY'
import json,sys
print(*json.load(open(sys.argv[1]))["repositories"], sep="\n")
PY
)
failed=0
for repo in "${repos[@]}"; do
  path="$workspace_root/$repo"
  [[ "$repo" == unduguvero-workspace ]] && path="$repo_root"
  [[ -d "$path/.git" || -f "$path/.git" ]] || { echo "[SKIP] missing $repo"; continue; }
  branch="$(git -C "$path" branch --show-current)"
  dirty="$(git -C "$path" status --porcelain --untracked-files=all)"
  fetch="$(git -C "$path" remote get-url origin 2>/dev/null || true)"
  push="$(git -C "$path" remote get-url --push origin 2>/dev/null || true)"
  expected="git@github-unduguvero:unduguvero/$repo.git"
  [[ "$branch" == main && -z "$dirty" && "$fetch" == "$expected" && "$push" == "$expected" ]] || {
    echo "[BLOCKED] $repo: branch=$branch dirty=$([[ -n "$dirty" ]] && echo yes || echo no) remotes=$([[ "$fetch" == "$expected" && "$push" == "$expected" ]] && echo canonical || echo mismatch)"
    failed=1
  }
done
((failed == 0)) || { echo "Preflight failed; no repository was switched or fast-forwarded." >&2; exit 1; }

if ((apply)); then
  for repo in "${repos[@]}"; do
    path="$workspace_root/$repo"
    [[ "$repo" == unduguvero-workspace ]] && path="$repo_root"
    git -C "$path" fetch origin
    git -C "$path" merge --ff-only origin/main
  done
else
  echo "Preflight passed. Run with --apply only to explicitly fast-forward clean main checkouts."
fi
