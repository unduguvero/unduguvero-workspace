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
if [[ -d "$workspace_root" ]]; then
  root_lexical="$(realpath -m -s -- "$workspace_root")"
  root_real="$(realpath -e -- "$workspace_root")"
  if [[ "$root_lexical" != "$root_real" ]]; then
    echo "[FAIL] Workspace root contains a symlink: $workspace_root" >&2
    failed=1
  else
    workspace_root="$root_real"
  fi
fi
if [[ -e "$workspace_root/.git" || -L "$workspace_root/.git" ]]; then
  echo "[FAIL] Workspace root is itself a Git checkout" >&2
  failed=1
elif [[ -d "$workspace_root" ]] && git -C "$workspace_root" rev-parse --show-toplevel >/dev/null 2>&1; then
  echo "[FAIL] Workspace root is inside a Git checkout" >&2
  failed=1
fi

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
    expected="git@github-unduguvero:unduguvero/$repo.git"
    fetch="$(git -C "$path" remote get-url origin 2>/dev/null || true)"
    push="$(git -C "$path" remote get-url --push origin 2>/dev/null || true)"
    if [[ "$fetch" == "$expected" && "$push" == "$expected" ]]; then
      printf '[OK] checkout and canonical remotes %s\n' "$repo"
    else
      printf '[FAIL] checkout has non-canonical remotes %s\n' "$repo"
      failed=1
    fi
  else
    printf '[MISSING] checkout %s\n' "$repo"
  fi
done

if ((apply && failed != 0)); then
  echo "Validation failed; no repositories were cloned and no root files were restored." >&2
  exit 1
fi

if ((apply == 0 && failed == 0)); then
  if ! python3 "$repo_root/scripts/workspace_config_audit.py" check-sync \
    --workspace-root "$workspace_root" \
    --template-dir "$repo_root/root-files" \
    --manifest "$repo_root/config/root-files-manifest.json"; then
    failed=1
  fi
fi

if ((apply)); then
  echo "[APPLY] Restoring only missing approved root files before any clone."
  "$repo_root/scripts/restore-root-config.sh" --apply --workspace-root "$workspace_root" || {
    echo "Root restoration preflight failed; no repositories were cloned." >&2
    exit 1
  }
  python3 "$repo_root/scripts/workspace_config_audit.py" check-sync \
    --workspace-root "$workspace_root" \
    --template-dir "$repo_root/root-files" \
    --manifest "$repo_root/config/root-files-manifest.json" || {
    echo "Canonical configuration parity failed; no repositories were cloned." >&2
    exit 1
  }
  echo "[APPLY] Missing approved repositories will only be cloned explicitly."
  for repo in "${repos[@]}"; do
    path="$workspace_root/$repo"
    if [[ -e "$path" ]]; then continue; fi
    git clone "git@github-unduguvero:unduguvero/$repo.git" "$path"
  done
  python3 "$repo_root/scripts/workspace_config_audit.py" check-sync \
    --workspace-root "$workspace_root" \
    --template-dir "$repo_root/root-files" \
    --manifest "$repo_root/config/root-files-manifest.json"
fi
((failed == 0))
