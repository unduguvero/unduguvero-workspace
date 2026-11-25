#!/usr/bin/env bash
set -Eeuo pipefail

repo_root="$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")/.." && pwd -P)"
workspace_root="${UNDUGUVERO_WORKSPACE_ROOT:-$(dirname -- "$repo_root")/unduguvero}"
export GIT_PAGER=cat GH_PAGER=cat GIT_TERMINAL_PROMPT=0
failed=0

[[ -d "$workspace_root" ]] || { echo "[FAIL] Missing workspace root" >&2; exit 1; }
[[ ! -e "$workspace_root/.git" ]] || { echo "[FAIL] Workspace root is a Git checkout" >&2; exit 1; }

if command -v gh-unduguvero >/dev/null; then
  account="$(gh-unduguvero api user --jq .login 2>/dev/null || echo UNKNOWN)"
  [[ "$account" == unduguvero ]] || failed=1
  echo "GitHub identity: $account"
else
  echo "[FAIL] gh-unduguvero unavailable"; failed=1
fi

for repo in uvse uvse-api uvse-web uvse-mobile uvse-nativekit uvse-surfacekit uvse-design-tokens unduguvero-workspace; do
  if [[ "$repo" == unduguvero-workspace ]]; then path="$repo_root"; else path="$workspace_root/$repo"; fi
  [[ -d "$path/.git" || -f "$path/.git" ]] || { echo "[MISSING] $repo"; continue; }
  name="$(git -C "$path" config user.name 2>/dev/null || true)"
  email="$(git -C "$path" config user.email 2>/dev/null || true)"
  fetch="$(git -C "$path" remote get-url origin 2>/dev/null || true)"
  push="$(git -C "$path" remote get-url --push origin 2>/dev/null || true)"
  [[ "$fetch" == "git@github-unduguvero:unduguvero/$repo.git" && "$push" == "$fetch" ]] || { echo "[FAIL] remote $repo"; failed=1; }
  [[ "$name" == "Undugu Vero" && "$email" == "316181299+unduguvero@users.noreply.github.com" ]] || { echo "[FAIL] author $repo"; failed=1; }
done

for port in 8100 8101 8102 8103 8081 8082 8084 5546 32768 3000 5173; do
  if command -v ss >/dev/null && ss -ltn "sport = :$port" 2>/dev/null | tail -n +2 | grep -q .; then
    echo "[OCCUPIED] port $port"
  else
    echo "[FREE] port $port"
  fi
done

((failed == 0))
