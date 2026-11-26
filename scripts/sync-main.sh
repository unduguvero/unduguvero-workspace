#!/usr/bin/env bash
set -Eeuo pipefail

repo_root="$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")/.." && pwd -P)"
workspace_root="${UNDUGUVERO_WORKSPACE_ROOT:-$(dirname -- "$repo_root")/unduguvero}"
mode=--check
repositories_manifest="$repo_root/config/repositories.json"

while (($#)); do
  case "$1" in
    --check|--apply) mode="$1"; shift ;;
    --workspace-root)
      (($# >= 2)) || { echo "Missing value for --workspace-root" >&2; exit 2; }
      workspace_root="$2"; shift 2 ;;
    --repositories-manifest)
      (($# >= 2)) || { echo "Missing value for --repositories-manifest" >&2; exit 2; }
      repositories_manifest="$2"; shift 2 ;;
    *) echo "Usage: scripts/sync-main.sh [--check|--apply] [--workspace-root PATH] [--repositories-manifest PATH]" >&2; exit 2 ;;
  esac
done

export GIT_PAGER=cat GIT_TERMINAL_PROMPT=0
repos_output="$(python3 - "$repositories_manifest" <<'PY'
import json
import re
import sys

try:
    with open(sys.argv[1], encoding="utf-8") as source:
        config = json.load(source)
except (OSError, json.JSONDecodeError):
    sys.exit(1)
repos = config.get("repositories") if isinstance(config, dict) else None
if not isinstance(repos, list) or not repos or any(
    not isinstance(repo, str) or re.fullmatch(r"[a-z0-9][a-z0-9-]*", repo) is None
    for repo in repos
):
    sys.exit(1)
if len(set(repos)) != len(repos):
    sys.exit(1)
print(*repos, sep="\n")
PY
)" || { echo "Repository manifest is malformed or contains unsafe repository names." >&2; exit 1; }
mapfile -t repos <<<"$repos_output"
declare -A repo_paths=()
failed=0

repo_path() {
  if [[ "$1" == unduguvero-workspace ]]; then
    printf '%s\n' "$repo_root"
  else
    printf '%s\n' "$workspace_root/$1"
  fi
}

if [[ "$mode" == --apply ]]; then
  for repo in "${repos[@]}"; do
    path="$(repo_path "$repo")"
    [[ -d "$path/.git" || -f "$path/.git" ]] || {
      echo "[BLOCKED] missing repository: $repo"
      failed=1
      continue
    }
    fetch="$(git -C "$path" remote get-url origin 2>/dev/null || true)"
    push="$(git -C "$path" remote get-url --push origin 2>/dev/null || true)"
    expected="git@github-unduguvero:unduguvero/$repo.git"
    [[ "$fetch" == "$expected" && "$push" == "$expected" ]] || {
      echo "[BLOCKED] non-canonical fetch/push remotes: $repo"
      failed=1
      continue
    }
    printf '[FETCH] %s\n' "$repo"
    git -C "$path" fetch origin || failed=1
  done
  ((failed == 0)) || { echo "Fetch preflight failed; no branches or tracked files were changed." >&2; exit 1; }
fi

for repo in "${repos[@]}"; do
  path="$(repo_path "$repo")"
  if [[ ! -d "$path/.git" && ! -f "$path/.git" ]]; then
    echo "[BLOCKED] missing repository: $repo"
    failed=1
    continue
  fi
  repo_paths["$repo"]="$path"
  branch="$(git -C "$path" branch --show-current)"
  dirty="$(git -C "$path" status --porcelain --untracked-files=all)"
  fetch="$(git -C "$path" remote get-url origin 2>/dev/null || true)"
  push="$(git -C "$path" remote get-url --push origin 2>/dev/null || true)"
  expected="git@github-unduguvero:unduguvero/$repo.git"
  local_main="$(git -C "$path" show-ref --verify --hash refs/heads/main 2>/dev/null || true)"
  origin_main="$(git -C "$path" show-ref --verify --hash refs/remotes/origin/main 2>/dev/null || true)"
  reason=""
  expected_root="$(realpath -e -- "$path" 2>/dev/null || true)"
  actual_root="$(git -C "$path" rev-parse --show-toplevel 2>/dev/null || true)"
  [[ -n "$expected_root" && "$actual_root" == "$expected_root" ]] || reason="repository root ownership mismatch"
  [[ "$branch" == main ]] || reason="${reason:+$reason; }current branch is $branch"
  [[ -z "$dirty" ]] || reason="${reason:+$reason; }working tree is dirty"
  [[ "$fetch" == "$expected" && "$push" == "$expected" ]] || reason="${reason:+$reason; }fetch/push remotes are not canonical"
  [[ -n "$local_main" && -n "$origin_main" ]] || reason="${reason:+$reason; }local or cached origin main is unavailable"
  if [[ -n "$local_main" && -n "$origin_main" ]] && ! git -C "$path" merge-base --is-ancestor "$local_main" "$origin_main"; then
    reason="${reason:+$reason; }local main is ahead of or diverged from origin/main"
  fi
  unintegrated_branches=()
  if [[ -n "$local_main" ]]; then
    while read -r local_branch branch_tip; do
      [[ "$local_branch" == main ]] && continue
      if ! git -C "$path" merge-base --is-ancestor "$branch_tip" "$local_main"; then
        unintegrated_branches+=("$local_branch")
      fi
    done < <(git -C "$path" for-each-ref --format='%(refname:short) %(objectname)' refs/heads)
  fi
  if ((${#unintegrated_branches[@]})); then
    reason="${reason:+$reason; }unintegrated local commits on ${unintegrated_branches[*]}"
  fi
  worktree_count="$(git -C "$path" worktree list --porcelain 2>/dev/null | sed -n 's/^worktree //p' | wc -l)"
  printf '[INFO] %s registered worktree(s)\n' "$worktree_count"
  if ((worktree_count > 1)); then
    reason="${reason:+$reason; }linked worktree(s) require manual review"
  fi
  if [[ -n "$reason" ]]; then
    printf '[BLOCKED] %s: %s\n' "$repo" "$reason"
    failed=1
  else
    behind="$(git -C "$path" rev-list --count "$local_main..$origin_main")"
    printf '[READY] %s branch=main behind=%s\n' "$repo" "$behind"
  fi
done

((failed == 0)) || { echo "Preflight failed; no branch was switched or fast-forwarded." >&2; exit 1; }

if [[ "$mode" == --apply ]]; then
  for repo in "${repos[@]}"; do
    path="${repo_paths[$repo]}"
    git -C "$path" merge --ff-only origin/main
  done
else
  echo "Preflight passed. No repository was modified. Use --apply to fetch and fast-forward clean main branches."
fi
