#!/usr/bin/env bash
set -Eeuo pipefail

repo_root="$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")/.." && pwd -P)"
workspace_root="${UNDUGUVERO_WORKSPACE_ROOT:-$(dirname -- "$repo_root")/unduguvero}"
apply=0

while (($#)); do
  case "$1" in
    --apply) apply=1; shift ;;
    --workspace-root)
      (($# >= 2)) || exit 2
      workspace_root="$2"; shift 2 ;;
    *) echo "Usage: scripts/bootstrap-workspace.sh [--apply] [--workspace-root PATH]" >&2; exit 2 ;;
  esac
done

export GIT_PAGER=cat GH_PAGER=cat GIT_TERMINAL_PROMPT=0 GH_PROMPT_DISABLED=1
failed=0
command -v gh-unduguvero >/dev/null || { echo "[FAIL] Missing gh-unduguvero" >&2; failed=1; }
if command -v gh-unduguvero >/dev/null; then
  account="$(gh-unduguvero api user --jq .login 2>/dev/null)" || account=UNKNOWN
  [[ "$account" == unduguvero ]] || { echo "[FAIL] GitHub identity: $account" >&2; failed=1; }
fi
[[ -d "$workspace_root" ]] || { echo "[FAIL] Workspace root missing: $workspace_root" >&2; failed=1; }
[[ ! -e "$workspace_root/.git" ]] || { echo "[FAIL] Workspace root is itself a Git checkout" >&2; failed=1; }

for tool in git bash python3 uv fnm corepack; do
  if command -v "$tool" >/dev/null; then printf '[OK] tool %s\n' "$tool"; else printf '[SKIP] tool %s\n' "$tool"; fi
done

mapfile -t repos < <(python3 - "$repo_root/config/repositories.json" <<'PY'
import json,sys
print(*json.load(open(sys.argv[1]))["repositories"][:-1], sep="\n")
PY
)
for repo in "${repos[@]}"; do
  path="$workspace_root/$repo"
  if [[ -d "$path/.git" || -f "$path/.git" ]]; then
    printf '[OK] checkout %s\n' "$repo"
  else
    printf '[MISSING] checkout %s\n' "$repo"
  fi
done
if ((apply)); then
  echo "[APPLY] Missing approved repositories will only be cloned explicitly."
  for repo in "${repos[@]}"; do
    path="$workspace_root/$repo"
    if [[ -e "$path" ]]; then continue; fi
    git clone "git@github-unduguvero:unduguvero/$repo.git" "$path"
  done
  "$repo_root/scripts/restore-root-config.sh" --apply --workspace-root "$workspace_root"
fi
((failed == 0))
